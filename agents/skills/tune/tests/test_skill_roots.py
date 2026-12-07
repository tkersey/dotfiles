"""Guard tracked skills against legacy ~/.codex/skills root inference."""
import os
from pathlib import Path
import re
import subprocess
import unittest


SKILLS = Path(__file__).resolve().parents[2]
LEGACY_CODEX_SKILLS_RE = re.compile(
    rb"(?:\$\{?CODEX_HOME(?::-[^}]+)?\}?|\.codex)/skills/"
)


def tracked_skill_files(root: Path = SKILLS) -> list[Path]:
    listed = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
        ],
        capture_output=True,
        check=True,
        timeout=10,
        env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    ).stdout
    paths: list[Path] = []
    for raw in listed.split(b"\0"):
        if not raw:
            continue
        path = root / os.fsdecode(raw)
        if path.is_file() and path.resolve() != Path(__file__).resolve():
            paths.append(path)
    return sorted(paths)


class SkillRootConventionTests(unittest.TestCase):
    def test_pattern_catches_legacy_codex_skill_paths(self):
        for sample in (
            b'realpath "${CODEX_HOME:-$HOME/.codex}/skills/ergon/definitions/ledger/task-protocol.json"',
            b"realpath $CODEX_HOME/skills/ledger",
            b"realpath ~/.codex/skills/review-fold",
        ):
            with self.subTest(sample=sample):
                self.assertRegex(sample, LEGACY_CODEX_SKILLS_RE)

    def test_no_tracked_skill_infers_codex_skills_root(self):
        hits: list[str] = []
        for path in tracked_skill_files():
            data = path.read_bytes()
            for lineno, line in enumerate(data.splitlines(), 1):
                if LEGACY_CODEX_SKILLS_RE.search(line):
                    hits.append(f"{path.relative_to(SKILLS)}:{lineno}")
        self.assertEqual(hits, [], f"Found legacy CODEX_HOME/.codex/skills references: {hits}")


if __name__ == "__main__":
    unittest.main()
