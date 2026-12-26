"""Structural, link, contract, and runner-classification tests (not model-efficacy tests)."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib
import unittest
from test_tools import Fixture
from toolchain import ZIG_VERSION

ROOT = Path(__file__).resolve().parents[1]


class ContractTests(unittest.TestCase):
    def test_decision_contract_references_are_closed_unique_and_neg000004_clean(self):
        contract = json.loads((ROOT / "references" / "decision-contract.json").read_text())["skill_decision_contract"]
        triggers = [t["trigger_id"] for t in contract["triggers"]]
        routes = [r["route_id"] for r in contract["routes"]]
        clauses = [c["clause_id"] for c in contract["clauses"]]
        for names in (triggers, routes, clauses):
            self.assertEqual(len(names), len(set(names)))
        for route in contract["routes"]:
            self.assertEqual(route["aliases"], [], f"NEG-000004 forbids generic aliases on {route['route_id']}")
        for clause in contract["clauses"]:
            self.assertTrue(set(clause["trigger_refs"]) <= set(triggers))
            self.assertTrue(set(clause["expected_routes"] + clause["prohibited_routes"]) <= set(routes))
            self.assertFalse(set(clause["expected_routes"]) & set(clause["prohibited_routes"]))
            self.assertEqual(clause["required_artifacts"], [], clause["clause_id"])
        self.assertEqual(contract["instrumentation"]["decision_receipt"], "not-needed")
        self.assertIn("ZIG-ROUTE-CONSTRUCT", set(routes))
        self.assertIn("ZIG-ROUTE-SKIP", set(routes))

    def test_markdown_links_resolve_and_no_playbooks_or_zig_examples_are_orphaned(self):
        md_files = sorted(ROOT.rglob("*.md"))
        link_re = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)")
        referenced_from_skill = set()
        referenced_anywhere = set()
        for source in md_files:
            text = source.read_text(encoding="utf-8")
            for raw_target in link_re.findall(text):
                if raw_target.startswith(("http://", "https://", "mailto:")):
                    continue
                target = (source.parent / raw_target).resolve()
                self.assertTrue(target.exists(), f"Broken link in {source.relative_to(ROOT)}: {raw_target}")
                referenced_anywhere.add(target)
                if source == ROOT / "SKILL.md":
                    referenced_from_skill.add(target)

        for ref_md in sorted((ROOT / "references").glob("*.md")):
            self.assertIn(ref_md.resolve(), referenced_from_skill, f"Orphaned playbook not in SKILL.md: {ref_md.name}")
        for ref_zig in sorted((ROOT / "references").glob("*.zig")):
            self.assertIn(ref_zig.resolve(), referenced_anywhere, f"Orphaned Zig example not linked in docs: {ref_zig.name}")

    def test_specialist_is_read_only_without_effort_override_and_links_valid_refs(self):
        path = ROOT.parents[2] / "codex" / "agents" / "zig-semantic-failure-auditor.toml"
        if not path.exists():
            self.skipTest("monorepo codex agent config not present outside dotfiles")
        with path.open("rb") as handle:
            agent = tomllib.load(handle)
        self.assertEqual(agent["sandbox_mode"], "read-only")
        self.assertNotIn("model", agent)
        self.assertNotIn("model_reasoning_effort", agent)
        instructions = agent["developer_instructions"]
        for ref_name in re.findall(r"\b([a-z0-9_]+\.md)\b", instructions):
            self.assertTrue((ROOT / "references" / ref_name).exists(), f"Auditor cites missing reference: {ref_name}")


FAKE_ZIG = '''import os, pathlib, re, sys
if sys.argv[1] == 'version':
    print(os.environ.get('FAKE_VERSION', '@VERSION@'))
    raise SystemExit(0)
for arg in sys.argv:
    if arg.startswith('-femit-bin='):
        pathlib.Path(arg.split('=', 1)[1]).write_bytes(b'obj')
if sys.argv[1] == 'test' and pathlib.Path(sys.argv[2]).name == 'negative.zig':
    mode = os.environ.get('FAKE_NEGATIVE', 'reject')
    if mode == 'accept': raise SystemExit(0)
    if mode == 'unrelated':
        print('negative.zig:1:1: error: missing import', file=sys.stderr)
    else:
        expected = re.search(r'// EXPECT: (.+)', pathlib.Path(sys.argv[2]).read_text())[1]
        print('negative.zig:3:1: error: ' + expected, file=sys.stderr)
    raise SystemExit(1)
if os.environ.get('FAKE_POSITIVE') == 'reject':
    print('example.zig:1:1: error: positive failed', file=sys.stderr)
    raise SystemExit(1)
'''.replace('@VERSION@', ZIG_VERSION)


class RunnerTests(Fixture):
    def checker(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "tests" / "check_zig_examples.py"), *args],
                              env=self.env, capture_output=True, text=True, timeout=120)

    def test_missing_compiler_is_unavailable_not_passed(self):
        result = self.checker("--zig", str(self.base / "absent"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("ZIG_EXAMPLES_UNAVAILABLE", result.stderr)

    def test_wrong_version_is_unavailable(self):
        self.stub("zig", FAKE_ZIG)
        for version in ("0.15.2", "0.16.0", "0.17.0", "0.17.1-dev.1+abc", "0.18.0"):
            with self.subTest(version=version):
                self.env["FAKE_VERSION"] = version
                result = self.checker()
                self.assertEqual(result.returncode, 2)
                self.assertIn("VERSION_MISMATCH", result.stderr)

    def test_negative_success_is_a_failure(self):
        self.stub("zig", FAKE_ZIG)
        self.env["FAKE_NEGATIVE"] = "accept"
        self.assertEqual(self.checker().returncode, 1)

    def test_unrelated_compiler_error_is_not_a_negative_pass(self):
        self.stub("zig", FAKE_ZIG)
        self.env["FAKE_NEGATIVE"] = "unrelated"
        result = self.checker()
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected intentional diagnostic", result.stderr)

    def test_diagnostic_matching_positive_control(self):
        self.stub("zig", FAKE_ZIG)
        result = self.checker()
        self.assertEqual(result.returncode, 0, result.stderr)
        expected_negatives = len(list((ROOT / "tests" / "compile_fail").glob("*.zig")))
        self.assertIn(f"{expected_negatives} forced compile-fail cases", result.stdout)
        for source in (ROOT / "references").glob("*.zig"):
            self.assertIn(f"PASS positive: {source.name}", result.stdout)

    def test_positive_failure_is_not_success(self):
        self.stub("zig", FAKE_ZIG)
        self.env["FAKE_POSITIVE"] = "reject"
        result = self.checker()
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL positive", result.stderr)

    def test_new_references_are_discovered_without_a_registry_edit(self):
        self.stub("zig", FAKE_ZIG)
        self.file("references/new_example.zig", '// fixture\n')
        self.file("tests/compile_fail/bad.zig", '// EXPECT: intentional\n')
        result = self.checker("--skill-root", str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS positive: new_example.zig", result.stdout)
        self.assertIn("1 positive files and 1 forced", result.stdout)

    def test_empty_reference_inventory_is_failure(self):
        self.stub("zig", FAKE_ZIG)
        self.file("tests/compile_fail/bad.zig", '// EXPECT: intentional\n')
        result = self.checker("--skill-root", str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn("INVALID_TEST_INPUT", result.stderr)

    def test_compile_only_does_not_claim_runtime_execution(self):
        self.stub("zig", FAKE_ZIG)
        result = self.checker("--compile-only", "--target", "aarch64_be-linux-musl", "--optimize", "safe")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--test-no-exec", result.stdout)
        self.assertIn("-target aarch64_be-linux-musl", result.stdout)
        self.assertIn("compile-only; no runtime evidence", result.stdout)
        self.assertNotIn("native execution", result.stdout)
        self.assertNotIn("(executed)", result.stdout)

    def test_cross_target_requires_explicit_compile_only(self):
        result = self.checker("--target", "aarch64-linux-musl")
        self.assertEqual(result.returncode, 2)
        self.assertIn("requires --compile-only", result.stderr)

    def test_modes_use_canonical_017_tags(self):
        self.stub("zig", FAKE_ZIG)
        result = self.checker("--optimize", "small")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("-O small", result.stdout)
        self.assertEqual(self.checker("--optimize", "ReleaseSmall").returncode, 2)

    def test_nonfinite_timeouts_are_rejected(self):
        for value in ("nan", "inf", "0", "-1"):
            with self.subTest(value=value):
                self.assertEqual(self.checker("--timeout", value).returncode, 2)


if __name__ == "__main__":
    unittest.main()
