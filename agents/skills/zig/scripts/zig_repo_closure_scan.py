#!/usr/bin/env python3
"""Read-only locator for contracts affected by an explicit Zig change scope."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

CONTRACT_NAME_RE = re.compile(r"(manifest|registry|paths?|golden|expected|compile[-_ ]?fail|generated|fixture|snapshot|checksum)", re.I)
RELEVANT_SUFFIXES = {".zig", ".zon", ".golden", ".expected", ".out", ".stderr", ".stdout", ".json", ".yaml", ".yml", ".toml", ".md"}
EXCLUDED_DIRS = {".git", ".zig-cache", "zig-cache", "zig-out", "zig-pkg", "node_modules"}
HEX_OID_RE = re.compile(r"^[0-9a-fA-F]{40,64}$")
MIN_NO_LAZY_FETCH_GIT = (2, 45)
PROMISOR_MISSING_RE = re.compile(
    r"(lazy fetching disabled|could not fetch .*promisor|unable to read [0-9a-f]{40,64}|missing object|invalid object name)",
    re.I,
)


class ScanError(RuntimeError):
    pass


def _git_env() -> dict[str, str]:
    return {
        **os.environ,
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "LC_ALL": "C",
        "LANGUAGE": "C",
    }


def run(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    env = _git_env() if args and args[0] == "git" else None
    try:
        proc = subprocess.run(args, cwd=root, env=env, capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ScanError(str(exc)) from exc
    if check and proc.returncode:
        raise ScanError(os.fsdecode(proc.stderr).strip() or "command failed")
    return proc


def _git_version(root: Path) -> tuple[int, int] | None:
    out = run(root, "git", "--version").stdout.decode("ascii", "replace")
    match = re.search(r"git version (\d+)\.(\d+)", out)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _parse_git_config_null(stdout: bytes) -> dict[bytes, tuple[bool, bytes]]:
    """Return last (has_value, value) per key in Git config precedence order."""
    last: dict[bytes, tuple[bool, bytes]] = {}
    for rec in stdout.split(b"\0"):
        if not rec:
            continue
        key, sep, val = rec.partition(b"\n")
        last[key] = (bool(sep), val)
    return last


_GIT_C_ESCAPES = {
    ord("a"): 0x07,
    ord("b"): 0x08,
    ord("f"): 0x0C,
    ord("n"): 0x0A,
    ord("r"): 0x0D,
    ord("t"): 0x09,
    ord("v"): 0x0B,
    ord("\\"): ord("\\"),
    ord('"'): ord('"'),
}


def _unquote_git_c_path(raw: bytes) -> bytes:
    """Decode Git's quote_c_style path format when enclosed in double quotes."""
    if not raw.startswith(b'"'):
        return raw
    if len(raw) < 2 or not raw.endswith(b'"'):
        raise ValueError("unterminated Git C-quoted path")
    inner = raw[1:-1]
    out = bytearray()
    idx = 0
    while idx < len(inner):
        byte = inner[idx]
        if byte != ord("\\"):
            out.append(byte)
            idx += 1
            continue
        if idx + 1 >= len(inner):
            raise ValueError("truncated Git C escape")
        nxt = inner[idx + 1]
        mapped = _GIT_C_ESCAPES.get(nxt)
        if mapped is not None:
            out.append(mapped)
            idx += 2
            continue
        octal = inner[idx + 1:idx + 4]
        if len(octal) == 3 and all(ord("0") <= c <= ord("7") for c in octal):
            val = int(octal, 8)
            if val > 255:
                raise ValueError("out-of-range octal escape")
            out.append(val)
            idx += 4
            continue
        raise ValueError("unknown Git C escape")
    return bytes(out)


