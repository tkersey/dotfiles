#!/usr/bin/env -S uv run --no-project python
"""Build and verify Codex :minimal sandbox permission overrides for Consilium."""
from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from typing import Any, Iterator

DEFAULT_TOOLCHAINS = (
    "/Library/Developer/CommandLineTools",
    "/opt/homebrew",
)
DEFAULT_DENY_TMP = ("/private/tmp", "/tmp")
PROFILE_RE = re.compile(r"<permission_profile[^>]*>.*?</permission_profile>", re.S)


class SandboxError(ValueError):
    """Fail-closed error for invalid MCP names, paths, or permission profiles."""


def _toml_key(value: str, *, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise SandboxError(f"empty or non-string {label}: {value!r}")
    if any(ord(c) < 0x20 or ord(c) == 0x7F or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise SandboxError(f"unsupported character in {label}: {value!r}")
    return json.dumps(value, ensure_ascii=False)


def _split_paths(argv: list[str]) -> tuple[str, str, str, str, str, list[str], list[str]]:
    if len(argv) < 6:
        raise SandboxError(
            "expected: <ro|rw> <repo> <git_dir> <git_common> <tmp_phys> [refs...] -- [extra_denies...]"
        )
    mode, repo, git_dir, git_common, tmp_phys, *rest = argv
    if mode not in {"ro", "rw"}:
        raise SandboxError(f"unsupported mode {mode!r}; expected 'ro' or 'rw'")
    if "--" not in rest:
        raise SandboxError("missing '--' separator between refs and extra_denies")
    sep = rest.index("--")
    return mode, repo, git_dir, git_common, tmp_phys, rest[:sep], rest[sep + 1 :]


def build_mcp_override(raw_json: str) -> str:
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise SandboxError(f"invalid JSON from codex mcp list: {exc}") from exc
    if not isinstance(data, list):
        raise SandboxError("expected JSON array from codex mcp list")
    names: list[str] = []
    for entry in data:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            raise SandboxError(f"malformed MCP entry: {entry!r}")
        names.append(entry["name"])
    entries = ",".join(f"{_toml_key(name, label='MCP name')}={{enabled=false}}" for name in names)
    return f"mcp_servers={{{entries}}}"


def _resolved_toolchains(toolchains: tuple[str, ...] = DEFAULT_TOOLCHAINS) -> list[str]:
    return [os.path.realpath(tc) for tc in toolchains if os.path.exists(tc)]


def _resolved_denies(
    tmp_phys: str,
    extra_denies: list[str],
    *,
    deny_tmp: tuple[str, ...] = DEFAULT_DENY_TMP,
) -> list[str]:
    seen: list[str] = []
    for path in (*deny_tmp, tmp_phys, *extra_denies):
        if path and os.path.exists(path):
            real = os.path.realpath(path)
            if real not in seen:
                seen.append(real)
    return seen


def _check_no_grant_in_deny(grants: list[str], denies: list[str]) -> None:
    for grant in grants:
        for deny in denies:
            try:
                common = os.path.commonpath([grant, deny])
            except ValueError:
                continue
            if common == deny:
                raise SandboxError(f"granted path {grant} sits inside denied root {deny}")


def build_fs_override(
    mode: str,
    repo: str,
    git_dir: str,
    git_common: str,
    tmp_phys: str,
    refs: list[str],
    extra_denies: list[str],
    *,
    toolchains: tuple[str, ...] = DEFAULT_TOOLCHAINS,
    deny_tmp: tuple[str, ...] = DEFAULT_DENY_TMP,
) -> str:
    if mode not in {"ro", "rw"}:
        raise SandboxError(f"unsupported mode {mode!r}; expected 'ro' or 'rw'")
    mapping: dict[str, str] = {":minimal": "read"}
    for tc in _resolved_toolchains(toolchains):
        mapping[tc] = "read"
    grants = [os.path.realpath(p) for p in (repo, git_dir, git_common, *refs)]
    for path in grants:
        mapping[path] = "read"
    if mode == "rw":
        repo_real = os.path.realpath(repo)
        mapping[repo_real] = "write"
        for protected in (os.path.join(repo_real, ".git"), git_dir, git_common):
            mapping[os.path.realpath(protected)] = "read"
    denies = _resolved_denies(tmp_phys, extra_denies, deny_tmp=deny_tmp)
    _check_no_grant_in_deny(grants, denies)
    for deny in denies:
        mapping[deny] = "none"
    profile = "consilium_ro" if mode == "ro" else "consilium_rw"
    body = ",".join(
        f"{_toml_key(path, label='path')}={_toml_key(access, label='access')}"
        for path, access in mapping.items()
    )
    return f"permissions.{profile}.filesystem={{{body}}}"


def _walk_strings(obj: Any) -> Iterator[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for value in obj.values():
            yield from _walk_strings(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk_strings(item)


def verify_prompt_input(
    raw_json: str,
    mode: str,
    repo: str,
    git_dir: str,
    git_common: str,
    tmp_phys: str,
    refs: list[str],
    extra_denies: list[str],
    *,
    codex_home: str | None = None,
    toolchains: tuple[str, ...] = DEFAULT_TOOLCHAINS,
    deny_tmp: tuple[str, ...] = DEFAULT_DENY_TMP,
) -> dict[str, Any]:
    if mode not in {"ro", "rw"}:
        raise SandboxError(f"unsupported mode {mode!r}; expected 'ro' or 'rw'")
    try:
        payload = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise SandboxError(f"invalid JSON from codex debug prompt-input: {exc}") from exc

    repo_real = os.path.realpath(repo)
    allowed_reads = {os.path.realpath(p) for p in (repo, git_dir, git_common, *refs)}
    allowed_reads.update(_resolved_toolchains(toolchains))
    allowed_writes: set[str] = set()
    if mode == "rw":
        allowed_reads.discard(repo_real)
        allowed_writes.add(repo_real)
        for protected in (os.path.join(repo_real, ".git"), git_dir, git_common):
            allowed_reads.add(os.path.realpath(protected))

    expected_denies = set(_resolved_denies(tmp_phys, extra_denies, deny_tmp=deny_tmp))
    _check_no_grant_in_deny(sorted(allowed_reads | allowed_writes), sorted(expected_denies))

    home = codex_home or os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
    codex_tmp = os.path.realpath(os.path.join(home, "tmp"))
    arg0_re = re.compile("^" + re.escape(codex_tmp) + r"/arg0-[^/]+/codex-arg0[^/]+$")

    xml_hits = [
        match.group(0)
        for text in _walk_strings(payload)
        for match in PROFILE_RE.finditer(text)
    ]
    if len(xml_hits) != 1:
        raise SandboxError(f"expected 1 permission_profile, got {len(xml_hits)}")

    try:
        root = ET.fromstring(xml_hits[0])
    except ET.ParseError as exc:
        raise SandboxError(f"malformed permission_profile XML: {exc}") from exc

    fs = root.find("file_system")
    if fs is None or fs.attrib.get("type") != "restricted":
        raise SandboxError(f"file_system must have type='restricted': {xml_hits[0]}")

    seen_minimal = False
    actual_reads: set[str] = set()
    actual_writes: set[str] = set()
    actual_denies: set[str] = set()
    arg0_hits: set[str] = set()

    for entry in fs:
        if entry.tag != "entry" or len(entry) != 1:
            raise SandboxError(f"malformed entry element: {ET.tostring(entry, encoding='unicode')}")
        access = entry.attrib.get("access")
        child = entry[0]
        if child.tag == "special":
            if access != "read" or child.text != ":minimal":
                raise SandboxError(f"disallowed special entry: {ET.tostring(entry, encoding='unicode')}")
            seen_minimal = True
        elif child.tag == "path" and child.text:
            path = child.text
            if access == "read":
                if path in allowed_reads:
                    actual_reads.add(path)
                elif arg0_re.match(path):
                    arg0_hits.add(path)
                else:
                    raise SandboxError(f"unexpected read grant: {path}")
            elif access == "write":
                if path not in allowed_writes:
                    raise SandboxError(f"unexpected write grant: {path}")
                actual_writes.add(path)
            elif access == "deny":
                if entry.attrib.get("escalatable") != "false":
                    raise SandboxError(f"escalatable deny: {path}")
                actual_denies.add(path)
            else:
                raise SandboxError(f"unexpected access mode: {access!r}")
        else:
            raise SandboxError(
                f"unexpected entry child: {ET.tostring(entry, encoding='unicode')}"
            )

    if not seen_minimal:
        raise SandboxError("missing required :minimal special read entry")
    if len(arg0_hits) > 1:
        raise SandboxError(f"multiple arg0 helpers: {sorted(arg0_hits)}")
    if allowed_reads != actual_reads:
        raise SandboxError(f"read mismatch: actual={sorted(actual_reads)} expected={sorted(allowed_reads)}")
    if allowed_writes != actual_writes:
        raise SandboxError(f"write mismatch: actual={sorted(actual_writes)} expected={sorted(allowed_writes)}")
    missing_denies = expected_denies - actual_denies
    if missing_denies:
        raise SandboxError(f"missing denies: {sorted(missing_denies)}")

    return {
        "mode": mode,
        "reads": sorted(actual_reads),
        "writes": sorted(actual_writes),
        "denies": sorted(actual_denies),
        "arg0_helpers": sorted(arg0_hits),
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] in {"-h", "--help"}:
        print(
            "usage: codex_sandbox.py <mcp-override | fs-override | verify-profile> [...]",
            file=sys.stderr,
        )
        return 0 if args else 2
    cmd, rest = args[0], args[1:]
    try:
        if cmd == "mcp-override":
            if rest:
                raise SandboxError("mcp-override takes no positional arguments (reads stdin)")
            print(build_mcp_override(sys.stdin.read()))
        elif cmd == "fs-override":
            mode, repo, gd, gc, tmp_p, refs, extra_denies = _split_paths(rest)
            print(build_fs_override(mode, repo, gd, gc, tmp_p, refs, extra_denies))
        elif cmd == "verify-profile":
            mode, repo, gd, gc, tmp_p, refs, extra_denies = _split_paths(rest)
            verify_prompt_input(sys.stdin.read(), mode, repo, gd, gc, tmp_p, refs, extra_denies)
        else:
            raise SandboxError(f"unknown subcommand: {cmd!r}")
    except SandboxError as exc:
        print(f"codex_sandbox: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
