"""Transport regression tests; native Ledger/writer boundaries are mocked.

Normalization, fingerprints, JSON note loading, lineage folding, and
reconciliation execute their real implementations. These are not native ABI or
model-behavior conformance tests.
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


A = load("synesthesia_admission_test_adapter", "synesthesia_memory_note.py")
R = load("synesthesia_admission_test_reconcile", "source-memory-reconcile.py")
DEFINITION = {"id": "synesthesia/protocol", "abi": "ledger-artifact-abi/v1", "digest": "test-digest"}


def sid(n):
    return f"SYN-20261001T000000Z-{n:016x}"


def raw_record(n, kind="mapping-endorsement", operation="assert", prior=None):
    payload = {
        "sensory_phrase": "resonant chamber",
        "engineering_translation": "inward dependency contracts",
        "activation_boundary": "explicit architectural explanation",
        "non_activation_boundary": "literal syntax",
        "verification": "identify actual imports and boundaries",
    }
    authority = "explicit-user-endorsement"
    if kind == "mapping-correction":
        authority = "explicit-user-correction"
        payload["engineering_translation"] = "ports owned by the domain"
    elif kind == "mapping-rejection":
        authority = "explicit-user-rejection"
        payload.pop("engineering_translation")
        payload["rejection_reason"] = "misleading acoustic implication"
    elif kind == "activation-boundary":
        payload = {key: payload[key] for key in (
            "activation_boundary", "non_activation_boundary", "verification"
        )}
    elif kind == "boundary-retraction":
        authority = "explicit-user-correction"
        payload = {"retracted_boundary": "explicit architectural explanation",
                   "reason": "withdraw this rule", "verification": "do not reuse"}
    return {
        "id": sid(n), "logical_kind": kind,
        "kind": A.LOGICAL_TO_PHYSICAL_KIND[kind], "operation": operation,
        "authority": authority, "summary": f"Event {n}",
        "scope": {"kind": "repo", "repo": "tkersey/dotfiles", "paths": []},
        "source_refs": [{"kind": "user-endorsement", "ref": f"test:{n}", "summary": "Explicit test authority"}],
        "related_ids": [prior] if prior and operation != "supersede" else [],
        "supersedes_id": prior if operation == "supersede" else None,
        "payload": payload,
    }


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "home"
        memory_root = self.home / "memories_v2"
        extension_root = memory_root / "extensions/synesthesia"
        self.layout = A.MemoryLayout("synesthesia", self.home, "v2", memory_root, extension_root,
                                     extension_root / "notes", extension_root / "instructions.md",
                                     extension_root / "resources")
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()
        self.records = {}
        self.serial = 0
        for name, value in (
            ("layout_for", self.layout),
            ("selected_layout", self.layout),
            ("find_ledger_binary", Path("/test/ledger")),
            ("_inspect_source_ledger", {"healthy": True, "status": "current", "result": {"definition": DEFINITION}}),
            ("_validate_submission_with_ledger", {"definition": DEFINITION}),
        ):
            mocker = patch.object(A, name, return_value=value)
            mocker.start()
            self.addCleanup(mocker.stop)
        mocker = patch.object(A.AdmissionResolver, "_record", side_effect=lambda ident: copy.deepcopy(self.records[ident]))
        self.record_reader = mocker.start()
        self.addCleanup(mocker.stop)
        self.record_patch = mocker

    def resolver(self):
        return A.AdmissionResolver(self.repo, self.home)

    def event(self, *args, **kwargs):
        record = raw_record(*args, **kwargs)
        self.records[record["id"]] = record
        return record["id"]

    def store(self, prepared):
        self.serial += 1
        normalized = copy.deepcopy(prepared["normalized"])
        fingerprint = prepared["writer_fingerprint"]
        note_id = f"MSN-20261001T000{self.serial:03d}Z-{fingerprint[:16]}"
        value = dict(normalized, id=note_id, kind=prepared["physical_kind"],
                     captured_at=f"2026-10-01T00:{self.serial // 60:02d}:{self.serial % 60:02d}Z",
                     fingerprint=fingerprint, extension="synesthesia")
        directory = A.notes_directory(self.home)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{note_id}.md"
        path.write_bytes(A.canonical_json_bytes(value))
        return note_id, path

    def admit_fixture(self, ident):
        return self.store(self.resolver().prepare(ident))

    def test_first_admission_preserves_canonical_input_and_provenance(self):
        ident = self.event(1)
        before = copy.deepcopy(self.records)
        prepared = self.resolver().prepare(ident)
        self.assertEqual(self.records, before)
        self.assertIsNone(prepared["existing_note_id"])
        self.assertIn(ident, [r["ref"] for r in prepared["normalized"]["source_refs"]])
        self.assertFalse(prepared["storage_mutated"])

    def test_existing_legacy_snapshot_is_reused_without_rewriting(self):
        ident = self.event(1)
        raw = {k: v for k, v in self.records[ident].items() if k not in {"id", "logical_kind", "kind"}}
        normalized = A._normalize_writer_input(raw)
        note_id, path = self.store({"normalized": normalized, "physical_kind": "mapping-endorsement",
                                   "writer_fingerprint": A.canonical_fingerprint("mapping-endorsement", normalized)})
        before = path.read_bytes()
        prepared = self.resolver().prepare(ident)
        self.assertEqual(prepared["existing_note_id"], note_id)
        self.assertEqual(prepared["normalized"], normalized)
        self.assertEqual(path.read_bytes(), before)

    def test_confirmation_resolves_canonical_relationship(self):
        first = self.event(1)
        note_id, _ = self.admit_fixture(first)
        confirm = self.event(2, "mapping-confirmation", "confirm", first)
        prepared = self.resolver().prepare(confirm)
        self.assertEqual(prepared["normalized"]["related_ids"], [note_id])
        self.assertIn(first, [r["ref"] for r in prepared["normalized"]["source_refs"]])
        self.store(prepared)
        projection = A.build_digest_projection(self.home)
        self.assertEqual(projection["active_mappings"][0]["confirmation_count"], 1)
        self.assertEqual(projection["unresolved_events"], [])

    def test_mixed_canonical_and_note_references_preserve_unique_relationships(self):
        first = self.event(1)
        note_id, _ = self.admit_fixture(first)
        confirm = self.event(2, "mapping-confirmation", "confirm", first)
        self.records[confirm]["related_ids"].append(note_id)
        prepared = self.resolver().prepare(confirm)
        self.assertEqual(prepared["normalized"]["related_ids"], [note_id])
        self.assertIn(first, [r["ref"] for r in prepared["normalized"]["source_refs"]])

    def test_correction_rejection_and_reopening_fold_in_one_lineage(self):
        first = self.event(1)
        self.admit_fixture(first)
        correction = self.event(2, "mapping-correction", "supersede", first)
        prepared = self.resolver().prepare(correction)
        self.assertTrue(prepared["normalized"]["supersedes_id"].startswith("MSN-"))
        self.store(prepared)
        rejection = self.event(3, "mapping-rejection", "reject", correction)
        self.admit_fixture(rejection)
        projection = A.build_digest_projection(self.home)
        self.assertEqual(len(projection["inactive_entries"]), 1)
        self.assertEqual(projection["active_mappings"], [])
        reopen = self.event(4, "mapping-endorsement", "reopen", rejection)
        self.admit_fixture(reopen)
        projection = A.build_digest_projection(self.home)
        self.assertEqual(projection["active_mappings"][0]["state"], "reopened")
        self.assertEqual(len(projection["active_mappings"][0]["events"]), 4)
        self.assertEqual(projection["unresolved_events"], [])

    def test_boundary_retraction_and_reopening(self):
        first = self.event(1, "activation-boundary")
        self.admit_fixture(first)
        retract = self.event(2, "boundary-retraction", "retract", first)
        self.admit_fixture(retract)
        reopen = self.event(3, "activation-boundary", "reopen", retract)
        self.admit_fixture(reopen)
        projection = A.build_digest_projection(self.home)
        self.assertEqual(projection["active_boundaries"][0]["state"], "reopened")
        self.assertEqual(projection["unresolved_events"], [])

    def test_missing_prior_admission_blocks_without_backfill(self):
        first = self.event(1)
        correction = self.event(2, "mapping-correction", "supersede", first)
        with self.assertRaisesRegex(A.ValidationError, "not admitted"):
            self.resolver().prepare(correction)
        self.assertFalse(A.notes_directory(self.home).exists())

    def test_duplicate_normalization_is_stable(self):
        ident = self.event(1)
        prepared = self.resolver().prepare(ident)
        note_id, _ = self.store(prepared)
        again = self.resolver().prepare(ident)
        self.assertEqual(again["existing_note_id"], note_id)
        self.assertEqual(again["normalized"], prepared["normalized"])

    def test_ambiguous_fingerprint_fails_closed(self):
        ident = self.event(1)
        prepared = self.resolver().prepare(ident)
        self.store(prepared)
        self.store(prepared)
        with self.assertRaisesRegex(A.ValidationError, "ambiguous"):
            self.resolver().prepare(ident)

    def test_unresolved_prior_note_cannot_be_reused(self):
        ident = self.event(1, "mapping-confirmation", "confirm", "MSN-20261001T000000Z-0000000000000000")
        raw = {k: v for k, v in self.records[ident].items() if k not in {"id", "logical_kind", "kind"}}
        normalized = A._normalize_writer_input(raw)
        self.store({"normalized": normalized, "physical_kind": "mapping-endorsement",
                    "writer_fingerprint": A.canonical_fingerprint("mapping-endorsement", normalized)})
        with self.assertRaisesRegex(A.ValidationError, "unresolved note"):
            self.resolver().prepare(ident)

    def test_cycles_fail_closed(self):
        first = self.event(1, "mapping-confirmation", "confirm", sid(2))
        self.event(2, "mapping-confirmation", "confirm", first)
        with self.assertRaisesRegex(A.ValidationError, "cycle"):
            self.resolver().prepare(first)

    def test_independent_reconciliation_reads_do_not_exhaust_chain_budget(self):
        resolver = self.resolver()
        for n in range(1, 260):
            resolver.prepare(self.event(n))
        self.assertEqual(len(resolver.cache), 259)

    def test_optional_relationship_defaults_match_projection(self):
        ident = self.event(1)
        del self.records[ident]["related_ids"]
        del self.records[ident]["supersedes_id"]
        prepared = self.resolver().prepare(ident)
        self.assertEqual(prepared["normalized"]["related_ids"], [])
        self.assertIsNone(prepared["normalized"]["supersedes_id"])

    def test_reserved_provenance_cannot_be_forged_in_new_source(self):
        ident = self.event(1)
        self.records[ident]["source_refs"][0]["kind"] = "synesthesia-canonical-event"
        with self.assertRaisesRegex(A.ValidationError, "reserved"):
            self.resolver().prepare(ident)

    def test_exact_canonical_id_required(self):
        with self.assertRaisesRegex(A.ValidationError, "exact SYN"):
            self.resolver().prepare(sid(1) + "-extra")

    def test_projection_checks_identity_closure_and_read_only_boundary(self):
        ident = self.event(1)
        self.record_patch.stop()
        resolver = self.resolver()
        event = dict(source="synesthesia", syn_id=ident, record=self.records[ident],
                     **{k: self.records[ident][k] for k in ("kind", "logical_kind", "operation")})
        envelope = dict(schema="ledger-projection-result/v1", projection="record", definition=DEFINITION,
                        authority_granted=False, storage_mutated=False, data=event)
        def run(value):
            with patch.object(A.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(value).encode(), b"")) as call:
                result = resolver._record(ident)
                self.assertIn("project", call.call_args.args[0])
                self.assertNotIn("transact", call.call_args.args[0])
                return result
        self.assertEqual(run(envelope), self.records[ident])
        for field, value in (("storage_mutated", True), ("authority_granted", True),
                             ("definition", dict(DEFINITION, digest="wrong")),
                             ("data", dict(event, syn_id=sid(2)))):
            with self.subTest(field=field), self.assertRaises(A.ValidationError):
                run(dict(envelope, **{field: value}))

    def test_reconciliation_uses_resolved_transport_fingerprint(self):
        first = self.event(1)
        self.admit_fixture(first)
        correction = self.event(2, "mapping-correction", "supersede", first)
        self.admit_fixture(correction)
        notes = [json.loads(p.read_text()) for p in A.notes_directory(self.home).glob("*.md")]
        report = R.source_report("synesthesia", [{"syn_id": x, "logical_kind": self.records[x]["logical_kind"]} for x in (first, correction)], notes,
            ledger="/test/ledger", cwd=self.repo, eligibility={}, compiled_corpus=[], unreadable_phase2=[],
            synesthesia_adapter=A, repository_identity="tkersey/dotfiles", standalone_note_ids=set(),
            fallback_show_count=0, codex_home=self.home)
        self.assertEqual(report["counts"]["admitted"], 2)
        self.assertEqual(report["orphan_note_ids"], [])

    def test_reconciliation_source_id_is_exact_and_unambiguous(self):
        note = {"source_refs": [{"kind": "synesthesia-canonical-event", "ref": sid(1)}]}
        self.assertEqual(R.note_source_id("synesthesia", note), sid(1))
        note["source_refs"][0]["ref"] += "-extra"
        self.assertIsNone(R.note_source_id("synesthesia", note))

    def test_low_level_append_rejects_canonical_relationships(self):
        with self.assertRaisesRegex(A.ValidationError, "MSN"):
            A._require_note_relationships({"related_ids": [sid(1)]})
        A._require_note_relationships({"related_ids": ["MSN-20261001T000000Z-0000000000000001"]})

    def test_writer_failure_and_dry_run_do_not_refresh_digest(self):
        args = argparse.Namespace(codex_home=str(self.home), dry_run=False)
        with patch.object(A, "find_memory_note_binary", return_value=Path("/test/memory-note")), \
             patch.object(A.subprocess, "run", return_value=subprocess.CompletedProcess([], 2, b"", b"")), \
             patch.object(A, "generate_memory_digest") as digest:
            self.assertEqual(A._append_normalized("mapping-endorsement", {"related_ids": []}, args), 2)
            digest.assert_not_called()
        args.dry_run = True
        with patch.object(A, "find_memory_note_binary", return_value=Path("/test/memory-note")), \
             patch.object(A.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, b"", b"")), \
             patch.object(A, "generate_memory_digest") as digest:
            self.assertEqual(A._append_normalized("mapping-endorsement", {"related_ids": []}, args), 0)
            digest.assert_not_called()

    def test_digest_failure_does_not_rollback_successful_writer(self):
        args = argparse.Namespace(codex_home=str(self.home), dry_run=False)
        with patch.object(A, "find_memory_note_binary", return_value=Path("/test/memory-note")), \
             patch.object(A.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, b"", b"")), \
             patch.object(A, "generate_memory_digest", side_effect=RuntimeError("test digest failure")), \
             patch.object(A.sys, "stderr", new_callable=io.StringIO) as stderr:
            self.assertEqual(A._append_normalized("mapping-endorsement", {"related_ids": []}, args), 0)
            self.assertIn("memory-digest warning", stderr.getvalue())

    def test_inspect_admission_never_calls_writer_or_digest(self):
        ident = self.event(1)
        args = argparse.Namespace(command="inspect-admission", repo=str(self.repo), codex_home=str(self.home), id=ident)
        with patch.object(A, "_append_normalized") as writer, patch.object(A, "generate_memory_digest") as digest, \
             patch.object(A.sys, "stdout", new_callable=io.StringIO):
            self.assertEqual(A.cmd_admission(args), 0)
            writer.assert_not_called()
            digest.assert_not_called()

    def test_digest_output_rejects_protected_memory_paths_and_partial_default(self):
        default_path = A.default_digest_path(self.home)
        forbidden = (
            self.layout.notes_dir / "MSN-20261001T000000Z-0000000000000001.md",
            self.layout.resources_dir / ".." / "notes" / "MSN-escape.md",
            self.layout.memory_root / "memory_summary.md",
            self.layout.memory_root / "extensions/learnings/notes/MSN-1.md",
            self.layout.instructions_path,
            self.home / "memories" / "MEMORY.md",
            self.repo / ".ledger" / "synesthesia" / "events.jsonl",
        )
        for target in forbidden:
            with self.subTest(target=target), self.assertRaises(A.ValidationError):
                A.generate_memory_digest(self.home, output=target)
        for kwargs in ({"include_inactive": False}, {"limit": 1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(A.ValidationError):
                A.generate_memory_digest(self.home, output=default_path, **kwargs)

    def test_digest_output_rejects_symlink_parent_traversal_and_case_aliases(self):
        default_path = A.default_digest_path(self.home)
        outside = Path(self.temp.name) / "outside" / "nested"
        outside.mkdir(parents=True, exist_ok=True)
        link = Path(self.temp.name) / "sym"
        link.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(A.ValidationError, "symlink"):
            A.generate_memory_digest(self.home, output=link / ".." / "escape.md")
        case_forbidden = (
            self.home / "MEMORIES" / "MEMORY.md",
            self.home / "MEMORIES_V2" / "memory_summary.md",
            self.layout.memory_root / "EXTENSIONS" / "synesthesia" / "NOTES" / "MSN-1.md",
            self.repo / ".LEDGER" / "synesthesia" / "events.jsonl",
        )
        for target in case_forbidden:
            with self.subTest(target=target), self.assertRaises(A.ValidationError):
                A.generate_memory_digest(self.home, output=target)
        case_default = default_path.parent / default_path.name.upper()
        for kwargs in ({"include_inactive": False}, {"limit": 1}):
            with self.subTest(kwargs=kwargs, phase="missing"), self.assertRaises(A.ValidationError):
                A.generate_memory_digest(self.home, output=case_default, **kwargs)
        default_path.parent.mkdir(parents=True, exist_ok=True)
        default_path.write_text("existing\n", encoding="utf-8")
        ext_dir = Path(self.temp.name) / "external-shared"
        ext_dir.mkdir(exist_ok=True)
        ext_dir.chmod(0o755)
        hardlink = ext_dir / "default-hardlink.md"
        hardlink.hardlink_to(default_path)
        existing_aliases = [hardlink]
        if A._safe_samefile(default_path, case_default):
            existing_aliases.append(case_default)
        for target in existing_aliases:
            with self.subTest(target=target, phase="existing"), self.assertRaises(A.ValidationError):
                A.generate_memory_digest(self.home, output=target, include_inactive=False)
        # Full export via external hardlink detaches the hardlink without mutating default_path
        # or chmodding the unowned external directory.
        default_path.parent.chmod(0o755)
        with patch.object(A, "_require_synesthesia_validator", return_value=Path("/test/ledger")):
            written = A.generate_memory_digest(self.home, output=hardlink, generated_at="2026-10-01T00:00:00Z")
            self.assertEqual(written["status"], "written")
            self.assertEqual(ext_dir.stat().st_mode & 0o777, 0o755)
            self.assertFalse(A._safe_samefile(default_path, hardlink))
            self.assertEqual(default_path.read_text(encoding="utf-8"), "existing\n")
            cached = A.generate_memory_digest(self.home, output=hardlink, generated_at="2026-10-01T00:01:00Z")
            self.assertEqual(cached["status"], "current")
            nested = ext_dir / "new-a" / "new-b" / "export.md"
            A.generate_memory_digest(self.home, output=nested, generated_at="2026-10-01T00:02:00Z")
            self.assertEqual(ext_dir.stat().st_mode & 0o777, 0o755)
            self.assertEqual((ext_dir / "new-a").stat().st_mode & 0o777, 0o700)
            self.assertEqual((ext_dir / "new-a" / "new-b").stat().st_mode & 0o777, 0o700)
            A.generate_memory_digest(self.home, generated_at="2026-10-01T00:03:00Z")
            self.assertEqual(default_path.parent.stat().st_mode & 0o777, 0o700)
        # Non-directory and nonexistent intermediate parent traversals before normpath are rejected.
        readme = ext_dir / "README.md"
        readme.write_text("file\n", encoding="utf-8")
        with self.assertRaisesRegex(A.ValidationError, "non-directory"):
            A.generate_memory_digest(self.home, output=readme / ".." / "sibling.md")
        with self.assertRaisesRegex(A.ValidationError, "nonexistent"):
            A.generate_memory_digest(self.home, output=ext_dir / "missing" / "sub" / ".." / "sibling.md")
        self.assertFalse((ext_dir / "sibling.md").exists())
        # Symlinked layout.resources_dir cannot grant write or chmod authority over external or notes dirs.
        alt_home = Path(self.temp.name).resolve() / "alt-codex"
        alt_memory = alt_home / "memories_v2"
        alt_syn = alt_memory / "extensions" / "synesthesia"
        alt_notes = alt_syn / "notes"
        alt_notes.mkdir(parents=True)
        alt_layout = A.MemoryLayout(
            "synesthesia", alt_home, "v2", alt_memory, alt_syn,
            alt_notes, alt_syn / "instructions.md", alt_syn / "resources",
        )
        shared = Path(self.temp.name).resolve() / "shared-target"
        shared.mkdir()
        shared.chmod(0o755)
        with (
            patch.object(A, "layout_for", return_value=alt_layout),
            patch.object(A, "selected_layout", return_value=alt_layout),
            patch.object(A, "_require_synesthesia_validator", return_value=Path("/test/ledger")),
        ):
            (alt_syn / "resources").symlink_to(shared, target_is_directory=True)
            with self.assertRaisesRegex(A.ValidationError, "symlink"):
                A.generate_memory_digest(alt_home, output=shared / "out.md")
            self.assertEqual(shared.stat().st_mode & 0o777, 0o755)
            self.assertFalse((shared / "out.md").exists())
            (alt_syn / "resources").unlink()
            (alt_syn / "resources").symlink_to(alt_notes, target_is_directory=True)
            with self.assertRaisesRegex(A.ValidationError, "symlink"):
                A.generate_memory_digest(alt_home, output=alt_notes / "MSN-forged.md")
            self.assertFalse((alt_notes / "MSN-forged.md").exists())
        # Concurrent swap of verified owned resources dir is rejected before any fchmod or write.
        swap_home = Path(self.temp.name).resolve() / "swap-codex"
        swap_res = swap_home / "memories_v2" / "extensions" / "synesthesia" / "resources"
        swap_res.mkdir(parents=True)
        anchor = A._capture_owned_anchor(swap_res)
        backup = swap_home / "resources-old"
        swap_res.rename(backup)
        replacement = swap_home / "unowned-replacement"
        replacement.mkdir()
        replacement.chmod(0o755)
        replacement.rename(swap_res)
        with self.assertRaisesRegex(A.ValidationError, "changed during digest write"):
            A._atomic_write_regular(swap_res / "sub" / "digest.md", b"x", owned_anchor=anchor)
        self.assertEqual(swap_res.stat().st_mode & 0o777, 0o755)
        self.assertFalse((swap_res / "sub").exists())
        # Swapping an intermediate parent to a symlink after anchor capture is caught via O_NOFOLLOW.
        swap_res.rmdir()
        swap_res.symlink_to(shared, target_is_directory=True)
        with self.assertRaisesRegex(A.ValidationError, "symlink"):
            A._atomic_write_regular(swap_res / "sub" / "digest.md", b"x", owned_anchor=anchor)
        self.assertEqual(shared.stat().st_mode & 0o777, 0o755)
        self.assertFalse((shared / "sub").exists())

        # Moving an existing owned anchor away rejects without recreating a stray directory.
        swap_res.unlink()
        with self.assertRaisesRegex(A.ValidationError, "disappeared during digest write"):
            A._atomic_write_regular(swap_res / "sub" / "digest.md", b"x", owned_anchor=anchor)
        self.assertFalse(swap_res.exists())
        self.assertFalse(swap_res.is_symlink())
        # Restoring an existing anchor fails closed when a missing suffix component drifts.
        missing_home = Path(self.temp.name).resolve() / "missing-codex"
        missing_syn = missing_home / "memories_v2" / "extensions" / "synesthesia"
        missing_syn.mkdir(parents=True)
        missing_anchor = A._capture_owned_anchor(missing_syn / "resources")
        with self.assertRaisesRegex(A.ValidationError, "drifted during digest write"):
            A._atomic_write_regular(missing_syn / "other" / "digest.md", b"x", owned_anchor=missing_anchor)
        self.assertFalse((missing_syn / "other").exists())
        # Search-only (0111) ancestor directories remain traversable for digest writes via O_SEARCH / O_PATH.
        if hasattr(os, "O_SEARCH") or hasattr(os, "O_PATH"):
            gate = Path(self.temp.name).resolve() / "search-only-gate"
            inner_home = gate / "codex"
            inner_mem = inner_home / "memories_v2"
            inner_syn = inner_mem / "extensions" / "synesthesia"
            inner_res = inner_syn / "resources"
            inner_res.mkdir(parents=True)
            inner_res.chmod(0o755)
            inner_layout = A.MemoryLayout(
                "synesthesia", inner_home, "v2", inner_mem, inner_syn,
                inner_syn / "notes", inner_syn / "instructions.md", inner_res,
            )
            gate.chmod(0o111)
            self.addCleanup(lambda: gate.exists() and gate.chmod(0o755))
            try:
                with (
                    patch.object(A, "layout_for", return_value=inner_layout),
                    patch.object(A, "selected_layout", return_value=inner_layout),
                    patch.object(A, "_require_synesthesia_validator", return_value=Path("/test/ledger")),
                ):
                    res = A.generate_memory_digest(inner_home, generated_at="2026-10-01T00:05:00Z")
                self.assertEqual(res["status"], "written")
                self.assertEqual(inner_res.stat().st_mode & 0o777, 0o700)
                self.assertTrue((inner_res / A.DIGEST_FILENAME).is_file())
            finally:
                gate.chmod(0o755)
        # Moving the destination directory concurrently before replace returns raises ValidationError.
        race_dir = Path(self.temp.name).resolve() / "race-dir"
        moved_dir = Path(self.temp.name).resolve() / "race-dir-moved"
        race_dir.mkdir()
        real_replace = os.replace
        def moving_replace(src, dst, **kwargs):
            race_dir.rename(moved_dir)
            return real_replace(src, dst, **kwargs)
        with patch.object(A.os, "replace", side_effect=moving_replace):
            with self.assertRaisesRegex(A.ValidationError, "changed during write"):
                A._atomic_write_regular(race_dir / "digest.md", b"payload")
        self.assertFalse((race_dir / "digest.md").exists())

    def test_digest_cache_checks_requested_render_mode_and_limit(self):
        self.layout.notes_dir.mkdir(parents=True, exist_ok=True)
        export = Path(self.temp.name) / "export.md"
        with patch.object(A, "_require_synesthesia_validator", return_value=Path("/test/ledger")):
            full = A.generate_memory_digest(self.home, output=export, generated_at="2026-10-01T00:00:00Z")
            self.assertEqual(full["status"], "written")
            self.assertIn("render_mode: full\n", export.read_text(encoding="utf-8"))
            same = A.generate_memory_digest(self.home, output=export, generated_at="2026-10-01T00:01:00Z")
            self.assertEqual(same["status"], "current")
            partial = A.generate_memory_digest(
                self.home,
                output=export,
                include_inactive=False,
                generated_at="2026-10-01T00:02:00Z",
            )
            self.assertEqual(partial["status"], "written")
            self.assertIn("render_mode: active-only\n", export.read_text(encoding="utf-8"))
            limited = A.generate_memory_digest(
                self.home,
                output=export,
                include_inactive=False,
                limit=5,
                generated_at="2026-10-01T00:03:00Z",
            )
            self.assertEqual(limited["status"], "written")
            self.assertIn("entry_limit: 5\n", export.read_text(encoding="utf-8"))
            limited_same = A.generate_memory_digest(
                self.home,
                output=export,
                include_inactive=False,
                limit=5,
                generated_at="2026-10-01T00:04:00Z",
            )
            self.assertEqual(limited_same["status"], "current")


if __name__ == "__main__":
    unittest.main()
