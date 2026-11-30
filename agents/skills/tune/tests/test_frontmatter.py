"""Check the raw skill-frontmatter boundary, not YAML or model behavior."""
from pathlib import Path
import unittest


SKILLS = Path(__file__).resolve().parents[2]


def check_boundary(source: bytes) -> None:
    lines = source.splitlines()
    if not lines or lines[0] != b"---":
        raise ValueError("missing standalone opening frontmatter delimiter")
    try:
        end = lines.index(b"---", 1)
    except ValueError:
        raise ValueError("missing standalone closing frontmatter delimiter") from None
    if any(b"---" in line for line in lines[1:end]):
        raise ValueError("embedded raw frontmatter delimiter")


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

    def test_collection(self):
        paths = sorted(SKILLS.glob("*/SKILL.md"))
        self.assertTrue(paths, "run against a skill source collection")
        for path in paths:
            with self.subTest(path=path.relative_to(SKILLS)):
                check_boundary(path.read_bytes())


if __name__ == "__main__":
    unittest.main()
