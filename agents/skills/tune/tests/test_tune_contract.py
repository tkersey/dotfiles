"""Structural, reachability, leak-containment, and SKDC-v1 guards for Tune."""
import json
from pathlib import Path
import re
import unittest


TUNE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TUNE_ROOT.parents[2]
LINK_RE = re.compile(r"(?<!!)\[(?:[^\[\]]|\[[^\[\]]*\])*?\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")


def strip_fences(text: str) -> str:
    out: list[str] = []
    fence: tuple[str, int] | None = None
    for line in text.splitlines():
        m = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
        if m:
            tok, rest = m.group(1), m.group(2)
            if fence is None and not (tok[0] == "`" and "`" in rest):
                fence = (tok[0], len(tok))
                continue
            if fence is not None and tok[0] == fence[0] and len(tok) >= fence[1] and rest.strip() == "":
                fence = None
                continue
        if fence is None:
            out.append(line)
    return "\n".join(out)


def relative_md_links(path: Path) -> list[Path]:
    clean = strip_fences(path.read_text(encoding="utf-8"))
    targets: list[Path] = []
    for match in LINK_RE.finditer(clean):
        raw = match.group(1).strip()
        if re.match(r"^(https?:|mailto:|file:|#)", raw):
            continue
        rel_target = raw.split("#", 1)[0]
        if not rel_target:
            continue
        dest = (path.parent / rel_target).resolve()
        if dest.is_file():
            targets.append(dest)
    return targets


class TuneContractTests(unittest.TestCase):
    def test_entrypoint_conciseness_and_metadata(self) -> None:
        skill_path = TUNE_ROOT / "SKILL.md"
        text = skill_path.read_text(encoding="utf-8")
        raw = skill_path.read_bytes()
        self.assertLessEqual(len(text.splitlines()), 135, "tune/SKILL.md exceeded 135-line ceiling")
        self.assertLess(len(raw), 7500, "tune/SKILL.md exceeded 7.5 KB ceiling")
        self.assertNotIn('<a id="', text, "dead legacy anchor stubs must stay removed from tune/SKILL.md")
        self.assertIn("allow_implicit_invocation: true", (TUNE_ROOT / "agents/openai.yaml").read_text(encoding="utf-8"))

    def test_full_markdown_reachability_and_zero_eval_leaks(self) -> None:
        entry = (TUNE_ROOT / "SKILL.md").resolve()
        visited = {entry}
        queue = [entry]
        while queue:
            cur = queue.pop(0)
            if cur.suffix != ".md" or TUNE_ROOT not in cur.parents:
                continue
            for nxt in relative_md_links(cur):
                if TUNE_ROOT in nxt.parents and nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)

        all_md = sorted(p.resolve() for p in TUNE_ROOT.rglob("*.md"))
        unreachable = [str(p.relative_to(TUNE_ROOT)) for p in all_md if p not in visited]
        self.assertEqual(unreachable, [], f"Unreachable Tune markdown files: {unreachable}")

        eval_root = (TUNE_ROOT / "evals").resolve()
        for md in all_md:
            if md == entry or eval_root in md.parents:
                continue
            leaked = [str(d.relative_to(TUNE_ROOT)) for d in relative_md_links(md) if eval_root in d.parents]
            self.assertEqual(leaked, [], f"Evaluator-key leak from {md.relative_to(TUNE_ROOT)}: {leaked}")

    def test_skdc_v1_integrity_and_neg_000004(self) -> None:
        dc = json.loads((TUNE_ROOT / "references/decision-contract.json").read_text(encoding="utf-8"))[
            "skill_decision_contract"
        ]
        self.assertEqual(dc["contract_version"], "SKDC-v1")
        self.assertEqual(dc["skill"]["name"], "tune")
        self.assertEqual(dc["instrumentation"]["decision_receipt"], "not-needed")

        trigger_ids = {t["trigger_id"] for t in dc["triggers"]}
        route_ids = {r["route_id"] for r in dc["routes"]}
        clause_ids = {c["clause_id"] for c in dc["clauses"]}
        self.assertEqual(len(trigger_ids), len(dc["triggers"]))
        self.assertEqual(len(route_ids), len(dc["routes"]))
        self.assertEqual(len(clause_ids), len(dc["clauses"]))

        for route in dc["routes"]:
            self.assertEqual(route["aliases"], [], f"{route['route_id']}: generic aliases forbidden (NEG-000004)")

        total_signals = 0
        for clause in dc["clauses"]:
            for ref in clause["trigger_refs"]:
                self.assertIn(ref, trigger_ids)
            for r in clause["expected_routes"] + clause["prohibited_routes"]:
                self.assertIn(r, route_ids)
            total_signals += (
                len(clause["required_artifacts"])
                + len(clause["success_signals"])
                + len(clause["failure_signals"])
            )
        self.assertLessEqual(total_signals, 65, f"SKDC-v1 signal bloat ({total_signals} > 65)")

    def test_retired_surfaces_stay_absent(self) -> None:
        for retired in (
            "create.md",
            "edit.md",
            "tuning.md",
            "references/agent-performance.md",
            "references/review-economy.md",
            "references/cognitive-operators.md",
            "references/cognitive-composition.md",
            "references/cognitive-compilation-probes.md",
            "references/decision-instrumentation.md",
            "references/workflow-probes.md",
            "references/performance-probes.md",
            "evals/skill-coherence-pilot-2026-10-13.md",
            "definitions/ledger/skill-decision-receipt.json",
        ):
            self.assertFalse((TUNE_ROOT / retired).exists(), f"retired surface still present: {retired}")

    def test_protected_cross_skill_contracts_exist(self) -> None:
        for rel in (
            "agents/skills/tune/authoring.md",
            "agents/skills/tune/performance.md",
            "agents/skills/tune/references/software-performance.md",
            "agents/skills/tune/references/feedback-dynamics.md",
            "agents/skills/tune/definitions/ledger/skill-decision-contract.json",
            "agents/skills/tune/definitions/seq/skill-decision-audit.json",
            "agents/skills/cybernating/references/evaluation.md",
            "agents/skills/cybernating/references/review-economy.md",
            "agents/skills/cybernating/references/context-and-caching.md",
        ):
            self.assertTrue((REPO_ROOT / rel).is_file(), f"missing protected contract target: {rel}")


if __name__ == "__main__":
    unittest.main()
