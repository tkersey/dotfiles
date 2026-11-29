from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skill_continuity.py"
T0 = 1_790_000_000.0


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).isoformat().replace("+00:00", "Z")


class Harness(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = self.root / "home"
        (self.home / ".claude").mkdir(parents=True)
        (self.home / ".codex").mkdir(parents=True)
        self.env = {**os.environ, "HOME": str(self.home), "TMPDIR": str(self.root / "state"),
                    "CODEX_HOME": str(self.home / ".codex")}
        self.transcript = self.root / "session.jsonl"
        self.transcript.write_text("")

    def tearDown(self):
        self.tmp.cleanup()

    def skill(self, name: str, mtime: float) -> Path:
        path = self.root / "skills" / name / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"---\nname: {name}\n---\n")
        os.utime(path, (mtime, mtime))
        return path

    def append(self, *entries):
        with self.transcript.open("a") as stream:
            for entry in entries:
                stream.write(json.dumps(entry) + "\n")

    def run_hook(self, agent: str, event: str, source: str | None = None, cwd: Path | None = None, raw=None):
        payload = {"session_id": "s-1", "transcript_path": str(self.transcript), "hook_event_name": event,
                   "cwd": str(cwd or self.root)}
        if source:
            payload["source"] = source
        result = subprocess.run([sys.executable, str(SCRIPT), agent], input=raw if raw is not None else json.dumps(payload),
                                capture_output=True, text=True, env=self.env, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        if not result.stdout.strip():
            return ""
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], event)
        return output["additionalContext"]


def claude_load(path: Path, t: float) -> dict:
    return {"type": "user", "timestamp": iso(t), "isMeta": True,
            "message": {"role": "user", "content": [{"type": "text", "text": f"Base directory for this skill: {path.parent}\n\n# Skill"}]}}


def claude_edit(path: Path, t: float) -> dict:
    return {"type": "assistant", "timestamp": iso(t),
            "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Edit", "input": {"file_path": str(path)}}]}}


