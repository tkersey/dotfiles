"""Check documented runner and cache-drain CLI arguments against real entrypoints."""
from pathlib import Path
import re
import shlex
import subprocess
import sys
import unittest

from test_contracts import FAKE_ZIG
from test_tools import Fixture

ROOT = Path(__file__).resolve().parents[1]


class DocumentationCommandTests(Fixture):
    def iter_documented_commands(self, script_name: str):
        for source in sorted(ROOT.rglob("*.md")):
            blocks = re.findall(
                r"```(?:bash|sh|shell)\n(.*?)```",
                source.read_text(encoding="utf-8"), re.DOTALL,
            )
            for block in blocks:
                for line in block.replace("\\\n", " ").splitlines():
                    if script_name not in line:
                        continue
                    words = shlex.split(line, comments=True)
                    positions = [i for i, word in enumerate(words)
                                 if word.rsplit("/", 1)[-1] == script_name]
                    if not positions:
                        continue
                    self.assertEqual(len(positions), 1, str(source))
                    yield source, words[positions[0] + 1:]

    def test_documented_example_runner_commands_accept_their_arguments(self):
        self.stub("zig", FAKE_ZIG)
        commands = 0
        for source, arguments in self.iter_documented_commands("check_zig_examples.py"):
            commands += 1
            with self.subTest(source=str(source.relative_to(ROOT)), arguments=arguments):
                result = subprocess.run(
                    [sys.executable, str(ROOT / "tests" / "check_zig_examples.py"), *arguments],
                    env=self.env, capture_output=True, text=True, timeout=120,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertGreater(commands, 0, "no documented example-runner commands found")

    def test_documented_cache_drain_dry_run_commands_accept_their_arguments(self):
        self.file(".zig-cache/o/item")
        self.file("o/hash/obj", root=self.global_cache)
        commands = 0
        for source, arguments in self.iter_documented_commands("zig_cache_drain.py"):
            if "--yes" in arguments:
                continue
            commands += 1
            rewritten = [str(self.root) if a == "." else a for a in arguments]
            with self.subTest(source=str(source.relative_to(ROOT)), arguments=rewritten):
                result = subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / "zig_cache_drain.py"), *rewritten],
                    env=self.env, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertGreater(commands, 0, "no documented cache-drain commands found")


if __name__ == "__main__":
    unittest.main()
