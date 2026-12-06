import copy
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "SKILL.md").read_text()
PROTOCOL = (ROOT / "references/landing-protocol.md").read_text()
RECORD = (ROOT / "references/land-record.md").read_text()
CONTRACT = json.loads((ROOT / "references/decision-contract.json").read_text())
AGENT = (ROOT / "agents/openai.yaml").read_text()
SCRIPT = ROOT / "scripts/evaluate_preflight.py"
SPEC = importlib.util.spec_from_file_location("land_preflight", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
H0 = "0" * 40
H1 = "1" * 40


def snapshot(head=H0, delivery="immediate"):
    return {
        "expected": {"repository": "o/r", "pr_number": 42, "base_ref": "main", "head_repository": "o/r", "head_ref": "feature", "head_oid": head},
        "observed": {"repository": "o/r", "pr_number": 42, "state": "OPEN", "is_draft": False, "base_ref": "main", "head_repository": "o/r", "head_ref": "feature", "head_oid": head},
        "reviews": {"inventory_complete": True, "unresolved_thread_ids": [], "review_decision": "APPROVED", "requested_changes_active": False, "explicit_blockers": 0, "reconciliation": {"initial_unresolved_thread_ids": [], "records": []}},
        "checks": {"required_expected": True, "items": [{"name": "tests", "required": True, "bucket": "pass"}]},
        "merge": {"delivery_mode": delivery, "conflict_free": True, "branch_up_to_date": True, "strict_freshness_required": True, "policy_satisfied": True, "method_allowed": True, "admin_override": False},
        "policy": {"approvals_required": True, "allow_required_skipping": False},
    }


def resolution(*, observed=H0, resolved=H1, authority="entailed", applicability="already-excluded", disposition="fixed-and-evidenced", tid="T1"):
    return {"thread_id": tid, "concern_ref": "https://github.com/o/r/pull/42#discussion_r1", "observed_head_oid": observed, "resolved_head_oid": resolved, "law_authority": authority, "current_applicability": applicability, "disposition": disposition, "evidence_refs": ["proof:current-head"], "resolution_readback": True}


def report(value):
    return MODULE.evaluate(value)["land_preflight"]


def codes(value, field="blockers"):
    return {item["code"] for item in value[field]}


class ContractTests(unittest.TestCase):
    def test_review_closure_is_explicit_owned_work(self):
        for phrase in ("allow_implicit_invocation: true", "reconcile every unresolved review thread"):
            self.assertIn(phrase, AGENT)
        for phrase in ("Every unresolved review thread", "must drive every unresolved thread"):
            self.assertIn(phrase, SKILL)

    def test_state_machine_and_order(self):
        modes = ("reconcile-reviews", "rebind-successor-head", "merge-now", "queue-and-wait", "auto-merge-and-wait", "cleanup-only", "obstructed")
        for mode in modes:
            self.assertIn(mode, SKILL)
            self.assertIn(mode, RECORD)
        self.assertLess(SKILL.index("## Review reconciliation"), SKILL.index("## Merge admission"))

    def test_resolution_cannot_erase_evidence(self):
        self.assertNotIn("resolve-only-with-user-authorization", SKILL + PROTOCOL)
        for phrase in ("Thread resolution records proof; it never creates proof", "bare thread IDs", "generic continuation instruction", "fixed-and-evidenced", "reviewer-withdrawn"):
            self.assertIn(phrase, SKILL + PROTOCOL)

    def test_successor_epoch_restarts_preflight(self):
        for phrase in ("successor landing epoch", "patch -> validate -> publish successor head", "discard every admission observation", "complete fresh preflight"):
            self.assertIn(phrase, SKILL + PROTOCOL)

    def test_existing_safety_invariants_remain(self):
        for phrase in ("--match-head-commit", "state == MERGED", "mergedAt", "mergeCommit OID", "git worktree list --porcelain -z", "git worktree remove --force", "rm -rf"):
            self.assertIn(phrase, SKILL + PROTOCOL)
        self.assertIn("Never use `--admin`", PROTOCOL)
        for field in ("record_version: LAND-v2", "review_reconciliation:", "epochs:", "obstructions:", "postcondition:", "associated_worktrees:"):
            self.assertIn(field, RECORD)

    def test_decision_contract_references_exist(self):
        contract = CONTRACT["skill_decision_contract"]
        triggers = {x["trigger_id"] for x in contract["triggers"]}
        routes = {x["route_id"] for x in contract["routes"]}
        self.assertTrue({"LAND-RECONCILE-REVIEWS", "LAND-REBIND-SUCCESSOR", "LAND-OBSTRUCT"} <= routes)
        for clause in contract["clauses"]:
            self.assertTrue(set(clause["trigger_refs"]) <= triggers, clause["clause_id"])
            self.assertTrue(set(clause["expected_routes"]) <= routes, clause["clause_id"])
            self.assertTrue(set(clause["prohibited_routes"]) <= routes, clause["clause_id"])
        self.assertLessEqual(len(SKILL.splitlines()), 500)


    def test_other_skills_are_referenced_by_name(self):
        # Installed skills need not be siblings; resolve another skill by its $name.
        # Exception: Claude Code reserves `ship` for its bundled /ship and does not
        # load a user skill of that name, so Ship is linked by path.
        path_linked = {"ship"}
        siblings = {path.name for path in ROOT.parent.iterdir() if path.is_dir() and path != ROOT}
        self.assertIn("actuating", siblings)
        self.assertTrue((ROOT.parent / "ship" / "SKILL.md").is_file())
        for path in [ROOT / "SKILL.md", *sorted((ROOT / "references").glob("*.md"))]:
            linked = set(re.findall(r"\]\((?:\.\./)+([A-Za-z0-9_-]+)/", path.read_text())) & siblings
            linked -= path_linked
            self.assertFalse(linked, f"{path.name} links into another skill by path: {sorted(linked)}")


class EvaluatorTests(unittest.TestCase):
    def assert_block(self, value, code):
        result = report(value)
        self.assertEqual("block", result["verdict"])
        self.assertIn(code, codes(result))

    def test_immediate_ready(self):
        value = report(snapshot())
        self.assertEqual(("pass", "ready", "merge-now"), (value["verdict"], value["merge_admission"], value["mode"]))

    def test_boolean_fields_reject_non_boolean_json_values(self):
        fields = (
            ("reviews", "requested_changes_active", "REQUESTED_CHANGES_STATE_INVALID"),
            ("policy", "approvals_required", "APPROVAL_POLICY_UNKNOWN"),
            ("checks", "required_expected", "REQUIRED_CHECK_POLICY_UNKNOWN"),
            ("policy", "allow_required_skipping", "REQUIRED_SKIP_POLICY_UNKNOWN"),
            ("merge", "branch_up_to_date", "BRANCH_FRESHNESS_UNKNOWN"),
            ("merge", "strict_freshness_required", "STRICT_FRESHNESS_POLICY_UNKNOWN"),
        )
        for section, field, code in fields:
            for invalid in (0, 1, 0.0, 1.0, "true", None, [], {}):
                with self.subTest(field=f"{section}.{field}", invalid=invalid):
                    value = snapshot()
                    value[section][field] = invalid
                    self.assert_block(value, code)

    def test_numeric_approval_policy_cannot_bypass_required_approval(self):
        value = snapshot()
        value["policy"]["approvals_required"] = 1
        value["reviews"]["review_decision"] = "REVIEW_REQUIRED"
        self.assert_block(value, "APPROVAL_POLICY_UNKNOWN")

    def test_malformed_required_flag_cannot_hide_failed_check(self):
        for invalid in (0, 1, 0.0, 1.0, "true", None, [], {}):
            with self.subTest(invalid=invalid):
                value = snapshot()
                value["checks"]["required_expected"] = False
                value["checks"]["items"][0].update(required=invalid, bucket="fail")
                self.assert_block(value, "CHECK_ITEM_INVALID")

    def test_unresolved_thread_continues(self):
        value = snapshot()
        value["reviews"]["unresolved_thread_ids"] = ["T1"]
        value["reviews"]["reconciliation"]["initial_unresolved_thread_ids"] = ["T1"]
        result = report(value)
        self.assertEqual(("continue", "not-ready", "reconcile-reviews"), (result["verdict"], result["merge_admission"], result["mode"]))
        self.assertIn("REVIEW_THREADS_UNRESOLVED", codes(result, "reasons"))

    def test_requested_changes_continue(self):
        value = snapshot()
        value["reviews"].update(requested_changes_active=True, review_decision="CHANGES_REQUESTED")
        self.assertEqual("continue", report(value)["verdict"])

    def test_successor_head_fix_reflights(self):
        value = snapshot(H1)
        value["reviews"]["reconciliation"] = {"initial_unresolved_thread_ids": ["T1"], "records": [resolution()]}
        self.assertEqual("pass", report(value)["verdict"])

    def test_unchanged_head_fix_is_rejected(self):
        value = snapshot()
        value["reviews"]["reconciliation"] = {"initial_unresolved_thread_ids": ["T1"], "records": [resolution(resolved=H0)]}
        self.assert_block(value, "FIXED_THREAD_HEAD_UNCHANGED")

    def test_disappeared_thread_requires_resolution_evidence(self):
        value = snapshot()
        value["reviews"]["reconciliation"]["initial_unresolved_thread_ids"] = ["T1"]
        result = report(value)
        self.assertEqual("continue", result["verdict"])
        self.assertIn("REVIEW_RECONCILIATION_INCOMPLETE", codes(result, "reasons"))

    def test_nonblocking_preference_can_resolve_without_head_change(self):
        value = snapshot()
        rec = resolution(resolved=H0, authority="preference", applicability="still-present", disposition="nonblocking-by-authority")
        value["reviews"]["reconciliation"] = {"initial_unresolved_thread_ids": ["T1"], "records": [rec]}
        self.assertEqual("pass", report(value)["verdict"])

    def test_reconciliation_provenance_failures(self):
        cases = []
        unbound = snapshot(); unbound["reviews"]["unresolved_thread_ids"] = ["T1"]
        cases.append((unbound, "REVIEW_RECONCILIATION_SCOPE_MISMATCH"))
        overlap = snapshot(); overlap["reviews"]["unresolved_thread_ids"] = ["T1"]
        overlap["reviews"]["reconciliation"] = {"initial_unresolved_thread_ids": ["T1"], "records": [resolution(resolved=H0, authority="preference", applicability="still-present", disposition="nonblocking-by-authority")]}
        cases.append((overlap, "REVIEW_RESOLUTION_STATE_CONTRADICTION"))
        entailed = snapshot(); entailed["reviews"]["reconciliation"] = {"initial_unresolved_thread_ids": ["T1"], "records": [resolution(resolved=H0, applicability="still-present", disposition="nonblocking-by-authority")]}
        cases.append((entailed, "REVIEW_RESOLUTION_AUTHORITY_CONTRADICTION"))
        for value, code in cases:
            with self.subTest(code=code): self.assert_block(value, code)

    def test_thread_id_shape_is_fail_closed(self):
        invalid = snapshot(); invalid["reviews"]["unresolved_thread_ids"] = False
        self.assert_block(invalid, "FIELD_LIST_INVALID")
        duplicate = snapshot(); duplicate["reviews"]["unresolved_thread_ids"] = ["T1", "T1"]
        duplicate["reviews"]["reconciliation"]["initial_unresolved_thread_ids"] = ["T1", "T1"]
        self.assert_block(duplicate, "FIELD_LIST_DUPLICATE")

    def test_checks_and_freshness_are_route_correct(self):
        canceled = snapshot(); canceled["checks"]["items"][0]["bucket"] = "cancel"
        self.assert_block(canceled, "REQUIRED_CHECK_CANCELLED")
        queued = snapshot(delivery="queue"); queued["merge"]["branch_up_to_date"] = False
        self.assertEqual(("pass", "not-applicable"), (report(queued)["verdict"], report(queued)["gates"]["branch_freshness"]))
        strict = snapshot(); strict["merge"]["branch_up_to_date"] = False
        self.assert_block(strict, "BRANCH_NOT_CURRENT")
        loose = snapshot(); loose["merge"].update(branch_up_to_date=False, strict_freshness_required=False)
        self.assertEqual("pass", report(loose)["verdict"])

    def test_admin_and_head_drift_block(self):
        admin = snapshot(); admin["merge"]["admin_override"] = True
        self.assert_block(admin, "ADMIN_OVERRIDE_PROHIBITED")
        drift = snapshot(); drift["observed"]["head_oid"] = H1
        self.assert_block(drift, "TARGET_HEAD_MISMATCH")

    def test_cleanup_only_needs_only_merged_identity(self):
        value = snapshot()
        value["observed"].update(state="MERGED", merged_at="2026-08-20T20:00:00Z", merge_commit_oid="a" * 40)
        for field in ("reviews", "checks", "merge", "policy"): value.pop(field)
        result = report(value)
        self.assertEqual(("pass", "cleanup-only", "not-applicable"), (result["verdict"], result["mode"], result["merge_admission"]))

    def test_skipping_requires_policy(self):
        value = snapshot(); value["checks"]["items"][0]["bucket"] = "skipping"
        self.assertEqual("block", report(value)["verdict"])
        value["policy"]["allow_required_skipping"] = True
        self.assertEqual("pass", report(value)["verdict"])

    def test_cli_exit_codes(self):
        continuing = snapshot(); continuing["reviews"]["unresolved_thread_ids"] = ["T1"]
        continuing["reviews"]["reconciliation"]["initial_unresolved_thread_ids"] = ["T1"]
        obstructed = snapshot(); obstructed["checks"]["items"][0]["bucket"] = "cancel"
        def run(value):
            return subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(value), text=True, capture_output=True).returncode
        self.assertEqual((0, 3, 2), (run(snapshot()), run(continuing), run(obstructed)))

    def test_contradictory_changes_requested_blocks_even_when_approvals_optional(self):
        value = snapshot()
        value["policy"]["approvals_required"] = False
        value["reviews"].update(requested_changes_active=False, review_decision="CHANGES_REQUESTED")
        result = report(value)
        self.assertEqual("block", result["verdict"])
        self.assertIn("REVIEW_DECISION_CONTRADICTION", codes(result, "blockers"))
        self.assertEqual("fail", result["gates"]["review_decision"])

    def test_contradictory_changes_requested_blocks_before_reconcile_route(self):
        value = snapshot()
        value["reviews"].update(
            unresolved_thread_ids=["T1"],
            requested_changes_active=False,
            review_decision="CHANGES_REQUESTED",
        )
        value["reviews"]["reconciliation"]["initial_unresolved_thread_ids"] = ["T1"]
        result = report(value)
        self.assertEqual("block", result["verdict"])
        self.assertIn("REVIEW_DECISION_CONTRADICTION", codes(result, "blockers"))
        self.assertEqual("fail", result["gates"]["review_decision"])

    def test_boolean_head_oid_fails_exact_head_gate(self):
        for bad in (True, 0, 1, {"sha": H0}, "not-a-sha", "A" * 40):
            with self.subTest(bad=bad):
                value = snapshot()
                value["expected"]["head_oid"] = bad
                value["observed"]["head_oid"] = bad
                result = report(value)
                self.assertEqual("block", result["verdict"])
                self.assertIn("TARGET_HEAD_MISMATCH", codes(result, "blockers"))
                self.assertEqual("fail", result["gates"]["exact_head"])
                self.assertEqual("fail", result["gates"]["target_identity"])
        merged_zero = snapshot()
        merged_zero["expected"]["head_oid"] = 0
        merged_zero["observed"].update(head_oid=0, state="MERGED", merged_at="2026-08-20T20:00:00Z", merge_commit_oid="a" * 40)
        for field in ("reviews", "checks", "merge", "policy"):
            merged_zero.pop(field)
        merged_res = report(merged_zero)
        self.assertEqual("block", merged_res["verdict"])
        self.assertEqual("fail", merged_res["gates"]["exact_head"])
        self.assertEqual("fail", merged_res["gates"]["target_identity"])
        sha256_head = "b" * 64
        self.assertEqual("pass", report(snapshot(sha256_head))["verdict"])

    def test_boolean_pr_number_cannot_match_integer_one(self):
        value = snapshot()
        value["expected"]["pr_number"] = 1
        value["observed"]["pr_number"] = True
        self.assert_block(value, "TARGET_IDENTITY_MISMATCH")

    def test_non_boolean_freshness_does_not_emit_spurious_branch_not_current(self):
        value = snapshot()
        value["merge"]["branch_up_to_date"] = "yes"
        result = report(value)
        self.assertEqual("block", result["verdict"])
        self.assertIn("BRANCH_FRESHNESS_UNKNOWN", codes(result, "blockers"))
        self.assertNotIn("BRANCH_NOT_CURRENT", codes(result, "blockers"))


if __name__ == "__main__":
    unittest.main()