def _is_promisor_repo(root: Path) -> bool:
    bool_cfg = run(
        root,
        "git",
        "config",
        "--null",
        "--type=bool",
        "--get-regexp",
        r"^remote\..*\.promisor$",
        check=False,
    )
    if bool_cfg.returncode == 0:
        last_bool = _parse_git_config_null(bool_cfg.stdout)
        if any(val.strip().lower() == b"true" for _has, val in last_bool.values()):
            return True
    elif bool_cfg.returncode != 1:
        return True

    filter_cfg = run(
        root,
        "git",
        "config",
        "--null",
        "--get-regexp",
        r"^remote\..*\.partialclonefilter$|^extensions\.partialclone$",
        check=False,
    )
    if filter_cfg.returncode == 0:
        last_filter = _parse_git_config_null(filter_cfg.stdout)
        if any((not has_val) or bool(val.strip()) for has_val, val in last_filter.values()):
            return True
    elif filter_cfg.returncode != 1:
        return True

    obj_proc = run(root, "git", "rev-parse", "--git-path", "objects", check=False)
    if obj_proc.returncode != 0:
        return True
    obj_path = Path(os.fsdecode(obj_proc.stdout).rstrip("\n"))
    if not obj_path.is_absolute():
        obj_path = root / obj_path
    obj_dirs: list[Path] = [obj_path]
    if (obj_path / "info" / "alternates").exists() or os.environ.get("GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        # Delegate C-quoted env entries and chained info/alternates resolution to Git itself.
        co = run(root, "git", "-c", "core.quotePath=false", "count-objects", "-v", check=False)
        if co.returncode != 0:
            return True
        prefix = b"alternate: "
        for raw_line in co.stdout.split(b"\n"):
            if raw_line.startswith(prefix):
                raw_alt = raw_line[len(prefix):].rstrip(b"\r")
                try:
                    decoded = os.fsdecode(_unquote_git_c_path(raw_alt))
                except ValueError:
                    return True
                alt_path = Path(decoded)
                if not alt_path.is_absolute():
                    alt_path = root / alt_path
                obj_dirs.append(alt_path)
    for odir in obj_dirs:
        pack_path = odir / "pack"
        if pack_path.is_dir() and any(pack_path.glob("*.promisor")):
            return True
    return False


def _promisor_lazy_fetch_blocked(root: Path) -> tuple[bool, bool]:
    """Return (is_promisor, lacks_no_lazy_fetch_support)."""
    if not _is_promisor_repo(root):
        return False, False
    version = _git_version(root)
    return True, version is None or version < MIN_NO_LAZY_FETCH_GIT


def discover_root(start: str) -> Path:
    return Path(os.fsdecode(run(Path(start).expanduser().resolve(), "git", "rev-parse", "--show-toplevel").stdout).rstrip("\n")).resolve()


def parse_name_status(data: bytes) -> list[dict[str, str]]:
    fields = data.split(b"\0")
    if fields.pop() != b"":
        raise ScanError("unterminated Git path record")
    rows, index = [], 0
    while index < len(fields):
        status = fields[index].decode("ascii")
        width = 3 if status.startswith(("R", "C")) else 2
        if not re.fullmatch(r"[ACDMRTUXB][0-9]*", status) or index + width > len(fields):
            raise ScanError("malformed Git name-status record")
        row = {"status": status, "path": os.fsdecode(fields[index + width - 1])}
        if width == 3:
            row["old_path"] = os.fsdecode(fields[index + 1])
        rows.append(row)
        index += width
    return rows


def resolve_commit(root: Path, ref: str) -> str:
    return run(root, "git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").stdout.decode().strip()


def _diff_name_status(
    root: Path,
    *diff_args: str,
    is_promisor: bool,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    try:
        data = run(root, "git", "diff", "--name-status", "-z", "--find-renames", *diff_args).stdout
        return parse_name_status(data), []
    except ScanError as exc:
        if is_promisor and PROMISOR_MISSING_RE.search(str(exc)):
            data = run(root, "git", "diff", "--name-status", "-z", "--no-renames", *diff_args).stdout
            return parse_name_status(data), [
                {"path": "<git-diff>", "reason": "rename detection skipped: missing promisor blob"}
            ]
        raise


def changed_paths(
    root: Path,
    base: str | None,
    head: str | None,
    *,
    is_promisor: bool = False,
) -> tuple[list[dict[str, str]], dict, list[dict[str, str]]]:
    untracked = run(root, "git", "ls-files", "--others", "--exclude-standard", "-z").stdout
    current = run(root, "git", "rev-parse", "--verify", "HEAD", check=False)
    if base:
        base_sha, head_sha = resolve_commit(root, base), resolve_commit(root, head or "HEAD")
        if current.returncode or current.stdout.decode().strip() != head_sha:
            raise ScanError("review scope requires the checked-out HEAD to match --head")
        if run(root, "git", "status", "--porcelain", "-z").stdout:
            raise ScanError("review scope requires a clean worktree; use working-tree scope for uncommitted work")
        rows, diff_skipped = _diff_name_status(root, f"{base_sha}...{head_sha}", "--", is_promisor=is_promisor)
        scope = {"kind": "review", "base": base_sha, "head": head_sha}
        return rows, scope, diff_skipped
    if head:
        raise ScanError("--head requires --base")
    cached_rows, cached_skipped = _diff_name_status(root, "--cached", "--", is_promisor=is_promisor)
    unstaged_rows, unstaged_skipped = _diff_name_status(root, "--", is_promisor=is_promisor)
    rows = []
    seen = set()
    for row in cached_rows + unstaged_rows:
        if row["path"] not in seen:
            rows.append(row)
            seen.add(row["path"])
    rows += [{"status": "??", "path": os.fsdecode(p)} for p in untracked.split(b"\0") if p]
    diff_skipped = cached_skipped or unstaged_skipped
    return rows, {"kind": "working-tree", "head": current.stdout.decode().strip() or None}, diff_skipped


def relevant_change(path_text: str) -> bool:
    path = Path(path_text)
    return path.suffix in RELEVANT_SUFFIXES or any(x in path_text.lower() for x in ("testdata/", "fixtures/", "examples/", "generated/"))


def is_contract_candidate_rel(rel: str) -> bool:
    path = PurePosixPath(rel)
    return bool(path.name in {"build.zig", "build.zig.zon", "AGENTS.md"} or CONTRACT_NAME_RE.search(rel)
                or path.suffix in {".yml", ".yaml"} and (".github/workflows/" in rel or "ci" in rel.lower()))


def is_contract_candidate(path: Path, root: Path) -> bool:
    return is_contract_candidate_rel(path.relative_to(root).as_posix())


def _fingerprint_contracts(texts: dict[str, str]) -> str:
    digest = hashlib.sha256()
    for rel, text in sorted(texts.items()):
        for part in (os.fsencode(rel), text.encode("utf-8")):
            digest.update(len(part).to_bytes(8, "big"))
            digest.update(part)
    return "sha256:" + digest.hexdigest()


def _read_exact(stream, count: int) -> bytes:
    chunks: list[bytes] = []
    remaining = count
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


class _GitBlobBatchReader:
    """Persistent `git cat-file --batch-check` / `--batch` reader with bounded payload reads."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._check_proc: subprocess.Popen[bytes] | None = None
        self._blob_proc: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> _GitBlobBatchReader:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    @staticmethod
    def _shutdown(proc: subprocess.Popen[bytes] | None) -> None:
        if proc is None:
            return
        try:
            if proc.stdin is not None:
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        try:
            if proc.stdout is not None:
                proc.stdout.close()
        except OSError:
            pass

    def close(self) -> None:
        self._shutdown(self._check_proc)
        self._check_proc = None
        self._shutdown(self._blob_proc)
        self._blob_proc = None

    def _spawn(self, mode_flag: str) -> subprocess.Popen[bytes]:
        try:
            return subprocess.Popen(
                ["git", "cat-file", f"{mode_flag}=%(objecttype) %(objectsize) %(objectname)"],
                cwd=self.root,
                env=_git_env(),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            raise ScanError(str(exc)) from exc

    def _ensure_check(self) -> subprocess.Popen[bytes]:
        if self._check_proc is None or self._check_proc.poll() is not None:
            self._shutdown(self._check_proc)
            self._check_proc = self._spawn("--batch-check")
        return self._check_proc

    def _ensure_blob(self) -> subprocess.Popen[bytes]:
        if self._blob_proc is None or self._blob_proc.poll() is not None:
            self._shutdown(self._blob_proc)
            self._blob_proc = self._spawn("--batch")
        return self._blob_proc

    def read_blob(self, obj_sha: str, max_bytes: int) -> bytes:
        if not HEX_OID_RE.fullmatch(obj_sha):
            raise ValueError("invalid Git object id")
        query = f"{obj_sha}\n".encode("ascii")
        expected_oid = obj_sha.lower()

        cproc = self._ensure_check()
        assert cproc.stdin is not None and cproc.stdout is not None
        try:
            cproc.stdin.write(query)
            cproc.stdin.flush()
            chdr = cproc.stdout.readline()
        except OSError as exc:
            self._shutdown(self._check_proc)
            self._check_proc = None
            raise ScanError(str(exc)) from exc
        if not chdr:
            self._shutdown(self._check_proc)
            self._check_proc = None
            raise ScanError("git cat-file --batch-check exited unexpectedly")
        cparts = chdr.rstrip(b"\r\n").split()
        if len(cparts) != 3 or cparts[2].decode("ascii", "replace").lower() != expected_oid:
            raise ScanError(chdr.decode("utf-8", "replace").strip() or "missing Git object")
        if cparts[0] != b"blob":
            raise ValueError(f"non-blob tree entry ({cparts[0].decode('ascii', 'replace')})")
        try:
            size = int(cparts[1])
        except ValueError as exc:
            raise ValueError("invalid Git blob size") from exc
        if size < 0:
            raise ValueError("invalid Git blob size")
        if size > max_bytes:
            raise ValueError("exceeds --max-file-bytes")

        bproc = self._ensure_blob()
        assert bproc.stdin is not None and bproc.stdout is not None
        try:
            bproc.stdin.write(query)
            bproc.stdin.flush()
            bhdr = bproc.stdout.readline()
        except OSError as exc:
            self._shutdown(self._blob_proc)
            self._blob_proc = None
            raise ScanError(str(exc)) from exc
        if not bhdr:
            self._shutdown(self._blob_proc)
            self._blob_proc = None
            raise ScanError("git cat-file --batch exited unexpectedly")
        bparts = bhdr.rstrip(b"\r\n").split()
        if len(bparts) != 3 or bparts[2].decode("ascii", "replace").lower() != expected_oid:
            raise ScanError(bhdr.decode("utf-8", "replace").strip() or "missing Git blob")
        if bparts[0] != b"blob":
            self._shutdown(self._blob_proc)
            self._blob_proc = None
            raise ValueError(f"non-blob tree entry ({bparts[0].decode('ascii', 'replace')})")
        try:
            bsize = int(bparts[1])
        except ValueError as exc:
            self._shutdown(self._blob_proc)
            self._blob_proc = None
            raise ValueError("invalid Git blob size") from exc
        if bsize < 0 or bsize > max_bytes:
            self._shutdown(self._blob_proc)
            self._blob_proc = None
            raise ValueError("exceeds --max-file-bytes")
        raw = _read_exact(bproc.stdout, bsize)
        trailer = _read_exact(bproc.stdout, 1)
        if len(raw) != bsize or trailer != b"\n":
            self._shutdown(self._blob_proc)
            self._blob_proc = None
            raise ScanError("truncated Git cat-file --batch stream")
        return raw


def _classify_noncandidate_tree_symlink(
    reader: _GitBlobBatchReader,
    rel: str,
    symlink_blobs: dict[str, str],
    blob_paths: set[str],
    dir_prefixes: set[str],
    *,
    max_hops: int = 16,
    max_target_bytes: int = 4096,
) -> str | None:
    """Return a skip reason unless rel provably targets an in-tree regular file."""
    current = rel
    visited = {current}
    for _ in range(max_hops):
        obj_sha = symlink_blobs[current]
        try:
            raw = reader.read_blob(obj_sha, max_target_bytes)
        except (ValueError, ScanError):
            return "symlink not followed"
        if not raw or b"\0" in raw:
            return "symlink not followed"
        # Match os.fsdecode() used for ls-tree paths so non-UTF-8 POSIX names stay aligned.
        target = os.fsdecode(raw)
        if target.startswith("/"):
            return "symlink not followed"
        if target == "." or target.endswith(("/", "/.")):
            return "symlink directory not followed"
        parent = PurePosixPath(current).parent
        parts = [] if str(parent) == "." else list(parent.parts)
        segments = [seg for seg in target.split("/") if seg not in ("", ".")]
        if not segments:
            return "symlink directory not followed"
        for idx, seg in enumerate(segments):
            is_last = idx == len(segments) - 1
            if seg == "..":
                if not parts:
                    return "symlink not followed"
                parts.pop()
                if is_last:
                    return "symlink directory not followed"
                continue
            parts.append(seg)
            cand = "/".join(parts)
            if not is_last:
                if cand in symlink_blobs or cand not in dir_prefixes:
                    return "symlink not followed"
                continue
            if cand in blob_paths:
                return None
            if cand in dir_prefixes:
                return "symlink directory not followed"
            if cand in symlink_blobs:
                if cand in visited:
                    return "symlink not followed"
                visited.add(cand)
                current = cand
                break
            return "symlink not followed"
    return "symlink not followed"


def read_contracts_from_tree(
    root: Path,
    tree_ref: str,
    max_bytes: int,
    *,
    check_promisor: bool = True,
) -> tuple[dict[str, str], list[dict[str, str]], str]:
    texts, skipped = {}, []
    if check_promisor:
        _is_promisor, blocked = _promisor_lazy_fetch_blocked(root)
        if blocked:
            skipped.append({
                "path": "<git-tree>",
                "reason": "Git < 2.45 cannot disable partial-clone lazy fetch",
            })
            return texts, skipped, _fingerprint_contracts(texts)
    # Omit -l so partial/blobless clones do not query sizes of unrelated or excluded blobs.
    listing = run(root, "git", "ls-tree", "-r", "-z", "--full-tree", "--end-of-options", tree_ref).stdout
    if listing and not listing.endswith(b"\0"):
        raise ScanError("unterminated Git ls-tree record")
    parsed: list[tuple[str, str, str, str]] = []
    blob_paths: set[str] = set()
    dir_prefixes: set[str] = set()
    symlink_blobs: dict[str, str] = {}
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        meta_bytes, sep, path_bytes = entry.partition(b"\t")
        if not sep:
            raise ScanError("malformed Git ls-tree record")
        parts = meta_bytes.decode("ascii").split()
        if len(parts) != 3:
            raise ScanError("malformed Git ls-tree metadata")
        mode, obj_type, obj_sha = parts
        rel = os.fsdecode(path_bytes)
        parsed.append((mode, obj_type, obj_sha, rel))
        rel_parts = PurePosixPath(rel).parts
        for depth in range(1, len(rel_parts)):
            dir_prefixes.add("/".join(rel_parts[:depth]))
        if mode == "120000" and obj_type == "blob":
            symlink_blobs[rel] = obj_sha
        elif obj_type == "blob":
            blob_paths.add(rel)

    with _GitBlobBatchReader(root) as reader:
        for mode, obj_type, obj_sha, rel in parsed:
            if any(part in EXCLUDED_DIRS for part in PurePosixPath(rel).parts):
                continue
            if mode == "120000":
                if is_contract_candidate_rel(rel) or obj_type != "blob":
                    skipped.append({"path": rel, "reason": "symlink not followed"})
                else:
                    reason = _classify_noncandidate_tree_symlink(
                        reader, rel, symlink_blobs, blob_paths, dir_prefixes
                    )
                    if reason is not None:
                        skipped.append({"path": rel, "reason": reason})
                continue
            if not is_contract_candidate_rel(rel):
                continue
            try:
                if obj_type != "blob":
                    raise ValueError(f"non-blob tree entry ({obj_type})")
                raw = reader.read_blob(obj_sha, max_bytes)
                texts[rel] = raw.decode("utf-8")
            except (ValueError, ScanError) as exc:
                skipped.append({"path": rel, "reason": str(exc)})
    return texts, skipped, _fingerprint_contracts(texts)


def read_contracts(
    root: Path,
    max_bytes: int,
    tree_ref: str | None = None,
    *,
    check_promisor: bool = True,
) -> tuple[dict[str, str], list[dict[str, str]], str]:
    if tree_ref is not None:
        return read_contracts_from_tree(root, tree_ref, max_bytes, check_promisor=check_promisor)
    texts, skipped = {}, []
    def walk_error(exc: OSError) -> None:
        skipped.append({"path": str(exc.filename), "reason": str(exc)})
    for dirpath, dirs, files in os.walk(root, onerror=walk_error):
        for name in dirs[:]:
            path = Path(dirpath) / name
            if name in EXCLUDED_DIRS:
                dirs.remove(name)
            elif path.is_symlink():
                dirs.remove(name)
                skipped.append({"path": str(path.relative_to(root)), "reason": "symlink directory not followed"})
        for name in files:
            path = Path(dirpath) / name
            if not is_contract_candidate(path, root):
                continue
            rel = path.relative_to(root).as_posix()
            try:
                if path.is_symlink():
                    raise ValueError("symlink not followed")
                if path.stat().st_size > max_bytes:
                    raise ValueError("exceeds --max-file-bytes")
                with path.open("rb") as handle:
                    raw = handle.read(max_bytes + 1)
                if len(raw) > max_bytes:
                    raise ValueError("exceeds --max-file-bytes")
                texts[rel] = raw.decode("utf-8")
            except (ValueError, OSError) as exc:
                skipped.append({"path": rel, "reason": str(exc)})
    return texts, skipped, _fingerprint_contracts(texts)


def references_for(change: dict[str, str], texts: dict[str, str]) -> list[dict[str, str]]:
    paths = {change["path"], change.get("old_path", change["path"])}
    needles = {item for p in paths for item in (p, Path(p).name, Path(p).stem) if len(item) >= 3}
    hits = []
    for rel, text in sorted(texts.items()):
        if rel in paths:
            continue
        for needle in sorted(needles, key=lambda n: (-len(n), n)):
            if needle in text:
                hits.append({"contract_path": rel, "matched": needle})
                break
    return hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--base", help="review committed merge-base..head changes in a clean checkout")
    parser.add_argument("--head", help="defaults to HEAD; requires --base and a matching checkout")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--max-file-bytes", type=int, default=2_000_000)
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args(argv)
    if args.max_file_bytes <= 0:
        parser.error("--max-file-bytes must be positive")
    try:
        if args.head and not args.base:
            raise ScanError("--head requires --base")
        root = discover_root(args.root)
        is_promisor, lazy_fetch_blocked = _promisor_lazy_fetch_blocked(root)
        if lazy_fetch_blocked:
            scope = (
                {"kind": "review", "base": args.base, "head": args.head or "HEAD"}
                if args.base
                else {"kind": "working-tree", "head": None}
            )
            changes = []
            texts: dict[str, str] = {}
            skipped = [
                {
                    "path": "<repository>",
                    "reason": "Git < 2.45 cannot disable partial-clone lazy fetch",
                }
            ]
            fingerprint = _fingerprint_contracts(texts)
        else:
            changes, scope, diff_skipped = changed_paths(
                root, args.base, args.head, is_promisor=is_promisor
            )
            changes = [c for c in changes if relevant_change(c["path"]) or relevant_change(c.get("old_path", ""))]
            tree_ref = scope["head"] if scope["kind"] == "review" else None
            texts, tree_skipped, fingerprint = read_contracts(
                root, args.max_file_bytes, tree_ref=tree_ref, check_promisor=False
            )
            skipped = diff_skipped + tree_skipped
        rows, gaps = [], []
        registry_exists = any(CONTRACT_NAME_RE.search(p) for p in texts)
        for change in changes:
            refs = references_for(change, texts)
            rows.append({**change, "contract_references": refs})
            if (change["status"].startswith(("A", "R", "C")) or change["status"] == "??") and registry_exists and not refs:
                gaps.append(change["path"])
        body = {
            "root": str(root), "base": args.base, "head": args.head, "scope": scope,
            "contract_fingerprint": fingerprint, "contract_candidates": sorted(texts),
            "changes": rows, "likely_unregistered_paths": gaps, "skipped": skipped,
            "coverage": "partial" if skipped else "complete-within-locator-scope",
            "verdict": "incomplete" if skipped else "review-required" if changes else "no-relevant-changes",
            "limitations": [
                "Name/reference matching is a locator, not proof of repository closure.",
                "Dynamic enumeration, excluded dependency/output directories and generated ownership require inspection.",
                "Working-tree scope does not review committed branch changes; supply --base in a clean checkout.",
            ],
        }
        if args.format == "json":
            print(json.dumps({"zig_repo_closure_scan": body}, indent=2, sort_keys=True))
        else:
            print(f"scope: {scope['kind']}\nverdict: {body['verdict']}")
            for row in rows:
                print(f"{row['status']} {row['path']!r}: {len(row['contract_references'])} contract refs")
            for item in skipped:
                print(f"SKIPPED: {item['path']!r}: {item['reason']}")
            for gap in gaps:
                print(f"LIKELY_UNREGISTERED: {gap!r}")
        return 1 if args.strict and skipped else 2 if args.strict and gaps else 0
    except (ScanError, OSError, ValueError) as exc:
        print(json.dumps({"zig_repo_closure_scan": {"verdict": "error", "error": str(exc)}}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
