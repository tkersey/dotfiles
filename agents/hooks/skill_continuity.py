#!/usr/bin/env -S uv run --script --quiet
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Advisory continuity at host lifecycle boundaries, not a loaded-skill inventory.

Observe conventional instruction candidates, shallow skill entrypoints, installed
skill-root locators, and committed skill sources on prompts. Never infer invocation,
source authority, loaded content, or delivery of a hint. Silence proves nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from itertools import islice
from pathlib import Path

MAX_FILE = 256 * 1024
MAX_CACHE = 128 * 1024
MAX_DEPTH = 32
MAX_ROOT_CHILDREN = 256
MAX_ENTRYPOINTS = 128
MAX_LABELS = 12
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
ENTRYPOINT = re.compile(r"skills:entrypoint:[0-9a-f]{64}:([A-Za-z0-9][A-Za-z0-9_.-]{0,63}|\?)")
RECOVER = (
    "Before dependent decisions, recover still-relevant instructions and working "
    "facts through the host's supported source resolution and invocation controls. "
    "Respect explicit-only skills, frozen policy bindings and supersession rules; "
    "preserve applicable evidence and do not replay completed effects. "
    "These hints establish neither activation nor additional authority."
)
GAP = "Continuity comparison incomplete; current instruction availability is not established."


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def observe(path: Path, directory: bool = False) -> str:
    try:
        resolved = path.resolve(strict=True)
        identity = os.fsencode(resolved)
        if directory:
            st = resolved.stat()
            if not stat.S_ISDIR(st.st_mode):
                return "unknown"
            data = f"{st.st_dev}:{st.st_ino}".encode()
        else:
            fd = os.open(resolved, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as stream:
                before = os.fstat(stream.fileno())
                if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_FILE:
                    return "unknown"
                data = stream.read(MAX_FILE + 1)
                after = os.fstat(stream.fileno())
                if len(data) > MAX_FILE or (before.st_dev, before.st_ino, before.st_size,
                    before.st_mtime_ns, before.st_ctime_ns) != (after.st_dev, after.st_ino,
                    after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                    return "unknown"
        if path.resolve(strict=True) != resolved:
            return "unknown"
        return "known:" + digest(identity + b"\0" + data)
    except FileNotFoundError:
        return "missing"
    except (OSError, RuntimeError, ValueError):
        return "unknown"


def committed_skills() -> str:
    checkout = Path(__file__).resolve().parents[2]
    try:
        result = subprocess.run(
            ["git", "-C", str(checkout), "rev-parse", "HEAD:agents/skills", "HEAD:claude/skills"],
            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=1, check=True,
        )
        refs = result.stdout.splitlines()
        if len(refs) != 2 or any(len(r) not in (40, 64) or any(c not in b"0123456789abcdef" for c in r) for r in refs):
            return "unknown"
        return "known:" + digest(result.stdout)
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def entrypoints(root: Path, identity: str, remaining: int) -> tuple[dict[str, str], int]:
    """Sample one shallow candidate root; never claim a complete host catalog."""
    scope = "skills:entrypoint-scope:" + digest(os.fsencode(root))
    if not identity.startswith("known:"):
        return {scope: identity}, remaining
    try:
        with os.scandir(root) as children:
            entries = list(islice(children, MAX_ROOT_CHILDREN + 1))
            if len(entries) > MAX_ROOT_CHILDREN:
                return {scope: "unknown"}, remaining
            paths = sorted(Path(child.path) for child in entries if child.is_dir())
        if len(paths) > remaining:
            return {scope: "unknown"}, remaining
        remaining -= len(paths)
        result = {scope: "known:" + digest(b"shallow enumeration")}
        for package in paths:
            path = package / "SKILL.md"
            observed = observe(path)
            if observed != "missing":
                label = package.name if LABEL.fullmatch(package.name) else "?"
                key = "skills:entrypoint:" + digest(os.fsencode(path)) + ":" + label
                result[key] = observed
        if observe(root, directory=True) != identity:
            return {scope: "unknown"}, remaining
        return result, remaining
    except OSError:
        return {scope: "unknown"}, remaining


def snapshot(agent: str, cwd: object) -> dict[str, str]:
    home = Path.home()
    if agent == "claude":
        instructions = [home / ".claude/CLAUDE.md"]
        roots = [home / ".claude/skills"]
        names = ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md")
        project_root = ".claude/skills"
    else:
        codex = Path(os.environ.get("CODEX_HOME") or home / ".codex")
        instructions = [codex / "AGENTS.md", codex / "AGENTS.override.md", home / ".agents/AGENTS.md"]
        roots = [codex / "skills", home / ".agents/skills"]
        names = ("AGENTS.md", "AGENTS.override.md")
        project_root = ".agents/skills"
    observations = {"skills:committed": committed_skills()}
    if isinstance(cwd, str) and os.path.isabs(cwd):
        work = Path(os.path.abspath(cwd))
        ancestors = (work, *work.parents)
        if len(ancestors) > MAX_DEPTH:
            observations["instructions:scope"] = "unknown"
        instructions += [parent / name for parent in ancestors[:MAX_DEPTH] for name in names]
        roots += [parent / project_root for parent in ancestors[:MAX_DEPTH]]
    else:
        observations["instructions:scope"] = "unknown"
    for path in dict.fromkeys(instructions):
        observations["instructions:" + digest(os.fsencode(path))] = observe(path)
    remaining = MAX_ENTRYPOINTS
    for path in dict.fromkeys(roots):
        identity = observe(path, directory=True)
        observations["skills:" + digest(os.fsencode(path))] = identity
        sampled, remaining = entrypoints(path, identity, remaining)
        observations.update(sampled)
    return observations


def cache_directory() -> Path:
    root = Path(tempfile.gettempdir()) / f"skill-continuity-v2-{os.getuid()}"
    root.mkdir(mode=0o700, exist_ok=True)
    st = root.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise OSError("not a private continuity directory")
    return root


def read_cache(path: Path) -> tuple[dict[str, str], bool]:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            st = os.fstat(stream.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077 or st.st_size > MAX_CACHE:
                return {}, True
            data = json.loads(stream.read(MAX_CACHE + 1))
        if not isinstance(data, dict) or not data or not all(
            isinstance(k, str) and k.startswith(("skills:", "instructions:"))
            and isinstance(v, str) and (v in ("unknown", "missing") or
                (v.startswith("known:") and len(v) == 70 and all(c in "0123456789abcdef" for c in v[6:])))
            for k, v in data.items()
        ) or "skills:committed" not in data:
            return {}, True
        return data, False
    except FileNotFoundError:
        return {}, False
    except (OSError, ValueError, RecursionError):
        return {}, True


def write_cache(path: Path, observations: dict[str, str]) -> None:
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        scratch = Path(stream.name)
        try:
            json.dump(observations, stream)
            stream.close()
            os.replace(scratch, path)
        finally:
            scratch.unlink(missing_ok=True)


def prompt_hint(agent: str, session: str, cwd: object) -> str:
    try:
        path = cache_directory() / (digest((agent + "\0" + session).encode()) + ".json")
        old, gap = read_cache(path)
        now = snapshot(agent, cwd)
        groups = set()
        labels = []
        scope_changed = bool(old) and old.keys() != now.keys()
        if old:
            for key in old.keys() | now.keys():
                previous, current = old.get(key), now.get(key)
                if previous == current:
                    continue
                if "unknown" in (previous, current):
                    gap = True
                    continue
                candidate = ENTRYPOINT.fullmatch(key)
                if candidate:
                    labels.append(candidate[1])
                elif previous is not None and current is not None:
                    groups.add(key.split(":", 1)[0])
        if any(value == "unknown" and old.get(key) != "unknown" for key, value in now.items()):
            gap = True
        if old != now:
            write_cache(path, now)
    except (OSError, ValueError):
        return GAP + " " + RECOVER
    hints = []
    if scope_changed:
        hints.append("Candidate-source observation scope changed or the prior comparison was incomplete.")
    if labels:
        named = sorted(set(labels) - {"?"})
        details = json.dumps(named[:MAX_LABELS], ensure_ascii=True)
        unnamed = labels.count("?")
        hints.append(f"Candidate skill entrypoint observations differ at {len(labels)} locator(s); "
                     f"directory labels (not invocation IDs): {details}."
                     + (f" {len(named) - MAX_LABELS} additional labels omitted." if len(named) > MAX_LABELS else "")
                     + (f" {unnamed} nonstandard labels omitted." if unnamed else ""))
    if "instructions" in groups:
        hints.append("Conventional instruction candidates differ from the previous prompt observation.")
    if "skills" in groups:
        hints.append("A candidate skill-root identity or the shared checkout's committed skill sources differ from the previous prompt observation.")
    if gap:
        hints.append(GAP)
    return " ".join([*hints, RECOVER]) if hints else ""


def main() -> None:
    agent = sys.argv[1] if len(sys.argv) > 1 else ""
    if agent not in {"claude", "codex"}:
        return
    payload = json.load(sys.stdin)
    if not isinstance(payload, dict):
        return
    event = payload.get("hook_event_name")
    if agent == "codex" and event == "SessionStart" and payload.get("source") == "compact":
        message = (
            "Context was compacted. If missing, recover the standing $metanoetic and "
            "$adequacy passages from the active global instructions. " + RECOVER
        )
    elif event == "UserPromptSubmit":
        session = payload.get("session_id")
        if not isinstance(session, str) or not session or len(session) > 4096:
            return
        message = prompt_hint(agent, session, payload.get("cwd"))
    else:
        return
    if message:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": message}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