def codex_inject(name: str, path: Path, t: float) -> dict:
    text = f"<skill>\n<name>{name}</name>\n<path>{path}</path>\n---\nname: {name}\n</skill>"
    return {"type": "response_item", "timestamp": iso(t),
            "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}}


def codex_exec(code: str, t: float) -> dict:
    return {"type": "response_item", "timestamp": iso(t), "payload": {"type": "custom_tool_call", "name": "exec", "input": code}}


class ClaudeTests(Harness):
    def test_changed_skill_is_reported_once(self):
        path = self.skill("metanoetic", T0 + 100)
        self.append({"type": "user", "timestamp": iso(T0), "message": {"content": "start"}}, claude_load(path, T0 + 10))
        message = self.run_hook("claude", "UserPromptSubmit")
        self.assertIn("metanoetic", message)
        self.assertIn(str(path), message)
        self.assertEqual(self.run_hook("claude", "UserPromptSubmit"), "")

    def test_unchanged_skill_is_silent(self):
        path = self.skill("universalist", T0 - 50)
        self.append(claude_load(path, T0))
        self.assertEqual(self.run_hook("claude", "UserPromptSubmit"), "")

    def test_own_edit_is_not_reported(self):
        path = self.skill("glaze", T0 + 20.5)
        self.append(claude_load(path, T0), claude_edit(path, T0 + 20))
        self.assertEqual(self.run_hook("claude", "UserPromptSubmit"), "")
        os.utime(path, (T0 + 500, T0 + 500))
        self.assertIn("glaze", self.run_hook("claude", "UserPromptSubmit"))

    def test_quoted_load_text_is_not_a_load(self):
        path = self.skill("tune", T0 + 100)
        quoted = {"type": "user", "timestamp": iso(T0),
                  "message": {"content": [{"type": "text", "text": f"see: Base directory for this skill: {path.parent}"}]}}
        self.append(quoted)
        self.assertEqual(self.run_hook("claude", "UserPromptSubmit"), "")

    def test_instruction_change_after_start_is_reported_once(self):
        claude_md = self.home / ".claude" / "CLAUDE.md"
        claude_md.write_text("rules")
        os.utime(claude_md, (T0 + 300, T0 + 300))
        self.append({"type": "user", "timestamp": iso(T0), "message": {"content": "start"}})
        message = self.run_hook("claude", "UserPromptSubmit")
        self.assertIn(str(claude_md), message)
        self.assertEqual(self.run_hook("claude", "UserPromptSubmit"), "")

    def test_incremental_scan_sees_later_loads(self):
        first = self.skill("seq", T0 - 10)
        self.append(claude_load(first, T0))
        self.assertEqual(self.run_hook("claude", "UserPromptSubmit"), "")
        later = self.skill("zig", T0 + 900)
        self.append(claude_load(later, T0 + 60))
        self.assertIn("zig", self.run_hook("claude", "UserPromptSubmit"))

    def test_partial_line_is_left_for_next_run(self):
        path = self.skill("land", T0 + 100)
        line = json.dumps(claude_load(path, T0))
        with self.transcript.open("a") as stream:
            stream.write(line[:40])
        self.assertEqual(self.run_hook("claude", "UserPromptSubmit"), "")
        with self.transcript.open("a") as stream:
            stream.write(line[40:] + "\n")
        self.assertIn("land", self.run_hook("claude", "UserPromptSubmit"))


class CodexTests(Harness):
    def test_compaction_lists_injected_and_read_skills(self):
        actuating = self.skill("actuating", T0 - 5)
        universalist = self.skill("universalist", T0 - 5)
        self.append({"type": "session_meta", "timestamp": iso(T0), "payload": {"id": "s-1"}},
                    codex_inject("actuating", actuating, T0 + 1),
                    codex_exec(f'text(await tools.exec_command({{cmd:"cat {universalist}; ls"}}))', T0 + 2))
        message = self.run_hook("codex", "SessionStart", source="compact")
        self.assertIn("compacted", message)
        self.assertLess(message.index("actuating"), message.index("universalist"))

    def test_startup_source_is_silent(self):
        path = self.skill("cas", T0 - 5)
        self.append(codex_inject("cas", path, T0))
        self.assertEqual(self.run_hook("codex", "SessionStart", source="startup"), "")

    def test_changed_injected_skill_is_reported(self):
        path = self.skill("land", T0 + 200)
        self.append(codex_inject("land", path, T0))
        self.assertIn("land", self.run_hook("codex", "UserPromptSubmit"))

    def test_apply_patch_edit_is_own_edit(self):
        path = self.skill("tune", T0 + 30.2)
        patch = f"*** Begin Patch\n*** Update File: {path}\n@@\n-a\n+b\n*** End Patch"
        self.append(codex_inject("tune", path, T0), codex_exec(patch, T0 + 30))
        self.assertEqual(self.run_hook("codex", "UserPromptSubmit"), "")

    def test_codex_agents_md_change_is_reported(self):
        agents = self.home / ".codex" / "AGENTS.md"
        agents.write_text("rules")
        os.utime(agents, (T0 + 400, T0 + 400))
        self.append({"type": "session_meta", "timestamp": iso(T0), "payload": {"id": "s-1"}})
        self.assertIn(str(agents), self.run_hook("codex", "UserPromptSubmit"))


class FailOpenTests(Harness):
    def test_garbage_input_is_silent(self):
        self.assertEqual(self.run_hook("claude", "UserPromptSubmit", raw="not json"), "")

    def test_missing_transcript_is_silent(self):
        self.transcript.unlink()
        self.assertEqual(self.run_hook("codex", "UserPromptSubmit"), "")

    def test_unknown_agent_is_silent(self):
        self.assertEqual(self.run_hook("other", "UserPromptSubmit"), "")


if __name__ == "__main__":
    unittest.main()
