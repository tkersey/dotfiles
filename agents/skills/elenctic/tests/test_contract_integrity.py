"""Real-package structural, cross-skill seam, and SKDC-v1 integrity checks."""
from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest
import yaml

SKILL = Path(__file__).resolve().parents[1]
SKILLS_ROOT = SKILL.parent
LEDGER_DEF = SKILLS_ROOT / "tune" / "definitions" / "ledger" / "skill-decision-contract.json"
LENS_BOUNDARY = "\n## Native output (Actuating only)\n"


def strip_fences(text: str) -> str:
    out, fence = [], None
    for line in text.splitlines():
        m = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
        if m:
            tok, rest = m.group(1), m.group(2)
            if fence is None and not (tok[0] == "`" and "`" in rest):
                fence = (tok[0], len(tok))
                continue
            if fence is not None and tok[0] == fence[0] and len(tok) >= fence[1] and not rest.strip():
                fence = None
                continue
        if fence is None:
            out.append(line)
    return "\n".join(out)


def local_md_links(path: Path) -> list[Path]:
    clean = strip_fences(path.read_text(encoding="utf-8"))
    targets = []
    for m in re.finditer(r"(?<!!)\[(?:[^\[\]]|\[[^\[\]]*\])*?\]\(([^)\s]+)", clean):
        href = m.group(1).strip()
        if re.match(r"^(https?:|mailto:|file:|#)", href):
            continue
        rel = href.split("#", 1)[0]
        if rel:
            targets.append((path.parent / rel).resolve())
    return targets


class ContractIntegrityTests(unittest.TestCase):
    def test_frontmatter_budget_and_openai_yaml(self):
        raw = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(raw.startswith("---\n"))
        _, fm_text, body = raw.split("---\n", 2)
        fm = yaml.safe_load(fm_text)
        self.assertEqual(fm["name"], "elenctic")
        desc = fm["description"].strip()
        self.assertLessEqual(len(desc), 1024)
        # The selector must survive truncation. Assess the meaning of that
        # opening without openai.yaml in evals/behavioral-cases.md.
        self.assertIn("$elenctic", desc[:200])
        # Entrypoint body stays concise (well below Tune's 550-line ceiling).
        self.assertLessEqual(len(body.splitlines()), 160)

        oy = yaml.safe_load((SKILL / "agents" / "openai.yaml").read_text(encoding="utf-8"))
        self.assertIs(oy["policy"]["allow_implicit_invocation"], False)
        self.assertIn("$elenctic", oy["interface"]["default_prompt"])

    def test_all_references_reachable_and_evals_unlinked_from_runtime(self):
        entry = (SKILL / "SKILL.md").resolve()
        visited = {entry}
        queue = [entry]
        while queue:
            cur = queue.pop(0)
            for target in local_md_links(cur):
                self.assertTrue(target.is_file(), f"Broken link in {cur.relative_to(SKILL)}: {target}")
                # Runtime docs must never link into evals/ or tests/ (per tune/authoring.md).
                if SKILL.resolve() in target.parents:
                    rel = target.relative_to(SKILL.resolve())
                    self.assertNotIn(rel.parts[0], ("evals", "tests"),
                                     f"Runtime doc {cur.relative_to(SKILL)} links evaluator file {rel}")
                    if target.suffix == ".md" and target not in visited:
                        visited.add(target)
                        queue.append(target)

        all_refs = {p.resolve() for p in (SKILL / "references").glob("*.md")}
        self.assertEqual(all_refs - visited, set(), "Unreachable markdown files in references/")

    def test_real_sibling_admission_and_auxiliary_lenses_exist_with_clean_boundaries(self):
        admission = SKILLS_ROOT / "review-fold" / "references" / "admission.md"
        self.assertTrue(admission.is_file())
        manifest = SKILLS_ROOT / "actuating" / "references" / "review-contract.json"
        self.assertTrue(manifest.is_file())
        contract = json.loads(manifest.read_text(encoding="utf-8"))
        aux = [lens for lens in contract["required_lenses"] if lens["role"] == "auxiliary"]
        self.assertGreaterEqual(len(aux), 5)
        for lens in aux:
            ref = lens["instructions_ref"]
            self.assertTrue(ref.startswith("agents/skills/"))
            lens_path = SKILLS_ROOT / ref.removeprefix("agents/skills/")
            self.assertTrue(lens_path.is_file(), f"Missing auxiliary lens: {lens_path}")
            body = lens_path.read_text(encoding="utf-8")
            self.assertEqual(body.count(LENS_BOUNDARY), 1,
                             f"Expected single Actuating output boundary in {lens_path.name}")
            self.assertTrue(body.split(LENS_BOUNDARY, 1)[0].strip())

    def test_retired_surfaces_absent_from_runtime_package(self):
        for retired in ("scripts/freeze_policy.py", "references/selection.md"):
            self.assertFalse((SKILL / retired).exists(), f"Retired file still present: {retired}")
        runtime_files = [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md")),
                         *sorted((SKILL / "scripts").glob("*.py")), SKILL / "assets" / "report.html"]
        for path in runtime_files:
            content = path.read_text(encoding="utf-8")
            for forbidden in ("ergasterion", "freeze_policy", "0.153.4",
                              "campaign_policy_id", "source_order_fingerprint"):
                self.assertNotIn(forbidden, content.lower(),
                                 f"Stale reference {forbidden!r} in {path.relative_to(SKILL)}")

    def test_decision_contract_matches_tune_rules(self):
        contract_path = SKILL / "references" / "decision-contract.json"
        doc = json.loads(contract_path.read_text(encoding="utf-8"))
        skdc = doc["skill_decision_contract"]
        self.assertEqual(skdc["contract_version"], "SKDC-v1")
        self.assertEqual(skdc["skill"]["name"], "elenctic")
        self.assertEqual(skdc["instrumentation"]["decision_receipt"], "not-needed")
        for route in skdc["routes"]:
            self.assertEqual(route["aliases"], [], f"Route {route['route_id']} must not declare aliases")

    def test_decision_contract_validates_with_ledger(self):
        self.assertTrue(LEDGER_DEF.is_file(), str(LEDGER_DEF))
        ledger_bin = shutil.which("ledger")
        if not ledger_bin:
            self.skipTest("Ledger CLI unavailable, SKDC-v1 validation unrun")
        contract_path = SKILL / "references" / "decision-contract.json"
        res = subprocess.run(
            [ledger_bin, "validate", "--definition", str(LEDGER_DEF),
             "--input", f"contract={contract_path}", "--format", "json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIs(json.loads(res.stdout).get("valid"), True, res.stdout)


if __name__ == "__main__":
    unittest.main()
