#!/usr/bin/env -S uv run --no-project python
"""Validate and transport one source-authorized Negative Ledger projection."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memory_layout import LayoutError, memory_note_binary, selected_layout


ALLOWED_KINDS = {
    "ledger-projection",
    "ledger-status-transition",
    "ledger-supersession",
    "ledger-retraction",
}
SKILLS_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DEFINITION = (
    SKILLS_ROOT
    / "negative-ledger/definitions/ledger/negative-evidence-protocol.json"
)
NOTE_DEFINITION = (
    SKILLS_ROOT
    / "memory-source-notes/definitions/ledger/"
    "negative-ledger-memory-note-payload.json"
)
SOURCE_DEFINITION_ID = "negative-ledger/negative-evidence-protocol"
NOTE_DEFINITION_ID = "memory-source-notes/negative-ledger-memory-note-payload"
LEDGER_ABI = "ledger-artifact-abi/v1"


class AdapterError(RuntimeError):
    """Deterministic adapter failure suitable for a checkpoint receipt."""


def _resolve_binary(explicit: str | None, env_name: str, name: str) -> str:
    candidate = explicit or os.environ.get(env_name) or shutil.which(name)
    if not candidate:
        raise AdapterError(f"{name}: unavailable")
    path = Path(candidate).expanduser()
    if path.is_absolute() and not path.is_file():
        raise AdapterError(f"{name}: not a file: {path}")
    return str(path if path.is_absolute() else candidate)


def _run(
    argv: list[str],
    *,
    cwd: Path,
    input_bytes: bytes | None = None,
) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            argv,
            cwd=cwd,
            input=input_bytes,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise AdapterError(f"{Path(argv[0]).name}: {exc}") from exc


def _require_success(proc: subprocess.CompletedProcess[bytes], stage: str) -> bytes:
    if proc.returncode != 0:
        detail = (
            proc.stderr.decode("utf-8", errors="replace").strip()
            or proc.stdout.decode("utf-8", errors="replace").strip()
        )
        raise AdapterError(f"{stage}: {detail or f'exit {proc.returncode}'}")
    return proc.stdout


def _parse_json(raw: bytes, stage: str) -> Any:
    try:
        return json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AdapterError(f"{stage}: invalid JSON: {exc}") from exc


def resolve_custody(
    repo: Path | None,
    store_id: str | None = None,
    *,
    catalog_root: str | None = None,
    ledger: str | None = None,
    definition: Path | None = None,
    owner_manifest: Path | None = None,
) -> dict[str, Any]:
    """Consume the Ledger owner's read-only context; never duplicate its policy."""
    if not catalog_root or not Path(catalog_root).is_absolute():
        raise AdapterError('ledger context requires the explicit absolute --catalog-root selected by $ledger')
    binary = ledger or _resolve_binary(None, "LEDGER_BIN", "ledger")
    selector = ["--store-id", store_id] if store_id else ["--workspace", str(repo or Path.cwd())]
    owner_args: list[str] = []
    if definition is not None:
        manifest = owner_manifest if owner_manifest is not None else definition.parents[2] / "migration.json"
        owner_args = ["--read-only", "--definition", str(definition), "--owner-manifest", str(manifest)]
    raw = _require_success(
        _run([binary, "context", "--catalog-root", catalog_root, *selector, *owner_args], cwd=repo or Path.cwd()),
        "ledger context",
    )
    context = _parse_json(raw, "ledger context")
    if not isinstance(context, dict):
        raise AdapterError("ledger context: unexpected result schema")
    if context.get("schema") == "ledger-workspace-context-error/v1":
        code = context.get("error_code") or context.get("status") or "blocked"
        coverage = context.get("source_coverage")
        detail = f"{code} (source_coverage={coverage})" if coverage is not None else str(code)
        raise AdapterError(f"ledger context: {detail}")
    if context.get("schema") != "ledger-workspace-context/v1":
        raise AdapterError("ledger context: unexpected result schema")
    root, store_id = context.get("store_root"), context.get("store_id")
    if not isinstance(root, str) or not Path(root).is_absolute() or not isinstance(store_id, str) or not store_id:
        raise AdapterError("ledger context: invalid custody identity")
    repository_id = context.get("repository_id")
    if not isinstance(repository_id, str) or not repository_id:
        raise AdapterError("ledger context: invalid repository_id")
    if context.get("native_args") != ["--store-root", root, "--store-id", store_id]:
        raise AdapterError("ledger context: invalid managed selector")
    if context.get("storage_mutated") is not False or context.get("authority_granted") is not False:
        raise AdapterError("ledger context: admission resolution must remain read-only")
    return context


