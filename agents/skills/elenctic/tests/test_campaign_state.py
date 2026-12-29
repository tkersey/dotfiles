"""Deterministic working-set traces; no model or native-runtime qualification."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "campaign_state.py"
SPEC = importlib.util.spec_from_file_location("elenctic_campaign_state", SCRIPT)
campaign = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(campaign)

# Independent oracle: do not derive expected epoch fields from the module under test.
REQUIRED_EPOCH_FIELDS = (
    "host", "viewer_id", "pr_node_id", "repo", "pr", "base_ref", "base_tip", "base", "candidate",
)


def epoch():
    return {
        "host": "github.com", "viewer_id": "user-1", "pr_node_id": "pr-node-1",
        "repo": "example/project", "pr": 7, "base_ref": "main", "base_tip": "base-tip",
        "base": "merge-base", "candidate": "head",
    }


def observation():
    return {**epoch(), "state": "OPEN"}


def assignment(assignment_id, state="queued", *, active=False, runnable=True):
    return {"assignment_id": assignment_id, "path": f"{assignment_id}.py",
            "state": state, "active": active, "runnable": runnable}


def schedule_input(rows, queue, *, concurrency=1, **extra):
    return {
        "bound_epoch": epoch(), "observed_epoch": observation(),
        "selected_paths": [row["path"] for row in rows],
        "assignments": rows, "queue": queue, "concurrency": concurrency, **extra,
    }


def report_input(assignment_id="a", coverage="complete", verdict="BLOCKED", *,
                 execution="fork", policy="pragmatic", turn_id="turn-2", attempt_id="attempt-2"):
    expected = {
        "schema": "elenctic-review-identity/v1", "mode": "single-file",
        "repo": "example/project", "pr": 7, "campaign_id": "campaign-1",
        "assignment_id": assignment_id, "campaign_context_id": "context-1",
        "campaign_seed_thread_id": None if execution == "subagents" else "seed-1",
        "merge_policy": policy, "execution_mode": execution,
        "target": f"{assignment_id}.py", "base_ref": "main", "base": "merge-base",
        "candidate": "head", "view": "pr-head",
    }
    active = {"worker_id": f"worker-{assignment_id}", "turn_id": turn_id}
    if execution == "subagents":
        expected["attempt_id"] = attempt_id
        active["attempt_id"] = attempt_id
    return {
        "bound_epoch": epoch(), "observed_epoch": observation(),
        "expected_identity": expected, "active_attempt": active,
        "report": {"worker_id": active["worker_id"], "turn_id": turn_id,
                   "identity": {**expected, "coverage": coverage, "verdict": verdict},
                   "decision": verdict},
    }


def admitted(assignment_id="a", verdict="BLOCKED", *, execution="fork", policy="pragmatic",
             turn_id="turn-2", worker_id=None, attempt_id=None):
    if attempt_id is None:
        attempt_id = f"attempt-{assignment_id}"
    claim = report_input(assignment_id, verdict=verdict, execution=execution, policy=policy,
                         turn_id=turn_id, attempt_id=attempt_id)
    if worker_id is not None:
        claim["active_attempt"]["worker_id"] = claim["report"]["worker_id"] = worker_id
    return {
        **assignment(assignment_id, "accepted", runnable=False),
        "expected_identity": claim["expected_identity"],
        "active_attempt": claim["active_attempt"], "accepted_report": claim["report"],
    }


def coverage_input(rows, *, execution="fork", policy="pragmatic",
                   context_id="context-1", seed_id="seed-1"):
    return {
        "bound_epoch": epoch(), "observed_epoch": observation(),
        "campaign_id": "campaign-1", "campaign_context_id": context_id,
        "campaign_seed_thread_id": None if execution == "subagents" else seed_id,
        "merge_policy": policy, "execution_mode": execution,
        "selected_paths": [row["path"] for row in rows], "assignments": rows,
    }


class CampaignStateTests(unittest.TestCase):
    def test_repeated_continuations_do_not_overtake_untouched_work(self):
        data = schedule_input(
            [assignment("a", "incomplete"), assignment("b"), assignment("c")],
            ["b", "c"], requeue="a",
        )
        original = copy.deepcopy(data)
        first = campaign.schedule(data)
        self.assertEqual(first["queue"], ["b", "c", "a"])
        self.assertEqual(first["dispatchable"], ["b"])
        self.assertEqual(data, original)

        first["assignments"][1]["state"] = "incomplete"
        second = campaign.schedule(schedule_input(first["assignments"], ["c", "a"], requeue="b"))
        self.assertEqual(second["queue"], ["c", "a", "b"])
        self.assertEqual(second["dispatchable"], ["c"])

    def test_batch_requeue_and_multi_slot_sliding_window(self):
        rows = [
            assignment("a", "running", active=True, runnable=False),
            assignment("b", "incomplete"),
            assignment("c", "failed"),
            assignment("d"),
            assignment("e"),
        ]
        result = campaign.schedule(schedule_input(rows, ["d", "e"], concurrency=3, requeue=["b", "c"]))
        self.assertEqual(result["active_count"], 1)
        self.assertEqual(result["queue"], ["d", "e", "b", "c"])
        self.assertEqual(result["dispatchable"], ["d", "e"])
        # Duplicate or invalid batch entries are rejected.
        for bad in (["b", "b"], [123], 42):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                campaign.schedule(schedule_input(rows, ["d", "e"], concurrency=3, requeue=bad))

    def test_concurrency_bounds_and_active_overflow_rejected(self):
        for bad in (0, -1, 21, True, "2"):
            with self.subTest(concurrency=bad), self.assertRaises(ValueError):
                campaign.schedule(schedule_input([assignment("a")], ["a"], concurrency=bad))
        rows = [
            assignment("a", "running", active=True, runnable=False),
            assignment("b", "launched", active=True, runnable=False),
        ]
        with self.assertRaises(ValueError):
            campaign.schedule(schedule_input(rows, [], concurrency=1))

    def test_all_assignment_state_and_active_invariants(self):
        # Completed, failed, needs-input (idle) are valid and requeueable when runnable.
        for state in ("completed", "failed", "needs-input"):
            row = assignment("a", state, active=False, runnable=True)
            with self.subTest(state=state):
                res = campaign.schedule(schedule_input([row], [], requeue="a"))
                self.assertEqual(res["dispatchable"], ["a"])
        # Active needs-input reserves a slot without being runnable.
        active_ni = assignment("a", "needs-input", active=True, runnable=False)
        res = campaign.schedule(schedule_input([active_ni, assignment("b")], ["b"], concurrency=2))
        self.assertEqual(res["active_count"], 1)
        self.assertEqual(res["dispatchable"], ["b"])
        # Invalid active/state combinations rejected.
        for bad_row in (
            assignment("a", "running", active=False, runnable=False),
            assignment("a", "launched", active=False, runnable=False),
            assignment("a", "queued", active=True, runnable=False),
            assignment("a", "completed", active=True, runnable=False),
            assignment("a", "failed", active=True, runnable=False),
            assignment("a", "accepted", active=False, runnable=True),
            assignment("a", "stale", active=False, runnable=True),
            assignment("a", "running", active=True, runnable=True),
            {"assignment_id": "a", "path": "a.py", "state": "queued", "active": 0, "runnable": 1},
        ):
            with self.subTest(bad_row=bad_row), self.assertRaises(ValueError):
                campaign.schedule(schedule_input([bad_row], ["a"] if bad_row["state"] == "queued" else []))

    def test_non_list_queue_raises_value_error(self):
        for bad_queue in (None, "a", 123, {"a": 1}):
            with self.subTest(queue=bad_queue), self.assertRaises(ValueError):
                campaign.schedule(schedule_input([assignment("a")], bad_queue))

    def test_provider_delay_retains_age_without_idling_other_work(self):
        data = schedule_input([assignment("a", runnable=False), assignment("b")], ["a", "b"])
        result = campaign.schedule(data)
        self.assertEqual(result["queue"], ["a", "b"])
        self.assertEqual(result["dispatchable"], ["b"])
        data["assignments"][0]["runnable"] = True
        self.assertEqual(campaign.schedule(data)["dispatchable"], ["a"])

    def test_requeue_is_idempotent_and_preserves_existing_position(self):
        data = schedule_input([assignment("a"), assignment("b")], ["a", "b"], requeue="a")
        self.assertEqual(campaign.schedule(data)["queue"], ["a", "b"])

    def test_live_or_ambiguous_attempt_reserves_its_slot(self):
        data = schedule_input(
            [assignment("a", "launched", active=True, runnable=False), assignment("b")], ["b"]
        )
        self.assertEqual(campaign.schedule(data)["dispatchable"], [])
        data["requeue"] = "a"
        with self.assertRaises(ValueError):
            campaign.schedule(data)

    def test_no_retry_for_approval_or_stale_work(self):
        for state in ("accepted", "stale"):
            with self.subTest(state=state), self.assertRaises(ValueError):
                campaign.schedule(schedule_input(
                    [assignment("a", state, runnable=False)], [], requeue="a"
                ))

    def test_missing_or_duplicate_order_and_expanded_selection_fail(self):
        for queue in ([], ["a", "a"], ["unknown"]):
            with self.subTest(queue=queue), self.assertRaises(ValueError):
                campaign.schedule(schedule_input([assignment("a")], queue))
        data = schedule_input([assignment("a")], ["a"])
        data["selected_paths"] = ["a.py", "excluded.py"]
        with self.assertRaises(ValueError):
            campaign.schedule(data)

    def test_paths_remain_exact_data(self):
        for path in (" ", "nested/a\nfile", "$(command)/'file'"):
            row = assignment("a")
            row["path"] = path
            result = campaign.schedule(schedule_input([row], ["a"]))
            self.assertEqual(result["assignments"][0]["path"], path)

    def test_superseded_attempt_and_wrong_worker_cannot_supply_completion(self):
        for field, value in (("turn_id", "turn-1"), ("worker_id", "old-worker")):
            data = report_input()
            data["report"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                campaign.check_report(data)

    def test_report_bindings_and_extra_keys_strictly_checked(self):
        for field in ("campaign_id", "assignment_id", "campaign_context_id",
                      "campaign_seed_thread_id", "target", "base_ref", "base", "candidate", "view"):
            data = report_input()
            data["report"]["identity"][field] = "another"
            with self.subTest(field=field), self.assertRaises(ValueError):
                campaign.check_report(data)
        # Extra unexpected/injected fields in report identity must be rejected.
        for extra_key in ("whole_pr_coverage", "mode_override", "unknown"):
            data = report_input()
            data["report"]["identity"][extra_key] = "injected"
            with self.subTest(extra_key=extra_key), self.assertRaises(ValueError):
                campaign.check_report(data)

    def test_explicit_modes_and_policies_required(self):
        for execution, turn_id in (("fork", "turn-2"), ("subagents", "turn-2"), ("subagents", None)):
            for policy in ("pragmatic", "pedantic"):
                data = report_input(execution=execution, policy=policy, turn_id=turn_id)
                with self.subTest(execution=execution, policy=policy, turn_id=turn_id):
                    result = campaign.check_report(data)
                    self.assertEqual(result["execution_mode"], execution)
                    self.assertEqual(result["merge_policy"], policy)
                    self.assertEqual(result["turn_id"], turn_id)
                    self.assertTrue(result["completion_claim_consistent"])
                    if execution == "subagents":
                        self.assertEqual(result["attempt_id"], "attempt-2")
                    else:
                        self.assertNotIn("attempt_id", result)
        for field in ("merge_policy", "execution_mode"):
            data = report_input()
            del data["expected_identity"][field]
            del data["report"]["identity"][field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                campaign.check_report(data)

    def test_worker_execution_and_policy_cannot_mismatch_or_be_invalid(self):
        for field, bad_values in (
            ("execution_mode", (None, "", "default", "subagent", "Fork", True, [], {})),
            ("merge_policy", (None, "", "default", "Pragmatic", True, [], {})),
        ):
            for value in bad_values:
                data = report_input()
                data["expected_identity"][field] = value
                data["report"]["identity"][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    campaign.check_report(data)
        data = report_input(policy="pragmatic")
        data["report"]["identity"]["merge_policy"] = "pedantic"
        with self.assertRaises(ValueError):
            campaign.check_report(data)

    def test_fork_requires_seed_and_subagents_require_null_seed_and_attempt(self):
        for value in (None, ""):
            data = report_input(execution="fork")
            data["expected_identity"]["campaign_seed_thread_id"] = value
            data["report"]["identity"]["campaign_seed_thread_id"] = value
            with self.subTest(seed=value), self.assertRaises(ValueError):
                campaign.check_report(data)
        for field, value in (("campaign_seed_thread_id", "seed-1"),
                             ("campaign_seed_thread_id", ""),
                             ("campaign_context_id", None), ("campaign_context_id", "")):
            data = report_input(execution="subagents")
            data["expected_identity"][field] = value
            data["report"]["identity"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                campaign.check_report(data)
        for source in ("expected_identity", "active_attempt", "report"):
            for value in (None, "", "attempt-old", "missing"):
                data = report_input(execution="subagents", turn_id=None)
                target = data[source] if source != "report" else data[source]["identity"]
                if value == "missing":
                    del target["attempt_id"]
                else:
                    target["attempt_id"] = value
                with self.subTest(source=source, value=value), self.assertRaises(ValueError):
                    campaign.check_report(data)
        # Fork cannot carry attempt_id.
        data = report_input(execution="fork")
        data["active_attempt"]["attempt_id"] = "attempt-2"
        with self.assertRaises(ValueError):
            campaign.check_report(data)

    def test_null_turn_only_valid_for_observed_subagent_match(self):
        with self.assertRaises(ValueError):
            campaign.check_report(report_input(execution="fork", turn_id=None))
        for recorded, returned in ((None, "invented-turn"), ("turn-2", None)):
            data = report_input(execution="subagents", turn_id=recorded)
            data["report"]["turn_id"] = returned
            with self.subTest(recorded=recorded, returned=returned), self.assertRaises(ValueError):
                campaign.check_report(data)
        data = report_input(execution="subagents", turn_id=None, attempt_id="attempt-1")
        data["expected_identity"]["attempt_id"] = "attempt-2"
        data["active_attempt"]["attempt_id"] = "attempt-2"
        with self.assertRaises(ValueError):
            campaign.check_report(data)

    def test_stale_epoch_blocks_admission_and_dispatch(self):
        for field in REQUIRED_EPOCH_FIELDS:
            data = report_input()
            data["observed_epoch"][field] = 8 if field == "pr" else "changed"
            with self.subTest(field=field), self.assertRaises(ValueError):
                campaign.check_report(data)
        data = schedule_input([assignment("a")], ["a"])
        data["observed_epoch"]["state"] = "CLOSED"
        with self.assertRaises(ValueError):
            campaign.schedule(data)

    def test_bound_destination_is_required_and_must_survive_even_when_commits_match(self):
        for operation, make_data in (
            (campaign.schedule, lambda: schedule_input([assignment("a")], ["a"])),
            (campaign.check_report, report_input),
            (campaign.coverage, lambda: coverage_input([admitted()])),
        ):
            with self.subTest(operation=operation.__name__):
                data = make_data()
                operation(data)
                for side in ("bound_epoch", "observed_epoch"):
                    missing = make_data()
                    del missing[side]["base_ref"]
                    with self.assertRaises((KeyError, ValueError)):
                        operation(missing)
                changed = make_data()
                changed["observed_epoch"]["base_ref"] = "release"
                with self.assertRaises(ValueError):
                    operation(changed)
                for invalid in (None, "", 4):
                    bad = make_data()
                    bad["bound_epoch"]["base_ref"] = bad["observed_epoch"]["base_ref"] = invalid
                    with self.assertRaises(ValueError):
                        operation(bad)

    def test_matching_assignment_and_report_must_target_the_bound_destination(self):
        data = report_input()
        data["expected_identity"]["base_ref"] = data["report"]["identity"]["base_ref"] = "release"
        with self.assertRaises(ValueError):
            campaign.check_report(data)
        data["bound_epoch"]["base_ref"] = data["observed_epoch"]["base_ref"] = "release"
        self.assertTrue(campaign.check_report(data)["completion_claim_consistent"])

    def test_coverage_and_verdict_remain_independent(self):
        for cov, verdict, complete in (
            ("complete", "BLOCKED", True), ("complete", "APPROVE", True),
            ("incomplete", "BLOCKED", False), ("incomplete", "INCOMPLETE", False),
        ):
            with self.subTest(coverage=cov, verdict=verdict):
                result = campaign.check_report(report_input(coverage=cov, verdict=verdict))
                self.assertEqual(result["completion_claim_consistent"], complete)
        for cov, verdict in (("complete", "INCOMPLETE"), ("incomplete", "APPROVE")):
            with self.subTest(coverage=cov, verdict=verdict), self.assertRaises(ValueError):
                campaign.check_report(report_input(coverage=cov, verdict=verdict))
        data = report_input()
        data["report"]["decision"] = "APPROVE"
        with self.assertRaises(ValueError):
            campaign.check_report(data)

    def test_coverage_validates_context_and_seed_even_with_zero_accepted_rows(self):
        # Empty selection with null context/seed is valid.
        empty = coverage_input([], execution="fork", context_id=None, seed_id=None)
        result = campaign.coverage(empty)
        self.assertEqual(result["complete_files"], 0)
        self.assertFalse(result["has_selected_files"])
        self.assertNotIn("verdict", result)
        # Seed without context is invalid even with 0 accepted rows.
        with self.assertRaises(ValueError):
            campaign.coverage(coverage_input([], execution="fork", context_id=None, seed_id="seed-1"))
        # Empty string context/seed or missing fields rejected.
        for bad in ({"context_id": ""}, {"seed_id": ""}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                campaign.coverage(coverage_input([], execution="fork", **bad))
        # Subagents cannot claim a seed even with 0 accepted rows.
        bad_sub = coverage_input([], execution="subagents", context_id=None)
        bad_sub["campaign_seed_thread_id"] = "seed-1"
        with self.assertRaises(ValueError):
            campaign.coverage(bad_sub)

    def test_coverage_counts_both_modes_and_enforces_bindings(self):
        for execution in ("fork", "subagents"):
            for policy in ("pragmatic", "pedantic"):
                rows = [admitted("a", execution=execution, policy=policy),
                        admitted("b", "APPROVE", execution=execution, policy=policy)]
                data = coverage_input(rows, execution=execution, policy=policy)
                with self.subTest(execution=execution, policy=policy):
                    result = campaign.coverage(data)
                    self.assertEqual(result["complete_files"], 2)
                    self.assertEqual(result["complete_verdict_counts"], {"BLOCKED": 1, "APPROVE": 1})
                    self.assertTrue(result["all_selected_files_have_accepted_reports"])
                # Mismatched policy or mode rejected.
                changed = copy.deepcopy(data)
                changed["merge_policy"] = "pragmatic" if policy == "pedantic" else "pedantic"
                with self.assertRaises(ValueError):
                    campaign.coverage(changed)
                changed = copy.deepcopy(data)
                changed["execution_mode"] = "fork" if execution == "subagents" else "subagents"
                with self.assertRaises(ValueError):
                    campaign.coverage(changed)

    def test_selected_coverage_counts_only_accepted_files_with_work_remaining(self):
        rows = [admitted("a", execution="subagents"), assignment("b", "incomplete"), assignment("c")]
        result = campaign.coverage(coverage_input(rows, execution="subagents"))
        self.assertEqual(result["selected_files"], 3)
        self.assertEqual(result["complete_files"], 1)
        self.assertEqual(result["complete_verdict_counts"], {"BLOCKED": 1, "APPROVE": 0})
        self.assertFalse(result["all_selected_files_have_accepted_reports"])
        self.assertNotIn("verdict", result)

    def test_accepted_flag_cannot_hide_incomplete_or_superseded_report(self):
        for change in ("incomplete", "old-turn", "other-campaign"):
            row = admitted()
            if change == "incomplete":
                row["accepted_report"]["identity"]["coverage"] = "incomplete"
            elif change == "old-turn":
                row["accepted_report"]["turn_id"] = "turn-1"
            else:
                row["expected_identity"]["campaign_id"] = "campaign-2"
                row["accepted_report"]["identity"]["campaign_id"] = "campaign-2"
            with self.subTest(change=change), self.assertRaises(ValueError):
                campaign.coverage(coverage_input([row]))

    def test_native_turn_cannot_complete_two_files_even_with_distinct_tokens(self):
        for execution in ("fork", "subagents"):
            with self.subTest(execution=execution):
                first = admitted("a", execution=execution, worker_id="w", turn_id="1")
                for worker, turn in (("v", "1"), ("w", "2")):
                    other = admitted("b", execution=execution, worker_id=worker, turn_id=turn)
                    self.assertEqual(campaign.coverage(coverage_input(
                        [first, other], execution=execution))["complete_files"], 2)
                reused = admitted("b", execution=execution, worker_id="w", turn_id="1")
                with self.assertRaises(ValueError):
                    campaign.coverage(coverage_input([first, reused], execution=execution))

    def test_subagent_token_is_unique_across_workers_even_without_turn_ids(self):
        for worker, turn in (("w", None), ("v", None), ("v", "1")):
            with self.subTest(worker=worker, turn=turn):
                first = admitted("a", execution="subagents", worker_id="w", turn_id=turn, attempt_id="t")
                second = admitted("b", execution="subagents", worker_id=worker, turn_id=turn, attempt_id="t")
                with self.assertRaises(ValueError):
                    campaign.coverage(coverage_input([first, second], execution="subagents"))
        distinct = [admitted(k, execution="subagents", worker_id="w", turn_id=None, attempt_id=k)
                    for k in ("a", "b")]
        self.assertEqual(campaign.coverage(coverage_input(distinct, execution="subagents"))["complete_files"], 2)

    def test_cli_stream_roundtrip_coverage_and_errors(self):
        run = subprocess.run([sys.executable, str(SCRIPT), "check-report"],
                             input=json.dumps(report_input()), text=True, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(json.loads(run.stdout)["completion_claim_consistent"])
        cov = subprocess.run([sys.executable, str(SCRIPT), "coverage"],
                             input=json.dumps(coverage_input([admitted("a")])), text=True, capture_output=True)
        self.assertEqual(cov.returncode, 0, cov.stderr)
        self.assertEqual(json.loads(cov.stdout)["complete_files"], 1)
        for bad_input, msg in (('{"queue":[],"queue":[]}', "duplicate JSON key"), ("[]", "JSON object")):
            bad = subprocess.run([sys.executable, str(SCRIPT), "schedule"],
                                 input=bad_input, text=True, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(bad.stdout, "")
            self.assertIn(msg, bad.stderr)


if __name__ == "__main__":
    unittest.main()
