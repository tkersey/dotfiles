"""Check the raw skill-frontmatter boundary, not YAML or model behavior."""
from pathlib import Path
import re
import subprocess
import unittest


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
    top = [line for line in interior if line and line[:1] not in (b" ", b"\t")]
    if any(not (TOP_LEVEL_KEY.match(line) or line.startswith(b"#")) for line in top):
        raise ValueError("non-key line inside frontmatter; the closing delimiter is likely missing")
    keys = {line.split(b":", 1)[0] for line in top if TOP_LEVEL_KEY.match(line)}
    if not {b"name", b"description"} <= keys:
        raise ValueError("frontmatter lacks a top-level name or description key")


def skill_files() -> list[Path]:
    """Tracked and new skill entrypoints; ignored or excluded installs are not this source's."""
    try:
        listed = subprocess.run(
            ["git", "-C", str(SKILLS), "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*/SKILL.md"],
            capture_output=True, check=True, timeout=10,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return sorted(SKILLS.glob("*/SKILL.md"))
    paths = {SKILLS / name.decode() for name in listed.split(b"\0") if name}
    return sorted(path for path in paths if len(path.relative_to(SKILLS).parts) == 2)


class FrontmatterBoundaryTests(unittest.TestCase):
    def test_original_deckset_form_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "embedded raw"):
            check_boundary(b"---\nname: deckset\ndescription: >-\n  One markdown file with `---` slide breaks.\n---\n")

    def test_embedded_delimiter_outside_values_is_rejected(self):
        for line in (b"# Example: ---", b"key---name: value"):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "embedded raw"):
                check_boundary(b"---\nname: example\n" + line + b"\ndescription: An example.\n---\n")

    def test_literal_separator_in_body_is_allowed(self):
        check_boundary(b"---\nname: deckset\ndescription: Horizontal-rule slide breaks.\n---\nSeparate slides with `---`.\n---\n")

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

    def test_collection(self):
        paths = skill_files()
        self.assertTrue(paths, "run against a skill source collection")
        for path in paths:
            with self.subTest(path=path.relative_to(SKILLS)):
                check_boundary(path.read_bytes())


if __name__ == "__main__":
    unittest.main()
