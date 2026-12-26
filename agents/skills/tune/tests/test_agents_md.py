"""Anti-ratchet budget and live-reference invariants for global agents/AGENTS.md."""
from pathlib import Path
import re
import unittest


REPO_ROOT = Path(__file__).resolve().parents[4]
AGENTS_MD = REPO_ROOT / "agents/AGENTS.md"
SKILLS_DIR = REPO_ROOT / "agents/skills"
LINKS_CONF = REPO_ROOT / "links.conf"

# Deliberate hard ceilings to prevent unconditional global-prompt re-accretion.
# New cross-cutting rules must earn space or live in their owning skill.
MAX_WORDS = 1200
MAX_BYTES = 8000
MAX_BULLET_WORDS = 65

SKILL_REF_RE = re.compile(r"\$([a-z][a-z0-9-]*)")
PLACEHOLDER_SKILL_REFS = {"skill-name"}


class GlobalAgentsMdTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = AGENTS_MD.read_text(encoding="utf-8")
        self.raw = AGENTS_MD.read_bytes()

    def test_global_budget_ceilings(self) -> None:
        word_count = len(self.text.split())
        byte_count = len(self.raw)
        self.assertLessEqual(
            word_count,
            MAX_WORDS,
            f"agents/AGENTS.md grew to {word_count} words (ceiling {MAX_WORDS}); "
            "move specialized doctrine into its owning skill or trim weaker rules.",
        )
        self.assertLessEqual(
            byte_count,
            MAX_BYTES,
            f"agents/AGENTS.md grew to {byte_count} bytes (ceiling {MAX_BYTES}).",
        )

    def test_no_mega_paragraph_bullets(self) -> None:
        bullets = [
            (lineno, ln.lstrip()[2:].strip())
            for lineno, ln in enumerate(self.text.splitlines(), 1)
            if ln.lstrip().startswith("- ")
        ]
        self.assertTrue(bullets, "expected operational bullet list in agents/AGENTS.md")
        oversized = [
            (lineno, len(body.split()), body[:60])
            for lineno, body in bullets
            if len(body.split()) > MAX_BULLET_WORDS
        ]
        self.assertEqual(
            oversized,
            [],
            f"Bullets exceed {MAX_BULLET_WORDS} words: {oversized}",
        )

    def test_all_dollar_skill_references_exist(self) -> None:
        refs = sorted(set(SKILL_REF_RE.findall(self.text)) - PLACEHOLDER_SKILL_REFS)
        self.assertTrue(refs, "expected at least one $skill reference")
        missing = [
            name for name in refs if not (SKILLS_DIR / name / "SKILL.md").is_file()
        ]
        self.assertEqual(
            missing,
            [],
            f"Stale $skill references in agents/AGENTS.md: {missing}",
        )

    def test_standing_prompts_match_their_skills(self) -> None:
        for name in ("metanoetic", "adequacy"):
            with self.subTest(skill=name):
                source = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
                _, body = source.split("\n---\n", 1)
                passage, _ = body.split("\n## Application\n", 1)
                passage = passage.strip()
                self.assertTrue(passage)
                self.assertEqual(self.text.count(passage), 1)
                self.assertIn(f"## `${name}`\n\n{passage}\n", self.text)

    def test_ledger_custody_delegation(self) -> None:
        self.assertIn("`$ledger`", self.text)
        self.assertNotIn(".ledger", self.text)
        self.assertNotIn("~/.codex/ledger", self.text)

    def test_links_conf_deploys_agents_md(self) -> None:
        links = LINKS_CONF.read_text(encoding="utf-8")
        for target in (
            "agents/AGENTS.md:$HOME/.claude/CLAUDE.md",
            "agents/AGENTS.md:$HOME/.codex/AGENTS.md",
            "agents/AGENTS.md:$HOME/.agents/AGENTS.md",
            "agents/AGENTS.md:$HOME/.pi/agent/AGENTS.md",
            "agents/AGENTS.md:$HOME/.config/opencode/AGENTS.md",
            "agents/AGENTS.md:$HOME/.gemini/AGENTS.md",
        ):
            with self.subTest(target=target):
                self.assertIn(target, links)


if __name__ == "__main__":
    unittest.main()
