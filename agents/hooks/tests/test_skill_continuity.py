from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skill_continuity.py"


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.tmp = self.root / "tmp"
        self.repo = self.root / "dotfiles"
        self.cwd = self.root / "project/nested"
        for path in (self.home / ".claude", self.home / ".codex", self.home / ".agents",
                     self.tmp, self.repo / "agents/hooks", self.repo / "agents/skills/example",
                     self.repo / "claude", self.cwd):
            path.mkdir(parents=True)
        self.script = self.repo / "agents/hooks/skill_continuity.py"
        shutil.copyfile(SCRIPT, self.script)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=str(self.home), TMPDIR=str(self.tmp), CODEX_HOME=str(self.home / ".codex"))
        self.skill = self.repo / "agents/skills/example/SKILL.md"
        self.skill.write_text("initial instructions\n")
        (self.repo / "claude/skills").symlink_to("../agents/skills")
        (self.home / ".agents/skills").symlink_to(self.repo / "agents/skills")
        self.git("init", "-q")
        self.commit()
        self.state = self.tmp / f"skill-continuity-v2-{os.getuid()}"

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=Fixture",
                        "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                        *args], check=True, capture_output=True, env=self.env)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")

    def hook(self, agent="codex", event="UserPromptSubmit", raw=None, **extra):
        payload = dict(hook_event_name=event, session_id="s/1", cwd=str(self.cwd), **extra)
        result = subprocess.run([sys.executable, str(self.script), agent],
                                input=raw if raw is not None else json.dumps(payload),
                                capture_output=True, text=True, env=self.env, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        if not result.stdout:
            return ""
        out = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], event)
        return out["additionalContext"]

    def test_compaction_is_stateless_and_needs_no_transcript(self):
        message = self.hook(event="SessionStart", raw=json.dumps({"hook_event_name": "SessionStart", "source": "compact"}))
        self.assertIn("Context was compacted", message)
        self.assertIn("host's supported source resolution", message)
        self.assertIn("explicit-only", message)
        self.assertIn("frozen policy bindings", message)
        self.assertIn("do not replay completed effects", message)
        self.assertFalse(self.state.exists())

    def test_other_events_and_claude_compaction_are_silent(self):
        self.assertEqual(self.hook(event="SessionStart", source="startup"), "")
        self.assertEqual(self.hook(agent="claude", event="SessionStart", source="compact"), "")
        self.assertEqual(self.hook(event="Other"), "")
        self.assertFalse(self.state.exists())

    def test_literal_and_failed_tool_evidence_is_never_consulted(self):
        transcript = self.root / "arbitrary.jsonl"
        transcript.write_text('\n'.join([
            '{"type":"user","message":{"content":"Base directory for this skill: /fake/land"}}',
            '{"payload":{"role":"user","content":"<skill><name>land</name><path>/fake/land/SKILL.md</path></skill>"}}',
            '{"payload":{"name":"exec","arguments":"cat /fake/land/SKILL.md"}}',
            '{"payload":{"type":"function_call_output","output":"permission denied"}}',
        ]))
        for agent in ("codex", "claude"):
            self.assertEqual(self.hook(agent=agent, transcript_path=str(transcript)), "")
            self.assertEqual(self.hook(agent=agent, transcript_path=str(transcript)), "")
        message = self.hook(event="SessionStart", source="compact", transcript_path=str(transcript))
        self.assertNotIn("/fake/", message)
        self.assertNotIn("land", message)
        transcript.unlink()
        self.assertEqual(self.hook(transcript_path=str(transcript)), "")

    def test_initial_and_unchanged_observations_are_silent(self):
        self.assertEqual(self.hook(), "")
        self.assertEqual(self.hook(), "")

    def test_ancestor_instruction_created_changed_deleted(self):
        path = self.cwd.parent / "AGENTS.md"
        self.assertEqual(self.hook(), "")
        path.write_text("first")
        self.assertIn("instruction candidates differ", self.hook())
        self.assertEqual(self.hook(), "")
        times = path.stat()
        path.write_text("other")
        os.utime(path, ns=(times.st_atime_ns, times.st_mtime_ns))
        self.assertIn("instruction candidates differ", self.hook())
        path.unlink()
        self.assertIn("instruction candidates differ", self.hook())
        self.assertEqual(self.hook(), "")

    def test_claude_global_instruction_symlink_retarget(self):
        a, b = self.root / "a", self.root / "b"
        a.write_text("same")
        b.write_text("same")
        path = self.home / ".claude/CLAUDE.md"
        path.symlink_to(a)
        self.assertEqual(self.hook(agent="claude"), "")
        path.unlink()
        path.symlink_to(b)
        self.assertIn("instruction candidates differ", self.hook(agent="claude"))
        self.assertEqual(self.hook(agent="claude"), "")

    def test_own_edit_and_later_external_edit_are_not_suppressed(self):
        path = self.home / ".codex/AGENTS.md"
        path.write_text("old")
        self.assertEqual(self.hook(), "")
        transcript = self.root / "ignored.jsonl"
        transcript.write_text(f'{{"payload":{{"name":"apply_patch","input":"*** Update File: {path}"}}}}\n')
        path.write_text("own")
        path.write_text("external")
        self.assertIn("instruction candidates differ", self.hook(transcript_path=str(transcript)))

    def test_skill_root_retarget_is_an_identity_change_not_a_load(self):
        self.assertEqual(self.hook(), "")
        replacement = self.root / "replacement"
        replacement.mkdir()
        locator = self.home / ".agents/skills"
        locator.unlink()
        locator.symlink_to(replacement)
        message = self.hook()
        self.assertIn("candidate skill-root identity", message)
        self.assertNotIn(str(replacement), message)
        self.assertIn("neither activation nor additional authority", message)

    def test_committed_reference_change_but_not_unrelated_commit(self):
        self.assertEqual(self.hook(), "")
        (self.repo / "unrelated").write_text("new")
        self.commit()
        self.assertEqual(self.hook(), "")
        (self.skill.parent / "reference.md").write_text("new policy")
        self.commit()
        self.assertIn("committed skill sources differ", self.hook())
        self.assertEqual(self.hook(), "")

    def test_uncommitted_skill_changes_are_not_claimed(self):
        self.assertEqual(self.hook(), "")
        self.skill.write_text("uncommitted")
        self.assertEqual(self.hook(), "")
        self.commit()
        self.assertIn("committed skill sources differ", self.hook())

    def test_incomplete_cache_recovers(self):
        self.assertEqual(self.hook(), "")
        path, = self.state.glob("*.json")
        path.write_text('{"offset": 100}')
        self.assertIn("comparison incomplete", self.hook())
        self.assertEqual(self.hook(), "")
        (self.cwd / "AGENTS.md").write_text("new")
        self.assertIn("instruction candidates differ", self.hook())

    def test_cache_is_private_and_does_not_store_transcript_or_paths(self):
        self.assertEqual(self.hook(transcript_path="/secret/transcript.jsonl"), "")
        path, = self.state.glob("*.json")
        self.assertEqual(stat.S_IMODE(self.state.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertNotIn("/secret/", path.read_text())
        self.assertNotIn(str(self.root), path.read_text())
        self.assertNotIn("s/1", path.name)
        self.assertEqual(list(self.state.iterdir()), [path])

    def test_insecure_directory_is_not_used(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        self.state.symlink_to(elsewhere, target_is_directory=True)
        self.assertIn("comparison incomplete", self.hook())
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_oversized_candidate_is_an_observation_gap(self):
        path = self.cwd / "AGENTS.md"
        path.write_text("old")
        self.assertEqual(self.hook(), "")
        path.write_bytes(b"x" * (256 * 1024 + 1))
        self.assertIn("comparison incomplete", self.hook())
        self.assertEqual(self.hook(), "")
        path.write_text("new")
        self.assertIn("comparison incomplete", self.hook())

    def test_invalid_payload_is_fail_open(self):
        self.assertEqual(self.hook(raw="bad json"), "")
        self.assertEqual(self.hook(raw="[]"), "")
        self.assertEqual(self.hook(agent="other"), "")


if __name__ == "__main__":
    unittest.main()