def _require_passive_result(
    value: Any,
    *,
    stage: str,
    schema: str,
    definition_id: str,
) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("schema") != schema:
        raise AdapterError(f"{stage}: unexpected result schema")
    definition = value.get("definition")
    if (
        not isinstance(definition, dict)
        or definition.get("id") != definition_id
        or definition.get("abi") != LEDGER_ABI
        or not isinstance(definition.get("digest"), str)
    ):
        raise AdapterError(f"{stage}: unexpected definition identity")
    if value.get("authority_granted") is not False:
        raise AdapterError(f"{stage}: authority must remain false")
    if value.get("storage_mutated") is not False:
        raise AdapterError(f"{stage}: storage mutation must remain false")
    return value


def validate_projection(
    raw: bytes,
    expected_id: str,
    *,
    ledger: str,
    repo: Path,
) -> dict[str, Any]:
    validation_raw = _require_success(
        _run(
            [
                ledger,
                "validate",
                "--definition",
                str(NOTE_DEFINITION),
                "--input",
                "note=-",
                "--format",
                "json",
            ],
            cwd=repo,
            input_bytes=raw,
        ),
        "note structural validation",
    )
    validation = _require_passive_result(
        _parse_json(validation_raw, "note structural validation"),
        stage="note structural validation",
        schema="ledger-validation-result/v1",
        definition_id=NOTE_DEFINITION_ID,
    )
    if validation.get("valid") is not True:
        raise AdapterError("note structural validation: invalid result")
    envelope = _parse_json(raw, "ledger project")
    if not isinstance(envelope, dict):
        raise AdapterError("ledger project: expected object")
    payload = envelope.get("payload")
    if not isinstance(payload, dict):
        raise AdapterError("ledger project.payload: expected object")
    if payload["neg_id"] != expected_id:
        raise AdapterError(
            f"ledger project.payload.neg_id: expected {expected_id}, got {payload['neg_id']}"
        )
    return envelope


def expected_writer_fingerprint(kind: str, raw: bytes) -> str:
    digest = hashlib.sha256()
    digest.update(b"negative-ledger\n")
    digest.update(kind.encode("utf-8"))
    digest.update(b"\n")
    digest.update(raw)
    return digest.hexdigest()


