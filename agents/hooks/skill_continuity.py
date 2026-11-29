#!/usr/bin/env -S uv run --script --quiet
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tell the agent when skill or instruction text it relies on has left its context.

usage: skill_continuity.py claude|codex   (hook payload JSON on stdin)

UserPromptSubmit: name skills loaded earlier in this session whose SKILL.md
changed after the load, and global or project instruction files changed after
the session started. SessionStart with source "compact" (Codex; Claude Code
re-attaches invoked skills itself): name every skill loaded before compaction.

The transcript is read incrementally; progress lives in $TMPDIR/skill-continuity.
Edits the agent made itself are not reported, and each change is reported once.
Any failure prints nothing and exits 0 so a session is never blocked.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

STATE_DIR = Path(os.environ.get("TMPDIR") or tempfile.gettempdir()) / "skill-continuity"
CLAUDE_LOAD = re.compile(r"Base directory for this skill: (\S+)")
CODEX_LOAD = re.compile(r"<skill>\s*<name>([^<]+)</name>\s*<path>([^<]+)</path>")
SKILL_PATH = re.compile(r"(/[^\s\"'`;|&<>()\\]+/SKILL\.md)")
CLAUDE_EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
CODEX_EDIT_MARKERS = ("*** Update File:", "*** Add File:", "*** Delete File:")
INTERESTING = (b"Base directory for this skill", b"SKILL.md", b"<skill>")
SLACK_SECONDS = 1.0


def epoch(stamp: str | None) -> float | None:
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def real(path: str) -> str:
    try:
        return os.path.realpath(os.path.expanduser(path))
    except (OSError, ValueError):
        return path


def mtime(path: str) -> float | None:
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(block.get("text", "")) for block in content if isinstance(block, dict))
    return ""


def load(state: dict, name: str, path: str, when: float) -> None:
    key = real(path)
    state["skills"][key] = {"name": name.strip(), "path": path.strip(), "loaded_at": when}


def self_edit(state: dict, path: str, when: float) -> None:
    record = state["skills"].get(real(path))
    if record is not None:
        record["self_edit_after"] = when


def claude_entry(entry: dict, when: float, state: dict) -> None:
    message = entry.get("message") or {}
    if entry.get("type") == "user":
        content = message.get("content")
        blocks = [content] if isinstance(content, str) else [text_of([b]) for b in content or [] if isinstance(b, dict)]
        for block in blocks:
            found = CLAUDE_LOAD.match(block)
            if found:
                base = found.group(1)
                load(state, os.path.basename(base.rstrip("/")), os.path.join(base, "SKILL.md"), when)
    elif entry.get("type") == "assistant" and isinstance(message.get("content"), list):
        for block in message["content"]:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") in CLAUDE_EDIT_TOOLS:
                target = (block.get("input") or {}).get("file_path")
                if isinstance(target, str):
                    self_edit(state, target, when)


def codex_entry(entry: dict, when: float, state: dict) -> None:
    if entry.get("type") != "response_item":
        return
    payload = entry.get("payload") or {}
    if payload.get("type") == "message":
        if payload.get("role") == "user":
            for name, path in CODEX_LOAD.findall(text_of(payload.get("content"))):
                load(state, name, path, when)
        return
    call = payload.get("arguments", payload.get("input", payload.get("action")))
    call = call if isinstance(call, str) else json.dumps(call or "")
    paths = SKILL_PATH.findall(call)
    if not paths:
        return
    editing = payload.get("name") == "apply_patch" or any(marker in call for marker in CODEX_EDIT_MARKERS)
    for path in paths:
        if editing:
            self_edit(state, path, when)
        else:
            load(state, Path(path).parent.name, path, when)


