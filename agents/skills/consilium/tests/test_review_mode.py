"""Source-contract checks for Consilium's review mode and default rubric."""

from pathlib import Path
import re
import unittest

SKILL_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = SKILL_ROOT / "SKILL.md"
REVIEW_MODE = SKILL_ROOT / "references" / "review-mode.md"
REVIEW_RUBRIC = SKILL_ROOT / "references" / "review-rubric.md"
TRANSPORTS = SKILL_ROOT / "references" / "transports.md"

FRESH_EYES_DOCTRINE = (
    "Once again, check over everything again with fresh eyes looking for any "
    "blunders, mistakes, errors, oversights, omissions, problems, "
    "misconceptions, bugs, etc. Be SUPER thorough and meticulous!"
)


class ConsiliumReviewModeTests(unittest.TestCase):
    def test_rubric_amalgamates_standard_and_all_five_angles(self) -> None:
        text = REVIEW_RUBRIC.read_text(encoding="utf-8")
        self.assertIn(FRESH_EYES_DOCTRINE, text)
        for marker in (
            "## Scope, Goal Alignment, and Repository Rules",
            "Repository Rule Attribution",
            "AGENTS.override.md",
            "`base_sha..C`",
            "`whole-file`",
            "`preservation`",
            "`policy-change`",
            "`mixed`",
            "### 1. Soundness-Skeptic",
            "### 2. Footgun",
            "### 3. Invariant",
            "### 4. Complexity & Semantic Authority",
            "### 5. Fresh-Eyes & Blunder Avoidance",
            '"verdict": "APPROVE" | "REQUEST_CHANGES"',
            '"severity": "BLOCKING" | "NON-BLOCKING"',
            '"overall_explanation"',
            '"overall_confidence_score"',
        ):
            self.assertIn(marker, text, f"missing rubric requirement: {marker}")

    def test_rubric_is_caller_agnostic(self) -> None:
        text = REVIEW_RUBRIC.read_text(encoding="utf-8")
        for leaked in ("Actuating", "Review Fold", "Codex", "overall_correctness"):
            self.assertNotIn(leaked, text, f"caller-specific term leaked into rubric: {leaked}")

    def test_review_mode_binds_defaults_overrides_and_freezing(self) -> None:
        text = REVIEW_MODE.read_text(encoding="utf-8")
        normalized = re.sub(r"\s+", " ", text)
        for marker in (
            "[review rubric](review-rubric.md)",
            "## When to invoke review mode",
            "## Kickoff inputs",
            "## Review guidance and overrides",
            "## Freezing the common premise",
            "## Caller-governed panel composition",
            "a caller may replace the default rubric with custom review guidance",
            "bind how each seat expresses its verdict and classifies each finding before dispatch",
            "SHA-256 of those exact frozen common bytes, excluding the digest itself",
        ):
            self.assertIn(marker, normalized, f"missing review-mode contract clause: {marker}")

    def test_skill_and_transports_wire_default_rubric_and_review_mode(self) -> None:
        skill = SKILL_MD.read_text(encoding="utf-8")
        self.assertIn("[review mode](references/review-mode.md)", skill)
        self.assertIn("[review rubric](references/review-rubric.md)", skill)
        self.assertIn("[review mode](references/review-mode.md#review-guidance-and-overrides)", skill)
        transports = TRANSPORTS.read_text(encoding="utf-8")
        self.assertIn("[review-rubric.md](review-rubric.md)", transports)
        self.assertIn('plain `codex exec` with `- <"$prompt"`', transports)


if __name__ == "__main__":
    unittest.main()
