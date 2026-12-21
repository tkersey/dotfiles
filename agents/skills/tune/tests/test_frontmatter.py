"""Check the collection's raw frontmatter convention, not YAML or model behavior."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SKILLS = Path(__file__).resolve().parents[2]
TOP_LEVEL_KEY = re.compile(rb"[A-Za-z0-9_][A-Za-z0-9_-]*:(?:\s|$)")


def check_boundary(source: bytes) -> None:
    lines = source.splitlines()
    if not lines or lines[0] != b"---":
        raise ValueError("missing standalone opening frontmatter delimiter")
    try:
        end = lines.index(b"---", 1)
    except ValueError:
        raise ValueError("missing standalone closing frontmatter delimiter") from None
    interior = lines[1:end]
    if any(b"---" in line for line in interior):
        raise ValueError("embedded raw frontmatter delimiter")
    top = [line for line in interior if line.strip() and line[:1] not in (b" ", b"\t")]
    if any(not (TOP_LEVEL_KEY.match(line) or line.startswith(b"#")) for line in top):
        raise ValueError("non-key line or non-plain key in frontmatter; check the closing delimiter and source convention")
    keys = {line.split(b":", 1)[0] for line in top if TOP_LEVEL_KEY.match(line)}
    if not {b"name", b"description"} <= keys:
        raise ValueError("frontmatter lacks a top-level name or description key")


def skill_files(root: Path = SKILLS, *, source: str = "git") -> list[Path]:
    """Select a Git collection, or an explicitly selected source-only snapshot."""
    if source == "snapshot":
        return sorted(root.glob("*/SKILL.md"))
    if source != "git":
        raise ValueError("frontmatter source must be git or snapshot")
    try:
        listed = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*/SKILL.md"],
            capture_output=True, check=True, timeout=10,
            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Git skill discovery incomplete; fix discovery or explicitly select a source-only snapshot") from exc
    paths = {root / os.fsdecode(name) for name in listed.split(b"\0") if name}
    entries = []
    for path in paths:
        if path.parent.parent != root:
            continue
        try:
            path.lstat()  # Keep broken symlinks visible to the read check.
        except FileNotFoundError:
            continue  # --cached includes unstaged deletions.
        entries.append(path)
    return sorted(entries)


class FrontmatterBoundaryTests(unittest.TestCase):
    def test_original_deckset_form_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "embedded raw"):
            check_boundary(b"---\nname: deckset\ndescription: >-\n  One markdown file with \x60---\x60 slide breaks.\n---\n")

    def test_embedded_delimiter_outside_values_is_rejected(self):
        for line in (b"# Example: ---", b"key---name: value"):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "embedded raw"):
                check_boundary(b"---\nname: example\n" + line + b"\ndescription: An example.\n---\n")

    def test_literal_separator_in_body_is_allowed(self):
        check_boundary(b"---\nname: deckset\ndescription: Horizontal-rule slide breaks.\n---\nSeparate slides with \x60---\x60.\n---\n")

    def test_multiline_frontmatter_with_crlf_is_allowed(self):
        check_boundary(b"---\r\nname: example\r\ndescription: >-\r\n  First line.\r\n  Second line.\r\n---\r\n")

    def test_missing_delimiter_is_rejected(self):
        for source in (b"name: example\n---\n", b"---\nname: example\n", b""):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "missing standalone"):
                check_boundary(source)

    def test_missing_closing_delimiter_before_body_rule_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "non-key line"):
            check_boundary(b"---\nname: x\ndescription: y\n\n# X\nBody text\n---\nmore\n")

    def test_missing_name_or_description_is_rejected(self):
        for source in (b"---\nname: x\n---\n", b"---\ndescription: y\n---\n"):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "lacks a top-level"):
                check_boundary(source)

    def test_plain_key_convention_is_not_general_yaml(self):
        with self.assertRaisesRegex(ValueError, "non-plain key"):
            check_boundary(b'---\n"name": example\ndescription: A valid YAML key style.\n---\n')
        check_boundary(b"---\nname: example\n  \n# comment\ndescription: Example.\n---\n")

    def test_git_selection_keeps_tracked_and_new_but_not_ignored_or_deleted(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
            root = repo / "agents/skills"
            for name in ("tracked", "new", "ignored"):
                package = root / name
                package.mkdir(parents=True)
                (package / "SKILL.md").write_text("fixture")
            (root / ".gitignore").write_text("ignored/\n")
            subprocess.run(["git", "-C", str(repo), "add", "-f", "agents/skills/tracked/SKILL.md"], check=True, env=env)
            self.assertEqual(skill_files(root), [root / "new/SKILL.md", root / "tracked/SKILL.md"])
            tracked = root / "tracked/SKILL.md"
            tracked.unlink()
            self.assertEqual(skill_files(root), [root / "new/SKILL.md"])
            tracked.symlink_to("missing")
            self.assertIn(tracked, skill_files(root))

    def test_failed_git_discovery_does_not_widen_scope(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "ignored").mkdir()
            (root / "ignored/SKILL.md").write_text("not selected by Git")
            for failure in (FileNotFoundError("git"), subprocess.TimeoutExpired("git", 10), subprocess.CalledProcessError(1, "git")):
                with self.subTest(failure=type(failure).__name__), patch.object(subprocess, "run", side_effect=failure):
                    with self.assertRaisesRegex(RuntimeError, "discovery incomplete"):
                        skill_files(root)

    def test_explicit_snapshot_selection_needs_no_git(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "example").mkdir()
            entry = root / "example/SKILL.md"
            entry.write_text("selected snapshot source")
            with patch.object(subprocess, "run", side_effect=AssertionError("unexpected Git discovery")):
                self.assertEqual(skill_files(root, source="snapshot"), [entry])
            with self.assertRaisesRegex(ValueError, "must be git or snapshot"):
                skill_files(root, source="guess")

    def test_collection(self):
        paths = skill_files(source=os.environ.get("TUNE_FRONTMATTER_SOURCE", "git"))
        self.assertTrue(paths, "run against a selected skill source collection")
        for path in paths:
            with self.subTest(path=path.relative_to(SKILLS)):
                check_boundary(path.read_bytes())


if __name__ == "__main__":
    unittest.main()