def scan(agent: str, transcript: str, state: dict) -> None:
    handle = claude_entry if agent == "claude" else codex_entry
    with open(transcript, "rb") as stream:
        stream.seek(state["offset"])
        for raw in stream:
            if not raw.endswith(b"\n"):
                break
            state["offset"] += len(raw)
            first = state.get("start") is None
            if not first and not any(token in raw for token in INTERESTING):
                continue
            try:
                entry = json.loads(raw)
            except ValueError:
                continue
            when = epoch(entry.get("timestamp"))
            if when is None:
                continue
            if first:
                state["start"] = when
            handle(entry, when, state)


def instruction_files(agent: str, cwd: str | None) -> list[str]:
    if agent == "claude":
        files = [os.path.expanduser("~/.claude/CLAUDE.md")]
        local = ("CLAUDE.md",)
    else:
        files = [os.path.join(os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"), "AGENTS.md")]
        local = ("AGENTS.md",)
    if cwd:
        files += [os.path.join(cwd, name) for name in local]
    seen, result = set(), []
    for path in files:
        key = real(path)
        if key not in seen and os.path.exists(path):
            seen.add(key)
            result.append(path)
    return result


def changed(agent: str, cwd: str | None, state: dict) -> str:
    notified = state["notified"]
    skills, instructions = [], []
    for key, record in state["skills"].items():
        stamp = mtime(key)
        if stamp is None or stamp <= record["loaded_at"] + SLACK_SECONDS:
            continue
        edited = record.pop("self_edit_after", None)
        if edited is not None and stamp >= edited:
            record["loaded_at"] = stamp
            continue
        if notified.get(key) != stamp:
            notified[key] = stamp
            skills.append(f"{record['name']} ({record['path']})")
    start = state.get("start")
    for path in instruction_files(agent, cwd):
        key, stamp = real(path), mtime(path)
        if start is None or stamp is None or stamp <= start + SLACK_SECONDS:
            continue
        if notified.get(key) != stamp:
            notified[key] = stamp
            instructions.append(path)
    parts = []
    if skills:
        parts.append("Skill files changed after you loaded them in this session: " + ", ".join(skills)
                     + ". Reload each one you still rely on before decisions that depend on it.")
    if instructions:
        parts.append("Instruction files changed after this session started: " + ", ".join(instructions)
                     + ". Re-read them before decisions they govern.")
    return " ".join(parts)


def compacted(state: dict) -> str:
    latest: dict[str, dict] = {}
    for record in state["skills"].values():
        if record["name"] not in latest or record["loaded_at"] > latest[record["name"]]["loaded_at"]:
            latest[record["name"]] = record
    if not latest:
        return ""
    listed = ", ".join(f"{r['name']} ({r['path']})" for r in sorted(latest.values(), key=lambda r: r["loaded_at"]))
    return ("Context was compacted. Skills loaded earlier in this session, whose text may no longer be in context: "
            + listed + ". Re-read the ones still relevant before decisions that depend on them.")


def main() -> None:
    agent = sys.argv[1] if len(sys.argv) > 1 else ""
    payload = json.load(sys.stdin)
    transcript, session = payload.get("transcript_path"), payload.get("session_id")
    event = payload.get("hook_event_name")
    if agent not in {"claude", "codex"} or not transcript or not session or not os.path.exists(transcript):
        return
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_path = STATE_DIR / f"{agent}-{re.sub(r'[^A-Za-z0-9_.-]', '_', session)}.json"
    try:
        state = json.loads(state_path.read_text())
        if state.get("transcript") != transcript:
            raise ValueError("different transcript")
    except (OSError, ValueError):
        state = {"transcript": transcript, "offset": 0, "start": None, "skills": {}, "notified": {}}
    scan(agent, transcript, state)
    if event == "SessionStart" and payload.get("source") == "compact":
        message = compacted(state)
    elif event == "UserPromptSubmit":
        message = changed(agent, payload.get("cwd"), state)
    else:
        message = ""
    scratch = state_path.with_suffix(".tmp")
    scratch.write_text(json.dumps(state))
    scratch.replace(state_path)
    if message:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": message}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - a context hint must never break the session
        pass
    sys.exit(0)
