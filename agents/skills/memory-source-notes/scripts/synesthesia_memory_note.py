#!/usr/bin/env -S uv run --no-project python
"""Validate, persist, synchronize, and diagnose Synesthesia memory-source notes.

This adapter deliberately keeps the live memory extension instruction file as a
regular copy. It never creates or follows a symlink in the live extension path.
"""

from __future__ import annotations

import argparse
import copy
import errno
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memory_layout import (
    LayoutError, MemoryLayout, compiled_documents, copy_instructions,
    layout_for, memory_note_binary, selected_layout,
)

LOGICAL_TO_PHYSICAL_KIND = {
    "mapping-endorsement": "mapping-endorsement",
    "mapping-confirmation": "mapping-endorsement",
    "mapping-correction": "mapping-correction",
    "mapping-rejection": "mapping-rejection",
    "activation-boundary": "activation-boundary",
    "boundary-retraction": "boundary-retraction",
}

COMPAT_SCOPE = {
    "global": "global_default",
    "repo": "repo_scoped",
    "path-family": "path_family_scoped",
    "task-family": "task_family_scoped",
    "workflow": "workflow_scoped",
    "tool": "tool_scoped",
}


class ValidationError(ValueError):
    """A deterministic validation failure suitable for user-facing reporting."""


def _trim_if_string(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


def _normalize_writer_input(raw: Any) -> Any:
    """Apply only deterministic writer transport normalization.

    Ledger owns every structural acceptance decision. Invalid values are
    preserved so the passive definition can reject them instead of this adapter
    silently repairing or dropping them.
    """
    if not isinstance(raw, dict):
        return copy.deepcopy(raw)
    normalized = copy.deepcopy(raw)
    for field in ("operation", "authority", "summary", "slug"):
        if field in normalized:
            normalized[field] = _trim_if_string(normalized[field])

    scope = normalized.get("scope")
    if isinstance(scope, dict):
        if "kind" in scope:
            scope["kind"] = _trim_if_string(scope["kind"])
        scope.setdefault("repo", None)

    source_refs = normalized.get("source_refs")
    if isinstance(source_refs, list):
        for row in source_refs:
            if not isinstance(row, dict):
                continue
            for field in ("kind", "ref", "summary"):
                if field in row:
                    row[field] = _trim_if_string(row[field])

    related_ids = normalized.setdefault("related_ids", [])
    if isinstance(related_ids, list):
        normalized["related_ids"] = [
            _trim_if_string(value) for value in related_ids
        ]
    if "supersedes_id" not in normalized:
        normalized["supersedes_id"] = None
    else:
        normalized["supersedes_id"] = _trim_if_string(
            normalized["supersedes_id"]
        )

    payload = normalized.get("payload")
    authority = normalized.get("authority")
    if isinstance(payload, dict):
        if "endorsement_type" not in payload and isinstance(authority, str):
            payload["endorsement_type"] = authority
        if isinstance(scope, dict):
            scope_kind = scope.get("kind")
            if (
                "scope" not in payload
                and isinstance(scope_kind, str)
                and scope_kind in COMPAT_SCOPE
            ):
                payload["scope"] = COMPAT_SCOPE[scope_kind]
            if "scope_anchor" not in payload:
                paths = scope.get("paths")
                repo = scope.get("repo")
                if (
                    isinstance(paths, list)
                    and paths
                    and isinstance(paths[0], str)
                    and paths[0]
                ):
                    payload["scope_anchor"] = paths[0]
                elif isinstance(repo, str) and repo:
                    payload["scope_anchor"] = repo
                elif isinstance(scope_kind, str) and scope_kind:
                    payload["scope_anchor"] = scope_kind
    return normalized


def find_ledger_binary(explicit: str | Path | None = None) -> Path | None:
    selected = str(explicit) if explicit is not None else os.environ.get("LEDGER_BIN")
    if selected:
        path = Path(selected).expanduser()
        if path.is_absolute() or path.parent != Path("."):
            if path.is_file() and os.access(path, os.X_OK):
                return path
            return None
        discovered = shutil.which(selected)
        return Path(discovered) if discovered else None
    discovered = shutil.which("ledger")
    return Path(discovered) if discovered else None


def skills_root() -> Path:
    return Path(__file__).resolve().parents[2]


def synesthesia_definition_path() -> Path:
    return (
        skills_root()
        / "memory-source-notes/definitions/ledger"
        / "synesthesia-memory-note-payload.json"
    )


def synesthesia_source_definition_path() -> Path:
    return (
        skills_root()
        / "synesthesia/definitions/ledger"
        / "synesthesia-protocol.json"
    )


def _validate_submission_with_ledger(
    submission: dict[str, Any],
    *,
    stored_note: Any | None = None,
    ledger_bin: str | Path | None = None,
) -> dict[str, Any]:
    binary = find_ledger_binary(ledger_bin)
    if binary is None:
        raise ValidationError(
            "ledger: Ledger 1.x with ledger-artifact-abi/v1 is required"
        )
    definition = synesthesia_definition_path()
    if not definition.is_file():
        raise ValidationError(f"ledger: definition not found: {definition}")
    command = [
        str(binary),
        "validate",
        "--definition",
        str(definition),
    ]
    input_bytes: bytes | None = canonical_json_bytes(submission)
    if stored_note is None:
        command.extend(["--input", "submission=-"])
        proc = subprocess.run(
            [*command, "--format", "json"],
            input=input_bytes,
            capture_output=True,
            check=False,
        )
    else:
        documents: dict[str, Any] = {"submission": submission}
        if stored_note is not None:
            documents["stored_note"] = stored_note
        with tempfile.TemporaryDirectory(prefix="synesthesia-ledger-validation-") as root:
            for name, value in documents.items():
                path = Path(root) / f"{name}.json"
                path.write_bytes(canonical_json_bytes(value))
                command.extend(["--input", f"{name}={path}"])
            proc = subprocess.run(
                [*command, "--format", "json"],
                capture_output=True,
                check=False,
            )
    try:
        result = json.loads(proc.stdout)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        detail = proc.stderr.decode("utf-8", errors="replace").strip()
        raise ValidationError(
            "ledger: validation command failed"
            + (f": {detail}" if detail else "")
        ) from exc
    definition_result = result.get("definition")
    if (
        not isinstance(definition_result, dict)
        or definition_result.get("id")
        != "memory-source-notes/synesthesia-memory-note-payload"
        or definition_result.get("abi") != "ledger-artifact-abi/v1"
        or result.get("authority_granted") is not False
        or result.get("storage_mutated") is not False
    ):
        raise ValidationError("ledger: unexpected structural validation result")
    if proc.returncode != 0 or result.get("valid") is not True:
        errors = result.get("errors")
        detail = (
            errors[0].get("message")
            if isinstance(errors, list)
            and errors
            and isinstance(errors[0], dict)
            else "definition rejected the submission"
        )
        raise ValidationError(
            "structurally invalid under "
            f"{definition_result.get('id')}@{definition_result.get('digest')}: "
            f"{detail}"
        )
    return result


def _require_synesthesia_validator(
    ledger_bin: str | Path | None = None,
) -> Path:
    binary = find_ledger_binary(ledger_bin)
    if binary is None:
        raise ValidationError(
            "ledger: Ledger 1.x with ledger-artifact-abi/v1 is required"
        )
    definition = synesthesia_definition_path()
    if not definition.is_file():
        raise ValidationError(f"ledger: definition not found: {definition}")
    proc = subprocess.run(
        [
            str(binary),
            "definition",
            "check",
            "--definition",
            str(definition),
            "--format",
            "json",
        ],
        capture_output=True,
        check=False,
    )
    try:
        result = json.loads(proc.stdout)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        detail = proc.stderr.decode("utf-8", errors="replace").strip()
        raise ValidationError(
            "ledger: definition check failed"
            + (f": {detail}" if detail else "")
        ) from exc
    definition_result = result.get("definition")
    if (
        proc.returncode != 0
        or result.get("schema") != "ledger-definition-check-result/v1"
        or result.get("valid") is not True
        or result.get("passive") is not True
        or result.get("authority_granted") is not False
        or not isinstance(definition_result, dict)
        or definition_result.get("id")
        != "memory-source-notes/synesthesia-memory-note-payload"
        or definition_result.get("abi") != "ledger-artifact-abi/v1"
    ):
        raise ValidationError("ledger: unexpected definition check result")
    return binary


def _inspect_source_ledger(
    repo: Path, *, ledger_bin: str | Path | None = None,
) -> dict[str, Any]:
    binary = find_ledger_binary(ledger_bin)
    definition = synesthesia_source_definition_path()
    report: dict[str, Any] = {
        "available": binary is not None and definition.is_file(),
        "binary": str(binary) if binary else None,
        "definition": str(definition),
        "repo": str(repo),
        "healthy": False,
        "status": "unavailable",
    }
    if binary is None:
        report["error"] = "Ledger 1.x with ledger-artifact-abi/v1 is required"
        return report
    if not definition.is_file():
        report["error"] = f"definition not found: {definition}"
        return report
    if not repo.is_dir():
        report["error"] = f"repo is not a directory: {repo}"
        return report

    proc = subprocess.run(
        [
            str(binary),
            "doctor",
            "--definition",
            str(definition),
            "--repo",
            str(repo),
            "--format",
            "json",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    report["exit_code"] = proc.returncode
    report["stderr"] = proc.stderr.strip()
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        report.update(
            status="invalid-result",
            error=f"ledger doctor returned invalid JSON: {exc}",
        )
        return report

    definition_result = result.get("definition")
    slots = result.get("slots")
    slot = (
        next(
            (
                row
                for row in slots
                if isinstance(row, dict) and row.get("name") == "events"
            ),
            None,
        )
        if isinstance(slots, list)
        else None
    )
    if (
        result.get("schema") != "ledger-doctor-result/v1"
        or not isinstance(definition_result, dict)
        or definition_result.get("id") != "synesthesia/protocol"
        or definition_result.get("abi") != "ledger-artifact-abi/v1"
        or result.get("authority_granted") is not False
        or result.get("storage_mutated") is not False
        or slot is None
        or slot.get("status") not in {"missing", "current", "invalid"}
    ):
        report.update(
            status="invalid-result",
            error="ledger doctor returned an unexpected structural result",
            result=result,
        )
        return report

    healthy = (
        proc.returncode == 0
        and result.get("healthy") is True
        and slot.get("healthy") is True
    )
    report.update(
        healthy=healthy,
        status=slot["status"],
        result=result,
    )
    return report


def _scope_anchor_source(normalized: Any) -> str:
    if not isinstance(normalized, dict):
        return "kind"
    scope = normalized.get("scope")
    if not isinstance(scope, dict):
        return "kind"
    paths = scope.get("paths")
    if isinstance(paths, list) and paths:
        return "path"
    repo = scope.get("repo")
    if isinstance(repo, str) and repo:
        return "repo"
    return "kind"


def validate_and_normalize(
    logical_kind: str,
    raw: Any,
    *,
    ledger_bin: str | Path | None = None,
) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """Normalize transport fields and obtain Ledger's structural decision."""
    physical_kind = LOGICAL_TO_PHYSICAL_KIND[logical_kind]
    normalized = _normalize_writer_input(raw)
    submission = {
        "fingerprint_profile": "append-v1",
        "expected_fingerprint": canonical_fingerprint(physical_kind, normalized),
        "scope_anchor_source": _scope_anchor_source(normalized),
        "stored_file_sha256": None,
        "stored_fingerprint": None,
        "stored_note_id": None,
        "source": {
            "logical_kind": logical_kind,
            "physical_kind": physical_kind,
            "record": normalized,
        },
    }
    structural_result = _validate_submission_with_ledger(
        submission,
        ledger_bin=ledger_bin,
    )
    return physical_kind, normalized, structural_result


def canonical_json_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def canonical_fingerprint(physical_kind: str, normalized: dict[str, Any]) -> str:
    digest = hashlib.sha256()
    digest.update(b"synesthesia\n")
    digest.update(physical_kind.encode("utf-8"))
    digest.update(b"\n")
    digest.update(canonical_json_bytes(normalized))
    return digest.hexdigest()


def read_json_input(path: str) -> Any:
    if path == "-":
        text = sys.stdin.read()
    else:
        text = Path(path).read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"json: {exc}") from exc


def find_memory_note_binary() -> Path | None:
    try:
        return Path(memory_note_binary())
    except LayoutError:
        return None


def repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def source_instructions_path() -> Path:
    return repo_root() / "codex/memories/extensions/synesthesia/instructions.md"


def live_instructions_path(home: Path) -> Path:
    return layout_for(home).instructions_path


def _existing_components(path: Path) -> list[Path]:
    absolute = path.absolute()
    parts = absolute.parts
    if not parts:
        return []
    current = Path(parts[0])
    rows: list[Path] = []
    for part in parts[1:]:
        current = current / part
        if current.exists() or current.is_symlink():
            rows.append(current)
        else:
            break
    return rows


_DARWIN_SYSTEM_SYMLINKS = {
    Path("/var"): "private/var",
    Path("/tmp"): "private/tmp",
    Path("/etc"): "private/etc",
}


def _is_darwin_system_symlink(component: Path) -> bool:
    if sys.platform != "darwin":
        return False
    expected = _DARWIN_SYSTEM_SYMLINKS.get(component)
    if expected is None:
        return False
    try:
        return os.readlink(component) == expected
    except OSError:
        return False


def ensure_no_symlink_components(path: Path) -> None:
    for component in _existing_components(path):
        if component.is_symlink() and not _is_darwin_system_symlink(component):
            raise ValidationError(
                f"live memory path contains symlink component: {component}"
            )


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sync_instructions(home: Path, source: Path | None = None) -> dict[str, Any]:
    return copy_instructions(layout_for(home), source or source_instructions_path())


class StoredNote:
    __slots__ = (
        "path", "id", "captured_at", "kind", "operation", "authority",
        "summary", "scope", "source_refs", "related_ids", "supersedes_id",
        "fingerprint", "payload", "file_sha256", "validation_profile",
    )

    def __init__(
        self, *, path: Path, id: str, captured_at: str, kind: str,
        operation: str, authority: str, summary: str, scope: dict[str, Any],
        source_refs: list[dict[str, str]], related_ids: list[str],
        supersedes_id: str | None, fingerprint: str, payload: dict[str, Any],
        file_sha256: str, validation_profile: str,
    ) -> None:
        self.path = path
        self.id = id
        self.captured_at = captured_at
        self.kind = kind
        self.operation = operation
        self.authority = authority
        self.summary = summary
        self.scope = scope
        self.source_refs = source_refs
        self.related_ids = related_ids
        self.supersedes_id = supersedes_id
        self.fingerprint = fingerprint
        self.payload = payload
        self.file_sha256 = file_sha256
        self.validation_profile = validation_profile


DIGEST_VERSION = "synesthesia-digest/v1"
DIGEST_FILENAME = "latest_synesthesia_digest.md"
LEGACY_CORRIDOR_NOTE_ID = "MSN-20260621T163031Z-13ff9b8733ea3532"
LEGACY_CORRIDOR_FINGERPRINT = (
    "13ff9b8733ea3532de358dc38dc7b0a0edea576907340d654b5164bd0dfd0dd5"
)
LEGACY_CORRIDOR_FILE_SHA256 = (
    "1d85f689cfe47773347c39ea9992b4f189d2b433140f1b4b5050f72abb99b94b"
)
SCOPE_SPECIFICITY = {
    "path-family": 6,
    "repo": 5,
    "task-family": 4,
    "workflow": 3,
    "tool": 3,
    "global": 1,
}


def _stored_note_from_value(
    path: Path,
    value: Any,
    file_sha256: str,
    *,
    ledger_bin: str | Path | None = None,
) -> StoredNote:
    note = value if isinstance(value, dict) else {}
    kind = note.get("kind") if isinstance(note.get("kind"), str) else ""
    operation = (
        note.get("operation") if isinstance(note.get("operation"), str) else ""
    )
    logical_kind = (
        "mapping-confirmation"
        if kind == "mapping-endorsement" and operation == "confirm"
        else kind
    )
    record = {
        field: copy.deepcopy(note.get(field))
        for field in (
            "operation",
            "authority",
            "summary",
            "scope",
            "source_refs",
            "related_ids",
            "supersedes_id",
            "payload",
        )
    }
    scope_anchor_source = _scope_anchor_source(record)
    payload = record.get("payload")
    scope = record.get("scope")
    if (
        scope_anchor_source == "kind"
        and isinstance(payload, dict)
        and isinstance(scope, dict)
        and isinstance(payload.get("scope_anchor"), str)
        and payload.get("scope_anchor") != scope.get("kind")
    ):
        scope_anchor_source = "declared"
    fingerprint = (
        note.get("fingerprint")
        if isinstance(note.get("fingerprint"), str)
        else ""
    )
    note_id = note.get("id") if isinstance(note.get("id"), str) else ""
    legacy_corridor = (
        note_id == LEGACY_CORRIDOR_NOTE_ID
        and fingerprint == LEGACY_CORRIDOR_FINGERPRINT
        and file_sha256 == LEGACY_CORRIDOR_FILE_SHA256
    )
    validation_profile = (
        "stored-legacy-corridor-v1" if legacy_corridor else "stored-v1"
    )
    submission = {
        "fingerprint_profile": validation_profile,
        "expected_fingerprint": canonical_fingerprint(kind, record),
        "scope_anchor_source": scope_anchor_source,
        "stored_file_sha256": file_sha256,
        "stored_fingerprint": fingerprint,
        "stored_note_id": note_id,
        "source": {
            "logical_kind": logical_kind,
            "physical_kind": kind,
            "record": record,
        },
    }
    _validate_submission_with_ledger(
        submission,
        stored_note=value,
        ledger_bin=ledger_bin,
    )
    return StoredNote(
        path=path,
        id=note["id"],
        captured_at=note["captured_at"],
        kind=kind,
        operation=operation,
        authority=record["authority"],
        summary=record["summary"],
        scope=record["scope"],
        source_refs=record["source_refs"],
        related_ids=record["related_ids"],
        supersedes_id=record["supersedes_id"],
        fingerprint=fingerprint,
        payload=record["payload"],
        file_sha256=file_sha256,
        validation_profile=validation_profile,
    )


def parse_note(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def notes_directory(home: Path) -> Path:
    return layout_for(home).notes_dir


def resources_directory(home: Path) -> Path:
    return layout_for(home).resources_dir


def default_digest_path(home: Path) -> Path:
    return resources_directory(home) / DIGEST_FILENAME


def _source_manifest_fingerprint(
    notes: list[StoredNote], invalid_notes: list[dict[str, Any]]
) -> str:
    manifest: list[dict[str, Any]] = []
    for note in sorted(notes, key=lambda item: item.id):
        manifest.append(
            {
                "id": note.id,
                "fingerprint": note.fingerprint,
                "kind": note.kind,
                "operation": note.operation,
                "file_sha256": note.file_sha256,
            }
        )
    for row in sorted(invalid_notes, key=lambda item: str(item.get("path", ""))):
        manifest.append(
            {
                "invalid_path": row.get("path"),
                "file_sha256": row.get("file_sha256"),
                "error": row.get("error"),
            }
        )
    return hashlib.sha256(canonical_json_bytes(manifest)).hexdigest()


def load_stored_notes(
    home: Path,
    *,
    ledger_bin: str | Path | None = None,
) -> tuple[list[StoredNote], list[dict[str, Any]], str, int]:
    directory = notes_directory(home)
    if directory.is_symlink():
        raise ValidationError(f"notes directory is a symlink: {directory}")
    ensure_no_symlink_components(directory)
    if not directory.exists():
        empty = hashlib.sha256(canonical_json_bytes([])).hexdigest()
        return [], [], empty, 0
    if not directory.is_dir():
        raise ValidationError(f"notes path is not a directory: {directory}")

    notes: list[StoredNote] = []
    invalid: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    paths = sorted(directory.glob("*.md"), key=lambda item: item.name)
    for path in paths:
        if path.is_symlink():
            invalid.append(
                {
                    "path": str(path),
                    "file_sha256": None,
                    "error": "source note is a symlink",
                }
            )
            continue
        if not path.is_file():
            continue
        try:
            raw = path.read_bytes()
            file_sha256 = hashlib.sha256(raw).hexdigest()
            value = json.loads(raw.decode("utf-8"))
            note = _stored_note_from_value(
                path,
                value,
                file_sha256,
                ledger_bin=ledger_bin,
            )
            if note.id in seen_ids:
                raise ValidationError(f"id: duplicate source note id {note.id}")
            seen_ids.add(note.id)
            notes.append(note)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
            try:
                file_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                file_sha256 = None
            invalid.append(
                {
                    "path": str(path),
                    "file_sha256": file_sha256,
                    "error": str(exc),
                }
            )
    notes.sort(key=lambda item: (item.captured_at, item.id, item.path.name))
    return notes, invalid, _source_manifest_fingerprint(notes, invalid), len(paths)


def _note_category(note: StoredNote) -> str | None:
    if note.kind in {"mapping-endorsement", "mapping-correction", "mapping-rejection"}:
        return "mapping"
    if note.kind == "activation-boundary":
        return "boundary"
    return None


def _prior_ids(note: StoredNote) -> list[str]:
    values: list[str] = []
    if note.supersedes_id:
        values.append(note.supersedes_id)
    for value in note.related_ids:
        if value not in values:
            values.append(value)
    return values


def _lineage_signature(note: StoredNote, category: str) -> tuple[str, ...]:
    scope = json.dumps(note.scope, sort_keys=True, separators=(",", ":"))
    if category == "mapping":
        fields = (
            "sensory_phrase",
            "engineering_translation",
            "activation_boundary",
            "non_activation_boundary",
            "verification",
        )
    else:
        fields = ("activation_boundary", "non_activation_boundary", "verification")
    return (scope, *(str(note.payload.get(field, "")).strip() for field in fields))


def _unresolved_event(note: StoredNote, reason: str) -> dict[str, Any]:
    return {
        "id": note.id,
        "captured_at": note.captured_at,
        "kind": note.kind,
        "operation": note.operation,
        "prior_ids": _prior_ids(note),
        "reason": reason,
        "path": str(note.path),
    }


def build_digest_projection(
    home: Path,
    *,
    ledger_bin: str | Path | None = None,
) -> dict[str, Any]:
    notes, invalid_notes, source_fingerprint, source_file_count = load_stored_notes(
        home,
        ledger_bin=ledger_bin,
    )
    lineages: dict[str, dict[str, Any]] = {}
    note_to_lineage: dict[str, str] = {}
    unresolved: list[dict[str, Any]] = []

    for note in notes:
        category = _note_category(note)
        if note.operation == "assert":
            if category not in {"mapping", "boundary"}:
                unresolved.append(_unresolved_event(note, "assert-kind-does-not-create-lineage"))
                continue
            lineage = {
                "root_id": note.id,
                "category": category,
                "active": True,
                "state": "asserted",
                "current_note": note,
                "last_active_note": note,
                "terminal_note": None,
                "events": [note],
                "confirmation_count": 0,
            }
            lineages[note.id] = lineage
            note_to_lineage[note.id] = note.id
            continue

        prior_ids = _prior_ids(note)
        if not prior_ids:
            unresolved.append(_unresolved_event(note, "missing-prior-note-relationship"))
            continue
        missing = [value for value in prior_ids if value not in note_to_lineage]
        if missing:
            unresolved.append(
                _unresolved_event(note, f"missing-or-forward-prior-note:{','.join(missing)}")
            )
            continue
        roots = {note_to_lineage[value] for value in prior_ids}
        if len(roots) != 1:
            unresolved.append(_unresolved_event(note, "prior-notes-cross-lineages"))
            continue
        root_id = next(iter(roots))
        lineage = lineages[root_id]

        if note.operation == "confirm":
            if not lineage["active"]:
                unresolved.append(_unresolved_event(note, "cannot-confirm-inactive-lineage"))
                continue
            if category != lineage["category"]:
                unresolved.append(_unresolved_event(note, "confirmation-category-mismatch"))
                continue
            current = lineage["current_note"]
            if _lineage_signature(note, category) != _lineage_signature(current, category):
                unresolved.append(_unresolved_event(note, "confirmation-content-mismatch"))
                continue
            lineage["events"].append(note)
            lineage["confirmation_count"] += 1
            lineage["state"] = "confirmed"
            note_to_lineage[note.id] = root_id
            continue

        if note.operation == "supersede":
            if not lineage["active"]:
                unresolved.append(_unresolved_event(note, "cannot-supersede-inactive-lineage"))
                continue
            if category != lineage["category"]:
                unresolved.append(_unresolved_event(note, "supersession-category-mismatch"))
                continue
            lineage["events"].append(note)
            lineage["current_note"] = note
            lineage["last_active_note"] = note
            lineage["terminal_note"] = None
            lineage["state"] = "corrected"
            note_to_lineage[note.id] = root_id
            continue

        if note.operation == "reject":
            if lineage["category"] != "mapping":
                unresolved.append(_unresolved_event(note, "rejection-target-is-not-mapping"))
                continue
            if not lineage["active"]:
                unresolved.append(_unresolved_event(note, "cannot-reject-inactive-lineage"))
                continue
            lineage["events"].append(note)
            lineage["active"] = False
            lineage["state"] = "rejected"
            lineage["terminal_note"] = note
            note_to_lineage[note.id] = root_id
            continue

        if note.operation == "retract":
            if not lineage["active"]:
                unresolved.append(_unresolved_event(note, "cannot-retract-inactive-lineage"))
                continue
            lineage["events"].append(note)
            lineage["active"] = False
            lineage["state"] = "retracted"
            lineage["terminal_note"] = note
            note_to_lineage[note.id] = root_id
            continue

        if note.operation == "reopen":
            if lineage["active"]:
                unresolved.append(_unresolved_event(note, "cannot-reopen-active-lineage"))
                continue
            if category != lineage["category"]:
                unresolved.append(_unresolved_event(note, "reopening-category-mismatch"))
                continue
            lineage["events"].append(note)
            lineage["active"] = True
            lineage["state"] = "reopened"
            lineage["current_note"] = note
            lineage["last_active_note"] = note
            lineage["terminal_note"] = None
            note_to_lineage[note.id] = root_id
            continue

        unresolved.append(_unresolved_event(note, "unsupported-event-operation"))

    def lineage_sort_key(lineage: dict[str, Any]) -> tuple[Any, ...]:
        note: StoredNote = lineage["current_note"]
        specificity = SCOPE_SPECIFICITY.get(note.scope["kind"], 0)
        label = (
            note.payload.get("sensory_phrase")
            if lineage["category"] == "mapping"
            else note.payload.get("activation_boundary")
        )
        return (-specificity, str(label).lower(), lineage["root_id"])

    active_mappings = sorted(
        [row for row in lineages.values() if row["active"] and row["category"] == "mapping"],
        key=lineage_sort_key,
    )
    active_boundaries = sorted(
        [row for row in lineages.values() if row["active"] and row["category"] == "boundary"],
        key=lineage_sort_key,
    )
    inactive = sorted(
        [row for row in lineages.values() if not row["active"]],
        key=lambda row: (row["state"], lineage_sort_key(row)),
    )
    unresolved.sort(key=lambda row: (row["captured_at"], row["id"]))

    kind_counts: dict[str, int] = {}
    operation_counts: dict[str, int] = {}
    for note in notes:
        kind_counts[note.kind] = kind_counts.get(note.kind, 0) + 1
        operation_counts[note.operation] = operation_counts.get(note.operation, 0) + 1

    return {
        "home": home,
        "notes": notes,
        "source_file_count": source_file_count,
        "valid_note_count": len(notes),
        "invalid_notes": invalid_notes,
        "source_fingerprint": source_fingerprint,
        "source_latest_at": notes[-1].captured_at if notes else None,
        "kind_counts": kind_counts,
        "operation_counts": operation_counts,
        "lineages": lineages,
        "active_mappings": active_mappings,
        "active_boundaries": active_boundaries,
        "inactive_entries": inactive,
        "unresolved_events": unresolved,
    }


def _markdown_text(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def _lineage_note_ids(lineage: dict[str, Any]) -> list[str]:
    return [note.id for note in lineage["events"]]


def _aggregate_source_refs(lineage: dict[str, Any]) -> list[dict[str, str]]:
    seen: set[tuple[str, str, str]] = set()
    rows: list[dict[str, str]] = []
    for note in lineage["events"]:
        for ref in note.source_refs:
            key = (ref["kind"], ref["ref"], ref["summary"])
            if key in seen:
                continue
            seen.add(key)
            rows.append(ref)
    rows.sort(key=lambda row: (row["kind"], row["ref"], row["summary"]))
    return rows


def _scope_lines(note: StoredNote) -> list[str]:
    lines = [f"- scope_kind: `{note.scope['kind']}`"]
    lines.append(f"- scope_repo: `{_markdown_text(note.scope.get('repo') or 'none')}`")
    paths = note.scope.get("paths", [])
    lines.append(f"- scope_paths: `{', '.join(paths) if paths else 'none'}`")
    return lines


def _suggested_target(lineage: dict[str, Any]) -> str:
    # The v2 compiler produces only a compact summary. Detailed mappings remain
    # in immutable notes; this is a possible routing target, not a promotion.
    return "memory_summary.md"


def _render_source_provenance(lines: list[str], lineage: dict[str, Any]) -> None:
    lines.append("- source_note_ids:")
    for note_id in _lineage_note_ids(lineage):
        lines.append(f"  - `{note_id}`")
    lines.append("- source_refs:")
    refs = _aggregate_source_refs(lineage)
    if not refs:
        lines.append("  - none")
    else:
        for ref in refs:
            lines.append(
                f"  - `{_markdown_text(ref['kind'])}` `{_markdown_text(ref['ref'])}` — "
                f"{_markdown_text(ref['summary'])}"
            )


def _render_active_mapping(lines: list[str], lineage: dict[str, Any]) -> None:
    note: StoredNote = lineage["current_note"]
    payload = note.payload
    phrase = _markdown_text(payload.get("sensory_phrase"))
    lines.extend(
        [
            f"### {phrase}",
            "",
            f"- state: `{lineage['state']}`",
            f"- lineage_root: `{lineage['root_id']}`",
            f"- authority: `{note.authority}`",
            f"- confirmation_count: `{lineage['confirmation_count']}`",
            f"- latest_event_at: `{note.captured_at}`",
            f"- suggested_target: `{_suggested_target(lineage)}`",
        ]
    )
    lines.extend(_scope_lines(note))
    lines.extend(
        [
            f"- sensory_phrase: {_markdown_text(payload.get('sensory_phrase'))}",
            f"- engineering_translation: {_markdown_text(payload.get('engineering_translation'))}",
            f"- activation_boundary: {_markdown_text(payload.get('activation_boundary'))}",
            f"- non_activation_boundary: {_markdown_text(payload.get('non_activation_boundary'))}",
            f"- verification: {_markdown_text(payload.get('verification'))}",
            "- retrieval_terms:",
            f"  - {_markdown_text(payload.get('sensory_phrase'))}",
            f"  - {_markdown_text(payload.get('engineering_translation'))}",
        ]
    )
    _render_source_provenance(lines, lineage)
    lines.append("")


def _render_active_boundary(lines: list[str], lineage: dict[str, Any]) -> None:
    note: StoredNote = lineage["current_note"]
    payload = note.payload
    title = _markdown_text(payload.get("activation_boundary"))[:96]
    lines.extend(
        [
            f"### {title}",
            "",
            f"- state: `{lineage['state']}`",
            f"- lineage_root: `{lineage['root_id']}`",
            f"- authority: `{note.authority}`",
            f"- confirmation_count: `{lineage['confirmation_count']}`",
            f"- latest_event_at: `{note.captured_at}`",
            f"- suggested_target: `{_suggested_target(lineage)}`",
        ]
    )
    lines.extend(_scope_lines(note))
    lines.extend(
        [
            f"- activation_boundary: {_markdown_text(payload.get('activation_boundary'))}",
            f"- non_activation_boundary: {_markdown_text(payload.get('non_activation_boundary'))}",
            f"- verification: {_markdown_text(payload.get('verification'))}",
        ]
    )
    _render_source_provenance(lines, lineage)
    lines.append("")


def _render_inactive_entry(lines: list[str], lineage: dict[str, Any]) -> None:
    active_note: StoredNote = lineage["last_active_note"]
    terminal: StoredNote = lineage["terminal_note"]
    if lineage["category"] == "mapping":
        title = _markdown_text(active_note.payload.get("sensory_phrase"))
        prior_rule = _markdown_text(active_note.payload.get("engineering_translation"))
    else:
        title = _markdown_text(active_note.payload.get("activation_boundary"))[:96]
        prior_rule = _markdown_text(active_note.payload.get("activation_boundary"))
    reason = _markdown_text(
        terminal.payload.get("rejection_reason")
        or terminal.payload.get("reason")
        or terminal.summary
    )
    lines.extend(
        [
            f"### {title}",
            "",
            f"- state: `{lineage['state']}`",
            f"- category: `{lineage['category']}`",
            f"- lineage_root: `{lineage['root_id']}`",
            f"- terminal_event: `{terminal.id}`",
            f"- prior_rule: {prior_rule}",
            f"- reason: {reason}",
            "- suggested_target: `none`",
        ]
    )
    _render_source_provenance(lines, lineage)
    lines.append("")


def render_memory_digest(
    projection: dict[str, Any],
    generated_at: str,
    *,
    include_inactive: bool = True,
    limit: int = 0,
) -> str:
    active_mappings = list(projection["active_mappings"])
    active_boundaries = list(projection["active_boundaries"])
    if limit > 0:
        combined = [*(('mapping', row) for row in active_mappings), *(('boundary', row) for row in active_boundaries)]
        combined = combined[:limit]
        active_mappings = [row for category, row in combined if category == 'mapping']
        active_boundaries = [row for category, row in combined if category == 'boundary']

    lines = [
        "# Synesthesia Digest",
        "",
        f"generated_at: {generated_at}",
        "generator: synesthesia_memory_note.py memory-digest",
        f"digest_version: {DIGEST_VERSION}",
        "canonical: false",
        "source: immutable memory-source-note/v1 events",
        f"source_fingerprint: sha256:{projection['source_fingerprint']}",
        f"source_latest_at: {projection['source_latest_at'] or 'none'}",
        f"source_note_count: {projection['source_file_count']}",
        f"valid_note_count: {projection['valid_note_count']}",
        f"invalid_note_count: {len(projection['invalid_notes'])}",
        f"active_mapping_count: {len(projection['active_mappings'])}",
        f"active_boundary_count: {len(projection['active_boundaries'])}",
        f"inactive_entry_count: {len(projection['inactive_entries'])}",
        f"unresolved_event_count: {len(projection['unresolved_events'])}",
        f"render_mode: {'full' if include_inactive else 'active-only'}",
        f"entry_limit: {limit}",
        "",
        "This is a generated current-state projection of immutable Synesthesia source notes.",
        "It is not independent evidence and must not replace the source-note event history.",
        "Phase 2 must resolve every `source_note_id` before promoting an entry.",
        "",
        "## Active mappings",
        "",
    ]
    if not active_mappings:
        lines.append("No active mappings.\n")
    else:
        for lineage in active_mappings:
            _render_active_mapping(lines, lineage)

    lines.extend(["## Active activation boundaries", ""])
    if not active_boundaries:
        lines.append("No active activation boundaries.\n")
    else:
        for lineage in active_boundaries:
            _render_active_boundary(lines, lineage)

    if include_inactive:
        lines.extend(["## Rejected or retracted mappings and boundaries", ""])
        if not projection["inactive_entries"]:
            lines.append("No rejected or retracted entries.\n")
        else:
            for lineage in projection["inactive_entries"]:
                _render_inactive_entry(lines, lineage)

    lines.extend(["## Unresolved event chains", ""])
    if not projection["unresolved_events"]:
        lines.append("No unresolved event chains.\n")
    else:
        for row in projection["unresolved_events"]:
            lines.extend(
                [
                    f"- `{row['id']}` kind=`{row['kind']}` operation=`{row['operation']}`",
                    f"  reason: {_markdown_text(row['reason'])}",
                    f"  prior_ids: {', '.join(row['prior_ids']) if row['prior_ids'] else 'none'}",
                ]
            )
        lines.append("")

    lines.extend(["## Invalid source notes", ""])
    if not projection["invalid_notes"]:
        lines.append("No invalid source notes.\n")
    else:
        for row in projection["invalid_notes"]:
            lines.extend(
                [
                    f"- `{_markdown_text(row.get('path'))}`",
                    f"  error: {_markdown_text(row.get('error'))}",
                ]
            )
        lines.append("")

    lines.extend(
        [
            "## Promotion rules",
            "",
            "- Use this digest as an index; immutable notes remain authoritative.",
            "- Promote only entries with resolvable source-note IDs and a current event chain.",
            "- Use `memory_summary.md` only for compact defaults or scoped retrieval routes.",
            "- Keep detailed mappings and verification evidence in immutable source notes.",
            "- The active Phase 2 contract decides promotion and permitted output artifacts.",
            "- Do not recreate the installed Synesthesia skill in memory.",
            "- Regenerate this digest after source-note changes before Phase 2 consolidation.",
            "",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def _digest_metadata(text: str) -> dict[str, str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "# Synesthesia Digest":
        return None
    out: dict[str, str] = {}
    for line in lines[1:40]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        if re.fullmatch(r"[a-z_]+", key):
            out[key] = value.strip()
    return out


def _metadata_int(metadata: dict[str, str], key: str) -> int:
    try:
        return int(metadata.get(key, "0") or 0)
    except ValueError as exc:
        raise ValidationError(f"digest metadata {key}: expected integer") from exc


def inspect_digest(
    home: Path,
    projection: dict[str, Any],
    path: Path | None = None,
    *,
    include_inactive: bool = True,
    limit: int = 0,
    require_secure_parent: bool = True,
) -> dict[str, Any]:
    digest_path = path or default_digest_path(home)
    expected = f"sha256:{projection['source_fingerprint']}"
    try:
        ensure_no_symlink_components(digest_path)
    except ValidationError as exc:
        return {
            "path": str(digest_path),
            "status": "symlinked",
            "expected_source_fingerprint": expected,
            "error": str(exc),
        }
    if not digest_path.exists():
        return {"path": str(digest_path), "status": "missing", "expected_source_fingerprint": expected}
    try:
        descriptor = os.open(digest_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return {
            "path": str(digest_path),
            "status": "invalid",
            "expected_source_fingerprint": expected,
        }
    try:
        file_stat = os.fstat(descriptor)
        if not stat.S_ISREG(file_stat.st_mode):
            return {
                "path": str(digest_path),
                "status": "not-file",
                "expected_source_fingerprint": expected,
            }
        with os.fdopen(descriptor, encoding="utf-8") as handle:
            descriptor = -1
            text = handle.read()
    except (OSError, UnicodeError):
        return {
            "path": str(digest_path),
            "status": "invalid",
            "expected_source_fingerprint": expected,
        }
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if not digest_path.is_file():
        return {"path": str(digest_path), "status": "not-file", "expected_source_fingerprint": expected}
    file_mode = file_stat.st_mode & 0o777
    directory_mode = digest_path.parent.stat().st_mode & 0o777
    if file_mode != 0o600 or (require_secure_parent and directory_mode != 0o700):
        return {
            "path": str(digest_path),
            "status": "insecure-permissions",
            "expected_source_fingerprint": expected,
            "file_mode": f"{file_mode:04o}",
            "expected_file_mode": "0600",
            "directory_mode": f"{directory_mode:04o}",
            "expected_directory_mode": "0700",
        }
    metadata = _digest_metadata(text)
    if metadata is None or metadata.get("digest_version") != DIGEST_VERSION:
        return {
            "path": str(digest_path),
            "status": "invalid",
            "expected_source_fingerprint": expected,
            "metadata": metadata,
        }
    expected_mode = "full" if include_inactive else "active-only"
    expected_limit = str(limit)
    matches_render = (
        metadata.get("render_mode") == expected_mode
        and metadata.get("entry_limit") == expected_limit
    )
    status = (
        "current"
        if metadata.get("source_fingerprint") == expected and matches_render
        else "stale"
    )
    generated_at = metadata.get("generated_at")
    if status == "current" and (
        not generated_at
        or text
        != render_memory_digest(
            projection,
            generated_at,
            include_inactive=include_inactive,
            limit=limit,
        )
    ):
        status = "invalid"
    try:
        counts = {
            "active_mappings": _metadata_int(metadata, "active_mapping_count"),
            "active_boundaries": _metadata_int(metadata, "active_boundary_count"),
            "inactive_entries": _metadata_int(metadata, "inactive_entry_count"),
            "unresolved_events": _metadata_int(metadata, "unresolved_event_count"),
            "invalid_notes": _metadata_int(metadata, "invalid_note_count"),
        }
    except ValidationError:
        return {
            "path": str(digest_path),
            "status": "invalid",
            "expected_source_fingerprint": expected,
            "metadata": metadata,
        }
    return {
        "path": str(digest_path),
        "status": status,
        "generated_at": generated_at,
        "source_fingerprint": metadata.get("source_fingerprint"),
        "expected_source_fingerprint": expected,
        **counts,
        "render_mode": metadata.get("render_mode"),
        "entry_limit": metadata.get("entry_limit"),
    }


_DIR_TRAVERSE_ACCESS = getattr(os, "O_SEARCH", getattr(os, "O_PATH", os.O_RDONLY))


def _fchmod_pinned_dir(dfd: int, mode: int) -> None:
    try:
        os.fchmod(dfd, mode)
    except OSError as exc:
        if exc.errno != errno.EBADF or not hasattr(os, "O_PATH"):
            raise
        # Linux O_PATH descriptors disallow fchmod(2) directly; reopen pinned inode without path traversal.
        try:
            reopen = os.open(".", os.O_RDONLY | getattr(os, "O_DIRECTORY", 0), dir_fd=dfd)
        except PermissionError:
            os.chmod(f"/proc/self/fd/{dfd}", mode)
            return
        try:
            os.fchmod(reopen, mode)
        finally:
            os.close(reopen)


def _step_existing_dir_nofollow(
    cur_fd: int,
    part: str,
    current_display: Path,
    phys_depth: int,
) -> tuple[int, int] | None:
    flags = _DIR_TRAVERSE_ACCESS | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        return os.open(part, flags, dir_fd=cur_fd), 1
    except FileNotFoundError:
        return None
    except OSError as exc:
        if exc.errno not in (errno.ELOOP, errno.ENOTDIR, getattr(errno, "EMLINK", -1)):
            raise
        try:
            st = os.lstat(part, dir_fd=cur_fd)
        except FileNotFoundError:
            return None
        if stat.S_ISLNK(st.st_mode):
            expected = _DARWIN_SYSTEM_SYMLINKS.get(current_display) if (sys.platform == "darwin" and phys_depth == 0) else None
            if expected is not None:
                try:
                    link_target = os.readlink(part, dir_fd=cur_fd)
                except OSError:
                    link_target = None
                if link_target == expected:
                    steps = [seg for seg in expected.split("/") if seg]
                    step_fd = cur_fd
                    opened: list[int] = []
                    try:
                        for seg in steps:
                            nxt = os.open(seg, flags, dir_fd=step_fd)
                            opened.append(nxt)
                            step_fd = nxt
                    except OSError as sub_exc:
                        for fd in opened:
                            os.close(fd)
                        raise ValidationError(
                            f"live memory path contains invalid system symlink target: {current_display}"
                        ) from sub_exc
                    for fd in opened[:-1]:
                        os.close(fd)
                    return opened[-1], len(steps)
            raise ValidationError(
                f"live memory path contains symlink component: {current_display}"
            ) from exc
        raise ValidationError(
            f"digest destination parent is not a directory: {current_display}"
        ) from exc


def _capture_owned_anchor(
    resources_dir: Path,
) -> tuple[int, tuple[int, int], tuple[str, ...]]:
    parts = resources_dir.absolute().parts
    if not parts:
        raise ValidationError(f"invalid synesthesia resources path: {resources_dir}")
    dir_flags = _DIR_TRAVERSE_ACCESS | getattr(os, "O_DIRECTORY", 0)
    cur_fd = os.open(parts[0], dir_flags)
    phys_depth = 0
    current = Path(parts[0])
    try:
        for idx, part in enumerate(parts[1:]):
            current = current / part
            stepped = _step_existing_dir_nofollow(cur_fd, part, current, phys_depth)
            if stepped is None:
                st = os.fstat(cur_fd)
                return phys_depth, (st.st_dev, st.st_ino), parts[1 + idx:]
            next_fd, added = stepped
            os.close(cur_fd)
            cur_fd = next_fd
            phys_depth += added
        st = os.fstat(cur_fd)
        return phys_depth, (st.st_dev, st.st_ino), ()
    finally:
        os.close(cur_fd)


def _open_or_create_parent_dir_fd(
    parent: Path,
    *,
    owned_anchor: tuple[int, tuple[int, int], tuple[str, ...]] | None,
) -> int:
    parts = parent.absolute().parts
    if not parts:
        raise ValidationError(f"invalid digest destination parent: {parent}")
    dir_flags = _DIR_TRAVERSE_ACCESS | getattr(os, "O_DIRECTORY", 0)
    cur_fd = os.open(parts[0], dir_flags)
    phys_depth = 0
    anchor_matched = False
    in_owned = False
    current = Path(parts[0])
    try:
        if owned_anchor is not None and owned_anchor[0] == 0:
            st0 = os.fstat(cur_fd)
            if (st0.st_dev, st0.st_ino) != owned_anchor[1]:
                raise ValidationError(f"synesthesia memory root changed during digest write: {current}")
            anchor_matched = True
            if not owned_anchor[2]:
                in_owned = True
        for part in parts[1:]:
            current = current / part
            created = False
            stepped = _step_existing_dir_nofollow(cur_fd, part, current, phys_depth)
            if stepped is None:
                if owned_anchor is not None:
                    a_depth, _a_id, a_tail = owned_anchor
                    if not anchor_matched:
                        raise ValidationError(
                            f"synesthesia memory directory disappeared during digest write: {current}"
                        )
                    if not in_owned:
                        offset = phys_depth - a_depth
                        if offset >= len(a_tail) or part != a_tail[offset]:
                            raise ValidationError(
                                f"synesthesia resources path drifted during digest write: {current}"
                            )
                try:
                    os.mkdir(part, 0o700, dir_fd=cur_fd)
                    created = True
                except FileExistsError:
                    pass
                stepped = _step_existing_dir_nofollow(cur_fd, part, current, phys_depth)
                if stepped is None:
                    raise ValidationError(
                        f"digest destination parent disappeared during write: {current}"
                    )
            next_fd, added = stepped
            os.close(cur_fd)
            cur_fd = next_fd
            phys_depth += added
            st = os.fstat(cur_fd)
            if owned_anchor is not None:
                a_depth, a_id, a_tail = owned_anchor
                if not anchor_matched:
                    if phys_depth == a_depth:
                        if (st.st_dev, st.st_ino) != a_id:
                            raise ValidationError(
                                f"synesthesia memory directory changed during digest write: {current}"
                            )
                        anchor_matched = True
                        if not a_tail:
                            in_owned = True
                    elif phys_depth > a_depth:
                        raise ValidationError(
                            f"synesthesia memory directory changed during digest write: {current}"
                        )
                elif not in_owned:
                    offset = phys_depth - a_depth - 1
                    if added != 1 or offset >= len(a_tail) or part != a_tail[offset]:
                        raise ValidationError(
                            f"synesthesia resources path drifted during digest write: {current}"
                        )
                    if offset + 1 == len(a_tail):
                        in_owned = True
            if in_owned or (created and (st.st_mode & 0o077) == 0):
                _fchmod_pinned_dir(cur_fd, 0o700)
        if owned_anchor is not None and not in_owned:
            raise ValidationError(
                f"digest destination left verified synesthesia resources tree: {parent}"
            )
        return cur_fd
    except BaseException:
        os.close(cur_fd)
        raise


def _verify_published_path_inode(path: Path, expected_id: tuple[int, int]) -> None:
    parts = path.parent.absolute().parts
    if not parts:
        raise ValidationError(f"digest destination changed during write: {path}")
    dir_flags = _DIR_TRAVERSE_ACCESS | getattr(os, "O_DIRECTORY", 0)
    try:
        cur_fd = os.open(parts[0], dir_flags)
    except OSError as exc:
        raise ValidationError(f"digest destination changed during write: {path}") from exc
    phys_depth = 0
    current = Path(parts[0])
    try:
        for part in parts[1:]:
            current = current / part
            try:
                stepped = _step_existing_dir_nofollow(cur_fd, part, current, phys_depth)
            except OSError as exc:
                raise ValidationError(f"digest destination changed during write: {path}") from exc
            if stepped is None:
                raise ValidationError(f"digest destination changed during write: {path}")
            next_fd, added = stepped
            os.close(cur_fd)
            cur_fd = next_fd
            phys_depth += added
        try:
            lst = os.lstat(path.name, dir_fd=cur_fd)
        except OSError as exc:
            raise ValidationError(f"digest destination changed during write: {path}") from exc
        if not stat.S_ISREG(lst.st_mode) or (lst.st_dev, lst.st_ino) != expected_id:
            raise ValidationError(f"digest destination changed during write: {path}")
    finally:
        os.close(cur_fd)


def _atomic_write_regular(
    path: Path,
    content: bytes,
    *,
    owned_anchor: tuple[int, tuple[int, int], tuple[str, ...]] | None = None,
) -> None:
    leaf_name = path.name
    if not leaf_name or leaf_name in (".", ".."):
        raise ValidationError(f"invalid digest destination filename: {path}")
    parent_fd = _open_or_create_parent_dir_fd(path.parent, owned_anchor=owned_anchor)
    temp_name: str | None = None
    replaced = False
    try:
        try:
            leaf_st = os.lstat(leaf_name, dir_fd=parent_fd)
        except FileNotFoundError:
            leaf_st = None
        if leaf_st is not None:
            if stat.S_ISLNK(leaf_st.st_mode):
                raise ValidationError(f"digest destination is a symlink: {path}")
            if stat.S_ISDIR(leaf_st.st_mode):
                raise ValidationError(f"digest destination is a directory: {path}")
        open_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd: int | None = None
        for _ in range(16):
            candidate = f".synesthesia-digest-{secrets.token_hex(8)}.tmp"
            try:
                fd = os.open(candidate, open_flags, 0o600, dir_fd=parent_fd)
                temp_name = candidate
                break
            except FileExistsError:
                continue
        if fd is None or temp_name is None:
            raise ValidationError(f"unable to allocate temporary digest file in {path.parent}")
        with os.fdopen(fd, "wb") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
            written_st = os.fstat(handle.fileno())
            written_id = (written_st.st_dev, written_st.st_ino)
        os.replace(temp_name, leaf_name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        replaced = True
        _verify_published_path_inode(path, written_id)
    finally:
        if temp_name is not None and not replaced:
            try:
                os.unlink(temp_name, dir_fd=parent_fd)
            except FileNotFoundError:
                pass
        os.close(parent_fd)


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _safe_samefile(left: Path, right: Path) -> bool:
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


def _split_existing_ancestor(path: Path) -> tuple[Path, tuple[str, ...]]:
    current = path
    tail: list[str] = []
    while not current.exists():
        parent = current.parent
        if parent == current:
            break
        tail.append(current.name)
        current = parent
    tail.reverse()
    return current, tuple(tail)


def _same_path_identity(left: Path, right: Path, *, casefold_missing: bool) -> bool:
    if left.exists() and right.exists():
        return _safe_samefile(left, right)
    left_anc, left_tail = _split_existing_ancestor(left)
    right_anc, right_tail = _split_existing_ancestor(right)
    if len(left_tail) != len(right_tail) or not _safe_samefile(left_anc, right_anc):
        return False
    if casefold_missing:
        return all(a.casefold() == b.casefold() for a, b in zip(left_tail, right_tail))
    return left_tail == right_tail


def _is_under_path(
    candidate: Path,
    root: Path,
    *,
    allow_equal: bool,
    casefold_missing: bool,
) -> bool:
    if allow_equal and _same_path_identity(candidate, root, casefold_missing=casefold_missing):
        return True
    return any(
        _same_path_identity(parent, root, casefold_missing=casefold_missing)
        for parent in candidate.parents
    )


def _validate_raw_digest_path(path: Path) -> None:
    absolute = path.absolute()
    parts = absolute.parts
    if not parts:
        return
    current = Path(parts[0])
    depth = 0
    darwin_floor = 0
    for idx, part in enumerate(parts[1:], start=1):
        current = current / part
        if part == "..":
            depth = max(0, depth - 1)
            if depth < darwin_floor:
                raise ValidationError(
                    f"live memory path contains symlink component: {current}"
                )
            continue
        depth += 1
        is_last = idx == len(parts) - 1
        if current.is_symlink():
            if not _is_darwin_system_symlink(current):
                raise ValidationError(
                    f"live memory path contains symlink component: {current}"
                )
            darwin_floor = max(darwin_floor, depth)
            continue
        if current.exists():
            if not is_last and not current.is_dir():
                raise ValidationError(
                    f"digest destination contains non-directory component: {current}"
                )
        else:
            if ".." in parts[idx + 1:]:
                raise ValidationError(
                    f"digest destination traverses nonexistent parent component: {current}"
                )
            break


def _validate_digest_destination(
    home: Path,
    destination: Path,
    *,
    include_inactive: bool,
    limit: int,
) -> tuple[bool, tuple[int, tuple[int, int], tuple[str, ...]] | None]:
    ensure_no_symlink_components(destination)
    if destination.is_symlink():
        raise ValidationError(f"digest destination is a symlink: {destination}")
    if destination.exists() and destination.is_dir():
        raise ValidationError(f"digest destination is a directory: {destination}")
    layout = layout_for(home)
    default_path = default_digest_path(home)
    for owned_path in (layout.codex_home, layout.memory_root, layout.resources_dir, default_path):
        ensure_no_symlink_components(owned_path)
    if layout.resources_dir.exists() and not layout.resources_dir.is_dir():
        raise ValidationError(
            f"synesthesia resources path is not a directory: {layout.resources_dir}"
        )
    dest_real = Path(os.path.realpath(destination))
    default_real = Path(os.path.realpath(default_path))
    targets_default_digest = _same_path_identity(dest_real, default_real, casefold_missing=True)
    if targets_default_digest and (not include_inactive or limit != 0):
        raise ValidationError(
            "partial digest options require a distinct --output path; "
            "the default latest digest must be complete"
        )
    if any(part.casefold() == ".ledger" for part in dest_real.parts):
        raise ValidationError(
            f"digest destination cannot target a canonical .ledger store: {destination}"
        )
    codex_real = Path(os.path.realpath(layout.codex_home))
    resources_real = Path(os.path.realpath(layout.resources_dir))
    memory_roots = {
        Path(os.path.realpath(layout.memory_root)),
        codex_real / "memories",
        codex_real / "memories_v2",
    }
    in_owned_resources = _is_under_path(
        dest_real.parent, resources_real, allow_equal=True, casefold_missing=False
    )
    for mroot in memory_roots:
        if _is_under_path(dest_real, mroot, allow_equal=True, casefold_missing=True):
            if not in_owned_resources:
                raise ValidationError(
                    "digest destination inside memory root must stay under "
                    f"synesthesia resources ({layout.resources_dir}): {destination}"
                )
    # Keep file/inode default-digest identity separate from parent directory ownership:
    # a hardlink to default_digest_path outside resources_dir must block partial overwrites
    # without chmodding the unowned external directory on a full export.
    owned_anchor = _capture_owned_anchor(layout.resources_dir) if in_owned_resources else None
    return targets_default_digest, owned_anchor


def generate_memory_digest(
    home: Path,
    *,
    output: Path | None = None,
    include_inactive: bool = True,
    limit: int = 0,
    force: bool = False,
    generated_at: str | None = None,
) -> dict[str, Any]:
    if limit < 0:
        raise ValidationError("limit: expected zero or a positive integer")
    raw_dest = output.expanduser().absolute() if output else default_digest_path(home)
    _validate_raw_digest_path(raw_dest)
    destination = Path(os.path.normpath(str(raw_dest)))
    _targets_default, owned_anchor = _validate_digest_destination(
        home,
        destination,
        include_inactive=include_inactive,
        limit=limit,
    )
    ledger_bin = _require_synesthesia_validator()
    projection = build_digest_projection(home, ledger_bin=ledger_bin)
    before = inspect_digest(
        home,
        projection,
        destination,
        include_inactive=include_inactive,
        limit=limit,
        require_secure_parent=(owned_anchor is not None),
    )
    if before["status"] == "current" and not force:
        return {
            "status": "current",
            "path": str(destination),
            "source_fingerprint": f"sha256:{projection['source_fingerprint']}",
            "source_notes": projection["source_file_count"],
            "active_mappings": len(projection["active_mappings"]),
            "active_boundaries": len(projection["active_boundaries"]),
            "inactive_entries": len(projection["inactive_entries"]),
            "unresolved_events": len(projection["unresolved_events"]),
            "invalid_notes": len(projection["invalid_notes"]),
        }
    timestamp = generated_at or now_utc()
    digest = render_memory_digest(
        projection,
        timestamp,
        include_inactive=include_inactive,
        limit=limit,
    )
    _atomic_write_regular(
        destination,
        digest.encode("utf-8"),
        owned_anchor=owned_anchor,
    )
    return {
        "status": "written",
        "path": str(destination),
        "generated_at": timestamp,
        "source_fingerprint": f"sha256:{projection['source_fingerprint']}",
        "source_notes": projection["source_file_count"],
        "active_mappings": len(projection["active_mappings"]),
        "active_boundaries": len(projection["active_boundaries"]),
        "inactive_entries": len(projection["inactive_entries"]),
        "unresolved_events": len(projection["unresolved_events"]),
        "invalid_notes": len(projection["invalid_notes"]),
    }


def _scan_compiled_memory(home: Path, note_ids: list[str]) -> dict[str, Any]:
    documents, unavailable = compiled_documents(layout_for(home))
    mentions: list[dict[str, Any]] = []
    for path, text in documents.items():
        hits = [term for term in note_ids if term and re.search(
            rf"(?<![A-Za-z0-9_-]){re.escape(term)}(?![A-Za-z0-9_-])", text
        )]
        if hits:
            mentions.append({"path": str(path), "terms": hits[:20]})
    return {"files_checked": len(documents), "mentions": mentions,
            "unavailable_paths": unavailable,
            "status": "note-id-observed" if mentions else "unknown" if unavailable else "not-observed"}


def doctor(home: Path, source_repo: Path | None = None) -> dict[str, Any]:
    home = layout_for(home)
    source_ledger = _inspect_source_ledger((source_repo or Path.cwd()).resolve())
    source = source_instructions_path()
    live = live_instructions_path(home)
    try:
        ensure_no_symlink_components(live)
    except ValidationError:
        adapter_status = "symlinked"
    else:
        if not live.exists():
            adapter_status = "missing"
        elif not live.is_file():
            adapter_status = "not-file"
        elif source.is_file() and sha256_file(source) == sha256_file(live):
            adapter_status = "current"
        else:
            adapter_status = "stale-or-local"

    projection = build_digest_projection(home)
    note_ids = [note.id for note in projection["notes"]]
    latest = [
        {
            "id": note.id,
            "kind": note.kind,
            "operation": note.operation,
            "captured_at": note.captured_at,
            "path": str(note.path),
        }
        for note in projection["notes"][-10:][::-1]
    ]

    binary = find_memory_note_binary()
    writer_result: dict[str, Any] = {
        "available": binary is not None,
        "binary": str(binary) if binary else None,
    }
    if binary:
        proc = subprocess.run(
            [
                str(binary),
                "doctor",
                "--extension",
                "synesthesia",
                *home.writer_args(),
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        writer_result.update(
            {
                "exit_code": proc.returncode,
                "stdout": proc.stdout.strip(),
                "stderr": proc.stderr.strip(),
            }
        )

    digest = inspect_digest(home, projection)
    compiled = _scan_compiled_memory(home, note_ids)
    if not source_ledger["available"]:
        stage = "source-ledger-unavailable"
        recommendation = source_ledger["error"]
    elif not source_ledger["healthy"]:
        stage = f"source-ledger-{source_ledger['status']}"
        recommendation = (
            "Repair or explicitly bind the selected Synesthesia store through "
            "the owning passive definition."
        )
    elif projection["invalid_notes"]:
        stage = "source-notes-invalid"
        recommendation = (
            "Repair the invalid immutable-note transport or source definition "
            "before regenerating the digest."
        )
    elif projection["source_file_count"] == 0:
        stage = "no-source-notes"
        recommendation = "Create a note only after a qualifying durable user event."
    elif adapter_status != "current":
        stage = "adapter-not-current"
        recommendation = "Run sync-instructions, then regenerate the digest."
    elif digest["status"] == "missing":
        stage = "source-notes-digest-missing"
        recommendation = "Run memory-digest to materialize the current Synesthesia state."
    elif digest["status"] in {
        "stale",
        "invalid",
        "insecure-permissions",
        "symlinked",
        "not-file",
    }:
        stage = f"source-notes-digest-{digest['status']}"
        recommendation = "Repair the digest path if needed, then run memory-digest --force."
    elif compiled["mentions"]:
        stage = "compiled-note-id-observed"
        recommendation = "Verify retrieval scope and wording if the mapping is still not recalled."
    else:
        stage = "source-notes-digest-current-promotion-unverified"
        recommendation = (
            "The current digest is ready for Phase 2. Resolve any invalid or unresolved chains, "
            "then inspect Phase 2 scheduling and promotion output."
        )

    return {
        "synesthesia_memory_doctor": {
            "codex_home": str(home.codex_home),
            "memory_layout": home.as_dict(),
            "stage": stage,
            "recommendation": recommendation,
            "source_ledger": source_ledger,
            "adapter": {
                "status": adapter_status,
                "source": str(source),
                "live": str(live),
                "source_sha256": sha256_file(source) if source.is_file() else None,
                "live_sha256": sha256_file(live) if live.is_file() and not live.is_symlink() else None,
            },
            "notes": {
                "directory": str(notes_directory(home)),
                "count": projection["source_file_count"],
                "valid_count": projection["valid_note_count"],
                "kind_counts": projection["kind_counts"],
                "operation_counts": projection["operation_counts"],
                "parse_errors": projection["invalid_notes"],
                "latest": latest,
            },
            "digest": digest,
            "projection": {
                "active_mappings": len(projection["active_mappings"]),
                "active_boundaries": len(projection["active_boundaries"]),
                "inactive_entries": len(projection["inactive_entries"]),
                "unresolved_events": len(projection["unresolved_events"]),
                "invalid_notes": len(projection["invalid_notes"]),
            },
            "writer": writer_result,
            "compiled_memory": compiled,
        }
    }


def print_doctor_text(report: dict[str, Any]) -> None:
    body = report["synesthesia_memory_doctor"]
    print(f"stage: {body['stage']}")
    print(f"codex_home: {body['codex_home']}")
    print(
        "source_ledger: "
        f"{body['source_ledger']['status']} "
        f"healthy={str(body['source_ledger']['healthy']).lower()} "
        f"({body['source_ledger']['repo']})"
    )
    print(f"adapter: {body['adapter']['status']} ({body['adapter']['live']})")
    print(f"source_notes: {body['notes']['count']} valid={body['notes']['valid_count']}")
    print(f"digest: {body['digest']['status']} ({body['digest']['path']})")
    print(
        "projection: "
        f"mappings={body['projection']['active_mappings']} "
        f"boundaries={body['projection']['active_boundaries']} "
        f"inactive={body['projection']['inactive_entries']} "
        f"unresolved={body['projection']['unresolved_events']} "
        f"invalid={body['projection']['invalid_notes']}"
    )
    print(f"compiled_mentions: {len(body['compiled_memory']['mentions'])}")
    print(f"memory_note_available: {str(body['writer']['available']).lower()}")
    print(f"recommendation: {body['recommendation']}")
    if body["notes"]["latest"]:
        print("latest:")
        for row in body["notes"]["latest"]:
            print(
                f"  {row.get('id')} kind={row.get('kind')} operation={row.get('operation')} "
                f"captured_at={row.get('captured_at')}"
            )


class AdmissionResolver:
    """Read-only, definition-bound bridge from canonical SYN IDs to MSN IDs.

    No identity table or historical backfill is written. Correspondence requires
    an exact validated admission fingerprint, not a phrase or ID substring.
    """

    def __init__(
        self, repo: Path, home: Path, *, ledger_bin: str | Path | None = None,
    ) -> None:
        self.repo = repo.expanduser().resolve()
        self.home = home
        self.ledger = find_ledger_binary(ledger_bin)
        self.doctor = _inspect_source_ledger(self.repo, ledger_bin=ledger_bin)
        if not self.doctor["healthy"]:
            raise ValidationError(f"canonical source: {self.doctor['status']}")
        self.definition = self.doctor["result"]["definition"]
        if not isinstance(self.definition.get("digest"), str):
            raise ValidationError("canonical source: missing definition digest")
        projection = build_digest_projection(home, ledger_bin=ledger_bin)
        if projection["invalid_notes"]:
            raise ValidationError("admission identity: invalid immutable note inventory")
        self.notes = {note.id: note for note in projection["notes"]}
        self.resolved_ids = {
            note.id for lineage in projection["lineages"].values()
            for note in lineage["events"]
        }
        self.cache: dict[str, dict[str, Any]] = {}
        self.visiting: set[str] = set()
        self.read_count = 0

    def _record(self, source_id: str) -> dict[str, Any]:
        proc = subprocess.run(
            [str(self.ledger), "project", "--definition",
             str(synesthesia_source_definition_path()), "--projection", "record",
             "--repo", str(self.repo), "--param", f"id={source_id}",
             "--format", "json"],
            capture_output=True, check=False,
        )
        try:
            result = json.loads(proc.stdout)
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValidationError("canonical record: invalid projection JSON") from exc
        if (
            proc.returncode != 0 or not isinstance(result, dict)
            or result.get("schema") != "ledger-projection-result/v1"
            or result.get("projection") != "record"
            or not isinstance(result.get("definition"), dict)
            or any(result["definition"].get(key) != self.definition.get(key)
                   for key in ("id", "abi", "digest"))
            or result.get("authority_granted") is not False
            or result.get("storage_mutated") is not False
        ):
            raise ValidationError(f"canonical record: invalid projection for {source_id}")
        event = result.get("data")
        record = event.get("record") if isinstance(event, dict) else None
        if (
            not isinstance(record, dict) or event.get("source") != "synesthesia"
            or event.get("syn_id") != source_id or record.get("id") != source_id
            or event.get("logical_kind") != record.get("logical_kind")
            or event.get("kind") != record.get("kind")
            or event.get("operation") != record.get("operation")
            or record.get("logical_kind") not in LOGICAL_TO_PHYSICAL_KIND
            or LOGICAL_TO_PHYSICAL_KIND[record["logical_kind"]] != record.get("kind")
        ):
            raise ValidationError(f"canonical record: identity mismatch for {source_id}")
        return record

    def _matching_note(self, kind: str, normalized: dict[str, Any]) -> StoredNote | None:
        fingerprint = canonical_fingerprint(kind, normalized)
        matches = [note for note in self.notes.values() if note.fingerprint == fingerprint]
        if len(matches) > 1:
            raise ValidationError(f"admission identity: ambiguous fingerprint {fingerprint}")
        if matches and matches[0].id not in self.resolved_ids:
            raise ValidationError(f"admission identity: unresolved note {matches[0].id}")
        return matches[0] if matches else None

    def prepare(self, source_id: str) -> dict[str, Any]:
        if not re.fullmatch(r"SYN-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{16}", source_id):
            raise ValidationError("canonical id: expected an exact SYN-* identity")
        if source_id in self.cache:
            return copy.deepcopy(self.cache[source_id])
        if source_id in self.visiting:
            raise ValidationError(f"canonical relationship cycle: {source_id}")
        if not self.visiting:
            self.read_count = 0
        if self.read_count >= 256 or len(self.visiting) >= 128:
            raise ValidationError("canonical relationship resolution exceeded its read/depth bound")
        self.read_count += 1
        self.visiting.add(source_id)
        try:
            record = self._record(source_id)
            logical = record["logical_kind"]
            physical = LOGICAL_TO_PHYSICAL_KIND[logical]
            raw = {field: copy.deepcopy(record.get(field)) for field in (
                "operation", "authority", "summary", "scope", "source_refs",
                "related_ids", "supersedes_id", "payload",
            )}
            raw["related_ids"] = copy.deepcopy(record.get("related_ids", []))
            # Existing exact snapshots keep their bytes, fingerprint, and identity.
            legacy = _normalize_writer_input(raw)
            existing = self._matching_note(physical, legacy)
            if existing is None:
                references = raw["source_refs"]
                if any(ref.get("kind") in {
                    "synesthesia-canonical-event", "synesthesia-canonical-relationship"
                } for ref in references):
                    raise ValidationError("canonical source uses reserved admission provenance kind")
                references.append({
                    "kind": "synesthesia-canonical-event", "ref": source_id,
                    "summary": "Canonical source of this immutable admission snapshot.",
                })

                def resolve(prior: str) -> str:
                    if prior.startswith("SYN-"):
                        prepared = self.prepare(prior)
                        note_id = prepared["existing_note_id"]
                        if note_id is None:
                            raise ValidationError(
                                f"prior canonical event is not admitted: {prior}; "
                                "source-authorized prior admission is required; no automatic backfill"
                            )
                        reference = {
                            "kind": "synesthesia-canonical-relationship", "ref": prior,
                            "summary": f"Derived relationship resolves to {note_id}.",
                        }
                        if reference not in references:
                            references.append(reference)
                        return note_id
                    if prior not in self.notes or prior not in self.resolved_ids:
                        raise ValidationError(f"prior admission is missing or unresolved: {prior}")
                    return prior

                raw["related_ids"] = list(dict.fromkeys(resolve(prior) for prior in raw["related_ids"]))
                if raw["supersedes_id"] is not None:
                    raw["supersedes_id"] = resolve(raw["supersedes_id"])
                _, normalized, _ = validate_and_normalize(logical, raw, ledger_bin=self.ledger)
                existing = self._matching_note(physical, normalized)
            else:
                normalized = legacy
            result = {
                "canonical_id": source_id, "logical_kind": logical,
                "physical_kind": physical, "normalized": normalized,
                "writer_fingerprint": canonical_fingerprint(physical, normalized),
                "existing_note_id": existing.id if existing else None,
                "authority_granted": False, "storage_mutated": False,
            }
            self.cache[source_id] = result
            return copy.deepcopy(result)
        finally:
            self.visiting.remove(source_id)


def _require_note_relationships(normalized: dict[str, Any]) -> None:
    relationships = [*normalized.get("related_ids", [])]
    if normalized.get("supersedes_id") is not None:
        relationships.append(normalized["supersedes_id"])
    if any(not re.fullmatch(r"MSN-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{16}", value)
           for value in relationships):
        raise ValidationError(
            "note relationships must be MSN-* identities; use admit --repo <custody-root> "
            "--id SYN-... for canonical relationships"
        )


def cmd_admission(args: argparse.Namespace) -> int:
    resolver = AdmissionResolver(Path(args.repo), selected_layout(args, "synesthesia"))
    prepared = resolver.prepare(args.id)
    if args.command == "inspect-admission":
        print(json.dumps({"synesthesia_admission": prepared}, indent=2, sort_keys=True))
        return 0
    if prepared["existing_note_id"] is not None:
        print(
            "memory-note: duplicate-skip: extension=synesthesia "
            f"fingerprint={prepared['writer_fingerprint']} id={prepared['existing_note_id']}"
        )
        if not args.dry_run:
            try:
                generate_memory_digest(resolver.home)
            except Exception as exc:  # An existing immutable admission remains successful.
                print(f"memory-digest warning: {exc}", file=sys.stderr)
        return 0
    return _append_normalized(prepared["physical_kind"], prepared["normalized"], args)


def cmd_validate(args: argparse.Namespace) -> int:
    raw = read_json_input(args.json)
    physical_kind, normalized, structural_result = validate_and_normalize(
        args.kind, raw
    )
    _require_note_relationships(normalized)
    result = {
        "valid": True,
        "logical_kind": args.kind,
        "physical_kind": physical_kind,
        "canonical_fingerprint": canonical_fingerprint(physical_kind, normalized),
        "structural_validation": structural_result["definition"],
        "normalized": normalized,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


def cmd_append(args: argparse.Namespace) -> int:
    raw = read_json_input(args.json)
    physical_kind, normalized, _ = validate_and_normalize(args.kind, raw)
    return _append_normalized(physical_kind, normalized, args)


def _append_normalized(
    physical_kind: str, normalized: dict[str, Any], args: argparse.Namespace,
) -> int:
    _require_note_relationships(normalized)
    binary = find_memory_note_binary()
    if binary is None:
        print("memory-note: not-attempted: cli unavailable", file=sys.stderr)
        return 127
    command = [
        str(binary),
        "append",
        "--extension",
        "synesthesia",
        "--kind",
        physical_kind,
        "--json",
        "-",
    ]
    layout = selected_layout(args, "synesthesia")
    command.extend(layout.writer_args())
    if args.dry_run:
        command.append("--dry-run")
    proc = subprocess.run(
        command,
        input=canonical_json_bytes(normalized),
        capture_output=True,
        check=False,
    )
    if proc.stdout:
        sys.stdout.buffer.write(proc.stdout)
    if proc.stderr:
        sys.stderr.buffer.write(proc.stderr)
    if proc.returncode == 0 and not args.dry_run:
        try:
            generate_memory_digest(layout)
        except Exception as exc:  # Digest failure must never roll back source-note capture.
            print(f"memory-digest warning: {exc}", file=sys.stderr)
    return proc.returncode


def cmd_memory_digest(args: argparse.Namespace) -> int:
    output = Path(args.output).expanduser() if args.output else None
    result = generate_memory_digest(
        selected_layout(args, "synesthesia"),
        output=output,
        include_inactive=args.include_inactive,
        limit=args.limit,
        force=args.force,
    )
    if args.format == "json":
        print(json.dumps({"synesthesia_memory_digest": result}, indent=2, sort_keys=True))
    else:
        print(
            f"memory-digest: {result['status']} {result['path']} "
            f"mappings={result['active_mappings']} boundaries={result['active_boundaries']} "
            f"inactive={result['inactive_entries']} unresolved={result['unresolved_events']} "
            f"invalid={result['invalid_notes']}"
        )
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    result = sync_instructions(
        selected_layout(args, "synesthesia"), Path(args.source).expanduser() if args.source else None
    )
    print(json.dumps({"synesthesia_instruction_sync": result}, indent=2, sort_keys=True))
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    report = doctor(
        selected_layout(args, "synesthesia"),
        Path(args.repo).expanduser().resolve(),
    )
    if args.format == "text":
        print_doctor_text(report)
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    body = report["synesthesia_memory_doctor"]
    if not body["source_ledger"]["healthy"]:
        return 2
    if body["notes"]["parse_errors"]:
        return 2
    if body["adapter"]["status"] in {"symlinked", "not-file"}:
        return 2
    if body["digest"]["status"] in {
        "symlinked",
        "not-file",
        "invalid",
        "insecure-permissions",
    }:
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Synesthesia memory-source note, digest, and deployment adapter"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    validate_parser = sub.add_parser("validate", help="Validate and normalize one append input")
    validate_parser.add_argument("--kind", required=True, choices=sorted(LOGICAL_TO_PHYSICAL_KIND))
    validate_parser.add_argument("--json", required=True, help="JSON input file or - for stdin")
    validate_parser.set_defaults(func=cmd_validate)

    append_parser = sub.add_parser("append", help="Validate, append, and refresh the digest")
    append_parser.add_argument("--kind", required=True, choices=sorted(LOGICAL_TO_PHYSICAL_KIND))
    append_parser.add_argument("--json", required=True, help="JSON input file or - for stdin")
    append_parser.add_argument("--codex-home")
    append_parser.add_argument("--memory-version", choices=("v1", "v2"))
    append_parser.add_argument("--dry-run", action="store_true")
    append_parser.set_defaults(func=cmd_append)

    for name in ("admit", "inspect-admission"):
        admission_parser = sub.add_parser(
            name, help="Resolve one source-authorized canonical event into note identities"
        )
        admission_parser.add_argument("--repo", required=True, help="Exact canonical custody root")
        admission_parser.add_argument("--id", required=True, help="Canonical SYN-* event identity")
        admission_parser.add_argument("--codex-home")
        admission_parser.add_argument("--memory-version", choices=("v1", "v2"))
        if name == "admit":
            admission_parser.add_argument("--dry-run", action="store_true")
        admission_parser.set_defaults(func=cmd_admission)

    digest_parser = sub.add_parser(
        "memory-digest", help="Fold Synesthesia events into a current-state digest"
    )
    digest_parser.add_argument("--codex-home")
    digest_parser.add_argument("--memory-version", choices=("v1", "v2"))
    digest_parser.add_argument("--output")
    digest_parser.add_argument("--limit", type=int, default=0)
    digest_parser.add_argument("--force", action="store_true")
    digest_mode = digest_parser.add_mutually_exclusive_group()
    digest_mode.add_argument(
        "--include-inactive", dest="include_inactive", action="store_true", default=True
    )
    digest_mode.add_argument(
        "--active-only", dest="include_inactive", action="store_false"
    )
    digest_parser.add_argument("--format", choices=("text", "json"), default="text")
    digest_parser.set_defaults(func=cmd_memory_digest)

    sync_parser = sub.add_parser(
        "sync-instructions", help="Copy the checked-in adapter into the live memory root"
    )
    sync_parser.add_argument("--codex-home")
    sync_parser.add_argument("--memory-version", choices=("v1", "v2"))
    sync_parser.add_argument("--source")
    sync_parser.set_defaults(func=cmd_sync)

    doctor_parser = sub.add_parser("doctor", help="Diagnose note, digest, and Phase 2 state")
    doctor_parser.add_argument("--codex-home")
    doctor_parser.add_argument("--memory-version", choices=("v1", "v2"))
    doctor_parser.add_argument("--repo", default=".")
    doctor_parser.add_argument("--format", choices=("json", "text"), default="json")
    doctor_parser.set_defaults(func=cmd_doctor)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except (ValidationError, LayoutError) as exc:
        print(
            json.dumps(
                {"synesthesia_memory_note": {"verdict": "fail", "error": str(exc)}},
                indent=2,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 2
    except OSError as exc:
        print(
            json.dumps(
                {"synesthesia_memory_note": {"verdict": "fail", "error": str(exc)}},
                indent=2,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