def admission_projection(raw: bytes) -> bytes:
    """Keep canonical predecessor fingerprints as provenance in a first snapshot."""
    envelope = _parse_json(raw, "ledger project")
    related = envelope.get("related_ids", [])
    supersedes = envelope.get("supersedes_id")
    canonical = [value for value in [*related, *([supersedes] if supersedes else [])]
                 if not isinstance(value, str) or not re.fullmatch(r"MSN-[0-9]{8}T[0-9]{6}Z-[a-f0-9]{16}", value)]
    if any(not isinstance(value, str) or not re.fullmatch(r"projection:[a-f0-9]{64}", value) for value in canonical):
        raise AdapterError("ledger project: unsupported canonical predecessor identity")
    if not canonical and envelope.get("operation") != "reopen":
        return raw
    for value in dict.fromkeys(canonical):
        envelope["source_refs"].append({
            "kind": "negative-ledger-canonical-relationship", "ref": value,
            "summary": "Canonical projection predecessor; not a memory-note identity.",
        })
    envelope["related_ids"] = [value for value in related if value not in canonical]
    if supersedes in canonical:
        envelope["supersedes_id"] = None
    if envelope.get("operation") == "reopen" and not envelope["related_ids"] and not envelope.get("supersedes_id"):
        envelope["operation"] = "assert"
    return (json.dumps(envelope, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def inspect_projection(args: argparse.Namespace, *, transport: bool = True) -> tuple[bytes, dict[str, Any]]:
    if args.kind in {"ledger-supersession", "ledger-retraction"}:
        raise AdapterError(
            "memory updates require source_memory_note.py with an exact --prior-note-id, "
            "--reason, and --evidence-ref; changing kind alone cannot update guidance"
        )
    repo = Path(args.repo).expanduser().resolve()
    if not repo.is_dir():
        raise AdapterError(f"repo: not a directory: {repo}")
    ledger = _resolve_binary(args.ledger_bin, "LEDGER_BIN", "ledger")
    context = resolve_custody(
        repo,
        getattr(args, "store_id", None),
        catalog_root=args.catalog_root,
        ledger=ledger,
        definition=SOURCE_DEFINITION,
        owner_manifest=SOURCE_DEFINITION.parents[2] / "migration.json",
    )
    doctor_argv = [
        ledger,
        "doctor",
        "--definition",
        str(SOURCE_DEFINITION),
        *context["native_args"],
        "--format",
        "json",
    ]
    export_argv = [
        ledger,
        "project",
        "--definition",
        str(SOURCE_DEFINITION),
        "--projection",
        "memory-note",
        *context["native_args"],
        "--param",
        f"id={args.id}",
        "--payload-only",
        "--format",
        "json",
    ]
    doctor_raw = _require_success(_run(doctor_argv, cwd=repo), "ledger doctor")
    doctor = _require_passive_result(
        _parse_json(doctor_raw, "ledger doctor"),
        stage="ledger doctor",
        schema="ledger-doctor-result/v1",
        definition_id=SOURCE_DEFINITION_ID,
    )
    if doctor.get("healthy") is not True:
        raise AdapterError("ledger doctor: source store is not healthy")
    export_raw = _require_success(_run(export_argv, cwd=repo), "ledger project")
    envelope = validate_projection(
        export_raw,
        args.id,
        ledger=ledger,
        repo=repo,
    )
    if transport:
        transport_raw = admission_projection(export_raw)
        if transport_raw != export_raw:
            envelope = validate_projection(transport_raw, args.id, ledger=ledger, repo=repo)
            export_raw = transport_raw
    return export_raw, {
        "schema": "negative-ledger-admission-inspection/v1",
        "status": "exportable",
        "neg_id": args.id,
        "kind": args.kind,
        "projection_status": envelope["payload"]["status"],
        "projection_fingerprint": envelope["payload"]["projection_fingerprint"],
        "writer_fingerprint": expected_writer_fingerprint(args.kind, export_raw),
        "doctor": doctor,
        "storage_context": context,
        "authority_granted": False,
        "storage_mutated": False,
    }


def cmd_inspect(args: argparse.Namespace) -> int:
    _, report = inspect_projection(args)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


def cmd_admit(args: argparse.Namespace) -> int:
    export_raw, _ = inspect_projection(args)
    repo = Path(args.repo).expanduser().resolve()
    memory_note = memory_note_binary(args.memory_note_bin)
    args.memory_note_bin = memory_note
    argv = [
        memory_note,
        "append",
        "--extension",
        "negative-ledger",
        "--kind",
        args.kind,
        "--json",
        "-",
    ]
    layout = selected_layout(args, "negative-ledger")
    argv.extend(layout.writer_args())
    if args.dry_run:
        argv.append("--dry-run")
    proc = _run(argv, cwd=repo, input_bytes=export_raw)
    stdout = _require_success(proc, "memory-note append")
    result = _parse_json(stdout, "memory-note append")
    if not isinstance(result, dict):
        raise AdapterError("memory-note append: expected object result")
    sys.stdout.buffer.write(stdout)
    if proc.stderr:
        sys.stderr.buffer.write(proc.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and transport a source-authorized Negative Ledger projection"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("inspect", cmd_inspect), ("admit", cmd_admit)):
        command = sub.add_parser(name)
        command.add_argument("--id", required=True)
        command.add_argument(
            "--kind", choices=sorted(ALLOWED_KINDS), default="ledger-projection"
        )
        command.add_argument("--repo", default=".", help="Evidence workspace; $ledger resolves canonical custody")
        command.add_argument("--catalog-root", required=True, help="Explicit Ledger catalog location selected by $ledger")
        command.add_argument("--store-id", help="Select a registered personal store without a workspace")
        command.add_argument("--ledger-bin")
        if name == "admit":
            command.add_argument("--memory-note-bin")
            command.add_argument("--codex-home")
            command.add_argument("--memory-version", choices=("v1", "v2"))
            command.add_argument("--dry-run", action="store_true")
        command.set_defaults(func=handler)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return int(args.func(args))
    except (AdapterError, LayoutError) as exc:
        print(
            json.dumps(
                {
                    "negative_ledger_memory_note": {
                        "verdict": "blocked",
                        "error": str(exc),
                        "canonical_rollback": False,
                    }
                },
                indent=2,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
