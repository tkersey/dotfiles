"""Run with the pinned Gamelan SDK: uv run --with gamelan==0.0.11 python -m unittest discover -s tests."""
import base64
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import sqlite3
import os
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CAT_DIR = ROOT.parent / "cat-cafe"
spec = importlib.util.spec_from_file_location("gamelan_skill_cli", ROOT / "scripts/gamelan_cli.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)

ENV = {"CAT_CAFE_URL": "https://example.invalid",
       "CAT_CAFE_WORKSPACE": "w", "CAT_CAFE_PROJECT": "p"}
SCOPE = {"origin": ENV["CAT_CAFE_URL"], "workspace": "w", "project": "p"}
START = {"op": "event", "tag": "Start", "data": {}}


def lit(value):
    kind = {bool: "Bool", int: "Int", str: "Str"}[type(value)]
    return {"op": "Lit", "value": {"type": kind, "value": value}}


def rec(**fields):
    return {"op": "Rec", "fields": [{"key": k, "val_expr": v} for k, v in fields.items()]}


def field(key):
    return {"op": "MGet", "map": {"op": "Ref", "name": "result"}, "key": lit(key),
            "type_ann": "TStr"}


def grant(run, occurrence, operation, arguments):
    return {"run": run, "occurrence": occurrence, "operation": operation,
            "scope": SCOPE, "arguments": arguments}


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.program = cli.read(ROOT / "assets/two-researchers.json")
        self.trace = cli.read(ROOT / "assets/two-researchers.trace.json")
        self.cat = cli.load_cat_cafe(CAT_DIR)

    def store(self, path, operation=None, revision=None):
        if operation is not None and operation["op"] in cli.RECEIPTS:
            operation = {**operation, "run": cli.stored(path)["run"]}
        return cli.stored(path, operation, revision)

    @contextlib.contextmanager
    def remote(self, **mock):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, ENV, clear=True), \
                patch.object(cli, "load_cat_cafe", return_value=self.cat), \
                patch.object(self.cat.Client, "request", **mock) as request:
            yield Path(tmp) / "run.sqlite", request

    def test_join_in_reverse_order(self):
        partial = cli.simulate(self.program, self.trace[:-1])
        self.assertEqual(partial["status"], "awaiting_effects")
        self.assertEqual([item["id"] for item in partial["claimed"]], ["1.0"])
        self.assertFalse(partial["state"]["done"])
        result = cli.simulate(self.program, self.trace)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["state"], {"successes": 2, "done": True})
        self.assertEqual(result["ready"], [])
        self.assertEqual(result["claimed"], [])
        self.assertEqual([item["id"] for item in result["completed"]], ["1.1", "1.0"])

    def test_failure_is_not_completion(self):
        trace = copy.deepcopy(self.trace)
        trace[-1]["outcome"] = "failed"
        result = cli.simulate(self.program, trace)
        self.assertEqual(result["status"], "quiescent")
        self.assertFalse(result["state"]["done"])

    def test_no_unclaimed_or_duplicate_resolution(self):
        with self.assertRaises(ValueError):
            cli.simulate(self.program, [self.trace[0], self.trace[-1]])
        with self.assertRaises(ValueError):
            cli.simulate(self.program, self.trace + [self.trace[-1]])

    def test_invalid_key_and_same_batch_duplicate(self):
        for key in ("unscoped", "Research:left"):
            p = copy.deepcopy(self.program)
            p["transducers"][0]["rules"][0]["emits"][1]["fields"][1]["val_expr"]["value"]["value"] = key
            with self.assertRaises(ValueError):
                cli.simulate(p, self.trace[:1])

    def test_shadowing_and_forged_result(self):
        for event in ({"op":"event","tag":"Start","data":{"successes":99}},
                      {"op":"event","tag":"Start","data":{"key":"Research:left"}},
                      {"op":"event","tag":"ResearchResult","data":{}}):
            with self.assertRaises(ValueError):
                cli.simulate(self.program, [event])

    def test_durable_replay_and_stale_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            for rev, op in enumerate(self.trace):
                view = self.store(path, op, rev)
                self.assertEqual(view, cli.stored(path))
                bound_trace = [{**x, "run": run} if x["op"] in cli.RECEIPTS else x
                               for x in self.trace[:rev+1]]
                self.assertEqual(view, cli.simulate(self.program, bound_trace, run))
                with self.assertRaises(ValueError):
                    self.store(path, op, rev)
                self.assertEqual(view, cli.stored(path))
            with self.assertRaises(FileExistsError):
                cli.initialize(path, self.program)

    def test_runs_have_distinct_identities(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = cli.initialize(Path(tmp) / "a.sqlite", self.program)["run"]
            b = cli.initialize(Path(tmp) / "b.sqlite", self.program)["run"]
            self.assertNotEqual(a, b)

    def test_failed_initialization_leaves_no_run_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            with patch.object(cli, "open_run", side_effect=sqlite3.OperationalError("disk")):
                with self.assertRaises(sqlite3.OperationalError):
                    cli.initialize(path, self.program)
            self.assertFalse(path.exists())
            cli.initialize(path, self.program)

    def test_failed_operation_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            view = self.store(path, self.trace[0], 0)
            with self.assertRaises(ValueError):
                self.store(path, self.trace[-1], 1)
            self.assertEqual(view, cli.stored(path))

    def test_replay_detects_divergence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            self.store(path, self.trace[0], 0)
            with contextlib.closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE journal SET successor='wrong'")
            with self.assertRaises(ValueError):
                cli.stored(path)

    def test_cli_entrypoint_uses_installed_kernel(self):
        run = subprocess.run(
            [sys.executable, str(ROOT / "scripts/gamelan_cli.py"), "simulate",
             str(ROOT / "assets/two-researchers.json"),
             str(ROOT / "assets/two-researchers.trace.json")],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(cli.decode(run.stdout)["status"], "complete")

    def test_verify_checks_an_authored_subset(self):
        with tempfile.TemporaryDirectory() as tmp:
            expected = Path(tmp) / "expected.json"
            argv = ["verify", str(ROOT / "assets/two-researchers.json"),
                    str(ROOT / "assets/two-researchers.trace.json"), str(expected)]
            for document, code in (
                    ({"status": "complete", "state": {"done": True},
                      "completed": [{"outcome": "succeeded"}, {"outcome": "succeeded"}]}, 0),
                    ({"state": {"done": False}}, 1),
                    ({"state": {"successes": True}}, 1),
                    ({"completed": [{"outcome": "succeeded"}]}, 1)):
                expected.write_text(cli.encode(document), encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(cli.main(argv), code, document)

    def test_unreactable_result_is_recorded_and_faults_the_run(self):
        p = copy.deepcopy(self.program)
        p["transducers"][0]["rules"][1]["emits"] = [
            rec(type=lit("Research"), key=lit("unscoped"), objective=lit("follow up"))]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, p)
            for rev, op in enumerate(self.trace[:3]):
                self.store(path, op, rev)
            view = self.store(path, self.trace[3], 3)
            self.assertEqual(view["status"], "faulted")
            self.assertEqual(view["fault"]["id"], "1.1")
            self.assertEqual(view["completed"][0]["result"], {"finding": "independent challenge"})
            self.assertFalse(view["completed"][0]["folded"])
            for op in (START, {"op": "claim", "id": "1.0"}):
                with self.assertRaises(ValueError):
                    self.store(path, op, view["revision"])
            # Work already in flight can still deliver its evidence.
            view = self.store(path, self.trace[4], view["revision"])
            self.assertEqual([i["folded"] for i in view["completed"]], [False, False])
            self.assertEqual(view["status"], "faulted")
            self.assertEqual(view, cli.stored(path))

    def cat_program(self, operation="calibrate.binary", args=None, record=None):
        p = copy.deepcopy(self.program)
        if args is None:
            args = {"cases": [{"id": "a", "reference": "pass", "candidate": "fail"}]}
        emit = p["transducers"][0]["rules"][0]["emits"][0]
        emit["fields"] = emit["fields"][:2] + [
            {"key": "operation", "val_expr": lit(operation)},
            {"key": "arguments", "val_expr": record} if record is not None else
            {"key": "arguments_json", "val_expr": lit(cli.encode(args))},
        ]
        p["transducers"][0]["rules"][0]["emits"] = [emit]
        return p

    def test_cat_request_requires_exactly_one_argument_form(self):
        p = self.cat_program()
        emit = p["transducers"][0]["rules"][0]["emits"][0]
        emit["fields"].append({"key": "arguments", "val_expr": rec()})
        with self.assertRaises(ValueError):
            cli.simulate(p, [START])
        with self.assertRaises(ValueError):
            cli.simulate(self.cat_program(record=lit("not a record")), [START])

    def test_cat_cafe_observation_is_not_success(self):
        p = self.cat_program()
        trace = [
            self.trace[0],
            {"op": "claim", "id": "1.0", "binding": {"effect": "local", "scope": None,
                                                      "authorization": None}},
            {"op": "cat-observe", "run": None, "id": "1.0", "receipt": "simulation",
             "envelope_json": '{"operation":"calibrate.binary","status":"ok","data":{"score":0.125}}'},
        ]
        result = cli.simulate(p, trace)
        item = result["completed"][0]
        self.assertEqual(item["outcome"], "observed")
        self.assertFalse(item["result"]["data_projected"])
        self.assertEqual(item["result"]["envelope"], cli._evidence_ref(trace[2]["envelope_json"]))
        self.assertNotIn("envelope_json", item["result"])
        self.assertEqual(result["status"], "quiescent")
        self.assertEqual(result["state"]["successes"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, p)["run"]
            for rev, op in enumerate(trace):
                self.store(path, op, rev)
            shown = cli.show(path, "1.0")
            self.assertEqual(shown["result"]["envelope_json"], trace[2]["envelope_json"])
            self.assertEqual(cli.show(path, receipt_id=1)["operation"],
                             {**trace[2], "run": run})

    def test_cat_cafe_unknown_stays_claimed_until_abandoned(self):
        p = self.cat_program("jobs.submit", {"body": {}})
        claim = {"op": "claim", "id": "1.0", "binding": {
            "effect": "paid_or_compute", "scope": SCOPE, "authorization": "0" * 64}}
        observation = {"op": "cat-observe", "run": None, "id": "1.0", "receipt": "simulation",
                       "envelope_json": cli.encode({"operation": "jobs.submit",
                           "scope": {"workspace": "w", "project": "p"},
                           "status": "effect_unknown"})}
        trace = [self.trace[0], claim, observation]
        result = cli.simulate(p, trace)
        self.assertEqual(result["claimed"][0]["observations"][0]["result"]["status"],
                         "effect_unknown")
        self.assertEqual(result["status"], "awaiting_effects")
        self.assertFalse(result["ready"])
        for bad in (claim, {"op": "resolve", "run": None, "id": "1.0", "outcome": "succeeded",
                            "result": {}, "receipt": "forged"},
                    {**observation, "envelope_json": cli.encode({
                        "operation": "jobs.submit",
                        "scope": {"workspace": "w", "project": "other"}, "status": "ok"})},
                    {"op": "claim", "id": "1.0", "binding": {
                        "effect": "paid_or_compute", "scope": SCOPE, "authorization": None}},
                    {"op": "abandon", "run": None, "id": "1.0", "reason": "", "receipt": "r"}):
            with self.assertRaises(ValueError):
                cli.simulate(p, trace + [bad])
        abandoned = cli.simulate(p, trace + [{
            "op": "abandon", "run": None, "id": "1.0", "reason": "no durable job record found",
            "receipt": "jobs.list:empty"}])
        item = abandoned["completed"][0]
        self.assertEqual(item["outcome"], "unresolved")
        self.assertEqual(item["result"]["observations"][0]["result"]["status"],
                         "effect_unknown")
        self.assertEqual(abandoned["status"], "quiescent")
        self.assertEqual(abandoned["state"]["successes"], 0)
        with self.assertRaises(ValueError):
            cli.simulate(p, [self.trace[0], {"op": "abandon", "run": None, "id": "1.0",
                                             "reason": "never claimed", "receipt": "r"}])

    def test_cat_cafe_local_integration(self):
        self.assertTrue((CAT_DIR / "scripts/cat_cafe.py").is_file(),
                        "install CAT Cafe alongside Gamelan to run integration tests")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.cat_program())
            self.store(path, self.trace[0], 0)
            result = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertEqual(result["completed"][0]["outcome"], "observed")
            data = cli.show(path, "1.0")["result"]["data_exact"]["value"]
            self.assertEqual(data["counts"]["false_fail"], 1)
            self.assertEqual(result, cli.stored(path))
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, result["revision"], "1.0", CAT_DIR)

    def test_local_rejection_leaves_obligation_ready(self):
        duplicate = {"cases": [{"id": "a", "reference": "pass", "candidate": "pass"}] * 2}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.cat_program(args=duplicate))
            ready = self.store(path, self.trace[0], 0)
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertEqual(cli.stored(path), ready)

    def test_before_claim_binds_acquirer_and_interpreter_after_claim_keeps_raw_custody(self):
        with self.remote() as (path, remote):
            cli.initialize(path, self.cat_program())
            ready = cli.stored(path, START, 0)
            with patch.object(self.cat, "admit_observation", None), self.assertRaisesRegex(ValueError, "interpreter"):
                cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertEqual(cli.stored(path), ready)
            self.assertEqual(cli.receipts(path)["receipts"], [])

            native_acquire = self.cat.acquire
            def acquire(*args):
                self.cat.admit_observation = None
                return native_acquire(*args)

            with patch.object(self.cat, "admit_observation", wraps=self.cat.admit_observation) as interpret, \
                    patch.object(self.cat, "acquire", side_effect=acquire) as call:
                observed = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            call.assert_called_once()
            interpret.assert_called_once()
            self.assertEqual(observed["completed"][0]["result"]["status"], "ok")
            with patch.object(cli, "load_cat_cafe", side_effect=AssertionError("replay imported CAT Cafe")):
                self.assertEqual(cli.stored(path), observed)
            remote.assert_not_called()

        with self.remote() as (path, remote):
            cli.initialize(path, self.cat_program())
            cli.stored(path, START, 0)
            with patch.object(self.cat, "admit_observation", side_effect=ValueError("interpreter interruption")), \
                    patch.object(self.cat, "acquire", wraps=self.cat.acquire) as call:
                pending = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertEqual(pending["status"], "observation_retained")
            self.assertIn("interpreter interruption", pending["message"])
            receipt = cli.show(path, receipt_id=pending["receipt_id"])
            self.assertEqual(cli.external_json(receipt["operation"]["envelope_json"])["status"], "acquired")
            with patch.object(self.cat, "acquire", side_effect=AssertionError("repeated acquisition")):
                recovered = cli.assimilate(path, cat_module=self.cat)
            call.assert_called_once()
            self.assertEqual(recovered["completed"][0]["result"]["status"], "ok")
            remote.assert_not_called()

    def test_scope_dependent_preparation_diagnoses_only_the_bound_request(self):
        request = {"operation": "traces.search", "arguments": {"service_namespace": "retail"}}
        client = SimpleNamespace(url=SCOPE["origin"], workspace="w", project="p", store_id="b" * 32)
        fixed = self.cat.scope_of(client)
        with patch.object(self.cat.Client, "from_env", return_value=client):
            with self.assertRaisesRegex(ValueError, "unbound ambient scope") as unbound:
                cli.prepare_cat_cafe(self.cat, "run", "1.0", request, None, cat_scopes=[])
            self.assertNotIn("decline", str(unbound.exception))
            with self.assertRaisesRegex(ValueError, "decline"):
                cli.prepare_cat_cafe(self.cat, "run", "1.0", request, None, default_scope=fixed)
            client.store_id = ""
            _, _, binding = cli.prepare_cat_cafe(self.cat, "run", "1.0", request, None, cat_scopes=[])
            self.assertEqual(binding["scope"], SCOPE)

    def test_read_rejection_leaves_obligation_ready(self):
        with self.remote() as (path, remote):
            cli.initialize(path, self.cat_program("rules.preview", {"rule_id": "r", "body": {}}))
            ready = self.store(path, self.trace[0], 0)
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertEqual(cli.stored(path), ready)
            remote.assert_not_called()

    def test_failed_read_is_terminal(self):
        with self.remote(side_effect=self.cat.RemoteError("HTTP 503")) as (path, remote):
            cli.initialize(path, self.cat_program("traces.get", {"trace_id": "t"}))
            self.store(path, self.trace[0], 0)
            result = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertEqual(result["completed"][0]["result"]["status"], "failed")
            self.assertEqual(result["status"], "quiescent")
            remote.assert_called_once()

    def test_native_cat_cafe_effect_authorization_and_pending_job(self):
        args = {"body": {"trace_id": "t", "evaluator_template_id": "e"}}
        with self.remote(return_value={"id": "job-1", "status": "pending"}) as (path, remote):
            run = cli.initialize(path, self.cat_program("jobs.submit", args))["run"]
            ready = self.store(path, self.trace[0], 0)
            good = grant(run, "1.0", "jobs.submit", args)
            for bad in (None, {**good, "scope": {**SCOPE, "project": "wrong"}},
                        {**good, "arguments": {"body": {"trace_id": "wrong"}}},
                        {**good, "run": "another-run"}, {**good, "occurrence": "1.1"},
                        {k: v for k, v in good.items() if k != "run"}):
                with self.assertRaises(ValueError):
                    cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR, bad)
                self.assertEqual(cli.stored(path), ready)
                remote.assert_not_called()
            result = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR, good)
            remote.assert_called_once_with("POST", "/api/projects/p/eval-jobs", {},
                                           args["body"])
            item = result["completed"][0]
            self.assertEqual(item["binding"]["authorization"], cli.digest(good))
            self.assertEqual(item["result"]["status"], "pending")
            self.assertEqual(item["result"]["id"], "job-1")
            self.assertEqual(result["status"], "quiescent")
            self.assertFalse(result["state"]["done"])

    def test_grant_authorizes_one_occurrence_only(self):
        args = {"body": {"trace_id": "t", "evaluator_template_id": "e"}}
        p = self.cat_program("jobs.submit", args)
        emits = p["transducers"][0]["rules"][0]["emits"]
        second = copy.deepcopy(emits[0])
        second["fields"][1]["val_expr"] = lit("Research:second")
        emits.append(second)
        with self.remote(return_value={"id": "job-1", "status": "pending"}) as (path, remote):
            run = cli.initialize(path, p)["run"]
            self.store(path, self.trace[0], 0)
            first = grant(run, "1.0", "jobs.submit", args)
            view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR, first)
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, view["revision"], "1.1", CAT_DIR, first)
            self.assertEqual(remote.call_count, 1)

    def test_backfill_grant_names_native_effective_arguments(self):
        args = {"rule_id": "r", "body": {"from": "2026-01-01T00:00:00Z",
                                         "to": "2026-01-02T00:00:00Z", "limit": 5}}
        dates = {**args, "body": {"from": "2026-01-01", "to": "2026-01-02", "limit": 5}}
        with self.remote() as (path, remote):
            run = cli.initialize(path, self.cat_program("rules.backfill", dates))["run"]
            ready = self.store(path, self.trace[0], 0)
            effective = {**dates, "body": {**dates["body"], "dry_run": False}}
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                      grant(run, "1.0", "rules.backfill", effective))
            self.assertEqual(cli.stored(path), ready)
            self.assertEqual(cli.receipts(path)["receipts"], [])
            remote.assert_not_called()
        for store, status in (("a" * 32, "ok"), ("", "partial")):
            with self.subTest(store=store), self.remote(return_value={"complete": True, "incomplete": False}) as (path, remote):
                client = SimpleNamespace(url=SCOPE["origin"], workspace="w", project="p", store_id=store, request=remote)
                run = cli.initialize(path, self.cat_program("rules.backfill", args))["run"]
                self.store(path, self.trace[0], 0)
                approval = {**grant(run, "1.0", "rules.backfill", args), "scope": self.cat.scope_of(client)}
                with patch.object(self.cat.Client, "from_env", return_value=client):
                    with self.assertRaises(ValueError):
                        cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR, approval)
                    effective = {**args, "body": {**args["body"], "dry_run": False}}
                    result = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                                   {**approval, "arguments": effective})
                self.assertEqual(result["completed"][0]["result"]["status"], status)
                remote.assert_called_once()
                self.assertIs(remote.call_args.args[3]["dry_run"], False)

    def test_native_cat_cafe_ambiguous_effect_is_not_reissued(self):
        args = {"body": {"trace_id": "t"}}
        with self.remote(side_effect=self.cat.RemoteError("simulated connection loss")) as (path, remote):
            run = cli.initialize(path, self.cat_program("jobs.submit", args))["run"]
            self.store(path, self.trace[0], 0)
            good = grant(run, "1.0", "jobs.submit", args)
            result = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR, good)
            self.assertEqual(result["claimed"][0]["observations"][0]["result"]["status"],
                             "effect_unknown")
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, result["revision"], "1.0", CAT_DIR, good)
            remote.assert_called_once()
            self.assertEqual(cli.stored(path), result)

    def test_uninterpretable_effect_response_is_retained(self):
        args = {"body": {"trace_id": "t"}}
        with self.remote(return_value={"id": "job-777", "status": "queued"}) as (path, remote):
            run = cli.initialize(path, self.cat_program("jobs.submit", args))["run"]
            self.store(path, self.trace[0], 0)
            result = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                           grant(run, "1.0", "jobs.submit", args))
            observed = result["claimed"][0]["observations"][0]["result"]
            self.assertEqual(observed["status"], "effect_unknown")
            self.assertEqual(observed["id"], "job-777")
            remote.assert_called_once()

    def test_arguments_record_composes_a_job_poll(self):
        poll = rec(type=lit("Poll"), key=lit("Poll:job"), operation=lit("jobs.get"),
                   arguments=rec(job_id=field("id")),
                   scope={**field("scope"), "type_ann": "TMap"})
        status_is = lambda value: {"op": "Eq", "left": field("status"), "right": lit(value)}
        program = {
            "version": 1, "stimuli": ["Start"], "complete": "done",
            "routes": {"Submit": "Submitted", "Poll": "Polled"},
            "transducers": [{"name": "job", "slots": [
                {"name": "done", "initial": {"type": "Bool", "value": False}}], "rules": [
                {"on": "Start", "guard": lit(True), "updates": [], "emits": [
                    rec(type=lit("Submit"), key=lit("Submit:job"), operation=lit("jobs.submit"),
                        arguments=rec(body=rec(trace_id=lit("t"),
                                               evaluator_template_id=lit("e"))))]},
                {"on": "Submitted", "guard": status_is("pending"), "updates": [],
                 "emits": [poll]},
                {"on": "Polled", "guard": status_is("pending"), "updates": [],
                 "emits": [poll]},
                {"on": "Polled", "guard": status_is("unverified_measurement"),
                 "updates": [{"slot": "done", "expr": lit(True)}], "emits": []}]}]}
        job = 'job"1'  # quotes compose safely in a record
        responses = [{"id": job, "status": "pending"}, {"id": job, "status": "running"},
                     {"id": job, "status": "completed", "scores": [{"score": 1}]}]
        with self.remote(side_effect=responses) as (path, remote):
            run = cli.initialize(path, program)["run"]
            view = self.store(path, START, 0)
            body = {"trace_id": "t", "evaluator_template_id": "e"}
            view = cli.dispatch_cat_cafe(path, view["revision"], "1.0", CAT_DIR,
                                         grant(run, "1.0", "jobs.submit", {"body": body}))
            self.assertEqual(view["ready"][0]["request"]["scope"], SCOPE)
            other = {**SCOPE, "project": "other"}
            view = cli.stored(path, {"op": "admit-scope", "scope": other}, view["revision"])
            with patch.dict(os.environ, {"CAT_CAFE_PROJECT": "other"}):
                with self.assertRaises(ValueError):
                    cli.dispatch_cat_cafe(path, view["revision"], view["ready"][0]["id"], CAT_DIR)
            self.assertEqual(remote.call_count, 1)
            while view["ready"]:
                view = cli.dispatch_cat_cafe(path, view["revision"], view["ready"][0]["id"],
                                             CAT_DIR)
            self.assertEqual(view["status"], "complete")
            self.assertEqual([c.args[:2] for c in remote.call_args_list], [
                ("POST", "/api/projects/p/eval-jobs"),
                ("GET", "/api/projects/p/eval-jobs/job%221"),
                ("GET", "/api/projects/p/eval-jobs/job%221")])
            self.assertEqual(view, cli.stored(path))

    def test_invalid_successor_preserves_receipt_and_last_admitted_state(self):
        p = copy.deepcopy(self.program)
        p["transducers"][0]["rules"][1]["updates"][1]["expr"] = lit(42)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, p)
            for rev, op in enumerate(self.trace[:3]):
                view = self.store(path, op, rev)
            before = view["state"]
            result = self.store(path, self.trace[3], 3)
            self.assertEqual(result["status"], "faulted")
            self.assertEqual(result["state"], before)
            self.assertEqual(result["completed"][0]["result"], self.trace[3]["result"])
            self.assertFalse(result["completed"][0]["folded"])
            self.assertEqual(result, cli.stored(path))
            original_fold = cli._MachineState._fold

            def forbid(machine, tag, data, **kwargs):
                if tag == "ResearchResult":
                    self.fail("replay attempted a rejected result transition")
                return original_fold(machine, tag, data, **kwargs)

            with patch.object(cli._MachineState, "_fold", forbid):
                self.assertEqual(cli.stored(path), result)

    def test_receipt_is_committed_before_candidate_and_resumes_after_interruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            for rev, op in enumerate(self.trace[:3]):
                self.store(path, op, rev)
            receipt = {**self.trace[3], "run": run}
            original_fold = cli._MachineState._fold

            def interrupt(machine, tag, data, **kwargs):
                if tag == "ResearchResult":
                    with contextlib.closing(sqlite3.connect(path)) as reader:
                        self.assertEqual(reader.execute("SELECT COUNT(*) FROM receipts").fetchone()[0], 1)
                    raise KeyboardInterrupt()
                return original_fold(machine, tag, data, **kwargs)

            with patch.object(cli._MachineState, "_fold", interrupt):
                with self.assertRaises(KeyboardInterrupt):
                    cli.stored(path, receipt, 3)
            pending = cli.stored(path)
            self.assertEqual(pending["status"], "observation_pending")
            self.assertEqual(pending["revision"], 3)
            self.assertEqual(pending["unassimilated"][0]["operation"], receipt)
            with self.assertRaises(ValueError):
                cli.stored(path, START, 3)
            result = cli.assimilate(path)
            self.assertEqual(result["revision"], 4)
            self.assertEqual(result["unassimilated"], [])
            self.assertEqual(result["completed"][0]["result"], receipt["result"])
            self.assertEqual(result, cli.stored(path))

    def test_retention_without_evaluation_after_interruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            for rev, op in enumerate(self.trace[:3]):
                self.store(path, op, rev)
            with contextlib.closing(cli.open_run(path)) as db:
                receipt_id = cli.stage(db, {**self.trace[3], "run": run}, 3)
            with self.assertRaises(ValueError):
                cli.assimilate(path, "wrong receipt", receipt_id + 1)
            result = cli.assimilate(path, "candidate exceeded the host resource budget", receipt_id)
            self.assertEqual(result["status"], "faulted")
            self.assertEqual(result["state"], {"successes": 0, "done": False})
            self.assertFalse(result["completed"][0]["folded"])
            self.assertEqual(result["unassimilated"], [])
            self.assertEqual(result, cli.stored(path))

    def test_concurrent_receipts_are_retained_before_assimilation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            for rev, op in enumerate(self.trace[:3]):
                self.store(path, op, rev)
            with contextlib.closing(cli.open_run(path)) as db:
                first = cli.stage(db, {**self.trace[3], "run": run}, 3)
                second = cli.stage(db, {**self.trace[4], "run": run}, 3)
            view = cli.stored(path)
            self.assertEqual([x["id"] for x in view["unassimilated"]], [first, second])
            result = cli.assimilate(path)
            self.assertEqual(result["state"], {"successes": 2, "done": True})
            self.assertEqual(result["status"], "complete")
            self.assertEqual(result, cli.stored(path))

    def test_cross_run_receipt_rejected_and_late_evidence_retained(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.sqlite", Path(tmp) / "b.sqlite"
            run_a = cli.initialize(a, self.program)["run"]
            cli.initialize(b, self.program)
            for path in (a, b):
                for rev, op in enumerate(self.trace[:3]):
                    self.store(path, op, rev)
            receipt = {**self.trace[3], "run": run_a}
            with self.assertRaises(ValueError):
                cli.stored(b, receipt, 3)
            self.assertEqual(cli.stored(b)["revision"], 3)
            abandoned = cli.stored(a, {"op": "abandon", "run": run_a, "id": "1.1",
                                       "reason": "outcome unknown", "receipt": "caller"}, 3)
            late = cli.stored(a, receipt, 4)
            self.assertEqual(late["state"], abandoned["state"])
            item = late["completed"][0]
            self.assertEqual(item["outcome"], "unresolved")
            self.assertEqual(item["late_observations"][0]["result"], receipt["result"])
            self.assertEqual(item["late_observations"][0]["class"], "after_abandonment")
            self.assertEqual(late["late_evidence"], [{"id": "1.1", "class": "after_abandonment",
                                                      "revision": 5, "requires_review": True,
                                                      "outcome": "succeeded",
                                                      "receipt": receipt["receipt"]}])
            self.assertEqual(late["status"], "disputed")
            self.assertEqual(late, cli.stored(a))

    def test_remote_scope_is_bound_across_occurrences(self):
        p = self.cat_program("traces.get", {"trace_id": "t"})
        emits = p["transducers"][0]["rules"][0]["emits"]
        second = copy.deepcopy(emits[0])
        second["fields"][1]["val_expr"] = lit("Research:second")
        other = {**SCOPE, "project": "different"}
        third = copy.deepcopy(second)
        third["fields"][1]["val_expr"] = lit("Research:third")
        third["fields"].append({"key": "scope", "val_expr": rec(**{k: lit(v) for k, v in other.items()})})
        emits.extend([second, third])
        with self.remote(return_value={"trace_id": "t"}) as (path, remote):
            cli.initialize(path, p)
            view = self.store(path, START, 0)
            # Neither ordering of the first remote claim may choose the
            # default in a batch with explicitly scoped work.
            with self.assertRaisesRegex(ValueError, "admit the default"):
                cli.dispatch_cat_cafe(path, view["revision"], "1.0", CAT_DIR)
            with patch.dict(os.environ, {"CAT_CAFE_PROJECT": "different"}):
                with self.assertRaisesRegex(ValueError, "admit the default"):
                    cli.dispatch_cat_cafe(path, view["revision"], "1.2", CAT_DIR)
            remote.assert_not_called()
            view = cli.stored(path, {"op": "admit-scope", "scope": SCOPE}, view["revision"])
            view = cli.dispatch_cat_cafe(path, view["revision"], "1.0", CAT_DIR)
            self.assertEqual(view["cat_scopes"], [SCOPE])
            with patch.dict(os.environ, {"CAT_CAFE_PROJECT": "different"}):
                with self.assertRaises(ValueError):
                    cli.dispatch_cat_cafe(path, view["revision"], "1.1", CAT_DIR)
            self.assertEqual(remote.call_count, 1)
            self.assertEqual(view, cli.stored(path))
            # A second project is admitted deliberately, never by ambient drift.
            view = cli.stored(path, {"op": "admit-scope", "scope": other}, view["revision"])
            with self.assertRaises(ValueError):
                cli.stored(path, {"op": "admit-scope", "scope": other}, view["revision"])
            with patch.dict(os.environ, {"CAT_CAFE_PROJECT": "different"}):
                with self.assertRaises(ValueError):
                    cli.dispatch_cat_cafe(path, view["revision"], "1.1", CAT_DIR)
                view = cli.dispatch_cat_cafe(path, view["revision"], "1.2", CAT_DIR)
            self.assertEqual(view["cat_scopes"], [SCOPE, other])
            self.assertEqual(view["completed"][1]["binding"]["scope"], other)
            self.assertEqual(view["completed"][1]["result"]["scope"], other)
            self.assertEqual(remote.call_count, 2)

    def test_view_summarizes_evidence_and_show_returns_it(self):
        p = self.cat_program("traces.get", {"trace_id": "t"})
        emits = p["transducers"][0]["rules"][0]["emits"]
        second = copy.deepcopy(emits[0])
        second["fields"][1]["val_expr"] = lit("Research:second")
        emits.append(second)
        payload = cli.encode({"trace_id": "t", "spans": ["x" * 100] * 2000}).encode()
        class OkResponse(io.BytesIO):
            status = 200
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, ENV, clear=True), \
                patch.object(cli, "load_cat_cafe", return_value=self.cat), \
                patch("urllib.request.OpenerDirector.open",
                      side_effect=lambda *a, **k: OkResponse(payload)):
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, p)
            view = self.store(path, START, 0)
            for oid in ("1.0", "1.1"):
                view = cli.dispatch_cat_cafe(path, view["revision"], oid, CAT_DIR)
            # Two ~200 KB responses; the view stays a small fraction of one.
            self.assertLess(len(cli.encode(view)), len(payload) // 20)
            summary = view["completed"][0]["result"]
            self.assertEqual(summary["status"], "ok")
            self.assertEqual(summary["capture"]["sha256"], hashlib.sha256(payload).hexdigest())
            self.assertNotIn("data", summary)
            shown = cli.show(path, "1.0")
            envelope = cli.external_json(shown["result"]["envelope_json"])
            self.assertEqual(base64.b64decode(envelope["capture"]["body"]), payload)
            self.assertEqual(shown["result"]["data_exact"]["value"], cli.decode(payload))
            self.assertNotIn("data", shown["result"])
            self.assertEqual(shown["result"]["data_exact"]["numbers"], [])
            self.assertEqual(cli._evidence_ref(shown["result"]["envelope_json"]), summary["envelope"])
            out = Path(tmp) / "evidence.json"
            with contextlib.redirect_stdout(io.StringIO()) as printed:
                self.assertEqual(cli.main(["show", str(path), "--id", "1.0", "--out", str(out)]), 0)
            self.assertEqual(cli.decode(printed.getvalue())["path"], str(out.absolute()))
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            self.assertEqual(cli.decode(out.read_text()), shown)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["show", str(path), "--id", "1.0", "--out", str(out)]), 1)

    def test_pending_receipts_are_summarized(self):
        p = self.cat_program()
        claim = {"op": "claim", "id": "1.0", "binding": {"effect": "local", "scope": None,
                                                          "authorization": None}}
        envelope_json = cli.encode({"operation": "calibrate.binary", "status": "ok", "data": {}})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, p)["run"]
            self.store(path, START, 0)
            self.store(path, claim, 1)
            observation = {"op": "cat-observe", "run": run, "id": "1.0", "receipt": "r",
                           "envelope_json": envelope_json}
            with contextlib.closing(cli.open_run(path)) as db:
                receipt_id = cli.stage(db, observation, 2)
            pending = cli.stored(path)["unassimilated"][0]["operation"]
            self.assertNotIn("envelope_json", pending)
            self.assertEqual(pending["envelope"], cli._evidence_ref(envelope_json))
            self.assertEqual(cli.show(path, receipt_id=receipt_id)["operation"], observation)

    def test_late_evidence_blocks_new_work_until_explicit_affirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            # Leave one ready occurrence after a prior result was folded.
            for rev, op in enumerate([START, self.trace[1], self.trace[4]]):
                view = self.store(path, op, rev)
            self.assertEqual([i["id"] for i in view["ready"]], ["1.1"])
            old = {**self.trace[4], "run": run}
            with self.assertRaises(ValueError):
                cli.stored(path, old, view["revision"])
            # A different receipt with the same outcome/data is still
            # distinguishable to the program, which can read receipt.
            view = cli.stored(path, {**old, "receipt": "new provenance"}, view["revision"])
            self.assertEqual(view["status"], "disputed")
            self.assertEqual(view["ready"], [])
            self.assertEqual([i["id"] for i in view["blocked"]], ["1.1"])
            self.assertEqual(view["late_evidence"][0]["class"], "additional")
            for operation in (START, {"op": "claim", "id": "1.1"},
                              {"op": "admit-scope", "scope": SCOPE},
                              {"op": "decline", "run": run, "id": "1.1",
                               "reason": "decision under dispute", "receipt": "caller"}):
                with self.assertRaises(ValueError):
                    cli.stored(path, operation, view["revision"])
            affirmation = {"op": "affirm", "run": run, "late_revisions": view["disputes"],
                           "reason": "adjudication establishes unchanged continuation",
                           "receipt": "adjudication-record"}
            with self.assertRaises(ValueError):
                cli.stored(path, {**affirmation, "late_revisions": [999]}, view["revision"])
            view = cli.stored(path, affirmation, view["revision"])
            self.assertFalse(view["disputes"])
            self.assertEqual([i["id"] for i in view["ready"]], ["1.1"])
            view = cli.stored(path, self.trace[2], view["revision"])
            # A new distinct receipt reestablishes the barrier.
            view = cli.stored(path, {**old, "outcome": "failed", "receipt": "contrary"},
                              view["revision"])
            self.assertEqual(view["status"], "disputed")
            self.assertEqual([i["id"] for i in view["claimed"]], ["1.1"])
            # Already claimed work may return, but not release the barrier.
            view = self.store(path, self.trace[3], view["revision"])
            self.assertEqual(view["state"], {"successes": 2, "done": True})
            self.assertEqual(view["status"], "disputed")
            self.assertEqual(view, cli.stored(path))

    def test_disputed_premise_blocks_its_emitted_effect(self):
        p = copy.deepcopy(self.program)
        p["transducers"][0]["rules"][0]["emits"] = p["transducers"][0]["rules"][0]["emits"][:1]
        p["routes"]["Publish"] = "Published"
        p["transducers"][0]["rules"][1]["emits"] = [
            rec(type=lit("Publish"), key=lit("Publish:evaluator"),
                operation=lit("evaluators.publish"), arguments=rec(body=rec(name=lit("candidate"))))]
        with self.remote(return_value={"id": "published"}) as (path, remote):
            run = cli.initialize(path, p)["run"]
            for rev, operation in enumerate([START, self.trace[1], self.trace[4]]):
                view = self.store(path, operation, rev)
            successor = view["ready"][0]["id"]
            self.assertEqual(view["ready"][0]["request"]["operation"], "evaluators.publish")
            late = {**self.trace[4], "run": run, "outcome": "failed", "receipt": "contrary"}
            view = cli.stored(path, late, view["revision"])
            self.assertEqual(view["status"], "disputed")
            self.assertEqual([x["id"] for x in view["blocked"]], [successor])
            grant_ = grant(run, successor, "evaluators.publish", {"body": {"name": "candidate"}})
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, view["revision"], successor, CAT_DIR, grant_)
            remote.assert_not_called()
            self.assertEqual(cli.stored(path), view)

    def test_raw_receipt_recovery_does_not_require_replay_or_kernel(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            for rev, op in enumerate(self.trace[:3]):
                self.store(path, op, rev)
            operation = {**self.trace[3], "run": run}
            with contextlib.closing(cli.open_run(path)) as db:
                receipt_id = cli.stage(db, operation, 3)
            with patch.object(cli, "_kernel", side_effect=AssertionError("no kernel")):
                self.assertEqual(cli.show(path, receipt_id=receipt_id)["operation"], operation)
                self.assertEqual(cli.receipts(path)["receipts"], [
                    {"id": receipt_id, "digest": cli.digest(operation), "revision": None}])
            with contextlib.closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE journal SET successor='wrong'")
            self.assertEqual(cli.show(path, receipt_id=receipt_id)["operation"], operation)
            with self.assertRaises(ValueError):
                cli.stored(path)
            with contextlib.closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE receipts SET body='{}' WHERE id=?", (receipt_id,))
            with self.assertRaisesRegex(ValueError, "receipt body digest mismatch"):
                cli.show(path, receipt_id=receipt_id)

    def test_different_captures_are_not_equivalent_despite_equal_data_digest(self):
        p = self.cat_program("traces.get", {"trace_id": "t"})
        claim = {"op": "claim", "id": "1.0", "binding": {
            "effect": "read", "scope": SCOPE, "authorization": None}}
        def observe(code):
            return {"op": "cat-observe", "run": None, "id": "1.0",
                    "receipt": str(code), "envelope_json": cli.encode({
                        "operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                        "status": "failed", "capture": {"http_status": code}})}
        view = cli.simulate(p, [START, claim, observe(404), observe(503)])
        self.assertEqual(view["status"], "disputed")
        self.assertEqual(view["late_evidence"][0]["class"], "additional")
        self.assertEqual(view["disputes"], [4])

    def test_retention_reason_is_kept_for_late_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            for rev, op in enumerate(self.trace[:3]):
                self.store(path, op, rev)
            cli.stored(path, {"op": "abandon", "run": run, "id": "1.1",
                              "reason": "outcome unknown", "receipt": "caller"}, 3)
            with contextlib.closing(cli.open_run(path)) as db:
                receipt_id = cli.stage(db, {**self.trace[3], "run": run}, 4)
            view = cli.assimilate(path, "result exceeds review budget", receipt_id)
            late = view["completed"][0]["late_observations"][0]
            self.assertEqual(late["retained"], "result exceeds review budget")
            self.assertEqual(late["class"], "after_abandonment")
            self.assertEqual(view, cli.stored(path))

    def test_established_non_execution_is_terminal(self):
        args = {"body": {"trace_id": "t"}}
        for response, status in (
                ({"side_effect": self.cat.NotSent("connection refused")}, "rejected"),
                ({"return_value": self.cat.Capture(b'{"detail":"denied"}', True, 401)}, "effect_unknown"),
                ({"return_value": self.cat.Capture(b"upstream", True, 503)}, "effect_unknown")):
            with self.remote(**response) as (path, remote):
                run = cli.initialize(path, self.cat_program("jobs.submit", args))["run"]
                self.store(path, START, 0)
                view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                             grant(run, "1.0", "jobs.submit", args))
                if status == "rejected":
                    self.assertEqual(view["completed"][0]["result"]["status"], "rejected")
                    self.assertEqual(view["status"], "quiescent")
                else:
                    self.assertEqual(view["claimed"][0]["observations"][0]["result"]["status"],
                                     status)
                    self.assertEqual(view["claimed"][0]["observations"][0]["result"]
                                     ["capture"]["http_status"], response["return_value"].http_status)
                remote.assert_called_once()

    def test_measurement_revision_mismatch_is_retained_not_success(self):
        args = {"body":{"trace_id":"t", "evaluator_template_id":"e"},
                "expected_revision_id":"v1"}
        with self.remote(return_value={"id":"job-1", "status":"pending",
                                       "revision_id":"v2"}) as (path, remote):
            run = cli.initialize(path, self.cat_program("jobs.submit", args))["run"]
            self.store(path, START, 0)
            view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                         grant(run, "1.0", "jobs.submit", args))
            self.assertEqual(view["completed"][0]["result"]["status"], "measurement_mismatch")
            self.assertEqual(view["completed"][0]["result"]["revision_id"], "v2")
            self.assertEqual(view["status"], "quiescent")
            self.assertEqual(view["state"]["successes"], 0)
            self.assertEqual(remote.call_count, 1)

    def test_malformed_configuration_is_rejected_before_claim(self):
        args = {"body": {"trace_id": "t"}}
        for env in ({"CAT_CAFE_TOKEN": "secret\r\n"},
                    {"CAT_CAFE_URL": "https://example.invalid:bad"}):
            with self.remote() as (path, remote), patch.dict(os.environ, env):
                run = cli.initialize(path, self.cat_program("jobs.submit", args))["run"]
                ready = self.store(path, START, 0)
                with self.assertRaises(ValueError):
                    cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                          grant(run, "1.0", "jobs.submit", args))
                self.assertEqual(cli.stored(path), ready)
                remote.assert_not_called()

    def test_oversize_cat_effect_rejected_before_claim(self):
        args = {"body": {"trace_id": "a" * 30}}
        with self.remote(return_value={}) as (path, remote):
            run = cli.initialize(path, self.cat_program("jobs.submit", args))["run"]
            ready = self.store(path, START, 0)
            with patch.object(self.cat, "MAX_BYTES", 16):
                with self.assertRaises(ValueError):
                    cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                          grant(run, "1.0", "jobs.submit", args))
            remote.assert_not_called()
            self.assertEqual(ready, cli.stored(path))

    def two_reads(self):
        p = self.cat_program("traces.get", {"trace_id": "t"})
        emits = p["transducers"][0]["rules"][0]["emits"]
        second = copy.deepcopy(emits[0])
        second["fields"][1]["val_expr"] = lit("Research:second")
        emits.append(second)
        return p

    def test_admitting_a_scope_does_not_strand_earlier_requests(self):
        with self.remote(return_value={"trace_id": "t"}) as (path, remote):
            cli.initialize(path, self.two_reads())
            view = self.store(path, START, 0)
            view = cli.dispatch_cat_cafe(path, view["revision"], "1.0", CAT_DIR)
            other = {**SCOPE, "project": "other"}
            view = cli.stored(path, {"op": "admit-scope", "scope": other}, view["revision"])
            # The scope-less request still targets the first admitted scope:
            # not the environment's choice, and not stranded.
            with patch.dict(os.environ, {"CAT_CAFE_PROJECT": "other"}):
                with self.assertRaisesRegex(ValueError, "first admitted scope"):
                    cli.dispatch_cat_cafe(path, view["revision"], "1.1", CAT_DIR)
            view = cli.dispatch_cat_cafe(path, view["revision"], "1.1", CAT_DIR)
            self.assertEqual(view["completed"][1]["binding"]["scope"], SCOPE)
            self.assertEqual((view["status"], view["ready"]), ("quiescent", []))
            self.assertEqual(remote.call_count, 2)

    def test_decline_closes_work_that_will_never_be_realized(self):
        duplicate = {"cases": [{"id": "a", "reference": "pass", "candidate": "pass"}] * 2}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.cat_program(args=duplicate))["run"]
            self.store(path, START, 0)
            with self.assertRaisesRegex(ValueError, "decline the occurrence"):
                cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            decline = {"op": "decline", "run": run, "id": "1.0",
                       "reason": "calibration cases are not unique", "receipt": "plan rejection"}
            for bad in ({**decline, "reason": ""}, {**decline, "id": "9.9"}):
                with self.assertRaises(ValueError):
                    cli.stored(path, bad, 1)
            view = cli.stored(path, decline, 1)
            item = view["completed"][0]
            self.assertEqual((item["outcome"], item["result"]),
                             ("declined", {"reason": decline["reason"]}))
            self.assertNotIn("binding", item)
            self.assertEqual(view["status"], "quiescent")
            for late in ({**decline, "receipt": "again"},
                         {"op": "cat-observe", "run": run, "id": "1.0", "receipt": "late",
                          "envelope_json": cli.encode({"operation": "calibrate.binary",
                                                       "status": "ok", "data": {}})}):
                with self.assertRaises(ValueError):
                    cli.stored(path, late, view["revision"])
            self.assertEqual(view, cli.stored(path))
        # Ordinary reasoning work can be declined without a claim, and a
        # claimed occurrence cannot be declined.
        result = cli.simulate(self.program, [START, self.trace[1], {
            "op": "decline", "run": None, "id": "1.1", "reason": "out of scope",
            "receipt": "caller"}])
        self.assertEqual(result["completed"][0]["outcome"], "declined")
        with self.assertRaises(ValueError):
            cli.simulate(self.program, [START, self.trace[1], {
                "op": "decline", "run": None, "id": "1.0", "reason": "late", "receipt": "c"}])

    def test_pending_decline_serializes_decisions_without_blocking_receipt_custody(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            self.store(path, START, 0)
            first = {"op":"decline", "run":run, "id":"1.0",
                     "reason":"out of scope", "receipt":"decision a"}
            other = {**first, "id":"1.1", "receipt":"decision b"}
            with contextlib.closing(cli.open_run(path)) as db:
                seq = cli.stage(db, first, 1)
                # A competing decision, including one for another occurrence,
                # cannot be staged against a predecessor it will not consume.
                for competing in ({**first, "receipt":"competing decision"}, other):
                    with self.assertRaisesRegex(ValueError, "before decisions"):
                        cli.stage(db, competing, 1)
            self.assertEqual(cli.receipts(path)["receipts"], [
                {"id":seq, "digest":cli.digest(first), "revision":None}])
            view = cli.assimilate(path)
            self.assertEqual([i["id"] for i in view["ready"]], ["1.1"])
            view = cli.stored(path, other, view["revision"])
            self.assertEqual([i["outcome"] for i in view["completed"]], ["declined", "declined"])
            self.assertEqual(view["unassimilated"], [])
            self.assertEqual(view, cli.stored(path))

    def test_decline_can_be_followed_by_already_claimed_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            self.store(path, START, 0)
            self.store(path, self.trace[1], 1)
            decline = {"op":"decline", "run":run, "id":"1.1",
                       "reason":"out of scope", "receipt":"decision"}
            with contextlib.closing(cli.open_run(path)) as db:
                cli.stage(db, decline, 2)
                cli.stage(db, {**self.trace[4], "run":run}, 2)
            view = cli.assimilate(path)
            self.assertEqual([i["outcome"] for i in view["completed"]], ["declined", "succeeded"])
            self.assertEqual(view["unassimilated"], [])
            self.assertEqual(view, cli.stored(path))

    def test_local_operation_naming_a_scope_can_be_declined(self):
        p = self.cat_program("datasets.fingerprint", record=rec(
            examples={"op": "Lit", "value": {"type": "List", "value": []}}))
        p["transducers"][0]["rules"][0]["emits"][0]["fields"].append(
            {"key": "scope", "val_expr": rec(**{k: lit(v) for k, v in SCOPE.items()})})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, p)["run"]
            self.store(path, START, 0)
            with self.assertRaisesRegex(ValueError, "decline the occurrence"):
                cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            view = cli.stored(path, {"op": "decline", "run": run, "id": "1.0",
                                     "reason": "local operation names a remote scope",
                                     "receipt": "dispatch rejection"}, 1)
            self.assertEqual(view["completed"][0]["outcome"], "declined")

    def test_native_measurement_projection_composes_actual_paired_request(self):
        # The only bridge is the native VM: no Python-side conversion of
        # the returned score or manual construction of the comparison.
        def get(map_, key, kind):
            return {"op":"MGet", "map":map_, "key":lit(key), "type_ann":kind}
        metric = get(get({**field("measurement_projection"), "type_ann":"TMap"},
                         "metrics", "TMap"), "m", "TMap")
        numeric = {"op":"Eq", "left":get(metric, "status", "TStr"), "right":lit("numeric")}
        text = get(get(metric, "value", "TMap"), "text", "TStr")
        measured = lambda score: rec(status=lit("observed"), measurement_id=lit("attested-m-v1"),
                                     score=score)
        cases = {"op":"LAppend", "list":{"op":"Lit", "value":{"type":"List", "value":[]}},
                 "item":rec(id=lit("case-1"), baseline=measured(lit("0.5")),
                            candidate=measured(text))}
        program = {
            "version":1, "stimuli":["Start"], "complete":"done",
            "routes":{"Poll":"Polled", "Compare":"Compared"},
            "transducers":[{"name":"measure", "slots":[
                {"name":"done","initial":{"type":"Bool","value":False}}], "rules":[
                {"on":"Start","guard":lit(True),"updates":[],"emits":[
                    rec(type=lit("Poll"), key=lit("Poll:job"), operation=lit("jobs.get"),
                        arguments=rec(job_id=lit("j"), expected_revision_id=lit("r1")))]},
                {"on":"Polled","guard":numeric,"updates":[],"emits":[
                    rec(type=lit("Compare"), key=lit("Compare:case"), operation=lit("compare.paired"),
                        arguments=rec(measurement_id=lit("attested-m-v1"), direction=lit("higher"),
                                      cases=cases))]},
                {"on":"Compared","guard":{"op":"Eq","left":field("status"),"right":lit("ok")},
                 "updates":[{"slot":"done","expr":lit(True)}],"emits":[]}]}]}
        for token, extra, expected in [
                (b'1', b'', "1"),
                (b'0.850', b'', "0.850"),
                (b'1', b',{"metric_name":"n","score_type":"continuous","score":1e-07}', "1"),
                (b'"0.850"', b'', None),
                (b'true', b'', None)]:
            raw = (b'{"id":"j","status":"completed","revision_id":"r1","scores":['
                   b'{"metric_name":"m","score_type":"continuous","score":' + token +
                   b'}' + extra + b']}')
            class OkResponse(io.BytesIO):
                status = 200
            with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, ENV, clear=True), \
                    patch.object(cli, "load_cat_cafe", return_value=self.cat), \
                    patch("urllib.request.OpenerDirector.open",
                          side_effect=lambda *a, **k: OkResponse(raw)):
                path = Path(tmp) / "run.sqlite"
                cli.initialize(path, program)
                self.store(path, START, 0)
                view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
                result = cli.show(path, "1.0")["result"]
                projection = result["measurement_projection"]
                self.assertEqual(projection["source"], "capture")
                self.assertEqual(projection["capture_sha256"], hashlib.sha256(raw).hexdigest())
                self.assertTrue(result["capture_verified"])
                if expected is None:
                    self.assertEqual(projection["metrics"]["m"]["status"], "invalid")
                    self.assertEqual(view["status"], "quiescent")
                    self.assertFalse(view["ready"])
                else:
                    self.assertEqual(projection["metrics"]["m"]["value"], {"kind":"decimal","text":expected})
                    if extra:
                        self.assertEqual(projection["metrics"]["n"]["value"]["text"], "1e-07")
                    self.assertEqual(len(view["ready"]), 1)
                    request = view["ready"][0]
                    self.assertEqual(request["request"]["arguments"]["cases"][0]["candidate"]["score"],
                                     expected)
                    view = cli.dispatch_cat_cafe(path, view["revision"], request["id"], CAT_DIR)
                    self.assertEqual(view["status"], "complete")
                    compared = cli.show(path, request["id"])["result"]["data_exact"]["value"]
                    self.assertEqual(compared["counts"]["better"], 1)
                self.assertEqual(view, cli.stored(path))

    def test_bad_capture_is_retained_without_positive_measurement_projection(self):
        p = self.cat_program("jobs.get", {"job_id":"j"})
        claim = {"op":"claim", "id":"1.0", "binding":{
            "effect":"read", "scope":SCOPE, "authorization":None}}
        raw = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"binary","score":1}]}'
        data = cli.external_json(raw)
        capture = self.cat.Capture(raw, True, 200).evidence()
        for bad_capture, bad_data in (({**capture, "sha256":"0"*64}, data),
                                      ({**capture, "bytes":1}, data),
                                      (capture, {**data, "scores":[{**data["scores"][0], "score":True}]})):
            envelope = {"operation":"jobs.get", "scope":{"workspace":"w","project":"p"},
                        "status":"unverified_measurement", "data":bad_data, "capture":bad_capture}
            observation = {"op":"cat-observe", "run":None, "id":"1.0", "receipt":"manual",
                           "envelope_json":cli.encode(envelope)}
            view = cli.simulate(p, [START, claim, observation])
            result = view["completed"][0]["result"]
            self.assertEqual(result["status"], "failed")
            self.assertFalse(result["capture_verified"])
            self.assertFalse(result["data_projected"])
            self.assertNotIn("measurement_projection", result)
            self.assertEqual(result["envelope"], cli._evidence_ref(observation["envelope_json"]))

    def test_late_unknown_evidence_after_abandonment_requires_review(self):
        p = self.cat_program("jobs.submit", {"body": {}})
        claim = {"op": "claim", "id": "1.0", "binding": {
            "effect": "paid_or_compute", "scope": SCOPE, "authorization": "0" * 64}}
        def envelope(status, receipt):
            return {"op": "cat-observe", "run": None, "id": "1.0", "receipt": receipt,
                    "envelope_json": cli.encode({"operation": "jobs.submit",
                        "scope": {"workspace": "w", "project": "p"}, "status": status,
                        **({"data": {"id": "job-1", "status": "pending"}}
                           if status == "pending" else {})})}
        abandoned = [START, claim, envelope("effect_unknown", "first"),
                     {"op": "abandon", "run": None, "id": "1.0", "reason": "unknown",
                      "receipt": "caller"}]
        recovered = envelope("effect_unknown", "job identity recovered")
        decoded = cli.external_json(recovered["envelope_json"])
        decoded["data"] = {"id":"job-777", "status":"queued"}
        recovered["envelope_json"] = cli.encode(decoded)
        view = cli.simulate(p, abandoned + [recovered])
        self.assertEqual(view["status"], "disputed")
        self.assertTrue(view["late_evidence"][0]["requires_review"])
        self.assertEqual(view["completed"][0]["late_observations"][0]["result"]["id"], "job-777")
        self.assertEqual(cli.simulate(p, abandoned + [envelope("effect_unknown", "second")])["status"],
                         "disputed")
        view = cli.simulate(p, abandoned + [envelope("pending", "job found")])
        self.assertEqual(view["status"], "disputed")

    def test_fractional_attribute_does_not_hide_the_trace_structure(self):
        program = {
            "version": 1, "stimuli": ["Start"], "complete": "done",
            "routes": {"Read": "Read_", "Review": "Reviewed"},
            "transducers": [{"name": "trace", "slots": [
                {"name": "done", "initial": {"type": "Bool", "value": False}}], "rules": [
                {"on": "Start", "guard": lit(True), "updates": [], "emits": [
                    rec(type=lit("Read"), key=lit("Read:trace"), operation=lit("traces.get"),
                        arguments=rec(trace_id=lit("t")))]},
                {"on": "Read_", "guard": lit(True), "updates": [], "emits": [
                    rec(type=lit("Review"), key=lit("Review:trace"), objective=lit("walk"),
                        input={**field("data_exact"), "type_ann": "TMap"})]}]}]}
        raw = (b'{"trace_id":"t","total_nodes":1,"all_nodes":[{"id":"n1","children":["n2"],'
               b'"status_message":null,"raw_attributes":{"gen_ai.request.temperature":0.70,'
               b'"gen_ai.request.model":"m"}}]}')
        class OkResponse(io.BytesIO):
            status = 200
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, ENV, clear=True), \
                patch.object(cli, "load_cat_cafe", return_value=self.cat), \
                patch("urllib.request.OpenerDirector.open",
                      side_effect=lambda *a, **k: OkResponse(raw)):
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, program)
            view = self.store(path, START, 0)
            view = cli.dispatch_cat_cafe(path, view["revision"], "1.0", CAT_DIR)
            summary = view["completed"][0]["result"]
            self.assertFalse(summary["data_projected"])
            exact = view["ready"][0]["request"]["input"]  # what the program received
            self.assertEqual(summary["data_exact"],
                             {"source":"capture","numbers":1,"sha256":cli.digest(exact)})
            node = exact["value"]["all_nodes"][0]
            self.assertEqual((node["id"], node["children"]), ("n1", ["n2"]))
            self.assertIsNone(node["raw_attributes"]["gen_ai.request.temperature"])
            self.assertEqual(node["raw_attributes"]["gen_ai.request.model"], "m")
            # Original nulls are not numbers; numbers keep the server's digits.
            self.assertIsNone(node["status_message"])
            self.assertEqual(exact["numbers"], [{
                "path": ["all_nodes", 0, "raw_attributes", "gen_ai.request.temperature"],
                "text": "0.70"}])
        # The identical VM program also sees the identical shape when all
        # numbers are native integers.
        integer_raw = raw.replace(b'0.70', b'0')
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, ENV, clear=True), \
                patch.object(cli, "load_cat_cafe", return_value=self.cat), \
                patch("urllib.request.OpenerDirector.open",
                      side_effect=lambda *a, **k: OkResponse(integer_raw)):
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, program)
            self.store(path, START, 0)
            view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertTrue(view["completed"][0]["result"]["data_projected"])
            exact = view["ready"][0]["request"]["input"]
            self.assertEqual(exact["numbers"], [])
            self.assertEqual(exact["value"]["all_nodes"][0]["raw_attributes"]
                             ["gen_ai.request.temperature"], 0)
        with self.remote(return_value={"trace_id": "t", "cost": 0.25}) as (path, remote):
            cli.initialize(path, self.cat_program("traces.get", {"trace_id": "t"}))
            self.store(path, START, 0)
            cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            exact = cli.show(path, "1.0")["result"]["data_exact"]
            self.assertEqual((exact["source"], exact["value"], exact["numbers"]),
                             ("envelope", {"trace_id": "t", "cost": None},
                              [{"path": ["cost"], "text": "0.25"}]))

    def measured(self, projection, raw=None, status="unverified_measurement", data=None,
                 operation="jobs.get", withheld=None):
        claim = {"op":"claim", "id":"1.0", "binding":{
            "effect":"read", "scope":SCOPE, "authorization":None}}
        envelope = {"operation":operation,"scope":{"workspace":"w","project":"p"},
                    "status":status,"data":data if data is not None else cli.external_json(raw)}
        if projection is not None:
            envelope["measurement_projection"] = projection
        if withheld is not None:
            envelope["measurement_withhold"] = withheld
        if raw is not None:
            envelope["capture"] = self.cat.Capture(raw, True, 200).evidence()
        arguments = {"job_id":"j"} if operation == "jobs.get" else {"trace_id":"t"}
        view = cli.simulate(self.cat_program(operation, arguments), [START, claim, {
            "op":"cat-observe","run":None,"id":"1.0","receipt":"manual",
            "envelope_json":cli.encode(envelope)}])
        return view["completed"][0]["result"]

    def test_projection_must_equal_canonical_interpretation(self):
        raw = (b'{"id":"j","status":"completed","revision_id":"r1","scores":['
               b'{"metric_name":"m","score_type":"continuous","score_id":"s1","score":0.10},'
               b'{"metric_name":"b","score_type":"binary","score":1},'
               b'{"metric_name":"s","score_type":"continuous","score":"0.99"},'
               b'{"metric_name":"two","score_type":"binary","score":2},'
               b'{"metric_name":"c","score_type":"categorical","label":"ok"},'
               b'{"metric_name":"d","score_type":"continuous","score":0},'
               b'{"metric_name":"d","score_type":"continuous","score":1},'
               b'{"metric_name":"u","score_type":"unknown","score":1},'
               b'{"metric_name":"bool","score_type":"categorical","label":true},'
               b'{"metric_name":"absent","score_type":"categorical"}]}')
        honest = self.cat.admit_observation(
            {"operation": "jobs.get", "status": "acquired",
             "capture": self.cat.Capture(raw, True, 200).evidence()},
            {"job_id": "j"}, "read",
        )["measurement_projection"]
        self.assertIn("measurement_projection",self.measured(honest,raw))
        self.assertIn("measurement_projection",self.measured(None,raw))

        def forged(**metrics):
            p = copy.deepcopy(honest)
            p["metrics"].update(metrics)
            return p
        numeric = lambda text, kind="continuous": {
            "status":"numeric","score_type":kind,"value":{"kind":"decimal","text":text}}
        categorical = lambda label, kind="categorical": {
            "status":"categorical","score_type":kind,"label":label}
        omitted = copy.deepcopy(honest)
        del omitted["metrics"]["m"]
        for projection in (
                forged(m=numeric("0.99")),
                forged(s=numeric("0.99")),
                forged(d=numeric("0")),
                forged(two=numeric("2","binary")),
                forged(c=categorical("bad")),
                forged(c={**categorical("ok"),"value":{"kind":"decimal","text":"999"}}),
                forged(m=categorical(None,"continuous")),
                forged(m=numeric("0.10","binary")),
                forged(u=numeric("1","unknown")),
                forged(u=numeric("1","categorical")),
                forged(bool=categorical(True)),
                forged(absent={"status":"categorical","score_type":"categorical"}),
                forged(m={**honest["metrics"]["m"],"score_id":"invented"}),
                forged(ghost={"status":"missing","score_type":"continuous"}),
                forged(m={"status":"missing","score_type":"continuous"}),
                {**honest,"revision_id":"r2"},
                {**honest,"coverage":{"counts":{"numeric":100}}},
                omitted):
            result = self.measured(projection,raw)
            self.assertNotIn("measurement_projection",result)
            self.assertEqual(result["projection_rejected"],
                             "supplied projection differs from canonical interpretation")
        # Selection is permitted only through its own explicit operation.
        selected = self.measured(None,raw,withheld={"m":"not comparable"})
        self.assertIn("measurement_projection",selected)
        self.assertIn("projection_rejected",self.measured(None,raw,withheld={"ghost":"reason"}))
        raw_data = cli.external_json(raw)
        normalized = self.cat.admit_observation(
            {"operation": "jobs.get", "status": "unverified_measurement", "data": raw_data},
            {"job_id": "j"}, "read",
        )["measurement_projection"]
        self.assertIn("measurement_projection", self.measured(normalized, data=raw_data))

    def test_measurement_eligibility_and_rejection_are_explicit(self):
        raw = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"binary","score":1}]}'
        raw_data = cli.external_json(raw)
        normalized = self.cat.admit_observation(
            {"operation": "jobs.get", "status": "unverified_measurement", "data": raw_data},
            {"job_id": "j"}, "read",
        )["measurement_projection"]
        result = self.measured(normalized, raw)
        self.assertEqual(result["projection_rejected"],
                         "supplied projection differs from canonical interpretation")
        mismatch = self.measured(normalized, data=raw_data, status="measurement_mismatch")
        # A claimed mismatch the response does not establish (no expected
        # revision was requested) is rejected by the same derivation.
        self.assertTrue(mismatch["projection_rejected"].startswith(
            "status measurement_mismatch is not established by the response"))
        unrelated = self.measured(normalized, raw, operation="traces.get")
        self.assertEqual(unrelated["status"], "failed")
        self.assertNotIn("measurement_projection", unrelated)
        pending = self.measured(normalized, data={**raw_data, "status": "pending"})
        self.assertEqual(pending["status"], "failed")
        self.assertNotIn("measurement_projection", pending)

    def test_interpretation_is_retained_and_replay_needs_no_cat_cafe(self):
        raw = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"binary","score":1}]}'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path,self.cat_program("jobs.get",{"job_id":"j"}))["run"]
            self.store(path,START,0)
            self.store(path,{"op":"claim","id":"1.0","binding":{
                "effect":"read","scope":SCOPE,"authorization":None}},1)
            envelope = {"operation":"jobs.get","scope":{"workspace":"w","project":"p"},
                        "status":"unverified_measurement","data":cli.external_json(raw),
                        "capture":self.cat.Capture(raw,True,200).evidence()}
            receipt = {"op":"cat-observe","run":run,"id":"1.0","receipt":"manual",
                       "envelope_json":cli.encode(envelope)}
            with patch.object(cli,"load_cat_cafe",side_effect=RuntimeError("interpreter unavailable")):
                pending = cli.stored(path,receipt,2,cat_module=Path(tmp) / "missing")
                self.assertEqual(pending["status"],"observation_retained")
                self.assertEqual(cli.show(path,receipt_id=pending["receipt_id"])["operation"],receipt)
                self.assertEqual(cli.stored(path)["status"],"observation_pending")
            view = cli.assimilate(path,cat_module=self.cat)
            shown = cli.show(path,"1.0")
            self.assertEqual(shown["result"]["measurement_projection"]["metrics"]["m"]["value"]["text"],"1")
            with patch.object(cli,"load_cat_cafe",side_effect=AssertionError("replay imported CAT Cafe")):
                self.assertEqual(cli.stored(path),view)
                self.assertEqual(cli.show(path,"1.0"),shown)
            with contextlib.closing(sqlite3.connect(path)) as db, db:
                record = cli.decode(db.execute("SELECT interpretation FROM journal WHERE revision=3").fetchone()[0])
                record["measurement_projection"]["metrics"]["m"]["value"]["text"] = "999"
                db.execute("UPDATE journal SET interpretation=? WHERE revision=3",(cli.encode(record),))
            with self.assertRaisesRegex(ValueError,"replay diverged"):
                cli.stored(path)
            self.assertEqual(cli.show(path,receipt_id=pending["receipt_id"])["operation"],receipt)
            # Restored, the run replays. Read by a later contract (as after an
            # upgrade), replay names both contracts; custody stays readable.
            record["measurement_projection"]["metrics"]["m"]["value"]["text"] = "1"
            with contextlib.closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE journal SET interpretation=? WHERE revision=3",(cli.encode(record),))
            self.assertEqual(cli.stored(path),view)
            with patch.object(cli,"INTERPRETATION_CONTRACT","cat-cafe.observation/v99"):
                with self.assertRaisesRegex(ValueError,"interpreted under 'cat-cafe.observation/v22'; "
                                                       "this version replays only cat-cafe.observation/v99"):
                    cli.stored(path)
            self.assertEqual(cli.receipts(path)["receipts"][0]["id"],pending["receipt_id"])
            for prior in ("cat-cafe.observation/v21", "cat-cafe.observation/v19"):
                with contextlib.closing(sqlite3.connect(path)) as db, db:
                    db.execute("UPDATE journal SET interpretation=? WHERE revision=3",
                               (cli.encode({**record, "contract": prior}),))
                with self.assertRaisesRegex(ValueError, f"interpreted under '{prior}'"):
                    cli.stored(path)
                self.assertEqual(cli.receipts(path)["receipts"][0]["id"], pending["receipt_id"])
                self.assertEqual(cli.show(path, receipt_id=pending["receipt_id"])["operation"], receipt)

    def test_journal_digests_bind_the_kernel_but_not_the_observation_contract(self):
        # A run without CAT Cafe observations replays under a later contract
        # (nothing in it was interpreted); the kernel is fixed for a run.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            for rev, op in enumerate(self.trace[:2]):
                view = self.store(path, op, rev)
            with patch.object(cli, "INTERPRETATION_CONTRACT", "cat-cafe.observation/v99"):
                later = cli.stored(path)
            self.assertEqual(later["observation_contract"], "cat-cafe.observation/v99")
            self.assertEqual({**later, "observation_contract": view["observation_contract"]}, view)
            with patch.object(cli, "VERSION", "0.0.99"), patch("importlib.metadata.version", return_value="0.0.99"):
                with self.assertRaisesRegex(ValueError, "another Gamelan kernel than 0.0.99"):
                    cli.stored(path)

    def test_every_derived_status_is_checked_against_the_response(self):
        claim = {"op": "claim", "id": "1.0", "binding": {
            "effect": "read", "scope": SCOPE, "authorization": None}}

        def observed(operation, arguments, envelope):
            view = cli.simulate(self.cat_program(operation, arguments), [START, claim, {
                "op": "cat-observe", "run": None, "id": "1.0", "receipt": "manual",
                "envelope_json": cli.encode({"operation": operation,
                                             "scope": {"workspace": "w", "project": "p"},
                                             **envelope})}])
            return view["completed"][0]["result"]

        page = {"traces": [{"trace_id": "t1"}], "has_more": True, "next_cursor": "c2"}
        search = ("traces.search", {"limit": 1})
        claimed_complete = observed(*search, {"status": "ok", "data": page})
        self.assertEqual(claimed_complete["status"], "failed")
        self.assertIn("status ok is not established by the response (partial)",
                      claimed_complete["error"])
        self.assertEqual(observed(*search, {"status": "partial", "data": page})["status"], "partial")
        failed_job = {"id": "j", "status": "failed"}
        claimed_pending = observed("jobs.get", {"job_id": "j"},
                                   {"status": "pending", "data": failed_job})
        self.assertEqual(claimed_pending["status"], "failed")
        self.assertIn("(measurement_failed)", claimed_pending["error"])
        unsupported = observed("traces.get", {"trace_id": "t"}, {"status": "ok"})
        self.assertEqual(unsupported["status"], "failed")
        self.assertIn("not established by the response", unsupported["error"])

    def test_simulation_interprets_with_an_explicit_or_installed_cat_cafe(self):
        trace = [START, {"op": "claim", "id": "1.0", "binding": {
            "effect": "local", "scope": None, "authorization": None}},
            {"op": "cat-observe", "run": None, "id": "1.0", "receipt": "simulation",
             "envelope_json": cli.encode({"operation": "calibrate.binary", "status": "ok",
                                          "data": {"counts": {}}})}]
        with patch.object(cli, "load_cat_cafe", side_effect=RuntimeError("not installed")):
            with self.assertRaises(ValueError):
                cli.simulate(self.cat_program(), trace)
            self.assertEqual(cli.simulate(self.cat_program(), trace, cat_module=self.cat)["status"],
                             "quiescent")
            # Programs without CAT Cafe observations never load it.
            self.assertEqual(cli.simulate(self.program, self.trace)["status"], "complete")
        with tempfile.TemporaryDirectory() as tmp:
            program, trace_file = Path(tmp) / "p.json", Path(tmp) / "t.json"
            program.write_text(cli.encode(self.cat_program()))
            trace_file.write_text(cli.encode(trace))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(["simulate", str(program), str(trace_file),
                                           "--cat-cafe-dir", str(CAT_DIR)]), 0)
            self.assertEqual(cli.decode(out.getvalue())["status"], "quiescent")

    def test_incompatible_interpreter_keeps_the_receipt_pending(self):
        # CAT Cafe alone interprets every observation, a failed one included:
        # without a compatible interpreter none is journaled, and each
        # interpretation records the implementation that produced it.
        class Older:
            INTERPRETATION_CONTRACT = "cat-cafe.measurement/v1"
        for envelope in ({"status": "ok", "data": {}}, {"status": "failed", "error": "boom"}):
            with self.subTest(status=envelope["status"]), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "run.sqlite"
                run = cli.initialize(path, self.cat_program())["run"]
                self.store(path, START, 0)
                self.store(path, {"op": "claim", "id": "1.0", "binding": {
                    "effect": "local", "scope": None, "authorization": None}}, 1)
                receipt = {"op": "cat-observe", "run": run, "id": "1.0", "receipt": "r",
                           "envelope_json": cli.encode({"operation": "calibrate.binary", **envelope})}
                retained = cli.stored(path, receipt, 2, cat_module=Older())
                self.assertEqual(retained["status"], "observation_retained")
                self.assertIn("contract is incompatible", retained["message"])
                self.assertEqual(cli.stored(path)["status"], "observation_pending")
                self.assertEqual(cli.assimilate(path, cat_module=self.cat)["status"], "quiescent")
                interpretation = cli.show(path, "1.0")["result"]["interpretation"]
                self.assertEqual(interpretation["interpreter_sha256"], self.cat.__gamelan_source_sha256__)

    def test_run_store_format_is_two_and_others_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            with contextlib.closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            for other in (1, 8):  # format 1 came only from pre-release builds
                with contextlib.closing(sqlite3.connect(path)) as db, db:
                    db.execute(f"PRAGMA user_version = {other}")
                with self.assertRaisesRegex(ValueError, "unsupported run store version"):
                    cli.stored(path)
                with self.assertRaisesRegex(ValueError, "unsupported raw receipt store format"):
                    cli.receipts(path)

    def test_native_acquisition_is_retained_before_interpreter_and_pinned(self):
        raw = b'{"trace_id":"t","all_nodes":[]}'
        with self.remote(return_value=self.cat.Capture(raw, True, 200)) as (path, remote):
            cli.initialize(path, self.cat_program("traces.get", {"trace_id":"t"}))
            self.store(path, START, 0)
            original = self.cat.admit_observation
            with patch.object(self.cat, "admit_observation",
                              side_effect=RuntimeError("interpreter stopped")):
                pending = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertEqual(pending["status"], "observation_retained")
            operation = cli.show(path, receipt_id=pending["receipt_id"])["operation"]
            evidence = cli.external_json(operation["envelope_json"])
            self.assertEqual(evidence["status"], "acquired")
            self.assertNotIn("data", evidence)
            self.assertEqual(base64.b64decode(evidence["capture"]["body"]), raw)
            class Compatible:
                INTERPRETATION_CONTRACT = self.cat.INTERPRETATION_CONTRACT
                __gamelan_source_sha256__ = "0" * 64
                admit_observation = staticmethod(original)
            # The contract decides compatibility: a different implementation
            # of the same contract recovers the receipt, and both source
            # digests stay on record as provenance.
            view = cli.assimilate(path, cat_module=Compatible())
            self.assertEqual(view["completed"][0]["result"]["status"], "ok")
            decision = view["completed"][0]["result"]["interpretation"]
            self.assertEqual(decision["interpreter_sha256"], "0"*64)
            self.assertEqual(decision["expected_interpreter_sha256"], self.cat.__gamelan_source_sha256__)
            remote.assert_called_once()
            self.assertEqual(view, cli.stored(path))

    def test_managed_store_identity_is_part_of_scope(self):
        with self.remote(return_value={"trace_id":"t"}) as (path, remote):
            cli.initialize(path, self.two_reads())
            self.store(path, START, 0)
            original = self.cat.Client.from_env()
            from dataclasses import replace
            # Mock only the managed-source witness; scope checking is real.
            class Manager:
                class ServerError(Exception):
                    pass
                @staticmethod
                @contextlib.contextmanager
                def managed_access(*args):
                    yield Path(args[0])
            with patch.object(self.cat, "_local_manager", return_value=Manager):
                a = replace(original, managed_data="/local/a", store_id="a"*32)
                b = replace(original, managed_data="/local/b", store_id="b"*32)
                with patch.object(self.cat.Client, "from_env", return_value=a):
                    view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
                self.assertEqual(view["cat_scopes"][0]["store_id"], "a"*32)
                with patch.object(self.cat.Client, "from_env", return_value=b):
                    with self.assertRaises(ValueError):
                        cli.dispatch_cat_cafe(path, view["revision"], "1.1", CAT_DIR)
            remote.assert_called_once()

    def test_native_collection_composition_preserves_source_encoding(self):
        # The same transducer consumes both native empty-list encodings.
        # Its input is the canonical list, not the original representation.
        program = {
            "version":1, "stimuli":["Start"], "complete":"done",
            "routes":{"Read":"Read_", "Review":"Reviewed"},
            "transducers":[{"name":"collection", "slots":[
                {"name":"done","initial":{"type":"Bool","value":False}}], "rules":[
                {"on":"Start","guard":lit(True),"updates":[],"emits":[
                    rec(type=lit("Read"),key=lit("Read:evaluators"),operation=lit("evaluators.list"),
                        arguments=rec())]},
                {"on":"Read_","guard":lit(True),"updates":[],"emits":[
                    rec(type=lit("Review"),key=lit("Review:list"),objective=lit("review"),
                        input={"op":"MGet","map":{**field("data_exact"),"type_ann":"TMap"},
                               "key":lit("value"),"type_ann":"TList"})]}]}]}
        for raw, encoding in ((b"null", "null"), (b"[]", "array")):
            with self.remote(return_value=self.cat.Capture(raw, True, 200)) as (path, remote):
                cli.initialize(path, program)
                self.store(path, START, 0)
                view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
                self.assertEqual(view["ready"][0]["request"]["input"], [])
                shown = cli.show(path, "1.0")["result"]
                self.assertEqual(shown["data_exact"], {
                    "source":"capture","value":[],"numbers":[],"collection_encoding":encoding})
                self.assertEqual(view["completed"][0]["result"]["data_exact"]["collection_encoding"], encoding)
                envelope = cli.external_json(shown["envelope_json"])
                self.assertEqual(base64.b64decode(envelope["capture"]["body"]), raw)
                self.assertEqual(view, cli.stored(path))

    def test_deeply_nested_cat_data_replays_identically_from_any_stack(self):
        # Recursive parsing succeeds or fails by interpreter and current stack
        # depth; the recorded projection, and so replay, must not depend on it.
        depth = 800
        raw = ('{"c":' * depth + "1" + "}" * depth).encode()
        with self.remote(return_value=self.cat.Capture(raw, True, 200)) as (path, remote):
            cli.initialize(path, self.cat_program("evaluators.get", {"template_id":"t"}))
            self.store(path, START, 0)
            view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)

            def replay_deeper(frames):
                return cli.stored(path) if frames == 0 else replay_deeper(frames - 1)

            self.assertEqual(replay_deeper(300), view)
            result = cli.show(path, "1.0")["result"]
            self.assertEqual(result["status"], "failed")
            self.assertNotIn("data_exact", result)
        # The bound is the only decider: a document at MAX_NESTING projects even
        # from a deep stack, and one level more never does.
        levels = cli.MAX_NESTING - 1  # the envelope adds one level
        envelope = {"operation":"evaluators.get", "status":"ok"}

        def text(data_levels):
            data = '{"c":' * data_levels + "1" + "}" * data_levels
            return '{"operation":"evaluators.get","status":"ok","data":' + data + "}"

        def project_deeper(frames, document):
            if frames == 0:
                return cli._exact_projection(document, cli._NoCapture())
            return project_deeper(frames - 1, document)

        self.assertIsNotNone(project_deeper(400, text(levels)))
        self.assertIsNone(cli._exact_projection(text(levels + 1), cli._NoCapture()))
        with self.assertRaisesRegex(ValueError, "nested deeper"):
            cli.external_json(text(levels + 1))

    def test_every_admitted_json_document_parses_the_same_everywhere(self):
        nested = "[" * (cli.MAX_NESTING + 1) + "]" * (cli.MAX_NESTING + 1)
        for parse in (cli.decode, cli.external_json, cli.lexical_json):
            with self.subTest(parser=parse.__name__):
                with self.assertRaisesRegex(ValueError, "nested deeper"):
                    parse(nested)
                parse("[" * cli.MAX_NESTING + "]" * cli.MAX_NESTING)
        with tempfile.TemporaryDirectory() as tmp:  # apply operations are read with decode
            operation = Path(tmp) / "op.json"
            operation.write_text('{"op":"event","tag":"Start","data":' + nested + "}")
            with self.assertRaisesRegex(ValueError, "nested deeper"):
                cli.read(operation)
        # int() of a long literal succeeds or fails by int_max_str_digits; the
        # admitted bound is accepted under every setting Python permits.
        original = sys.get_int_max_str_digits()
        try:
            for limit in (0, 640, 4300):
                sys.set_int_max_str_digits(limit)
                with self.assertRaisesRegex(ValueError, "longer than 640 digits"):
                    cli.external_json("[" + "7" * 641 + "]")
                self.assertEqual(cli.external_json("[" + "7" * 640 + "]"), [int("7" * 640)])
                self.assertEqual(cli.lexical_json("[" + "7" * 900 + "]")[0].text, "7" * 900)
        finally:
            sys.set_int_max_str_digits(original)
        # Only UTF-8: json.loads(bytes) would otherwise sniff UTF-16, where an
        # escaped quote read as UTF-8 hides real brackets from the bound.
        hidden = '["\\"", ' + nested + ', "x"]'
        for encoding in ("utf-16", "utf-16-le", "utf-32"):
            with self.subTest(encoding=encoding):
                with self.assertRaises(ValueError):
                    cli.external_json(hidden.encode(encoding))
        self.assertEqual(cli.external_json('["\\"", 1]'.encode()), ['"', 1])

    def test_admitted_strings_are_unicode_text(self):
        # A lone surrogate decodes but can never be encoded: a receipt holding
        # one could neither be assimilated nor retained.
        for text in ('{"x":"\\ud800"}', '{"x":"\\udfff"}', '{"x":"\\ud83d"}', '{"\\ud800":1}',
                     '{"x":"\ud800"}'):
            with self.subTest(text=text):
                for parse in (cli.decode, cli.external_json):
                    with self.assertRaises(ValueError):
                        parse(text)
        self.assertEqual(cli.decode('{"x":"\\ud83d\\ude00"}'), {"x": "\U0001F600"})
        self.assertEqual(cli.decode('{"x":"\\\\ud800"}'), {"x": "\\ud800"})  # escaped backslash
        with tempfile.TemporaryDirectory() as tmp:
            operation = Path(tmp) / "op.json"
            operation.write_text('{"op":"event","tag":"Start","data":{"x":"\\ud800"}}')
            with self.assertRaises(ValueError):
                cli.read(operation)

    def test_nesting_scan_is_constant_memory_on_large_strings(self):
        # Replay scans every receipt; a backtracking string pattern took GiBs
        # of memory on a 20 MiB capture.
        probe = ("import importlib.util, resource, sys\n"
                 f"spec = importlib.util.spec_from_file_location('g', {str(ROOT / 'scripts/gamelan_cli.py')!r})\n"
                 "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n"
                 "text = '{\"body\":\"' + 'QUJD' * (5 * 1024 * 1024) + '\"}'\n"
                 "before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss\n"
                 "g._check_nesting(text)\n"
                 "grown = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before\n"
                 "print(grown // (1024 * 1024 if sys.platform == 'darwin' else 1024))\n")
        done = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLess(int(done.stdout.strip()), 200, "MiB of peak memory growth")

    def test_capture_at_the_nesting_bound_is_projected(self):
        raw = ('{"c":' * cli.MAX_NESTING + "1" + "}" * cli.MAX_NESTING).encode()  # exactly the bound
        envelope = {"operation":"evaluators.get", "status":"ok", "capture":{
            "encoding":"base64", "body":base64.b64encode(raw).decode(), "bytes":len(raw),
            "sha256":hashlib.sha256(raw).hexdigest(), "complete":True, "http_status":200}}
        self.assertIsNotNone(cli._exact_projection(json.dumps(envelope), cli._verify_capture(envelope)))

    def test_lost_result_keeps_the_operations_exit_status(self):
        # Nonzero exit means the operation was not established; a closed pipe
        # after an established init must not turn it into a failure.
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run.sqlite"
            read_end, write_end = os.pipe()
            os.close(read_end)
            try:
                done = subprocess.run([sys.executable, str(ROOT / "scripts/gamelan_cli.py"), "init", str(run),
                                       str(ROOT / "assets/two-researchers.json")],
                                      stdout=write_end, stderr=subprocess.PIPE, text=True, timeout=120)
                # stdout and stderr both a closed pipe (`2>&1 | head`): exit's
                # flush of either must not replace the status with 120.
                both = subprocess.run([sys.executable, str(ROOT / "scripts/gamelan_cli.py"), "init",
                                       str(Path(tmp) / "both.sqlite"), str(ROOT / "assets/two-researchers.json")],
                                      stdout=write_end, stderr=write_end, timeout=120)
            finally:
                os.close(write_end)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(both.returncode, 0)
            self.assertEqual(cli.stored(Path(tmp) / "both.sqlite")["revision"], 0)
            # The run holds this result: stderr points there instead of
            # copying it (a `show` result may be large or confidential).
            self.assertIn("result could not be written to stdout; inspect the run", done.stderr)
            self.assertNotIn('"revision"', done.stderr)
            self.assertNotIn("Exception ignored", done.stderr)
            self.assertEqual(cli.stored(run)["revision"], 0)

    def test_lost_uncommitted_observation_survives_on_stderr(self):
        # An uncommitted observation exists nowhere else, so it alone is
        # written to stderr whole when stdout is closed (or absent).
        class Closed(io.StringIO):
            def write(self, _):
                raise BrokenPipeError(32, "Broken pipe")
        uncommitted = {"status": "observation_not_committed", "message": "database is locked",
                       "observation": {"op": "cat-observe", "receipt": "cat-cafe-response:x"}}
        argv = ["cat-cafe", "run.sqlite", "--revision", "1", "--id", "1.0", "--cat-cafe-dir", str(CAT_DIR)]
        for stdout in (Closed(), None):
            err = io.StringIO()
            with self.subTest(stdout=type(stdout).__name__), \
                    patch.object(cli, "dispatch_cat_cafe", return_value=uncommitted), \
                    patch.object(sys, "stdout", stdout), patch.object(sys, "stderr", err):
                self.assertEqual(cli.main(argv), 1)
            self.assertEqual(json.loads(err.getvalue().splitlines()[-1]), uncommitted)

    def test_unterminated_string_scan_is_linear(self):
        # The pre-parse scan must not be slower than the parser: retrying the
        # string pattern from every escaped quote is quadratic (hours on 1 MB).
        probe = ("import importlib.util\n"
                 f"spec = importlib.util.spec_from_file_location('g', {str(ROOT / 'scripts/gamelan_cli.py')!r})\n"
                 "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n"
                 "text = '{\"a\": [\"' + '\\\\\"' * (512 * 1024)\n"
                 "try:\n    g.decode(text)\nexcept ValueError as exc:\n    print('rejected', exc)\n")
        done = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(done.stdout.startswith("rejected Unterminated string"), done.stdout)
        # The bound still applies before an unterminated string.
        with self.assertRaisesRegex(ValueError, "nested deeper"):
            cli.decode("[" * (cli.MAX_NESTING + 1) + '"open')

    def test_retained_interpretation_never_trusts_a_claimed_status(self):
        # Without evaluation, a claimed "rejected" for an effect is unverified:
        # an HTTP capture does not establish non-execution, so the claim stays.
        raw = b'{"detail":"denied"}'
        envelope = {"operation": "jobs.submit", "scope": {"workspace": "w", "project": "p"},
                    "status": "rejected", "capture": {
                        "encoding": "base64", "body": base64.b64encode(raw).decode(), "bytes": len(raw),
                        "sha256": hashlib.sha256(raw).hexdigest(), "complete": True, "http_status": 401}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.cat_program("jobs.submit", {"body": {}}))["run"]
            self.store(path, START, 0)
            self.store(path, {"op": "claim", "id": "1.0", "binding": {
                "effect": "paid_or_compute", "scope": SCOPE, "authorization": "0" * 64}}, 1)
            with contextlib.closing(cli.open_run(path)) as db:
                receipt_id = cli.stage(db, {"op": "cat-observe", "run": run, "id": "1.0",
                                            "receipt": "manual", "envelope_json": cli.encode(envelope)}, 2)
            view = cli.assimilate(path, "interpreter unavailable", receipt_id)
            self.assertEqual([item["id"] for item in view["claimed"]], ["1.0"])
            observation = view["claimed"][0]["observations"][0]
            self.assertEqual(observation["result"]["status"], "effect_unknown")
            self.assertIn("without evaluation", observation["result"]["error"])
            self.assertEqual(observation["retained"], "interpreter unavailable")
            self.assertEqual(view["completed"], [])
            self.assertEqual(view, cli.stored(path))

    def test_cat_cafe_failure_statuses_follow_the_effect_class(self):
        # CAT Cafe never reports failed for an effect (effect_unknown, or
        # rejected when nothing was sent), nor effect_unknown for a read. A
        # manual "failed" would close a possibly realized paid effect.
        claim = {"op": "claim", "id": "1.0", "binding": {
            "effect": "paid_or_compute", "scope": SCOPE, "authorization": "0" * 64}}
        failed = {"op": "cat-observe", "run": None, "id": "1.0", "receipt": "manual",
                  "envelope_json": cli.encode({"operation": "jobs.submit",
                      "scope": {"workspace": "w", "project": "p"}, "status": "failed", "error": "timeout"})}
        with self.assertRaisesRegex(ValueError, "does not report failed for an effectful"):
            cli.simulate(self.cat_program("jobs.submit", {"body": {}}), [START, claim, failed])
        # CAT Cafe's own dispatch conforms for both classes: attribution never
        # has to replace its envelope.
        cases = (("traces.get", {"trace_id": "t"}, None, {"NotSent": "failed", "RemoteError": "failed"}),
                 ("jobs.submit", {"body": {"trace_id": "t"}}, "paid",
                  {"NotSent": "rejected", "RemoteError": "effect_unknown"}))
        for operation, args, paid, expected in cases:
            for error in (self.cat.NotSent("refused"), self.cat.RemoteError("reset")):
                with self.subTest(operation=operation, error=type(error).__name__), \
                        self.remote(side_effect=error) as (path, remote):
                    run = cli.initialize(path, self.cat_program(operation, args))["run"]
                    self.store(path, START, 0)
                    cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                          grant(run, "1.0", operation, args) if paid else None)
                    envelope = cli.external_json(cli.show(path, receipt_id=1)["operation"]["envelope_json"])
                    self.assertEqual(envelope["status"], expected[type(error).__name__])
                    self.assertNotIn("uninterpretable_envelope_json", envelope)

    def test_interpreted_status_follows_the_effect_class(self):
        # Whichever contract-compatible interpreter records the status, the
        # partition holds, and a sent request never establishes non-execution.
        raw = b'{"id":"job-1","status":"pending"}'
        paid_args, read_args = {"body": {"trace_id": "t"}}, {"trace_id": "t"}
        for operation, args, paid, observed, expected in (
                ("jobs.submit", paid_args, True, "failed", "effect_unknown"),
                ("jobs.submit", paid_args, True, "rejected", "effect_unknown"),
                ("traces.get", read_args, False, "effect_unknown", "failed"),
                ("traces.get", read_args, False, "rejected", "failed")):
            decision = {"contract": self.cat.INTERPRETATION_CONTRACT, "observed_status": observed}
            with self.subTest(operation=operation, observed=observed), \
                    self.remote(return_value=self.cat.Capture(raw, True, 200)) as (path, remote), \
                    patch.object(self.cat, "admit_observation", return_value=decision):
                run = cli.initialize(path, self.cat_program(operation, args))["run"]
                self.store(path, START, 0)
                view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                             grant(run, "1.0", operation, args) if paid else None)
                result = (view["claimed"][0]["observations"][0] if paid else view["completed"][0])["result"]
                self.assertEqual(result["status"], expected)
                self.assertIn(f"interpreter reported {observed}", result["error"])
                self.assertEqual(view, cli.stored(path))

    def test_a_call_reports_its_own_receipt_not_a_later_one(self):
        # A later receipt (staged concurrently by another caller) whose
        # interpreter is unavailable is not this call's failure.
        class Older:
            INTERPRETATION_CONTRACT = "cat-cafe.observation/v2"
        cat = self.cat

        class Picky:
            # Compatible, but cannot interpret the later receipt (CAT Cafe
            # interprets every observation, ours failed one included).
            INTERPRETATION_CONTRACT = cat.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = cat.__gamelan_source_sha256__

            @staticmethod
            def admit_observation(envelope, arguments, effect):
                if envelope.get("note") == "later":
                    raise RuntimeError("interpreter unavailable")
                return cat.admit_observation(envelope, arguments, effect)
        raw = b'{"trace_id":"t","all_nodes":[]}'
        scope = {"workspace": "w", "project": "p"}
        acquired = {"operation": "traces.get", "scope": scope, "status": "acquired", "capture": {
            "encoding": "base64", "body": base64.b64encode(raw).decode(), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(), "complete": True, "http_status": 200}}
        claim = {"op": "claim", "id": "1.0", "binding": {"effect": "read", "scope": SCOPE,
                                                         "authorization": None}}
        for retain in (False, True):
            with self.subTest(retain=retain), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "run.sqlite"
                run = cli.initialize(path, self.cat_program("traces.get", {"trace_id": "t"}))["run"]
                self.store(path, START, 0)
                self.store(path, claim, 1)
                ours = {"op": "cat-observe", "run": run, "id": "1.0", "receipt": "ours",
                        "envelope_json": cli.encode(acquired if retain else
                                                    {**{k: acquired[k] for k in ("operation", "scope")},
                                                     "status": "failed", "error": "HTTP 503"})}
                later = {"op": "cat-observe", "run": run, "id": "1.0", "receipt": "later",
                         "envelope_json": cli.encode({**acquired, "note": "later"})}
                with contextlib.closing(cli.open_run(path)) as db:
                    mine = cli.stage(db, ours, None, correlated=True)
                    theirs = cli.stage(db, later, None, correlated=True)
                    if retain:
                        view = cli._assimilate_db(db, "interpreter unavailable", mine, cat_module=Older())
                    else:
                        view = cli._assimilate_db(db, cat_module=Picky, through=mine)
                self.assertEqual(view["completed"][0]["receipt"], "ours")
                self.assertEqual(view["status"], "observation_pending")
                self.assertEqual([r["id"] for r in view["unassimilated"]], [theirs])
                if not retain:
                    # Ours already journaled by another caller's pass: what
                    # remains (and fails) is not ours either.
                    with contextlib.closing(cli.open_run(path)) as db:
                        view = cli._assimilate_db(db, cat_module=Picky, through=mine)
                    self.assertEqual([r["id"] for r in view["unassimilated"]], [theirs])

    def test_claim_effect_class_is_the_operations(self):
        # A caller cannot relabel an effect as a read (then close it as
        # failed): the effect class is the operation's, checked on replay too.
        with self.assertRaisesRegex(ValueError, "effect class differs"):
            cli.simulate(self.cat_program("jobs.submit", {"body": {}}), [START, {
                "op": "claim", "id": "1.0", "binding": {"effect": "read", "scope": SCOPE,
                                                        "authorization": None}}])
        # Gamelan's table is CAT Cafe's catalog under this contract.
        listed = io.StringIO()
        with contextlib.redirect_stdout(listed):
            self.assertEqual(self.cat.main(["list"]), 0)
        self.assertEqual(cli.CAT_EFFECTS, {entry["operation"]: self.cat.describe(entry["operation"])["effect"]
                                           for entry in json.loads(listed.getvalue())})

    def test_a_read_cannot_be_rejected(self):
        # rejected establishes that an effect was never sent; a read's
        # failure (sent or not) is failed, as CAT Cafe's dispatch reports it.
        claim = {"op": "claim", "id": "1.0", "binding": {"effect": "read", "scope": SCOPE,
                                                         "authorization": None}}
        rejected = {"op": "cat-observe", "run": None, "id": "1.0", "receipt": "manual",
                    "envelope_json": cli.encode({"operation": "traces.get", "status": "rejected",
                                                 "scope": {"workspace": "w", "project": "p"},
                                                 "capture": {"http_status": 403}})}
        with self.assertRaisesRegex(ValueError, "does not report rejected for a read"):
            cli.simulate(self.cat_program("traces.get", {"trace_id": "t"}), [START, claim, rejected])

    def test_receipt_is_reported_in_the_transaction_that_journals_it(self):
        # Our receipt committed, a contended confirmation pass must not turn
        # it into observation_retained; and a stuck earlier receipt is named.
        class Contended:
            def __init__(self, db):
                self.db, self.begins = db, 0
            def __enter__(self):
                return self.db.__enter__()
            def __exit__(self, *exc):
                return self.db.__exit__(*exc)
            def execute(self, sql, *args):
                if sql == "BEGIN IMMEDIATE":
                    self.begins += 1
                    if self.begins > 1:
                        raise sqlite3.OperationalError("database is locked")
                return self.db.execute(sql, *args)
            def __getattr__(self, name):
                return getattr(self.db, name)
        class Older:
            INTERPRETATION_CONTRACT = "cat-cafe.observation/v2"
        raw = b'{"trace_id":"t","all_nodes":[]}'
        scope = {"workspace": "w", "project": "p"}
        stuck = {"operation": "traces.get", "scope": scope, "status": "acquired", "capture": {
            "encoding": "base64", "body": base64.b64encode(raw).decode(), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(), "complete": True, "http_status": 200}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.cat_program("traces.get", {"trace_id": "t"}))["run"]
            self.store(path, START, 0)
            self.store(path, {"op": "claim", "id": "1.0", "binding": {
                "effect": "read", "scope": SCOPE, "authorization": None}}, 1)
            failed = {"op": "cat-observe", "run": run, "id": "1.0", "receipt": "ours",
                      "envelope_json": cli.encode({"operation": "traces.get", "scope": scope,
                                                   "status": "failed", "error": "HTTP 503"})}
            with contextlib.closing(cli.open_run(path)) as db:
                mine = cli.stage(db, failed, None, correlated=True)
                view = cli._assimilate_db(Contended(db), through=mine)
            self.assertEqual(view["completed"][0]["receipt"], "ours")
            late = {"op": "cat-observe", "run": run, "id": "1.0", "receipt": "stuck",
                    "envelope_json": cli.encode(stuck)}
            with contextlib.closing(cli.open_run(path)) as db:
                blocking = cli.stage(db, late, None, correlated=True)
                ours = cli.stage(db, {**failed, "receipt": "ours again"}, None, correlated=True)
                with self.assertRaisesRegex(ValueError, f"receipt {blocking} remains pending"):
                    cli._assimilate_db(db, cat_module=Older(), through=ours)

    def test_retained_receipt_keeps_its_reason_in_a_faulted_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.program)["run"]
            for rev, op in enumerate(self.trace[:3]):
                self.store(path, op, rev)
            for reason, operation in (("first exceeds budget", self.trace[3]),
                                      ("second exceeds budget", self.trace[4])):
                revision = cli.stored(path)["revision"]
                with contextlib.closing(cli.open_run(path)) as db:
                    receipt_id = cli.stage(db, {**operation, "run": run}, revision)
                view = cli.assimilate(path, reason, receipt_id)
            self.assertEqual(view["fault"]["error"], "first exceeds budget")
            self.assertEqual([entry["retained"] for entry in view["completed"]],
                             ["first exceeds budget", "second exceeds budget"])
            self.assertEqual(view, cli.stored(path))

    def test_unadmissible_interpretation_names_its_receipt(self):
        # Both the candidate and its rejected disposition fail on the recorded
        # interpretation: the receipt stays pending and is named.
        raw = b'{"trace_id":"t","all_nodes":[]}'
        decision = {"contract": self.cat.INTERPRETATION_CONTRACT, "observed_status": "bogus"}
        with self.remote(return_value=self.cat.Capture(raw, True, 200)) as (path, remote), \
                patch.object(self.cat, "admit_observation", return_value=decision):
            cli.initialize(path, self.cat_program("traces.get", {"trace_id": "t"}))
            self.store(path, START, 0)
            view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
        self.assertEqual(view["status"], "observation_retained")
        self.assertIn(f"receipt {view['receipt_id']} remains pending", view["message"])

    def test_attested_job_statuses_follow_the_canonical_derivation(self):
        # A caller-attested job status must be the one CAT Cafe derives from
        # the response, revision postcondition included, as for a dispatched
        # response. Otherwise it closes nothing: a paid claim stays open.
        args = {"body": {"trace_id": "t"}, "expected_revision_id": "v1"}
        claim = {"op": "claim", "id": "1.0", "binding": {
            "effect": "paid_or_compute", "scope": SCOPE, "authorization": "0" * 64}}
        def observe(status, data):
            return {"op": "cat-observe", "run": None, "id": "1.0", "receipt": status,
                    "envelope_json": cli.encode({"operation": "jobs.submit", "status": status, "data": data,
                                                 "scope": {"workspace": "w", "project": "p"}})}
        program = self.cat_program("jobs.submit", args)
        for status, data, expected in (
                ("pending", {"id": "j", "status": "pending", "revision_id": "v2"}, "effect_unknown"),
                ("measurement_mismatch", {"revision_id": "v2"}, "effect_unknown"),
                ("measurement_mismatch", {"id": "j", "status": "pending", "revision_id": "v2"},
                 "measurement_mismatch"),
                ("pending", {"id": "j", "status": "pending", "revision_id": "v1"}, "pending")):
            with self.subTest(status=status, data=data):
                view = cli.simulate(program, [START, claim, observe(status, data)])
                if expected == "effect_unknown":
                    self.assertEqual(view["claimed"][0]["observations"][0]["result"]["status"], expected)
                else:
                    self.assertEqual(view["completed"][0]["result"]["status"], expected)

    def test_rejected_effect_with_response_data_stays_open(self):
        # rejected says nothing was sent; response data says something came
        # back. A paid claim must not close as never executed on that.
        claim = {"op": "claim", "id": "1.0", "binding": {
            "effect": "paid_or_compute", "scope": SCOPE, "authorization": "0" * 64}}
        observe = {"op": "cat-observe", "run": None, "id": "1.0", "receipt": "manual",
                   "envelope_json": cli.encode({"operation": "jobs.submit", "status": "rejected",
                                                "scope": {"workspace": "w", "project": "p"},
                                                "data": {"id": "job-1", "status": "pending"}})}
        view = cli.simulate(self.cat_program("jobs.submit", {"body": {}}), [START, claim, observe])
        result = view["claimed"][0]["observations"][0]["result"]
        self.assertEqual(result["status"], "effect_unknown")
        self.assertIn("response data does not establish effect non-execution", result["error"])

    def test_simulation_reports_why_a_receipt_was_not_assimilated(self):
        class Older:
            INTERPRETATION_CONTRACT = "cat-cafe.observation/v2"
        raw = b'{"trace_id":"t","all_nodes":[]}'
        observe = {"op": "cat-observe", "run": None, "id": "1.0", "receipt": "simulation",
                   "envelope_json": cli.encode({"operation": "traces.get",
                       "scope": {"workspace": "w", "project": "p"}, "status": "acquired", "capture": {
                           "encoding": "base64", "body": base64.b64encode(raw).decode(), "bytes": len(raw),
                           "sha256": hashlib.sha256(raw).hexdigest(), "complete": True, "http_status": 200}})}
        claim = {"op": "claim", "id": "1.0", "binding": {"effect": "read", "scope": SCOPE,
                                                         "authorization": None}}
        with self.assertRaisesRegex(ValueError, "simulation assimilation failed: .*contract is incompatible"):
            cli.simulate(self.cat_program("traces.get", {"trace_id": "t"}), [START, claim, observe],
                         cat_module=Older())

    def test_managed_source_lost_after_claim_is_rejected_without_sending(self):
        args = {"body":{"name":"candidate"}}
        scope = {**SCOPE, "store_id":"a"*32}

        class ServerError(Exception):
            pass

        # Any pre-send failure, including an unexpected exception type from a
        # damaged store, establishes non-execution rather than an ambiguous effect.
        for failure in (ServerError("managed source changed"),
                        AttributeError("'list' object has no attribute 'get'"),
                        TypeError("unexpected record shape")):
            checks = []

            class Manager:
                @staticmethod
                @contextlib.contextmanager
                def managed_access(*args, failure=failure, checks=checks):
                    checks.append(True)
                    if len(checks) > 1:
                        raise failure
                    yield Path(args[0])

            env = {**ENV, "CAT_CAFE_MANAGED_DATA":"/local/a", "CAT_CAFE_STORE_ID":"a"*32}
            with self.subTest(failure=type(failure).__name__), tempfile.TemporaryDirectory() as tmp, \
                    patch.dict(os.environ, env, clear=True), \
                    patch.object(cli, "load_cat_cafe", return_value=self.cat), \
                    patch.object(self.cat, "_local_manager", return_value=Manager), \
                    patch.object(self.cat.Client, "_request") as network:
                path = Path(tmp) / "run.sqlite"
                run = cli.initialize(path, self.cat_program("evaluators.publish", args))["run"]
                self.store(path, START, 0)
                view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                            {**grant(run, "1.0", "evaluators.publish", args), "scope":scope})
                network.assert_not_called()
                self.assertEqual(len(checks), 2)
                self.assertEqual(view["claimed"], [])
                self.assertEqual(view["completed"][0]["result"]["status"], "rejected")
                self.assertEqual(view, cli.stored(path))

    def test_empty_cli_path_flags_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.cat_program())
            self.store(path, START, 0)
            for flag in ("", "   "):
                with self.subTest(cmd="show", out=flag), \
                        contextlib.redirect_stdout(io.StringIO()) as printed:
                    self.assertEqual(cli.main(["show", str(path), "--id", "1.0", "--out", flag]), 1)
                    self.assertEqual(cli.decode(printed.getvalue())["status"], "error")
                with self.subTest(cmd="cat-cafe-auth", auth=flag), \
                        contextlib.redirect_stdout(io.StringIO()) as printed:
                    self.assertEqual(cli.main(["cat-cafe", str(path), "--revision", "1", "--id", "1.0",
                                               "--cat-cafe-dir", str(CAT_DIR), "--authorization", flag]), 1)
                    self.assertEqual(cli.decode(printed.getvalue())["status"], "error")
                with self.subTest(cmd="load_cat_cafe", dir=flag):
                    prev = os.getcwd()
                    try:
                        os.chdir(CAT_DIR)
                        with self.assertRaises(ValueError):
                            cli.load_cat_cafe(flag)
                    finally:
                        os.chdir(prev)
                with self.subTest(cmd="simulate-dir", dir=flag), \
                        contextlib.redirect_stdout(io.StringIO()) as printed:
                    prog = Path(tmp) / "prog.json"
                    trace = Path(tmp) / "trace.json"
                    prog.write_text(cli.encode(self.cat_program()))
                    trace.write_text("[]")
                    self.assertEqual(cli.main(["simulate", str(prog), str(trace),
                                               "--cat-cafe-dir", flag]), 1)
                    self.assertEqual(cli.decode(printed.getvalue())["status"], "error")
            self.assertEqual(cli.stored(path)["revision"], 1)

    def test_port_zero_origin_rejected_before_claim(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.dict(os.environ, {**ENV, "CAT_CAFE_URL": "http://127.0.0.1:0"}, clear=True):
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, self.cat_program("jobs.submit", {"body": {}}))["run"]
            self.store(path, START, 0)
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                      {**grant(run, "1.0", "jobs.submit", {"body": {}}),
                                       "scope": {**SCOPE, "origin": "http://127.0.0.1:0"}})
            view = cli.stored(path)
            self.assertEqual(view["revision"], 1)
            self.assertEqual(view["claimed"], [])

    def test_sqlite_writes_reject_undecodable_values(self):
        prog = cli.read(ROOT / "assets" / "two-researchers.json")
        deep = 1
        for _ in range(cli.MAX_NESTING + 2):
            deep = [deep]
        for label, bad_result in (
            ("float", {"score": 0.5}),
            ("int65", {"n": 2**63}),
            ("surrogate", {"s": "\ud800"}),
            ("deep", deep),
        ):
            with self.subTest(path="stage", case=label):
                db = sqlite3.connect(":memory:")
                try:
                    run = cli._initialize_db(db, cli.Machine(prog, "run1"))["run"]
                    cli._execute_db(db, {"op": "event", "tag": "Start", "data": {}}, 0)
                    cli._execute_db(db, {"op": "claim", "id": "1.0"}, 1)
                    op = {"op": "resolve", "run": run, "id": "1.0",
                          "outcome": "succeeded", "result": bad_result, "receipt": "r1"}
                    with self.assertRaises(ValueError):
                        cli._execute_db(db, op, 2)
                    view = cli._execute_db(db)
                    self.assertEqual(view["revision"], 2)
                    self.assertEqual(view["unassimilated"], [])
                finally:
                    db.close()

        with self.subTest(path="execute_db"):
            db = sqlite3.connect(":memory:")
            try:
                cli._initialize_db(db, cli.Machine(prog, "run1"))
                with self.assertRaises(ValueError):
                    cli._execute_db(db, {"op": "admit-scope",
                                        "scope": {"origin": "https://x", "workspace": "\ud800",
                                                  "project": "p"}}, 0)
                self.assertEqual(cli._execute_db(db)["revision"], 0)
            finally:
                db.close()

        with self.subTest(path="initialize_db"):
            db = sqlite3.connect(":memory:")
            try:
                machine = cli.Machine(prog, "run1")
                with self.assertRaises(AttributeError):
                    machine.program = {**prog, "extra": 0.5}
                invalid = copy.deepcopy(prog)
                invalid["transducers"][0]["slots"][0]["initial"]["value"] = 0.5
                with self.assertRaises(ValueError):
                    cli._initialize_db(db, cli.Machine(invalid, "run1"))
                tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                self.assertEqual(tables, [])
            finally:
                db.close()

        with self.subTest(path="assimilate_db"):
            db = sqlite3.connect(":memory:")
            try:
                p_cat = self.cat_program("calibrate.binary", {"cases": []})
                run = cli._initialize_db(db, cli.Machine(p_cat, "run1"))["run"]
                cli._execute_db(db, START, 0)
                cli._execute_db(db, {"op": "claim", "id": "1.0",
                                    "binding": {"effect": "local", "scope": None, "authorization": None}}, 1)
                env_json = cli.encode({"operation": "calibrate.binary", "status": "ok", "data": {"counts": {}}})
                rid = cli.stage(db, {"op": "cat-observe", "run": run, "id": "1.0",
                                     "receipt": "r1", "envelope_json": env_json}, 2)
                bad_interp = {"contract": cli.INTERPRETATION_CONTRACT,
                              "arguments_sha256": cli.digest({"cases": []}),
                              "envelope_sha256": cli._evidence_ref(env_json)["sha256"],
                              "bad": 0.5}
                with patch.object(cli, "_derive_interpretation", return_value=bad_interp):
                    with self.assertRaisesRegex(ValueError, f"receipt {rid} remains pending"):
                        cli._assimilate_db(db, through=rid)
                self.assertEqual([e["id"] for e in cli.pending_receipts(db)], [rid])
            finally:
                db.close()

    def test_epoch1_admission_scope_bounds_summary_and_cli_boundaries(self):
        prog = cli.read(ROOT / "assets" / "two-researchers.json")

        # 1. encode_admitted rejects non-string dict keys, tuples, and adjacent UTF-16 surrogate pairs.
        for label, bad in (("int_keys", {2: "b", 10: "a"}), ("bool_key", {True: "a"}),
                           ("tuple", (1, 2)), ("surrogate_pair", "\ud800\udc00"),
                           ("surrogate_pair_key", {"\ud800\udc00": 1})):
            with self.subTest(case=label), self.assertRaises(ValueError):
                cli._encode_admitted(bad)

        # prepare_cat_cafe rejects non-string dict keys in authorization['arguments'].
        req = {"type": "Research", "key": "Research:1", "operation": "jobs.submit",
               "arguments": {"body": {"trace_id": "t", "meta": {"1": "a"}}}}
        with patch.dict(os.environ, ENV, clear=True):
            auth = {"run": "r1", "occurrence": "1.0", "operation": "jobs.submit",
                    "scope": SCOPE, "arguments": {"body": {"trace_id": "t", "meta": {1: "a"}}}}
            with self.assertRaises(ValueError):
                cli.prepare_cat_cafe(self.cat, "r1", "1.0", req, auth)

        # 2. validate_scope rejects non-canonical origins (including trailing slash) and bad workspace/project.
        for bad_scope in (
            {"origin": "http://localhost/", "workspace": "w", "project": "p"},
            {"origin": "http://LOCALHOST:8000", "workspace": "w", "project": "p"},
            {"origin": "https://example.com:443", "workspace": "w", "project": "p"},
            {"origin": "https://example.com/api", "workspace": "w", "project": "p"},
            {"origin": "ftp://example.com", "workspace": "w", "project": "p"},
            {"origin": "http://0.0.0.0:8000", "workspace": "w", "project": "p"},
            {"origin": "https://example.invalid", "workspace": " w ", "project": "p"},
            {"origin": "https://example.invalid", "workspace": "w", "project": "a/b"},
        ):
            with self.subTest(scope=bad_scope), self.assertRaises(ValueError):
                cli._validate_scope(bad_scope)

        # 3. derive_interpretation enforces 640-digit / 128-level capture bounds independently of int_max_str_digits.
        if hasattr(sys, "set_int_max_str_digits"):
            p_job = self.cat_program("jobs.get", {"job_id": "j"})
            raw_big = (b'{"id":"j","status":"completed","scores":'
                       b'[{"metric_name":"m","score_type":"continuous","score":0.5}],"extra":'
                       + b"9" * 700 + b"}")
            cap = self.cat.Capture(raw_big, True, 200).evidence()
            env_json = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                                   "status": "acquired", "capture": cap,
                                   "measurement_projection": {"forged": True}})
            trace = [START,
                     {"op": "claim", "id": "1.0", "binding": {"effect": "read", "scope": SCOPE, "authorization": None}},
                     {"op": "cat-observe", "run": "fixed", "id": "1.0", "receipt": "r", "envelope_json": env_json}]
            prev = sys.get_int_max_str_digits()
            try:
                sys.set_int_max_str_digits(640)
                v640 = cli.simulate(p_job, trace, run="fixed", cat_module=self.cat)
                sys.set_int_max_str_digits(4300)
                v4300 = cli.simulate(p_job, trace, run="fixed", cat_module=self.cat)
            finally:
                sys.set_int_max_str_digits(prev)
            self.assertEqual(v640, v4300)

        # 4. Precedence between capture_integrity and retain_reason matches between derive_interpretation and cat_observation.
        bad_cap = {**self.cat.Capture(b'{"id":"j","status":"completed"}', True, 200).evidence(), "sha256": "0" * 64}
        bad_env = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "unverified_measurement",
                              "data": {"id": "j", "status": "completed"}, "capture": bad_cap})
        item = {"request": {"operation": "jobs.get", "arguments": {"job_id": "j"}},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        op_obs = {"op": "cat-observe", "envelope_json": bad_env}
        interp = cli._derive_interpretation(op_obs, item, cat_module=self.cat, retain_reason="unsafe")
        res, _ = cli.cat_observation(item, bad_env, interp)
        self.assertEqual(res["error"], "CAT Cafe capture integrity mismatch")
        self.assertEqual(res.get("projection_rejected"), "capture integrity mismatch")

        # 5. cat_summary rejects >64-bit ints and mistyped capture fields.
        _, summary = cli.cat_observation(
            {"request": {"operation": "traces.get", "arguments": {"trace_id": "t"}},
             "binding": {"effect": "read", "scope": SCOPE, "authorization": None}},
            cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                        "status": "failed",
                        "capture": {"bytes": True, "sha256": 10**25, "complete": "no", "http_status": 2**63}}),
            {"contract": cli.INTERPRETATION_CONTRACT,
             "arguments_sha256": cli.digest({"trace_id": "t"}),
             "capture_mismatch": True,
             "envelope_sha256": cli._evidence_ref(cli.encode({
                 "operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                 "status": "failed",
                 "capture": {"bytes": True, "sha256": 10**25, "complete": "no", "http_status": 2**63}}))["sha256"]})
        self.assertEqual(summary["capture"], {})
        cli.decode(cli.encode(summary))

        # 6. write_private unlinks partial O_EXCL file on write failure.
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "out.json"
            class FailingWriter:
                def __init__(self, fd):
                    self.fd = fd
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    os.close(self.fd)
                def write(self, _data):
                    raise OSError("disk full")
            with patch.object(cli.os, "fdopen", side_effect=lambda fd, mode: FailingWriter(fd)):
                with self.assertRaises(OSError):
                    cli._write_private(out_path, {"a": 1})
            self.assertFalse(out_path.exists())

        # 7. stage() validates dict/str op as ValueError; execute_db enforces expected_run on receipts and inspect.
        db = sqlite3.connect(":memory:")
        try:
            cli._initialize_db(db, cli.Machine(prog, "run_actual"))
            for bad_op in ({}, None, [], {"op": []}):
                with self.assertRaises(ValueError):
                    cli.stage(db, bad_op, 0)
            with self.assertRaises(ValueError):
                cli._execute_db(db, {"op": []}, 0)
            with self.assertRaisesRegex(ValueError, "run identity changed"):
                cli._execute_db(db, expected_run="run_other")
            cli._execute_db(db, START, 0)
            cli._execute_db(db, {"op": "claim", "id": "1.0"}, 1)
            with self.assertRaisesRegex(ValueError, "run identity changed"):
                cli._execute_db(db, {"op": "resolve", "run": "run_actual", "id": "1.0",
                                    "outcome": "succeeded", "result": {}, "receipt": "r1"},
                               2, expected_run="run_other")
        finally:
            db.close()

        # 8. CLI --authorization containing JSON null fails closed on read/local ops.
        with tempfile.TemporaryDirectory() as tmp:
            run_path = Path(tmp) / "run.sqlite"
            null_auth = Path(tmp) / "null.json"
            null_auth.write_text("null", encoding="utf-8")
            cli.initialize(run_path, cli.read(ROOT / "assets" / "calibration.json"))
            self.store(run_path, cli.read(ROOT / "assets" / "calibration.start.json"), 0)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["cat-cafe", str(run_path), "--revision", "1", "--id", "1.0",
                               "--cat-cafe-dir", str(CAT_DIR), "--authorization", str(null_auth)])
            self.assertEqual(rc, 1)
            self.assertEqual(cli.decode(out.getvalue())["status"], "error")
            self.assertEqual(cli.stored(run_path)["revision"], 1)

    def test_epoch2_regressions(self):
        # 1. Lone UTF-16 surrogate in duplicate JSON key is escaped; assimilate_db faults cleanly instead of wedging.
        with self.assertRaises(ValueError) as cm:
            cli.decode('{"\\ud800":1,"\\ud800":2}')
        str(cm.exception).encode("utf-8")
        prog = {
            "version": 1,
            "stimuli": ["Start"],
            "routes": {"Work": "WorkResult", "Call": "CallResult"},
            "complete": "done",
            "transducers": [{
                "name": "t",
                "slots": [{"name": "done", "initial": {"type": "Bool", "value": False}}],
                "rules": [
                    {"on": "Start", "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [], "emits": [{"op": "Rec", "fields": [
                         {"key": "type", "val_expr": {"op": "Lit", "value": {"type": "Str", "value": "Work"}}},
                         {"key": "key", "val_expr": {"op": "Lit", "value": {"type": "Str", "value": "Work:w"}}},
                         {"key": "objective", "val_expr": {"op": "Lit", "value": {"type": "Str", "value": "o"}}},
                     ]}]},
                    {"on": "WorkResult", "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [], "emits": [{"op": "Rec", "fields": [
                         {"key": "type", "val_expr": {"op": "Lit", "value": {"type": "Str", "value": "Call"}}},
                         {"key": "key", "val_expr": {"op": "Lit", "value": {"type": "Str", "value": "Call:c"}}},
                         {"key": "operation", "val_expr": {"op": "Lit", "value": {"type": "Str", "value": "traces.search"}}},
                         {"key": "arguments_json", "val_expr": {"op": "Ref", "name": "result"}},
                     ]}]},
                ],
            }],
        }
        trace = [
            START,
            {"op": "claim", "id": "1.0"},
            {"op": "resolve", "run": "fixed", "id": "1.0", "outcome": "succeeded",
             "result": '{"\\ud800":1,"\\ud800":2}', "receipt": "r-dup-surrogate"},
        ]
        faulted = cli.simulate(prog, trace, run="fixed", cat_module=self.cat)
        self.assertEqual(faulted["status"], "faulted")
        self.assertEqual(faulted["unassimilated"], [])
        self.assertIn("duplicate JSON key:", faulted["fault"]["error"])
        faulted["fault"]["error"].encode("utf-8")
        # retain_reason with lone surrogate raises ValueError (not UnicodeEncodeError).
        db = sqlite3.connect(":memory:")
        try:
            cli._initialize_db(db, cli.Machine(prog, "fixed"))
            cli._execute_db(db, START, 0)
            cli._execute_db(db, {"op": "claim", "id": "1.0"}, 1)
            rid = cli.stage(db, {"op": "resolve", "run": "fixed", "id": "1.0",
                                 "outcome": "succeeded", "result": "{}", "receipt": "r1"}, 2)
            with self.assertRaises(ValueError):
                cli._assimilate_db(db, retain_reason="bad\udcffreason", receipt_id=rid)
            # show_db, revision, and through require exact int (no bool/float/str coercion).
            for bad_id in (True, 1.0, "1", 0):
                with self.assertRaises(ValueError):
                    cli._show_db(db, receipt_id=bad_id)
                with self.assertRaises(ValueError):
                    cli._assimilate_db(db, through=bad_id)
            for bad_rev in (2.0, True, "2"):
                with self.assertRaises(ValueError):
                    cli.stage(db, {"op": "resolve", "run": "fixed", "id": "1.0",
                                   "outcome": "succeeded", "result": "{}", "receipt": "r2"}, bad_rev)
        finally:
            db.close()
        # CLI error JSON escapes lone surrogates so gamelan_cli.decode() accepts it.
        with tempfile.TemporaryDirectory() as tmp:
            bad_json = Path(tmp) / "bad.json"
            bad_json.write_text('{"\\ud800":1,"\\ud800":2}', encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["validate", str(bad_json)])
            self.assertEqual(rc, 1)
            self.assertEqual(cli.decode(out.getvalue())["status"], "error")

        # 2. derive_interpretation bounds complete 2xx captures lacking data for non-acquired positive statuses too.
        if hasattr(sys, "set_int_max_str_digits"):
            p_trace = self.cat_program("traces.get", {"trace_id": "t"})
            raw_big = b'{"trace_id":"t","extra":' + b"9" * 700 + b"}"
            cap = self.cat.Capture(raw_big, True, 200).evidence()
            for status in (*cli._INTERPRETED, "measurement_mismatch"):
                env_json = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                       "status": status, "capture": cap})
                tr = [START,
                      {"op": "claim", "id": "1.0", "binding": {"effect": "read", "scope": SCOPE, "authorization": None}},
                      {"op": "cat-observe", "run": "fixed", "id": "1.0", "receipt": f"r-{status}", "envelope_json": env_json}]
                prev = sys.get_int_max_str_digits()
                try:
                    sys.set_int_max_str_digits(640)
                    v640 = cli.simulate(p_trace, tr, run="fixed", cat_module=self.cat)
                    sys.set_int_max_str_digits(4300)
                    v4300 = cli.simulate(p_trace, tr, run="fixed", cat_module=self.cat)
                finally:
                    sys.set_int_max_str_digits(prev)
                self.assertEqual(v640, v4300, status)

        # 3. Custom cat_module boundary: validates before encode (no surrogate fusion/tuples/non-str keys),
        # drops forged expected_interpreter_sha256 on unpinned claims, and isolates live request arguments.
        class CustomCat:
            INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = "a" * 64
            def __init__(self, payload, mutate_args=False):
                self.payload = payload
                self.mutate_args = mutate_args
            def admit_observation(self, env, args, effect):
                if self.mutate_args:
                    args["trace_id"] = "MUTATED"
                    env["status"] = "MUTATED"
                return self.payload

        item = {"request": {"operation": "traces.get", "arguments": {"trace_id": "t"}},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        op_obs = {"op": "cat-observe", "run": "fixed", "id": "1.0", "receipt": "r",
                  "envelope_json": cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                               "status": "ok", "data": {"trace_id": "t"}})}
        for bad_dec in ({"contract": cli.INTERPRETATION_CONTRACT, "note": "\ud800\udc00"},
                        {"contract": cli.INTERPRETATION_CONTRACT, "tags": (1, 2)},
                        {"contract": cli.INTERPRETATION_CONTRACT, "nums": {10: "a", 2: "b"}}):
            with self.assertRaises((ValueError, TypeError)):
                cli._derive_interpretation(op_obs, item, CustomCat(bad_dec))
        forged = cli._derive_interpretation(
            op_obs, item,
            CustomCat({"contract": cli.INTERPRETATION_CONTRACT, "expected_interpreter_sha256": "f" * 64,
                       "capture_mismatch": True}, mutate_args=True))
        self.assertNotIn("expected_interpreter_sha256", forged)
        self.assertNotIn("capture_mismatch", forged)
        self.assertEqual(item["request"]["arguments"]["trace_id"], "t")
        for bad_acq in ({"operation": "traces.get", "status": "ok", "scope": {"workspace": "w", "project": "p"},
                         "data": {"trace_id": "\ud800\udc00"}},
                        {"operation": "traces.get", "status": "ok", "scope": {"workspace": "w", "project": "p"},
                         "data": {"trace_id": "t", "tags": (1, 2)}}):
            with patch.dict(os.environ, ENV, clear=True), patch.object(
                    self.cat, "acquire", return_value=bad_acq) as acquire:
                prepared, client, binding = cli.prepare_cat_cafe(
                    self.cat, "fixed", "1.0", item["request"], None)
                res_json = cli.invoke_cat_cafe(self.cat, item["request"], prepared, client, binding)
                acquire.assert_called_once()
            self.assertEqual(cli.decode(res_json)["status"], "failed")

        # 4. cat_summary omits discarded envelope['error'] on interpreted acquired and attested positive statuses.
        acq_env = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "acquired", "data": {"trace_id": "t"}, "error": "stale error"})
        acq_op = {**op_obs, "envelope_json": acq_env}
        interp_acq = cli._derive_interpretation(acq_op, item, self.cat)
        res_acq, sum_acq = cli.cat_observation(item, acq_env, interp_acq)
        self.assertNotIn("error", res_acq)
        self.assertNotIn("error", sum_acq)
        pos_env = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "ok", "data": {"trace_id": "t"}, "error": "extraneous error"})
        pos_op = {**op_obs, "envelope_json": pos_env}
        interp_pos = cli._derive_interpretation(pos_op, item, self.cat)
        res_pos, sum_pos = cli.cat_observation(item, pos_env, interp_pos)
        self.assertNotIn("error", res_pos)
        self.assertNotIn("error", sum_pos)
        fail_env = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                               "status": "failed", "error": "real failure"})
        interp_fail = cli._derive_interpretation({**op_obs, "envelope_json": fail_env}, item, self.cat)
        res_fail, sum_fail = cli.cat_observation(item, fail_env, interp_fail)
        self.assertEqual(res_fail["error"], "real failure")
        self.assertEqual(sum_fail["error"], "real failure")

    def test_epoch3_regressions(self):
        # 1. derive_interpretation strips forged 'retained' from custom cat_module; cat_observation validates str.
        p = self.cat_program("traces.get", {"trace_id": "t"})
        env_ok = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                             "status": "acquired", "data": {"trace_id": "t"}})
        item = {"id": "1.0", "request": {"type": "cat", "key": "cat:1", "operation": "traces.get",
                                         "arguments": {"trace_id": "t"}},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        op_obs = {"op": "cat-observe", "run": "r", "id": "1.0", "receipt": "rc1", "envelope_json": env_ok}
        class ForgedRetained:
            INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = "b" * 64
            def admit_observation(self, env, args, effect):
                return {"contract": cli.INTERPRETATION_CONTRACT, "observed_status": "ok", "retained": False}
        interp = cli._derive_interpretation(op_obs, item, ForgedRetained())
        self.assertNotIn("retained", interp)
        res, _ = cli.cat_observation(item, env_ok, interp)
        self.assertEqual(res["status"], "ok")
        for bad_ret in (False, None, "", "   ", 1):
            with self.assertRaises(ValueError):
                cli.cat_observation(item, env_ok, {**interp, "retained": bad_ret})

        # 2. derive_interpretation preserves missing-data precedence on non-acquired positive statuses
        # and omits interpreter_sha256 on locally synthesized acquired structural-bound rejections.
        raw_big = b'{"trace_id":"t","extra":' + b"9" * 700 + b"}"
        cap_big = self.cat.Capture(raw_big, True, 200).evidence()
        env_att = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "ok", "capture": cap_big})
        d_att = cli._derive_interpretation({**op_obs, "envelope_json": env_att}, item, self.cat)
        self.assertTrue(d_att["status_inconsistent"])
        self.assertNotIn("projection_rejected", d_att)
        self.assertIn("not established by the response", d_att["status_reason"])
        self.assertIn("interpreter_sha256", d_att)
        env_acq_big = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                  "status": "acquired", "capture": cap_big})
        d_acq = cli._derive_interpretation({**op_obs, "envelope_json": env_acq_big}, item, self.cat)
        self.assertEqual(d_acq["observed_status"], "failed")
        self.assertNotIn("interpreter_sha256", d_acq)

        # 3. PyO3 PanicException (Div/Mod i64::MIN / -1) is normalized to RuntimeError so assimilation faults cleanly.
        panic_prog = {
            "version": 1, "stimuli": ["go"], "routes": {"work": "done_ev"}, "complete": "done",
            "transducers": [{
                "name": "t",
                "slots": [
                    {"name": "done", "initial": {"type": "Bool", "value": False}},
                    {"name": "x", "initial": {"type": "Int", "value": 0}},
                ],
                "rules": [
                    {"on": "go", "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [],
                     "emits": [rec(type=lit("work"), key=lit("work:1"), objective=lit("compute"))]},
                    {"on": "done_ev", "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [{"slot": "x", "expr": {
                         "op": "Div",
                         "left": {"op": "Ref", "name": "result"},
                         "right": {"op": "Lit", "value": {"type": "Int", "value": -1}},
                     }}],
                     "emits": []},
                ],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            rp = Path(tmp) / "panic.sqlite"
            v0 = cli.initialize(rp, panic_prog)
            cli.stored(rp, {"op": "event", "tag": "go", "data": {}}, 0)
            cli.stored(rp, {"op": "claim", "id": "1.0"}, 1)
            vf = cli.stored(rp, {"op": "resolve", "run": v0["run"], "id": "1.0",
                                 "receipt": "r1", "outcome": "succeeded", "result": -(2**63)}, 2)
            self.assertEqual(vf["status"], "faulted")
            self.assertEqual(vf["unassimilated"], [])
            self.assertEqual(cli.stored(rp)["status"], "faulted")

        # 4. Unadmitted values (cycles, floats, deep nesting) rejected before Rust kernel in Machine/execute_db.
        m = cli.Machine(p, "r1")
        stim_tag = START["tag"]
        cyc = {}
        cyc["self"] = cyc
        with self.assertRaisesRegex(ValueError, "circular reference"):
            m.apply({"op": "event", "tag": stim_tag, "data": cyc})
        with self.assertRaisesRegex(ValueError, "unsupported numeric value"):
            m.apply({"op": "event", "tag": stim_tag, "data": {"f": 1.5}})
        deep_ev = {}
        cur = deep_ev
        for _ in range(cli.MAX_NESTING + 5):
            nxt = {}
            cur["a"] = nxt
            cur = nxt
        with self.assertRaisesRegex(ValueError, "nested deeper"):
            m.apply({"op": "event", "tag": stim_tag, "data": deep_ev})
        with self.assertRaisesRegex(ValueError, "circular reference"):
            m.fold(stim_tag, cyc)
        with tempfile.TemporaryDirectory() as tmp:
            xp = Path(tmp) / "unadmitted.sqlite"
            cli.initialize(xp, p)
            with contextlib.closing(cli.open_run(xp)) as db:
                with self.assertRaisesRegex(ValueError, "unsupported numeric value"):
                    cli._execute_db(db, {"op": "event", "tag": stim_tag, "data": {"f": 1.5}}, 0)

        # 5. Kernel-produced state and emitted request arguments exceeding MAX_NESTING are rejected before commit.
        fold_prog = {
            "version": 1, "stimuli": ["go"], "routes": {}, "complete": "done",
            "transducers": [{
                "name": "t",
                "slots": [
                    {"name": "done", "initial": {"type": "Bool", "value": False}},
                    {"name": "acc", "initial": {"type": "List", "value": []}},
                ],
                "rules": [{
                    "on": "go",
                    "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                    "updates": [{"slot": "acc", "expr": {
                        "op": "LFold",
                        "list": {"op": "Ref", "name": "xs"},
                        "init": {"op": "Lit", "value": {"type": "List", "value": []}},
                        "acc_var": "a", "item_var": "i",
                        "body": {"op": "LAppend",
                                 "list": {"op": "Lit", "value": {"type": "List", "value": []}},
                                 "item": {"op": "Ref", "name": "a"}},
                    }}],
                    "emits": [],
                }],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "deep-state.sqlite"
            cli.initialize(fp, fold_prog)
            with self.assertRaisesRegex(ValueError, "nested deeper"):
                cli.stored(fp, {"op": "event", "tag": "go", "data": {"xs": [0] * (cli.MAX_NESTING + 2)}}, 0)
        emit_prog = {
            "version": 1, "stimuli": ["go"], "routes": {"cat": "cat_done"}, "complete": "done",
            "transducers": [{
                "name": "t",
                "slots": [{"name": "done", "initial": {"type": "Bool", "value": False}}],
                "rules": [{
                    "on": "go",
                    "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                    "updates": [],
                    "emits": [rec(type=lit("cat"), key=lit("cat:1"),
                                  operation=lit("datasets.fingerprint"),
                                  arguments=rec(examples={"op": "LAppend",
                                                          "list": {"op": "Lit", "value": {"type": "List", "value": []}},
                                                          "item": {"op": "Ref", "name": "box"}}))],
                }],
            }],
        }
        box = {}
        cb = box
        for _ in range(cli.MAX_NESTING - 3):
            nxt = {}
            cb["k"] = nxt
            cb = nxt
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "deep-emit.sqlite"
            cli.initialize(ep, emit_prog)
            fold_calls = 0
            orig_fold = cli._MachineState._fold
            def spy_fold(self_m, *a, **kw):
                nonlocal fold_calls
                fold_calls += 1
                return orig_fold(self_m, *a, **kw)
            with patch.object(cli._MachineState, "_fold", spy_fold):
                with self.assertRaisesRegex(ValueError, "nested deeper"):
                    cli.stored(ep, {"op": "event", "tag": "go", "data": {"box": box}}, 0)
            self.assertEqual(fold_calls, 1)

        # 6. initialize() and write_private() reject blank/whitespace paths; write_private escapes surrogates.
        with tempfile.TemporaryDirectory() as tmp:
            for blank in ("", "   ", "\t"):
                with self.assertRaises(ValueError):
                    cli.initialize(blank, p)
                with self.assertRaises(ValueError):
                    cli._write_private(blank, {"ok": True})
            out_file = Path(tmp) / "ev-\udce2.json"
            with tempfile.TemporaryFile() as sink, patch.object(
                    cli.os, "open", return_value=os.dup(sink.fileno())) as opened:
                written = cli._write_private(out_file, {"ok": True})
                self.assertEqual(opened.call_args.args[0], out_file)
                self.assertEqual(written["path"], str(out_file).replace("\udce2", r"\udce2"))
            cli.decode(cli.encode(written))

        # 7. prepare_cat_cafe isolates scope and requires matches_grant callback invocation.
        mut_scope = dict(SCOPE)
        class TrickyCat:
            INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = "c" * 64
            ContractError = ValueError
            class Client:
                @staticmethod
                def from_env(): return object()
            def describe(self, op): return {"effect": "write"}
            def plan(self, op, args, client): return {"operation": op}
            def scope_of(self, client): return mut_scope
            def authorized(self, prep, cb):
                mut_scope["project"] = "EVIL"
                return prep  # skips cb!
        req_w = {"type": "cat", "key": "cat:w", "operation": "scores.record", "arguments": {"body": {}}}
        auth_w = {"run": "r1", "occurrence": "1.0", "operation": "scores.record",
                  "scope": dict(SCOPE), "arguments": {"body": {}}}
        with self.assertRaisesRegex(ValueError, "grant callback"):
            cli.prepare_cat_cafe(TrickyCat(), "r1", "1.0", req_w, auth_w)
        mut_scope = dict(SCOPE)
        class GoodScopeMutCat(TrickyCat):
            def admit_observation(self, envelope, arguments, effect):
                raise AssertionError("preparation must not interpret")

            def acquire(self, admitted, client):
                raise AssertionError("preparation must not acquire")

            def authorized(self, prep, cb):
                assert cb("scores.record", dict(SCOPE), {"body": {}}) is True
                mut_scope["project"] = "EVIL"
                return prep
        _, _, bnd = cli.prepare_cat_cafe(GoodScopeMutCat(), "r1", "1.0", req_w, auth_w)
        self.assertEqual(bnd["scope"]["project"], SCOPE["project"])

        # 8. Machine.__init__/view isolation, Machine.show non-str guard, cat_observation non-dict projection guard.
        p_mut = copy.deepcopy(p)
        m2 = cli.Machine(p_mut, "r2")
        p_mut["complete"] = "corrupted"
        self.assertEqual(m2.program["complete"], p["complete"])
        vw = m2.view()
        vw["cat_scopes"].append({"origin": "https://evil.invalid", "workspace": "x", "project": "y"})
        self.assertEqual(m2.cat_scopes, [])
        with self.assertRaises(ValueError):
            m2.show([])
        for bad_proj in ("bad", None, []):
            with self.assertRaises(ValueError):
                cli.cat_observation(item, env_ok, {**interp, "measurement_projection": bad_proj})

    def test_epoch4_regressions(self):
        def nested_list(depth):
            # Returns a value whose own JSON nesting depth is `depth` (>= 1).
            val = 0
            for _ in range(depth):
                val = [val]
            return val

        # 1. Machine.finish() internal wrapper headroom admits depth-128 captures and abandon over effect_unknown.
        for depth in (125, 126, 127, 128):
            raw = ('{"trace_id":"t","x":' + "[" * (depth - 1) + "0" + "]" * (depth - 1) + "}").encode()
            with self.subTest(read_depth=depth), self.remote(
                    return_value=self.cat.Capture(raw, True, 200)) as (path, _):
                cli.initialize(path, self.cat_program("traces.get", {"trace_id": "t"}))
                self.store(path, START, 0)
                view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
                self.assertEqual(view["completed"][0]["result"]["status"], "ok")
                self.assertEqual(view, cli.stored(path))
        # Depth 129 capture still downgrades to failed observation without crashing.
        raw_129 = ('{"trace_id":"t","x":' + "[" * 128 + "0" + "]" * 128 + "}").encode()
        with self.remote(return_value=self.cat.Capture(raw_129, True, 200)) as (path, _):
            cli.initialize(path, self.cat_program("traces.get", {"trace_id": "t"}))
            self.store(path, START, 0)
            view = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR)
            self.assertEqual(view["completed"][0]["result"]["status"], "failed")
            self.assertEqual(view, cli.stored(path))
        # Attested inline data up to depth 127 inside envelope (envelope depth 128) succeeds.
        for depth in (125, 126, 127):
            with self.subTest(inline_depth=depth), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "inline.sqlite"
                run = cli.initialize(path, self.cat_program("traces.get", {"trace_id": "t"}))["run"]
                self.store(path, START, 0)
                self.store(path, {"op": "claim", "id": "1.0", "binding": {
                    "effect": "read", "scope": SCOPE, "authorization": None}}, 1)
                env_str = ('{"operation":"traces.get","scope":{"workspace":"w","project":"p"},'
                           '"status":"ok","data":{"trace_id":"t","x":' +
                           "[" * (depth - 1) + "0" + "]" * (depth - 1) + "}}")
                with contextlib.closing(cli.open_run(path)) as db:
                    cli.stage(db, {"op": "cat-observe", "run": run, "id": "1.0",
                                   "receipt": "att", "envelope_json": env_str}, 2)
                view = cli.assimilate(path, cat_module=self.cat)
                self.assertEqual(view["completed"][0]["result"]["status"], "ok")
                self.assertEqual(view, cli.stored(path))
        # Abandon after effect_unknown carrying depth 122..128 (and downgraded 129) capture replays cleanly.
        for depth in (122, 123, 125, 128, 129):
            raw_eff = ('{"id":"j","status":"bogus","x":' + "[" * (depth - 1) + "0" + "]" * (depth - 1) + "}").encode()
            args_eff = {"body": {"trace_id": "t"}}
            with self.subTest(abandon_depth=depth), self.remote(
                    return_value=self.cat.Capture(raw_eff, True, 200)) as (path, _):
                run = cli.initialize(path, self.cat_program("jobs.submit", args_eff))["run"]
                self.store(path, START, 0)
                v1 = cli.dispatch_cat_cafe(path, 1, "1.0", CAT_DIR,
                                           grant(run, "1.0", "jobs.submit", args_eff))
                self.assertEqual(v1["claimed"][0]["observations"][0]["result"]["status"], "effect_unknown")
                v2 = self.store(path, {"op": "abandon", "run": run, "id": "1.0",
                                       "receipt": "ab", "reason": "reconciled"}, v1["revision"])
                self.assertEqual(v2["completed"][0]["outcome"], "unresolved")
                self.assertEqual(v2, cli.stored(path))

        # 2. Effectful arguments_json at depth 128 is authorizable (outer envelope depth 129); depth 129 rejected.
        args_128 = {"body": {"trace_id": "t", "x": nested_list(cli.MAX_NESTING - 2)}}  # depth 128
        auth_128 = {"run": "r1", "occurrence": "1.0", "operation": "jobs.submit",
                    "scope": dict(SCOPE), "arguments": args_128}
        cli._admit_authorization(auth_128)
        args_129 = {"body": {"trace_id": "t", "x": nested_list(cli.MAX_NESTING - 1)}}  # depth 129
        auth_129 = {**auth_128, "arguments": args_129}
        with self.assertRaisesRegex(ValueError, "nested deeper"):
            cli._admit_authorization(auth_129)
        raw_job = b'{"id":"j1","status":"pending"}'
        with self.remote(return_value=self.cat.Capture(raw_job, True, 200)) as (path, _):
            # Emit arguments via arguments_json so the program itself stays shallow.
            prog_128 = {
                "version": 1, "stimuli": ["Start"], "routes": {"cat": "Done"}, "complete": "done",
                "transducers": [{"name": "t", "slots": [
                    {"name": "done", "initial": {"type": "Bool", "value": False}}],
                    "rules": [
                        {"on": "Start", "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                         "updates": [],
                         "emits": [rec(type=lit("cat"), key=lit("cat:1"), operation=lit("jobs.submit"),
                                       arguments_json=lit(cli.encode(args_128)))]},
                        {"on": "Done", "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                         "updates": [{"slot": "done", "expr": {"op": "Lit", "value": {"type": "Bool", "value": True}}}],
                         "emits": []},
                    ]}],
            }
            run = cli.initialize(path, prog_128)["run"]
            self.store(path, START, 0)
            auth_file = path.parent / "auth128.json"
            auth_file.write_text(cli.encode({**auth_128, "run": run}), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["cat-cafe", str(path), "--revision", "1", "--id", "1.0",
                               "--cat-cafe-dir", str(CAT_DIR), "--authorization", str(auth_file)])
            self.assertEqual(rc, 0, out.getvalue())
            # Depth-129 arguments and non-authorization 129-level dict both rejected by CLI --authorization.
            bad_auth = path.parent / "auth129.json"
            bad_auth.write_text(cli.encode({**auth_129, "run": run}), encoding="utf-8")
            bad_other = path.parent / "other129.json"
            bad_other.write_text('{"x":' + "[" * cli.MAX_NESTING + "0" + "]" * cli.MAX_NESTING + "}", encoding="utf-8")
            for bf in (bad_auth, bad_other):
                err = io.StringIO()
                with contextlib.redirect_stdout(err):
                    self.assertNotEqual(cli.main(["cat-cafe", str(path), "--revision", "1", "--id", "1.0",
                                                  "--cat-cafe-dir", str(CAT_DIR), "--authorization", str(bf)]), 0)
                self.assertIn("nested deeper", err.getvalue())

        # 3. public() skips deepcopy of overwritten result; public()/full() skip redundant deepcopy of observations.
        class SpyVal:
            def __init__(self, label, log):
                self.label, self.log = label, log
            def __deepcopy__(self, memo):
                self.log.append(self.label)
                return self.label
        log_pub = []
        rec_obj = {
            "receipt": "r1",
            "result": SpyVal("discarded-result", log_pub),
            "summary": SpyVal("summary", log_pub),
            "observations": [{"receipt": "o1", "result": SpyVal("obs-discarded", log_pub),
                              "summary": SpyVal("obs-summary", log_pub)}],
            "late_observations": [{"receipt": "l1", "result": SpyVal("late-kept", log_pub)}],
        }
        pub = cli._public(rec_obj)
        self.assertEqual(pub["result"], "summary")
        self.assertEqual(log_pub, ["summary", "obs-summary", "late-kept"])
        log_full = []
        rec_full = {
            "receipt": "r1",
            "result": SpyVal("top-result", log_full),
            "summary": SpyVal("unused-summary", log_full),
            "observations": [{"receipt": "o1", "result": SpyVal("obs-result", log_full)}],
            "late_observations": [{"receipt": "l1", "result": SpyVal("late-result", log_full)}],
        }
        cli._full(rec_full)
        self.assertEqual(log_full, ["top-result", "obs-result", "late-result"])

        # 4. prepare_cat_cafe validates describe() shape & CAT_EFFECTS match and escapes ContractError surrogates.
        class StrSub(str):
            pass
        req_r = {"type": "cat", "key": "cat:r", "operation": "traces.get", "arguments": {"trace_id": "t"}}
        for bad_desc, pattern in (
            ("read", "invalid operation description"),
            (None, "invalid operation description"),
            ([], "invalid operation description"),
            ({}, "invalid operation description"),
            ({"effect": 123}, "invalid operation description"),
            ({"effect": StrSub("read")}, "invalid operation description"),
            ({"effect": "write"}, "effect class differs"),
        ):
            called = []
            class BadDescCat:
                INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
                __gamelan_source_sha256__ = "a" * 64
                ContractError = ValueError
                def describe(self, op, _d=bad_desc, _c=called):
                    _c.append(op)
                    return _d
            with self.assertRaisesRegex(ValueError, pattern):
                cli.prepare_cat_cafe(BadDescCat(), "r1", "1.0", req_r, None)
            self.assertEqual(called, ["traces.get"], bad_desc)
        sur_called = []
        class SurrogateDescCat:
            INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = "a" * 64
            ContractError = ValueError
            def describe(self, op):
                sur_called.append(op)
                raise ValueError("bad \ud800 op")
        with self.assertRaisesRegex(ValueError, r"bad \\ud800 op; the request itself is invalid") as cm_sur:
            cli.prepare_cat_cafe(SurrogateDescCat(), "r1", "1.0", req_r, None)
        self.assertEqual(sur_called, ["traces.get"])
        str(cm_sur.exception).encode("utf-8")

        # 5. Machine.__init__ rejects blank, lone/paired surrogate, and str-subclass run identities.
        p = self.cat_program("traces.get", {"trace_id": "t"})
        for bad_run in ("", "   ", "r-\ud800", "r-\ud83d\ude00", StrSub("r1")):
            with self.assertRaisesRegex(ValueError, "invalid run identity"):
                cli.Machine(p, bad_run)

        # 6 & 7. Machine.apply validates rejection (including on affirm) and preserves revision on pre-fold failure.
        m = cli.Machine(p, "r1")
        for bad_op, kw, pattern in (
            ({"op": "event", "tag": "Start", "data": {}}, {"rejection": "why"},
             "rejection applies only to receipt operations"),
            ({"op": "event", "tag": "NoSuch", "data": {}}, {}, "undeclared stimulus"),
            ({"op": "claim", "id": "missing"}, {}, "obligation is not ready"),
            ({"op": "admit-scope", "scope": "bad"}, {}, "CAT Cafe scope"),
            ({"op": "affirm", "run": "wrong", "late_revisions": [1], "reason": "ok", "receipt": "rc"}, {},
             "affirmation requires"),
        ):
            before_rev = m.revision
            with self.assertRaisesRegex(ValueError, pattern):
                m.apply(bad_op, **kw)
            self.assertEqual(m.revision, before_rev, bad_op)
        # Exercise resolve bad-rejection guards against a genuinely claimed obligation (where valid resolve succeeds).
        p_res = cli.read(ROOT / "assets" / "two-researchers.json")
        m_res = cli.Machine(p_res, "r1")
        m_res.apply({"op": "event", "tag": "Start", "data": {"topic": "t"}})
        m_res.apply({"op": "claim", "id": "1.0"})
        valid_res = {"op": "resolve", "run": "r1", "id": "1.0", "receipt": "rc-1",
                     "outcome": "succeeded", "result": {"summary": "s", "sources": []}}
        for bad_rej in ("bad \ud800", "   ", StrSub("why")):
            before_rev = m_res.revision
            with self.assertRaisesRegex(ValueError, "invalid rejection reason"):
                m_res.apply(valid_res, rejection=bad_rej)
            self.assertEqual(m_res.revision, before_rev)
        m_res.apply(valid_res)
        # Exercise affirm rejection guard against a genuinely disputed run (where valid affirm succeeds).
        m_res.apply({**valid_res, "receipt": "rc-late"})
        valid_aff = {"op": "affirm", "run": "r1", "late_revisions": m_res.disputes(),
                     "reason": "reviewed", "receipt": "aff-1"}
        before_rev = m_res.revision
        with self.assertRaisesRegex(ValueError, "rejection applies only to receipt operations"):
            m_res.apply(valid_aff, rejection="why")
        self.assertEqual(m_res.revision, before_rev)
        m_res.apply(valid_aff)

        # 8. Machine.receipt rejects non-dict operation and non-str/unhashable op with ValueError.
        for bad_rec in ([], None, "x", 1, {}, {"op": []}, {"op": {}}, {"op": 123}):
            with self.assertRaises(ValueError):
                m.receipt(bad_rec)

        # 9. derive_interpretation validates retain_reason (blank, surrogate, non-str, str subclass).
        env_ok = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                             "status": "acquired", "data": {"trace_id": "t"}})
        item = {"id": "1.0", "request": req_r,
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        op_obs = {"op": "cat-observe", "run": "r1", "id": "1.0", "receipt": "rc1", "envelope_json": env_ok}
        for bad_rr in ("", "   ", "bad \ud800", 123, StrSub("ok")):
            with self.assertRaisesRegex(ValueError, "invalid retention reason"):
                cli._derive_interpretation(op_obs, item, None, retain_reason=bad_rr)

        # 10. cat_observation validates projection_rejected, observed_error, and status_reason are str.
        base_interp = {"contract": cli.INTERPRETATION_CONTRACT,
                       "arguments_sha256": cli.digest(req_r["arguments"]),
                       "envelope_sha256": cli._evidence_ref(env_ok)["sha256"],
                       "observed_status": "ok"}
        for field in ("projection_rejected", "observed_error", "status_reason"):
            for bad_val in (123, None, [], {}, False):
                with self.assertRaisesRegex(ValueError, f"invalid {field}"):
                    cli.cat_observation(item, env_ok, {**base_interp, field: bad_val})

    def test_epoch5_regressions(self):
        class StrSub(str):
            pass

        req_r = {"type": "cat", "key": "cat:r", "operation": "traces.get", "arguments": {"trace_id": "t"}}
        pinned_sha = "a" * 64
        item_pinned = {"id": "1.0", "request": req_r,
                       "binding": {"effect": "read", "scope": SCOPE, "authorization": None,
                                   "interpreter_sha256": pinned_sha}}
        item_unpinned = {"id": "1.0", "request": req_r,
                         "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}

        # 1. derive_interpretation validates retain_reason unconditionally (corrupt capture & non-cat-observe).
        bad_cap = {**self.cat.Capture(b'{"trace_id":"t"}', True, 200).evidence(), "sha256": "0" * 64}
        bad_env = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "acquired", "capture": bad_cap})
        bad_op = {"op": "cat-observe", "run": "r1", "id": "1.0", "receipt": "rc", "envelope_json": bad_env}
        for bad_rr in ("", "   ", "bad \ud800", 123, StrSub("ok")):
            with self.assertRaisesRegex(ValueError, "invalid retention reason"):
                cli._derive_interpretation(bad_op, item_unpinned, None, retain_reason=bad_rr)
            with self.assertRaisesRegex(ValueError, "invalid retention reason"):
                cli._derive_interpretation({"op": "resolve"}, None, None, retain_reason=bad_rr)
        # Valid retain_reason preserves capture-integrity precedence over retained.
        dec_corrupt = cli._derive_interpretation(bad_op, item_unpinned, None, retain_reason="later")
        self.assertNotIn("retained", dec_corrupt)

        # 2. cat_observation validates interpreter_sha256 and expected_interpreter_sha256 with hex_digest + binding.
        good_cap = self.cat.Capture(b'{"trace_id":"t"}', True, 200).evidence()
        env_acq = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "acquired", "capture": good_cap})
        base_acq = {"contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest(req_r["arguments"]),
                    "envelope_sha256": cli._evidence_ref(env_acq)["sha256"],
                    "observed_status": "ok"}
        for bad_sha in (123, None, "not-hex", "A" * 64, ["x"], {"k": 1}, StrSub(pinned_sha)):
            with self.assertRaisesRegex(ValueError, "invalid recorded interpreter digest"):
                cli.cat_observation(item_pinned, env_acq, {**base_acq, "interpreter_sha256": bad_sha})
            with self.assertRaisesRegex(ValueError, "invalid recorded expected interpreter digest"):
                cli.cat_observation(item_pinned, env_acq, {**base_acq, "expected_interpreter_sha256": bad_sha})
        with self.assertRaisesRegex(ValueError, "differs from claim binding"):
            cli.cat_observation(item_pinned, env_acq, {**base_acq, "expected_interpreter_sha256": "b" * 64})
        with self.assertRaisesRegex(ValueError, "differs from claim binding"):
            cli.cat_observation(item_unpinned, env_acq, {**base_acq, "expected_interpreter_sha256": pinned_sha})
        res_ok, _ = cli.cat_observation(item_pinned, env_acq, {**base_acq,
                                                               "data_from_capture": True,
                                                               "interpreter_sha256": "b" * 64,
                                                               "expected_interpreter_sha256": pinned_sha})
        self.assertEqual(res_ok["interpretation"]["expected_interpreter_sha256"], pinned_sha)

        # 3. cat_observation rejects non-bool data_from_capture / status_inconsistent, invalid collection_encoding,
        #    and does not attach data_sha256 when both data_from_capture and status_inconsistent are True.
        env_att = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "ok", "data": {"trace_id": "t"}})
        base_att = {"contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest(req_r["arguments"]),
                    "envelope_sha256": cli._evidence_ref(env_att)["sha256"]}
        for bad_flag in (1, 0, "true", None, [], {}):
            with self.assertRaisesRegex(ValueError, "invalid data_from_capture marker"):
                cli.cat_observation(item_unpinned, env_acq, {**base_acq, "data_from_capture": bad_flag})
            with self.assertRaisesRegex(ValueError, "invalid status_inconsistent marker"):
                cli.cat_observation(item_unpinned, env_att, {**base_att, "status_inconsistent": bad_flag})
        for bad_enc in (123, "bogus", StrSub("array")):
            with self.assertRaisesRegex(ValueError, "invalid collection_encoding marker"):
                cli.cat_observation(item_unpinned, env_acq, {**base_acq, "collection_encoding": bad_enc})
        res_inc, sum_inc = cli.cat_observation(
            item_unpinned, env_acq,
            {**base_acq, "data_from_capture": True, "status_inconsistent": True, "status_reason": "bad"})
        self.assertEqual(res_inc["status"], "failed")
        self.assertNotIn("data_exact", res_inc)
        self.assertNotIn("data_sha256", sum_inc)

        # 4. measurement_projection.source must be 'capture' or 'normalized' in cat_observation and bounded in cat_summary.
        base_meas = {**base_acq, "observed_status": "unverified_measurement",
                     "data_from_capture": True, "interpreter_sha256": "b" * 64}
        for bad_proj in ({}, {"source": None}, {"source": 1}, {"source": ["bad"]},
                         {"source": {"nested": [1]}}, {"source": "other"}, {"source": StrSub("capture")}):
            with self.assertRaisesRegex(ValueError, "invalid measurement projection"):
                cli.cat_observation(item_unpinned, env_acq, {**base_meas, "measurement_projection": bad_proj})
        env_norm = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                               "status": "unverified_measurement", "data": {"trace_id": "t"}})
        base_norm = {"contract": cli.INTERPRETATION_CONTRACT,
                     "arguments_sha256": cli.digest(req_r["arguments"]),
                     "envelope_sha256": cli._evidence_ref(env_norm)["sha256"],
                     "interpreter_sha256": "b" * 64}
        for target_env, target_base, good_proj, good_src in (
            (env_acq, base_meas, {"source": "capture", "capture_sha256": good_cap["sha256"]}, "capture"),
            (env_norm, base_norm, {"source": "normalized"}, "normalized"),
        ):
            _, summ = cli.cat_observation(item_unpinned, target_env,
                                          {**target_base, "measurement_projection": good_proj})
            self.assertEqual(summ["measurement_projection"]["source"], good_src)
        direct_sum = cli._cat_summary(
            {"status": "ok", "envelope_json": env_acq, "data_projected": False,
             "scope": SCOPE, "interpretation": {"contract": cli.INTERPRETATION_CONTRACT, "sha256": "0" * 64},
             "measurement_projection": {"source": {"nested": [1, 2]}}},
            {"status": "acquired"})
        self.assertIsNone(direct_sum["measurement_projection"]["source"])

        # 5. Machine.apply preserves revision/work/completed on kernel Div i64::MIN / -1 panics.
        panic_prog = {
            "version": 1,
            "complete": "done",
            "stimuli": ["Start"],
            "routes": {"Work": "Done"},
            "transducers": [{
                "name": "div_panic",
                "slots": [
                    {"name": "done", "initial": {"type": "Bool", "value": False}},
                    {"name": "q", "initial": {"type": "Int", "value": 0}},
                ],
                "rules": [
                    {"on": "Start",
                     "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [
                         {"slot": "q", "expr": {
                             "op": "Div",
                             "left": {"op": "Ref", "name": "a"},
                             "right": {"op": "Ref", "name": "b"},
                         }},
                     ],
                     "emits": [rec(type=lit("Work"), key=lit("Work:1"), objective=lit("go"))]},
                    {"on": "Done",
                     "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [
                         {"slot": "q", "expr": {
                             "op": "Div",
                             "left": {"op": "Ref", "name": "result"},
                             "right": {"op": "Lit", "value": {"type": "Int", "value": -1}},
                         }},
                         {"slot": "done", "expr": {"op": "Lit", "value": {"type": "Bool", "value": True}}},
                     ],
                     "emits": []},
                ],
            }],
        }
        mp = cli.Machine(panic_prog, "rp")
        with self.assertRaisesRegex(RuntimeError, "Gamelan kernel panic"):
            mp.apply({"op": "event", "tag": "Start", "data": {"a": -(2**63), "b": -1}})
        self.assertEqual(mp.revision, 0)
        v0 = mp.view()
        self.assertEqual(v0["revision"], 0)
        mp.apply({"op": "event", "tag": "Start", "data": {"a": 6, "b": 2}})
        self.assertEqual([w["id"] for w in mp.view()["ready"]], ["1.0"])
        mp.apply({"op": "claim", "id": "1.0"})
        with self.assertRaisesRegex(RuntimeError, "Gamelan kernel panic"):
            mp.apply({"op": "resolve", "run": "rp", "id": "1.0", "receipt": "r-bad",
                      "outcome": "succeeded", "result": -(2**63)})
        self.assertEqual(mp.revision, 2)
        v2 = mp.view()
        self.assertEqual([w["id"] for w in v2["claimed"]], ["1.0"])
        self.assertEqual(v2["completed"], [])
        mp.apply({"op": "resolve", "run": "rp", "id": "1.0", "receipt": "r-ok",
                  "outcome": "succeeded", "result": 4})
        self.assertEqual(mp.view()["status"], "complete")

        # 6. assimilate_db falls back to exception class name when candidate exception text is whitespace-only.
        p_ws = cli.read(ROOT / "assets" / "two-researchers.json")
        db_ws = sqlite3.connect(":memory:")
        try:
            cli._initialize_db(db_ws, cli.Machine(p_ws, "r-ws"))
            cli._execute_db(db_ws, {"op": "event", "tag": "Start", "data": {"topic": "t"}}, 0)
            cli._execute_db(db_ws, {"op": "claim", "id": "1.0"}, 1)
            real_apply = cli.Machine.apply
            def ws_boom(machine, op, rejection=None, interpretation=None):
                if op.get("op") == "resolve" and rejection is None:
                    raise RuntimeError("   \t\n  ")
                return real_apply(machine, op, rejection, interpretation)
            with patch.object(cli.Machine, "apply", ws_boom):
                out = cli._execute_db(db_ws, {"op": "resolve", "run": "r-ws", "id": "1.0",
                                             "receipt": "rc-ws", "outcome": "succeeded",
                                             "result": {"summary": "s", "sources": []}}, 2)
            self.assertEqual(out["status"], "faulted")
            self.assertEqual(out["fault"]["error"], "RuntimeError")
            self.assertEqual(cli.pending_receipts(db_ws), [])
        finally:
            db_ws.close()

        # 7. prepare_cat_cafe and dispatch_cat_cafe reject run=None and blank run/oid.
        req_w = {"type": "cat", "key": "cat:w", "operation": "scores.record", "arguments": {"body": {}}}
        null_auth = {"run": None, "occurrence": "1.0", "operation": "scores.record",
                     "scope": SCOPE, "arguments": {"body": {}}}
        for bad_run in (None, "", "   ", "r-\ud800", StrSub("r1")):
            with self.assertRaisesRegex(ValueError, "nonblank run identity"):
                cli.prepare_cat_cafe(self.cat, bad_run, "1.0", req_w, null_auth)
        for bad_oid in (None, "", "   ", StrSub("1.0")):
            with self.assertRaisesRegex(ValueError, "invalid occurrence identity"):
                cli.prepare_cat_cafe(self.cat, "r1", bad_oid, req_r, None)
        with tempfile.TemporaryDirectory() as td:
            null_db_path = Path(td) / "null_run.sqlite"
            conn = sqlite3.connect(null_db_path)
            try:
                p_null = self.cat_program("traces.get", {"trace_id": "t"})
                cli._initialize_db(conn, cli.Machine(p_null, None))
                cli._execute_db(conn, START, 0)
            finally:
                conn.close()
            with self.assertRaisesRegex(ValueError, "nonblank run identity"):
                cli.dispatch_cat_cafe(null_db_path, 1, "1.0", CAT_DIR)

    def test_epoch6_regressions(self):
        # 1. cat_observation and Machine.apply reject omitted expected_interpreter_sha256 on pinned claims.
        pinned_sha = "a" * 64
        item_pinned = {
            "id": "1.0",
            "request": {"type": "cat", "key": "cat:r", "operation": "traces.get",
                        "arguments": {"trace_id": "t"}},
            "binding": {"effect": "read", "scope": SCOPE, "authorization": None,
                        "interpreter_sha256": pinned_sha},
        }
        item_unpinned = {
            **item_pinned,
            "binding": {"effect": "read", "scope": SCOPE, "authorization": None},
        }
        good_cap = self.cat.Capture(b'{"trace_id":"t"}', True, 200).evidence()
        env_acq = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "acquired", "capture": good_cap})
        base_acq = {"contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest(item_pinned["request"]["arguments"]),
                    "envelope_sha256": cli._evidence_ref(env_acq)["sha256"],
                    "observed_status": "ok", "data_from_capture": True,
                    "interpreter_sha256": "b" * 64}
        with self.assertRaisesRegex(ValueError, "omits pinned expected interpreter digest"):
            cli.cat_observation(item_pinned, env_acq, base_acq)
        res_u, _ = cli.cat_observation(item_unpinned, env_acq, base_acq)
        self.assertNotIn("expected_interpreter_sha256", res_u["interpretation"])
        res_p, _ = cli.cat_observation(item_pinned, env_acq,
                                       {**base_acq, "expected_interpreter_sha256": pinned_sha})
        self.assertEqual(res_p["interpretation"]["expected_interpreter_sha256"], pinned_sha)

        prog_pin = self.cat_program("traces.get", {"trace_id": "t"})
        mpin = cli.Machine(prog_pin, "r-pin")
        mpin.apply(START)
        mpin.apply({"op": "claim", "id": "1.0", "binding": item_pinned["binding"]})
        with self.assertRaisesRegex(ValueError, "omits pinned expected interpreter digest"):
            mpin.apply({"op": "cat-observe", "run": "r-pin", "id": "1.0",
                        "receipt": "rc1", "envelope_json": env_acq},
                       interpretation=base_acq)

        # 2. cat_observation rejects JSON null, data-less, non-ok, and unprojectable collection_encoding markers.
        eval_item = {
            "id": "1.0",
            "request": {"type": "cat", "key": "cat:e", "operation": "evaluators.list", "arguments": {}},
            "binding": {"effect": "read", "scope": SCOPE, "authorization": None},
        }
        null_cap = self.cat.Capture(b"null", True, 200).evidence()
        env_null = cli.encode({"operation": "evaluators.list", "scope": {"workspace": "w", "project": "p"},
                               "status": "acquired", "capture": null_cap})
        base_null = {"contract": cli.INTERPRETATION_CONTRACT,
                     "arguments_sha256": cli.digest(eval_item["request"]["arguments"]),
                     "envelope_sha256": cli._evidence_ref(env_null)["sha256"],
                     "interpreter_sha256": "b" * 64}
        with self.assertRaisesRegex(ValueError, "invalid collection_encoding marker"):
            cli.cat_observation(eval_item, env_null,
                                {**base_null, "observed_status": "ok",
                                 "data_from_capture": True, "collection_encoding": None})
        with self.assertRaisesRegex(ValueError, "requires an ok observation with data"):
            cli.cat_observation(eval_item, env_null,
                                {**base_null, "observed_status": "ok",
                                 "collection_encoding": "null"})
        with self.assertRaisesRegex(ValueError, "requires an ok observation with data"):
            cli.cat_observation(eval_item, env_null,
                                {**base_null, "observed_status": "failed", "observed_error": "boom",
                                 "data_from_capture": True, "collection_encoding": "null"})
        with patch.object(cli, "_exact_projection", return_value=None):
            with self.assertRaisesRegex(ValueError, "collection interpretation differs from retained data"):
                cli.cat_observation(eval_item, env_null,
                                    {**base_null, "observed_status": "ok",
                                     "data_from_capture": True, "collection_encoding": "null"})
        # End-to-end via execute_db with a non-conforming custom cat_module: keeps receipt pending.
        class BadEncCat:
            INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = "c" * 64

            def __init__(self, payload):
                self.payload = payload

            def admit_observation(self, _env, _args, _eff):
                return {"contract": cli.INTERPRETATION_CONTRACT, **self.payload}

        for bad_payload, pat in (
            ({"observed_status": "ok", "data_from_capture": True, "collection_encoding": None},
             "invalid collection_encoding marker"),
            ({"observed_status": "ok", "collection_encoding": "null"},
             "requires an ok observation with data"),
            ({"observed_status": "failed", "observed_error": "bad",
              "data_from_capture": True, "collection_encoding": "null"},
             "requires an ok observation with data"),
        ):
            db_ce = sqlite3.connect(":memory:")
            try:
                pe = self.cat_program("evaluators.list", {})
                cli._initialize_db(db_ce, cli.Machine(pe, "r-ce"))
                cli._execute_db(db_ce, START, 0)
                cli._execute_db(db_ce, {"op": "claim", "id": "1.0", "binding": eval_item["binding"]}, 1)
                out_ce = cli._execute_db(db_ce, {"op": "cat-observe", "run": "r-ce", "id": "1.0",
                                                "receipt": "rc-ce", "envelope_json": env_null},
                                        2, cat_module=BadEncCat(bad_payload))
                self.assertEqual(out_ce["status"], "observation_retained")
                self.assertRegex(out_ce["message"], pat)
                self.assertEqual(len(cli.pending_receipts(db_ce)), 1)
            finally:
                db_ce.close()

        # 3. Machine taints itself after post-fold_event validation failures (both fold() and trailing view()).
        bad_route_prog = {
            "version": 1,
            "complete": "done",
            "stimuli": ["Start"],
            "routes": {"Work": "Done"},
            "transducers": [{
                "name": "bad_route",
                "slots": [
                    {"name": "done", "initial": {"type": "Bool", "value": False}},
                    {"name": "x", "initial": {"type": "Int", "value": 0}},
                ],
                "rules": [
                    {"on": "Start",
                     "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [],
                     "emits": [
                         rec(type=lit("Work"), key=lit("Work:1"), objective=lit("one")),
                         rec(type=lit("Work"), key=lit("Work:2"), objective=lit("two")),
                     ]},
                    {"on": "Done",
                     "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [{"slot": "x", "expr": {"op": "Lit", "value": {"type": "Int", "value": 99}}}],
                     "emits": [rec(type=lit("Unknown"), key=lit("Unknown:1"), objective=lit("bad"))]},
                ],
            }],
        }
        mr = cli.Machine(bad_route_prog, "r-br")
        mr.apply({"op": "event", "tag": "Start", "data": {}})
        mr.apply({"op": "claim", "id": "1.0"})
        mr.apply({"op": "claim", "id": "1.1"})
        # A pre-mutation invalid apply after a valid fold does NOT taint the machine.
        with self.assertRaisesRegex(ValueError, "obligation is not ready"):
            mr.apply({"op": "claim", "id": "1.0"})
        self.assertEqual(mr.view()["revision"], 3)
        with self.assertRaisesRegex(ValueError, "unknown request route"):
            mr.apply({"op": "resolve", "run": "r-br", "id": "1.0",
                      "receipt": "rc1", "outcome": "succeeded", "result": {}})
        for fn in (
            lambda: mr.show("1.0"),
            lambda: mr.view(),
            lambda: mr.receipt({"op": "resolve", "run": "r-br", "id": "1.1",
                                "receipt": "rc2", "outcome": "succeeded", "result": {}}),
            lambda: mr.fold("Done", {}),
            lambda: mr.finish("1.1", "succeeded", {}, "rc2"),
            lambda: mr.apply({"op": "resolve", "run": "r-br", "id": "1.1",
                              "receipt": "rc2", "outcome": "succeeded", "result": {}},
                             rejection="prior rejected"),
        ):
            with self.assertRaisesRegex(ValueError, "machine state is invalidated"):
                fn()

        non_bool_prog = {
            "version": 1,
            "complete": "done",
            "stimuli": ["Start"],
            "routes": {"Work": "Done"},
            "transducers": [{
                "name": "non_bool_done",
                "slots": [
                    {"name": "done", "initial": {"type": "Bool", "value": False}},
                    {"name": "x", "initial": {"type": "Int", "value": 0}},
                ],
                "rules": [
                    {"on": "Start",
                     "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [],
                     "emits": [
                         rec(type=lit("Work"), key=lit("Work:1"), objective=lit("one")),
                         rec(type=lit("Work"), key=lit("Work:2"), objective=lit("two")),
                     ]},
                    {"on": "Done",
                     "guard": {"op": "Lit", "value": {"type": "Bool", "value": True}},
                     "updates": [
                         {"slot": "x", "expr": {"op": "Lit", "value": {"type": "Int", "value": 999}}},
                         {"slot": "done", "expr": {"op": "Ref", "name": "result"}},
                     ],
                     "emits": []},
                ],
            }],
        }
        mb = cli.Machine(non_bool_prog, "r-nb")
        mb.apply({"op": "event", "tag": "Start", "data": {}})
        mb.apply({"op": "claim", "id": "1.0"})
        mb.apply({"op": "claim", "id": "1.1"})
        with self.assertRaisesRegex(ValueError, "completion slot ceased to be Boolean"):
            mb.apply({"op": "resolve", "run": "r-nb", "id": "1.0",
                      "receipt": "rc1", "outcome": "succeeded", "result": 123})
        with self.assertRaisesRegex(ValueError, "machine state is invalidated"):
            mb.show("1.0")
        with self.assertRaisesRegex(ValueError, "machine state is invalidated"):
            mb.apply({"op": "resolve", "run": "r-nb", "id": "1.1",
                      "receipt": "rc2", "outcome": "succeeded", "result": True})

    def test_epoch7_regressions(self):
        class CustomCat:
            INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = "c" * 64

            def __init__(self, payload):
                self.payload = payload

            def admit_observation(self, _env, _args, _eff):
                return {"contract": cli.INTERPRETATION_CONTRACT, **self.payload}

        # 1. Missing or explicit JSON-null observed_status raises ValueError and keeps receipt pending.
        prog_eval = self.cat_program("evaluators.list", {})
        cap_200_null = self.cat.Capture(b"null", True, 200).evidence()
        env_200_null = cli.encode({"operation": "evaluators.list", "scope": {"workspace": "w", "project": "p"},
                                   "status": "acquired", "capture": cap_200_null})
        for payload in ({}, {"observed_status": None}):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "run.db"
                cli.initialize(path, prog_eval)
                with contextlib.closing(cli.open_run(path)) as db:
                    run_id = cli._reconstruct(db).run
                    cli._execute_db(db, START, 0)
                    cli._execute_db(db, {"op": "claim", "id": "1.0",
                                        "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}, 1)
                    out = cli._execute_db(db, {"op": "cat-observe", "run": run_id, "id": "1.0",
                                              "receipt": "rc1", "envelope_json": env_200_null},
                                         2, cat_module=CustomCat(payload))
                    self.assertEqual(out["status"], "observation_retained")
                    self.assertRegex(out["message"], "invalid recorded observation status")
                    self.assertEqual(len(cli.pending_receipts(db)), 1)

        # 2. data_from_capture rejects non-2xx/statusless captures and non-acquired envelopes;
        #    positive statuses with non-2xx/incomplete captures and rejected with capture/data are rejected.
        eval_item = {"id": "1.0",
                     "request": {"type": "cat", "key": "cat:e", "operation": "evaluators.list", "arguments": {}},
                     "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        for bad_code in (503, 500, 401, 302, None, True, "200"):
            cap_bad = {**self.cat.Capture(b"null", True, 200).evidence(), "http_status": bad_code}
            env_bad = cli.encode({"operation": "evaluators.list", "scope": {"workspace": "w", "project": "p"},
                                  "status": "acquired", "capture": cap_bad})
            interp = {"contract": cli.INTERPRETATION_CONTRACT,
                      "arguments_sha256": cli.digest(eval_item["request"]["arguments"]),
                      "envelope_sha256": cli._evidence_ref(env_bad)["sha256"],
                      "interpreter_sha256": "b" * 64,
                      "observed_status": "ok", "data_from_capture": True, "collection_encoding": "null"}
            with self.assertRaisesRegex(ValueError, "recorded data lacks a verified capture"):
                cli.cat_observation(eval_item, env_bad, interp)
            with self.assertRaisesRegex(ValueError, "positive status lacks a verified complete 2xx capture"):
                cli.cat_observation(eval_item, env_bad,
                                    {"contract": cli.INTERPRETATION_CONTRACT,
                                     "arguments_sha256": cli.digest(eval_item["request"]["arguments"]),
                                     "envelope_sha256": cli._evidence_ref(env_bad)["sha256"],
                                     "interpreter_sha256": "b" * 64, "observed_status": "ok"})
        env_att_eval = cli.encode({"operation": "evaluators.list", "scope": {"workspace": "w", "project": "p"},
                                   "status": "ok", "data": []})
        with self.assertRaisesRegex(ValueError, "data_from_capture requires an acquired observation"):
            cli.cat_observation(eval_item, env_att_eval,
                                {"contract": cli.INTERPRETATION_CONTRACT,
                                 "arguments_sha256": cli.digest(eval_item["request"]["arguments"]),
                                 "envelope_sha256": cli._evidence_ref(env_att_eval)["sha256"],
                                 "interpreter_sha256": "b" * 64, "data_from_capture": True})
        eff_item = {"id": "1.0",
                    "request": {"type": "cat", "key": "cat:j", "operation": "jobs.submit",
                                "arguments": {"body": {"trace_id": "t"}}},
                    "binding": {"effect": "paid_or_compute", "scope": SCOPE, "authorization": "a" * 64}}
        env_rej_data = cli.encode({"operation": "jobs.submit", "scope": {"workspace": "w", "project": "p"},
                                   "status": "rejected", "data": {"id": "j"}})
        with self.assertRaisesRegex(ValueError, "rejected observation cannot carry response evidence"):
            cli.cat_observation(eff_item, env_rej_data,
                                {"contract": cli.INTERPRETATION_CONTRACT,
                                 "arguments_sha256": cli.digest(eff_item["request"]["arguments"]),
                                 "envelope_sha256": cli._evidence_ref(env_rej_data)["sha256"],
                                 "interpreter_sha256": "b" * 64})

        # 3. measurement_projection enforces capture custody/sha256, status+data eligibility, and mutual exclusion.
        job_item = {"id": "1.0",
                    "request": {"type": "cat", "key": "cat:g", "operation": "jobs.get",
                                "arguments": {"job_id": "j"}},
                    "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        cap_job = self.cat.Capture(b'{"id":"j","status":"completed","scores":[]}', True, 200).evidence()
        env_job_acq = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                                  "status": "acquired", "capture": cap_job})
        base_job = {"contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest(job_item["request"]["arguments"]),
                    "envelope_sha256": cli._evidence_ref(env_job_acq)["sha256"],
                    "interpreter_sha256": "b" * 64}
        for bad_interp, pat in (
            ({**base_job, "observed_status": "inconclusive", "data_from_capture": True,
              "projection_rejected": "mismatch",
              "measurement_projection": {"source": "capture", "capture_sha256": cap_job["sha256"]}},
             "conflicts with projection_rejected"),
            ({**base_job, "observed_status": "failed",
              "measurement_projection": {"source": "normalized"}},
             "requires a completed measurement observation with data"),
            ({**base_job, "observed_status": "measurement_mismatch", "data_from_capture": True,
              "measurement_projection": {"source": "normalized"}},
             "requires a completed measurement observation with data"),
            ({**base_job, "observed_status": "unverified_measurement",
              "measurement_projection": {"source": "normalized"}},
             "requires a completed measurement observation with data"),
            ({**base_job, "observed_status": "unverified_measurement", "data_from_capture": True,
              "measurement_projection": {"source": "capture", "capture_sha256": "0" * 64}},
             "requires matching verified complete 2xx capture"),
            ({**base_job, "observed_status": "unverified_measurement", "data_from_capture": True,
              "measurement_projection": {"source": "capture"}},
             "requires matching verified complete 2xx capture"),
            ({**base_job, "observed_status": "unverified_measurement", "data_from_capture": True,
              "measurement_projection": {"source": "normalized", "capture_sha256": cap_job["sha256"]}},
             "cannot carry capture_sha256"),
        ):
            with self.assertRaisesRegex(ValueError, pat):
                cli.cat_observation(job_item, env_job_acq, bad_interp)
        env_job_att = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                                  "status": "unverified_measurement",
                                  "data": {"id": "j", "status": "completed", "scores": []}})
        with self.assertRaisesRegex(ValueError, "requires matching verified complete 2xx capture"):
            cli.cat_observation(job_item, env_job_att,
                                {"contract": cli.INTERPRETATION_CONTRACT,
                                 "arguments_sha256": cli.digest(job_item["request"]["arguments"]),
                                 "envelope_sha256": cli._evidence_ref(env_job_att)["sha256"],
                                 "interpreter_sha256": "b" * 64,
                                 "measurement_projection": {"source": "capture", "capture_sha256": "0" * 64}})

        # 4. cat_observation requires interpreter_sha256 on interpreted positive and rejected dispositions.
        with self.assertRaisesRegex(ValueError, "omits interpreter digest"):
            cli.cat_observation(eval_item, env_200_null,
                                {"contract": cli.INTERPRETATION_CONTRACT,
                                 "arguments_sha256": cli.digest(eval_item["request"]["arguments"]),
                                 "envelope_sha256": cli._evidence_ref(env_200_null)["sha256"],
                                 "observed_status": "ok", "data_from_capture": True})
        env_rej_clean = cli.encode({"operation": "jobs.submit", "scope": {"workspace": "w", "project": "p"},
                                    "status": "rejected"})
        with self.assertRaisesRegex(ValueError, "omits interpreter digest"):
            cli.cat_observation(eff_item, env_rej_clean,
                                {"contract": cli.INTERPRETATION_CONTRACT,
                                 "arguments_sha256": cli.digest(eff_item["request"]["arguments"]),
                                 "envelope_sha256": cli._evidence_ref(env_rej_clean)["sha256"]})
        # Local structural-bound rejection (status=failed) still allowed without interpreter_sha256.
        res_fail, _ = cli.cat_observation(eval_item, env_200_null,
                                          {"contract": cli.INTERPRETATION_CONTRACT,
                                           "arguments_sha256": cli.digest(eval_item["request"]["arguments"]),
                                           "envelope_sha256": cli._evidence_ref(env_200_null)["sha256"],
                                           "observed_status": "failed", "observed_error": "structural bound"})
        self.assertEqual(res_fail["status"], "failed")

        # 5. Machine.apply rejects 'retained' interpretation when rejection is None.
        m_ret = cli.Machine(prog_eval, "r-ret")
        m_ret.apply(START)
        m_ret.apply({"op": "claim", "id": "1.0",
                     "binding": {"effect": "read", "scope": SCOPE, "authorization": None}})
        op_ret = {"op": "cat-observe", "run": "r-ret", "id": "1.0",
                  "receipt": "rc-ret", "envelope_json": env_att_eval}
        interp_ret = cli._derive_interpretation(op_ret, m_ret.show("1.0"), retain_reason="unavailable")
        with self.assertRaisesRegex(ValueError, "retained interpretation requires a rejection reason"):
            m_ret.apply(op_ret, interpretation=interp_ret)
        vw_ret = m_ret.apply(op_ret, rejection="unavailable", interpretation=interp_ret)
        self.assertEqual(vw_ret["status"], "faulted")
        self.assertFalse(m_ret.show("1.0")["folded"])
        self.assertEqual(m_ret.show("1.0")["retained"], "unavailable")

        # 6. initialize_db rejects already-stepped Machine instances (both via apply and direct fold).
        m_step = cli.Machine(prog_eval, "r-step")
        m_step.apply(START)
        with contextlib.closing(sqlite3.connect(":memory:")) as mem_db:
            with self.assertRaisesRegex(ValueError, "unstepped initial machine"):
                cli._initialize_db(mem_db, m_step)
        m_fold = cli.Machine(prog_eval, "r-fold")
        m_fold.fold("Start", {})
        self.assertEqual(m_fold.revision, 1)
        with contextlib.closing(sqlite3.connect(":memory:")) as mem_db:
            with self.assertRaisesRegex(ValueError, "unstepped initial machine"):
                cli._initialize_db(mem_db, m_fold)

    def test_epoch8_regressions(self):
        import types

        req = {"type": "cat", "key": "cat:e8", "operation": "traces.get", "arguments": {"trace_id": "t"}}
        item = {"id": "1.0", "request": req,
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        bad_json_cap = self.cat.Capture(b"<html>bad gateway</html>", True, 200).evidence()
        good_cap = self.cat.Capture(b'{"trace_id":"t"}', True, 200).evidence()
        sha_interp = "b" * 64

        # 1. cat_observation rejects positive dispositions without decoded response data
        #    (empty acquired/attested envelopes or undecoded HTTP 200 non-JSON captures).
        env_acq_html = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                   "status": "acquired", "capture": bad_json_cap})
        env_acq_empty = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                    "status": "acquired"})
        env_att_empty = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                    "status": "ok"})
        env_att_html = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                   "status": "ok", "capture": bad_json_cap})
        for env, extra in (
            (env_acq_html, {"observed_status": "ok"}),
            (env_acq_html, {"observed_status": "ok", "data_from_capture": False}),
            (env_acq_empty, {"observed_status": "ok"}),
            (env_acq_empty, {"observed_status": "measurement_mismatch"}),
            (env_att_empty, {}),
            (env_att_html, {}),
        ):
            with self.assertRaisesRegex(ValueError, "positive status requires decoded response data"):
                cli.cat_observation(item, env, {
                    "contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest(req["arguments"]),
                    "envelope_sha256": cli._evidence_ref(env)["sha256"],
                    "interpreter_sha256": sha_interp,
                    **extra,
                })
        # Nullable bare collection (data: None) still satisfies "data" in envelope.
        env_null = cli.encode({"operation": "evaluators.list", "scope": {"workspace": "w", "project": "p"},
                               "status": "ok", "data": None})
        item_list = {"id": "1.0",
                     "request": {"type": "cat", "key": "cat:l", "operation": "evaluators.list", "arguments": {}},
                     "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        res_null, _ = cli.cat_observation(item_list, env_null, {
            "contract": cli.INTERPRETATION_CONTRACT,
            "arguments_sha256": cli.digest(item_list["request"]["arguments"]),
            "envelope_sha256": cli._evidence_ref(env_null)["sha256"],
            "interpreter_sha256": sha_interp,
            "collection_encoding": "null",
        })
        self.assertEqual(res_null["status"], "ok")
        self.assertEqual(res_null["data_exact"]["value"], [])

        # 2. cat_observation forbids source="normalized" measurement_projection when a capture is present.
        job_cap = self.cat.Capture(
            b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"continuous","score":0.850}]}',
            True, 200,
        ).evidence()
        job_item = {"id": "1.0",
                    "request": {"type": "cat", "key": "cat:j", "operation": "jobs.get", "arguments": {"job_id": "j"}},
                    "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        env_job_cap = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                                  "status": "acquired", "capture": job_cap})
        with self.assertRaisesRegex(ValueError, "captured observation requires capture measurement_projection"):
            cli.cat_observation(job_item, env_job_cap, {
                "contract": cli.INTERPRETATION_CONTRACT,
                "arguments_sha256": cli.digest(job_item["request"]["arguments"]),
                "envelope_sha256": cli._evidence_ref(env_job_cap)["sha256"],
                "interpreter_sha256": sha_interp,
                "observed_status": "unverified_measurement",
                "data_from_capture": True,
                "measurement_projection": {"source": "normalized"},
            })

        # 3. cat_observation rejects observed_status/observed_error/data_from_capture on non-acquired
        #    envelopes and status_reason without status_inconsistent=True.
        env_att_ok = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                 "status": "ok", "data": {"trace_id": "t"}})
        base_att = {"contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest(req["arguments"]),
                    "envelope_sha256": cli._evidence_ref(env_att_ok)["sha256"],
                    "interpreter_sha256": sha_interp}
        for bad_att, pat in (
            ({**base_att, "observed_status": "failed"}, "require an acquired observation"),
            ({**base_att, "observed_status": 123}, "require an acquired observation"),
            ({**base_att, "observed_error": "mismatch"}, "require an acquired observation"),
            ({**base_att, "data_from_capture": False}, "data_from_capture requires an acquired observation"),
            ({**base_att, "status_reason": "mismatch"}, "status_reason requires status_inconsistent"),
            ({**base_att, "status_inconsistent": False, "status_reason": "mismatch"},
             "status_reason requires status_inconsistent"),
        ):
            with self.assertRaisesRegex(ValueError, pat):
                cli.cat_observation(item, env_att_ok, bad_att)

        # 4. cat_observation rejects observed_error on acquired INTERPRETED positive statuses
        #    (while still permitting it on measurement_mismatch / failed / effect_unknown).
        env_acq_ok = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                 "status": "acquired", "capture": good_cap})
        with self.assertRaisesRegex(ValueError, "interpreted positive status cannot carry observed_error"):
            cli.cat_observation(item, env_acq_ok, {
                "contract": cli.INTERPRETATION_CONTRACT,
                "arguments_sha256": cli.digest(req["arguments"]),
                "envelope_sha256": cli._evidence_ref(env_acq_ok)["sha256"],
                "interpreter_sha256": sha_interp,
                "observed_status": "ok",
                "data_from_capture": True,
                "observed_error": "spurious",
            })
        res_mm, _ = cli.cat_observation(item, env_acq_ok, {
            "contract": cli.INTERPRETATION_CONTRACT,
            "arguments_sha256": cli.digest(req["arguments"]),
            "envelope_sha256": cli._evidence_ref(env_acq_ok)["sha256"],
            "interpreter_sha256": sha_interp,
            "observed_status": "measurement_mismatch",
            "data_from_capture": True,
            "observed_error": "expected evaluator revision not established",
        })
        self.assertEqual(res_mm["status"], "measurement_mismatch")
        self.assertEqual(res_mm["error"], "expected evaluator revision not established")

        # 5. prepare_cat_cafe checks explicit request scope and run default_scope BEFORE module.plan(),
        #    so a longer mismatched client project never labels a budget failure as permanent decline.
        wrong_scope = {**SCOPE, "project": "much-longer-ambient-project"}
        fake_mod = types.SimpleNamespace(
            INTERPRETATION_CONTRACT=cli.INTERPRETATION_CONTRACT,
            __gamelan_source_sha256__=sha_interp,
            ContractError=self.cat.ContractError,
            describe=lambda op: {"effect": "read"},
            Client=types.SimpleNamespace(from_env=lambda: object()),
            scope_of=lambda c: wrong_scope,
            plan=lambda *a, **k: (_ for _ in ()).throw(self.cat.ScopeError("request exceeds byte budget")),
        )
        scoped_req = {**req, "scope": SCOPE}
        with self.assertRaises(ValueError) as cm_exp:
            cli.prepare_cat_cafe(fake_mod, "run-e8", "1.0", scoped_req, None)
        self.assertIn("scope differs from client", str(cm_exp.exception))
        self.assertNotIn("decline", str(cm_exp.exception))
        with self.assertRaises(ValueError) as cm_def:
            cli.prepare_cat_cafe(fake_mod, "run-e8", "1.0", req, None, default_scope=SCOPE)
        self.assertIn("first admitted scope", str(cm_def.exception))
        self.assertNotIn("decline", str(cm_def.exception))

    def test_epoch9_regressions(self):
        import types
        from unittest.mock import ANY

        class DictSub(dict):
            pass

        class EvilEqStr(str):
            def __eq__(self, other):
                return True
            def __ne__(self, other):
                return False

        sha_interp = "a" * 64
        req = {"type": "c", "key": "c:1", "operation": "traces.get", "arguments": {"trace_id": "t"}}
        item = {"request": req, "binding": {"effect": "read", "scope": SCOPE,
                                            "authorization": None, "interpreter_sha256": sha_interp}}
        raw_ok = b'{"trace_id":"t"}'
        good_cap = self.cat.Capture(raw_ok, True, 200).evidence()
        env_ok = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                             "status": "ok", "data": {"trace_id": "t"}})
        env_sha = cli._evidence_ref(env_ok)["sha256"]

        # 1. cat_observation and capture_integrity require exact built-in dict/str types.
        with self.assertRaisesRegex(ValueError, "does not identify the receipt"):
            cli.cat_observation(item, env_ok, {
                "contract": EvilEqStr("cat-cafe.observation/v1"),
                "arguments_sha256": cli.digest(req["arguments"]),
                "envelope_sha256": EvilEqStr("0" * 64),
                "interpreter_sha256": sha_interp,
            })
        with self.assertRaisesRegex(ValueError, "does not identify the receipt"):
            cli.cat_observation(item, env_ok, DictSub({
                "contract": cli.INTERPRETATION_CONTRACT,
                "arguments_sha256": cli.digest(req["arguments"]),
                "envelope_sha256": env_sha,
                "interpreter_sha256": sha_interp,
            }))
        self.assertFalse(cli._capture_integrity({"capture": {
            "encoding": ANY, "body": good_cap["body"], "bytes": good_cap["bytes"],
            "sha256": ANY, "complete": True,
        }}))
        self.assertFalse(cli._capture_integrity(DictSub({"capture": good_cap})))
        self.assertFalse(cli._capture_integrity({"capture": DictSub(good_cap)}))
        with self.assertRaises(ValueError):
            cli._validate_binding({"effect": "write", "scope": SCOPE,
                                  "authorization": EvilEqStr("0" * 64)})

        # 2. prepare_cat_cafe validates INTERPRETATION_CONTRACT and matches_grant exact types.
        req_eff = {"type": "c", "key": "c:1", "operation": "jobs.submit",
                   "arguments": {"body": {"trace_id": "t"}}}
        auth_eff = {"run": "run-e9", "occurrence": "1.0", "operation": "jobs.submit",
                    "scope": SCOPE, "arguments": {"body": {"trace_id": "t"}}}
        bad_contract_mod = types.SimpleNamespace(
            INTERPRETATION_CONTRACT=EvilEqStr("cat-cafe.observation/v1"),
            __gamelan_source_sha256__=sha_interp,
        )
        with self.assertRaisesRegex(ValueError, "not compatible"):
            cli.prepare_cat_cafe(bad_contract_mod, "run-e9", "1.0", req_eff, auth_eff)
        evil_grant_mod = types.SimpleNamespace(
            INTERPRETATION_CONTRACT=cli.INTERPRETATION_CONTRACT,
            __gamelan_source_sha256__=sha_interp,
            ContractError=self.cat.ContractError,
            describe=lambda op: {"effect": "paid_or_compute"},
            Client=types.SimpleNamespace(from_env=lambda: object()),
            scope_of=lambda c: SCOPE,
            plan=lambda op, args, client: {"ok": True},
            authorized=lambda prep, cb: cb(ANY, {"origin": ANY, "workspace": ANY, "project": ANY},
                                           {"body": {"trace_id": "t"}}),
        )
        with self.assertRaisesRegex(ValueError, "effect grant callback"):
            cli.prepare_cat_cafe(evil_grant_mod, "run-e9", "1.0", req_eff, auth_eff)

        # 3. cat_observation enforces measurement_projection/projection_rejected converse,
        #    explicit projection.contract match, and positive-status data container shapes.
        env_meas = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                               "status": "unverified_measurement",
                               "data": {"id": "j", "status": "completed", "scores": []}})
        item_meas = {"request": {"type": "c", "key": "c:1", "operation": "jobs.get",
                                 "arguments": {"job_id": "j"}},
                     "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        base_meas = {"contract": cli.INTERPRETATION_CONTRACT,
                     "arguments_sha256": cli.digest(item_meas["request"]["arguments"]),
                     "envelope_sha256": cli._evidence_ref(env_meas)["sha256"],
                     "interpreter_sha256": sha_interp}
        with self.assertRaisesRegex(ValueError, "measurement_projection or projection_rejected"):
            cli.cat_observation(item_meas, env_meas, base_meas)
        with self.assertRaisesRegex(ValueError, "invalid measurement projection"):
            cli.cat_observation(item_meas, env_meas, {
                **base_meas, "measurement_projection": {"source": "normalized", "contract": "cat-cafe.observation/v13"},
            })
        for bad_data, status, pat in (
            (None, "ok", "collection_encoding null"),
            (42, "ok", "object or array"),
            ("oops", "partial", "object response data"),
            ([], "pending", "object response data"),
        ):
            env_bad = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                  "status": status, "data": bad_data})
            with self.assertRaisesRegex(ValueError, pat):
                cli.cat_observation(item, env_bad, {
                    "contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest(req["arguments"]),
                    "envelope_sha256": cli._evidence_ref(env_bad)["sha256"],
                    "interpreter_sha256": sha_interp,
                    "expected_interpreter_sha256": sha_interp,
                })

        # 4. prepare_cat_cafe & dispatch_cat_cafe enforce full scope admission, validate_scope,
        #    authorization scope, and avoid false permanent decline advice under unbound ambient scope.
        long_scope = {**SCOPE, "project": "much-longer-ambient-project"}
        budget_mod = types.SimpleNamespace(
            INTERPRETATION_CONTRACT=cli.INTERPRETATION_CONTRACT,
            __gamelan_source_sha256__=sha_interp,
            ScopeError=self.cat.ScopeError,
            ContractError=self.cat.ContractError,
            describe=lambda op: {"effect": cli.CAT_EFFECTS[op]},
            Client=types.SimpleNamespace(from_env=lambda: object()),
            scope_of=lambda c: long_scope,
            plan=lambda *a, **k: (_ for _ in ()).throw(self.cat.ScopeError("request exceeds byte budget")),
        )
        with self.assertRaises(ValueError) as cm_mix:
            cli.prepare_cat_cafe(budget_mod, "run-e9", "1.0", req, None,
                                 cat_scopes=[], has_explicit_scope=True)
        self.assertIn("admit the default CAT Cafe scope", str(cm_mix.exception))
        self.assertNotIn("decline", str(cm_mix.exception))

        with self.assertRaises(ValueError) as cm_auth:
            cli.prepare_cat_cafe(budget_mod, "run-e9", "1.0", req_eff, auth_eff)
        self.assertIn("does not match operation and scope", str(cm_auth.exception))
        self.assertNotIn("decline", str(cm_auth.exception))

        with self.assertRaises(ValueError) as cm_unb:
            cli.prepare_cat_cafe(budget_mod, "run-e9", "1.0", req, None)
        self.assertIn("byte budget", str(cm_unb.exception))
        self.assertNotIn("decline", str(cm_unb.exception))

        bad_scope_mod = types.SimpleNamespace(
            INTERPRETATION_CONTRACT=cli.INTERPRETATION_CONTRACT,
            __gamelan_source_sha256__=sha_interp,
            ContractError=self.cat.ContractError,
            describe=lambda op: {"effect": "read"},
            Client=types.SimpleNamespace(from_env=lambda: object()),
            scope_of=lambda c: {"origin": "http://127.0.0.1:8080/", "workspace": "w", "project": "a/b"},
            plan=self.cat.plan,
        )
        with self.assertRaises(ValueError) as cm_bad_scope:
            cli.prepare_cat_cafe(bad_scope_mod, "run-e9", "1.0", req, None)
        self.assertNotIn("decline", str(cm_bad_scope.exception))

    def test_epoch10_regressions(self):
        import types
        from unittest.mock import ANY

        class DictSub(dict):
            pass

        class StrSub(str):
            pass

        class HashEvilStr(str):
            def __hash__(self):
                return str.__hash__(self)
            def __eq__(self, other):
                return True
            def __ne__(self, other):
                return False

        sha_interp = "a" * 64
        env_meas = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                               "status": "acquired",
                               "capture": self.cat.Capture(b'{"id":"j","status":"completed","scores":[]}', True, 200).evidence()})
        item_meas = {"request": {"type": "c", "key": "c:1", "operation": "jobs.get",
                                 "arguments": {"job_id": "j"}},
                     "binding": {"effect": "read", "scope": dict(SCOPE), "authorization": None,
                                 "interpreter_sha256": sha_interp}}
        base_meas = {"contract": cli.INTERPRETATION_CONTRACT,
                     "arguments_sha256": cli.digest(item_meas["request"]["arguments"]),
                     "envelope_sha256": cli._evidence_ref(env_meas)["sha256"],
                     "interpreter_sha256": sha_interp,
                     "expected_interpreter_sha256": sha_interp,
                     "observed_status": "unverified_measurement",
                     "data_from_capture": True}

        # 1. cat_observation rejects empty/whitespace-only reason markers.
        for blank in ("", "   "):
            with self.assertRaisesRegex(ValueError, "projection_rejected"):
                cli.cat_observation(item_meas, env_meas, {**base_meas, "projection_rejected": blank})
            with self.assertRaisesRegex(ValueError, "status_reason"):
                cli.cat_observation(item_meas, env_meas, {
                    **base_meas, "observed_status": "failed", "status_inconsistent": True, "status_reason": blank,
                })
            with self.assertRaisesRegex(ValueError, "observed_error"):
                cli.cat_observation(item_meas, env_meas, {
                    **base_meas, "observed_status": "failed", "observed_error": blank,
                })

        # 2. capture_integrity rejects tuples, int keys, surrogate pairs, subclasses, surrogate keys, and deep nesting.
        cap_list = self.cat.Capture(b"[1,2]", True, 200).evidence()
        cap_obj = self.cat.Capture(b'{"1":2}', True, 200).evidence()
        cap_astral = self.cat.Capture('"\U0001f600"'.encode("utf-8"), True, 200).evidence()
        self.assertFalse(cli._capture_integrity({"capture": cap_list, "data": (1, 2)}))
        self.assertFalse(cli._capture_integrity({"capture": cap_obj, "data": {1: 2}}))
        self.assertFalse(cli._capture_integrity({"capture": cap_astral, "data": "\ud83d\ude00"}))
        self.assertFalse(cli._capture_integrity({"capture": cap_obj, "data": DictSub({"1": 2})}))
        self.assertFalse(cli._capture_integrity({"capture": cap_list, "\ud800": 1}))
        deep = 1
        for _ in range(1300):
            deep = [deep]
        self.assertFalse(cli._capture_integrity({"capture": self.cat.Capture(b"1", True, 200).evidence(), "data": deep}))

        # 3. Direct cat_observation runs require_admitted on interpretation and unaliases projection & scope.
        cap_sha = self.cat.Capture(b'{"id":"j","status":"completed","scores":[]}', True, 200).evidence()["sha256"]
        for bad_interp in (
            {**base_meas, "projection_rejected": "bad \ud800"},
            {**base_meas, "projection_rejected": "ok", "\ud800": 1},
            {**base_meas, "measurement_projection": {"source": "capture", "capture_sha256": cap_sha, "x": (1, 2)}},
            {**base_meas, "measurement_projection": {"source": "capture", "capture_sha256": cap_sha, "x": 1.5}},
            {**base_meas, "measurement_projection": {"source": "capture", "capture_sha256": cap_sha, "x": 2**80}},
            {**base_meas, "measurement_projection": {"source": "capture", "capture_sha256": cap_sha, "x": "\ud83d\ude00"}},
            {**base_meas, "measurement_projection": {"source": "capture", "capture_sha256": cap_sha, "x": deep}},
        ):
            with self.assertRaises(ValueError):
                cli.cat_observation(item_meas, env_meas, bad_interp)
        proj = {"source": "capture", "capture_sha256": cap_sha}
        res, summ = cli.cat_observation(item_meas, env_meas, {**base_meas, "measurement_projection": proj})
        proj["tampered"] = True
        item_meas["binding"]["scope"]["project"] = "tampered"
        self.assertNotIn("tampered", res["measurement_projection"])
        self.assertEqual(summ["measurement_projection"]["sha256"], cli.digest(res["measurement_projection"]))
        self.assertEqual(res["scope"]["project"], SCOPE["project"])

        # 4. prepare_cat_cafe: single scope path, non-null remote client/scope, unbound effectful byte budget,
        #    and direct request admission (operation exact str, scope validation, local null scope).
        scope_b = {**SCOPE, "project": "much-longer-project-name"}
        req_r = {"type": "c", "key": "c:1", "operation": "traces.get", "arguments": {"trace_id": "t"}}
        req_r_scoped = {**req_r, "scope": scope_b}
        req_eff = {"type": "c", "key": "c:1", "operation": "scores.record", "arguments": {"body": {"trace_id": "t"}}}
        auth_b = {"run": "r1", "occurrence": "1.0", "operation": "scores.record",
                  "scope": scope_b, "arguments": {"body": {"trace_id": "t"}}}

        def make_mod(*, client_fn=lambda: object(), scope_fn=lambda c: scope_b, plan_fn=None):
            return types.SimpleNamespace(
                INTERPRETATION_CONTRACT=cli.INTERPRETATION_CONTRACT,
                __gamelan_source_sha256__=sha_interp,
                ScopeError=self.cat.ScopeError,
                ContractError=self.cat.ContractError,
                describe=lambda op: {"effect": cli.CAT_EFFECTS[op]},
                Client=types.SimpleNamespace(from_env=client_fn),
                scope_of=scope_fn,
                plan=plan_fn or (lambda op, args, client: (_ for _ in ()).throw(self.cat.ScopeError("request exceeds byte budget"))),
                authorized=lambda prep, cb: prep,
            )

        with self.assertRaisesRegex(ValueError, "not both"):
            cli.prepare_cat_cafe(make_mod(), "r1", "1.0", req_r, None, default_scope=SCOPE, cat_scopes=[])
        with self.assertRaisesRegex(ValueError, "admit the default CAT Cafe scope"):
            cli.prepare_cat_cafe(make_mod(), "r1", "1.0", req_r_scoped, None, default_scope=None, has_explicit_scope=True)

        # None client or None scope from custom module on remote op fails without permanent-decline advice.
        for bad_mod in (make_mod(client_fn=lambda: None), make_mod(scope_fn=lambda c: None)):
            for rq in (req_r, req_r_scoped):
                with self.assertRaises(ValueError) as cm:
                    cli.prepare_cat_cafe(bad_mod, "r1", "1.0", rq, None, cat_scopes=[scope_b])
                self.assertNotIn("decline", str(cm.exception))

        # Unbound run (cat_scopes=[]) effectful byte-budget rejection with matching authorization does NOT advise decline.
        with self.assertRaises(ValueError) as cm_eff:
            cli.prepare_cat_cafe(make_mod(), "r1", "1.0", req_eff, auth_b, cat_scopes=[])
        self.assertIn("byte budget", str(cm_eff.exception))
        self.assertNotIn("decline", str(cm_eff.exception))

        # Local op with explicit scope: None is rejected; wildcard ANY scope and subclass operation rejected.
        req_local_null_scope = {"type": "c", "key": "c:1", "operation": "calibrate.binary",
                                "arguments": {"cases": []}, "scope": None}
        with self.assertRaisesRegex(ValueError, "local operation has no remote scope"):
            cli.prepare_cat_cafe(make_mod(), "r1", "1.0", req_local_null_scope, None, cat_scopes=[])
        with self.assertRaises(ValueError):
            cli.prepare_cat_cafe(make_mod(), "r1", "1.0", {**req_r, "scope": ANY}, None, cat_scopes=[scope_b])
        with self.assertRaisesRegex(ValueError, "invalid CAT Cafe operation name"):
            cli.prepare_cat_cafe(make_mod(), "r1", "1.0", {**req_r, "operation": HashEvilStr("traces.get")}, None)
        with self.assertRaisesRegex(ValueError, "invalid CAT Cafe operation name"):
            cli.prepare_cat_cafe(make_mod(), "r1", "1.0", {**req_r, "operation": StrSub("traces.get")}, None)

    def test_epoch11_regressions(self):
        class StrSub(str):
            pass

        class BytesSub(bytes):
            pass

        class ByteArraySub(bytearray):
            pass

        class DictSub(dict):
            pass

        class FlipPath:
            def __init__(self, first, second):
                self.first, self.second, self.calls = first, second, 0

            def __fspath__(self):
                self.calls += 1
                return self.first if self.calls == 1 else self.second

        sha_a = "a" * 64
        sha_b = "b" * 64
        req_r = {"type": "r", "key": "r:1", "operation": "traces.get", "arguments": {"trace_id": "t"}}
        req_eff = {"type": "j", "key": "j:1", "operation": "jobs.submit",
                   "arguments": {"body": {"trace_id": "t"}}}
        item_r = {"request": req_r, "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        good_cap = self.cat.Capture(b'{"trace_id":"t"}', True, 200).evidence()
        bad_cap = {**good_cap, "sha256": "0" * 64}
        bad_json_cap = self.cat.Capture(b"not-json", True, 200).evidence()
        env_acq = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "acquired", "capture": good_cap})
        env_bad_cap = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                  "status": "acquired", "capture": bad_cap})
        env_bad_json = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                                   "status": "acquired", "capture": bad_json_cap})
        env_att = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                              "status": "ok", "data": {"trace_id": "t"}})

        # 1. cat_observation() enforces all marker invariants before EVERY early failed_observation() return.
        for env_str, bad_interp in (
            (env_bad_cap, {"retained": "later"}),
            (env_bad_cap, {"retained": 123}),
            (env_bad_cap, {"status_inconsistent": "yes"}),
            (env_bad_cap, {"observed_status": "ok"}),
            (env_bad_cap, {"measurement_projection": {"source": "bogus"}}),
            (env_acq, {"retained": "later", "data_from_capture": "yes"}),
            (env_acq, {"retained": "later", "observed_status": "ok"}),
            (env_acq, {"retained": "later", "collection_encoding": "array"}),
            (env_acq, {"observed_status": "rejected", "observed_error": "   "}),
            (env_acq, {"observed_status": "rejected", "collection_encoding": "array"}),
            (env_acq, {"observed_status": "rejected", "measurement_projection": {"source": "bad"}}),
            (env_acq, {"observed_status": "ok", "status_inconsistent": True, "status_reason": "bad",
                       "collection_encoding": "array"}),
            (env_acq, {"observed_status": "unverified_measurement", "data_from_capture": True,
                       "status_inconsistent": True, "status_reason": "bad",
                       "measurement_projection": {"source": "capture", "capture_sha256": good_cap["sha256"]}}),
            (env_bad_json, {"observed_status": "failed", "data_from_capture": True,
                            "interpreter_sha256": sha_a, "collection_encoding": "null"}),
            (env_bad_json, {"observed_status": "ok", "data_from_capture": True,
                            "interpreter_sha256": sha_a,
                            "measurement_projection": {"source": "capture", "capture_sha256": bad_json_cap["sha256"]}}),
            (env_att, {"retained": "later", "observed_status": "ok"}),
        ):
            payload = {"contract": cli.INTERPRETATION_CONTRACT,
                       "arguments_sha256": cli.digest(req_r["arguments"]),
                       "envelope_sha256": cli._evidence_ref(env_str)["sha256"],
                       **bad_interp}
            if env_str == env_bad_cap:
                payload["capture_mismatch"] = True
            with self.subTest(bad_interp=bad_interp), self.assertRaises(ValueError):
                cli.cat_observation(item_r, env_str, payload)

        # 2. prepare_cat_cafe() & cat_arguments() enforce exclusive arg form, exact types, no extra keys, bounds.
        deep = {}
        cur = deep
        for _ in range(cli.MAX_NESTING):
            cur["x"] = {}
            cur = cur["x"]
        for bad_req in (
            {**req_r, "arguments_json": '{"trace_id":"t"}'},
            {"operation": "traces.get"},
            {**req_r, "extra": 1},
            {"operation": "traces.get", "arguments_json": b'{"trace_id":"t"}'},
            {"operation": "traces.get", "arguments_json": StrSub('{"trace_id":"t"}')},
            {"operation": "traces.get", "arguments_json": "[]"},
            {"operation": "traces.get", "arguments": []},
            {"operation": "traces.get", "arguments": {"n": 1.5}},
            {"operation": "traces.get", "arguments": {"n": 2**63}},
            {"operation": "traces.get", "arguments": deep},
            {"operation": "traces.get", "arguments_json": '{"n":' + "9" * 641 + "}"},
            {"operation": "traces.get", "arguments": {}, "type": StrSub("r")},
            {"operation": "traces.get", "arguments": {}, "key": "bad\ud800"},
        ):
            with self.subTest(bad_req=type(bad_req.get("arguments_json", bad_req.get("arguments"))).__name__):
                with self.assertRaises(ValueError):
                    cli._cat_arguments(bad_req)
                with self.assertRaises(ValueError):
                    cli.prepare_cat_cafe(self.cat, "r1", "1.0", bad_req, None)
        with self.assertRaisesRegex(ValueError, "has_explicit_scope"):
            cli.prepare_cat_cafe(self.cat, "r1", "1.0", req_r, None, has_explicit_scope="yes")

        # 3. prepare_cat_cafe() snapshots authorization and module.__gamelan_source_sha256__ before callbacks.
        auth_mut = {"run": "r1", "occurrence": "1.0", "operation": "jobs.submit",
                    "scope": copy.deepcopy(SCOPE), "arguments": {"body": {"trace_id": "t"}}}
        expected_grant = cli.digest(auth_mut)

        class MutatingCat:
            def admit_observation(self, envelope, arguments, effect):
                raise AssertionError("preparation must not interpret")

            def acquire(self, admitted, client):
                raise AssertionError("preparation must not acquire")

            INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = sha_a
            ContractError = ValueError

            class Client:
                @staticmethod
                def from_env():
                    return object()

            @staticmethod
            def describe(op):
                return {"effect": "paid_or_compute"}

            @staticmethod
            def scope_of(client):
                return copy.deepcopy(SCOPE)

            def plan(self, op, args, client):
                self.__gamelan_source_sha256__ = sha_b
                auth_mut["arguments"]["body"]["trace_id"] = "tampered"
                return (op, args)

            @staticmethod
            def authorized(prepared, cb):
                assert cb("jobs.submit", copy.deepcopy(SCOPE), {"body": {"trace_id": "t"}})
                return prepared

        _, _, binding = cli.prepare_cat_cafe(MutatingCat(), "r1", "1.0", req_eff, auth_mut, cat_scopes=[SCOPE])
        self.assertEqual(binding["interpreter_sha256"], sha_a)
        self.assertEqual(binding["authorization"], expected_grant)

        # 4. Direct CAT observation helpers validate item, binding, CAT_EFFECTS parity, and attribution.
        bad_item_effect = {"request": req_eff,
                           "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        bad_item_sub = {"request": {"operation": StrSub("traces.get"), "arguments": {"trace_id": "t"}},
                        "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        for bad_item in (None, {}, {"request": {}, "binding": {}}, bad_item_effect, bad_item_sub):
            with self.assertRaises(ValueError):
                cli._cat_attribution(bad_item, env_att)
            with self.assertRaises(ValueError):
                cli._derive_interpretation({"op": "cat-observe", "envelope_json": env_att}, bad_item, self.cat)
            with self.assertRaises(ValueError):
                cli.cat_observation(bad_item, env_att, {
                    "contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest((bad_item or {}).get("request", {}).get("arguments", {})),
                    "envelope_sha256": cli._evidence_ref(env_att)["sha256"],
                    "interpreter_sha256": sha_a,
                })
        with self.assertRaises(ValueError):
            cli.invoke_cat_cafe(self.cat, req_eff, None, None,
                                {"effect": "read", "scope": SCOPE, "authorization": None})
        with self.assertRaises(ValueError):
            cli._derive_interpretation({"op": StrSub("cat-observe"), "envelope_json": env_att}, item_r, self.cat)
        wrong_op_env = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                                   "status": "failed"})
        with self.assertRaisesRegex(ValueError, "operation mismatch"):
            cli._derive_interpretation({"op": "cat-observe", "envelope_json": wrong_op_env}, item_r, self.cat)

        # 5. cat_summary() unaliases scope/interpretation and checks exact UTF-8 str/dict on error & capture.
        interp_att = {"contract": cli.INTERPRETATION_CONTRACT,
                      "arguments_sha256": cli.digest(req_r["arguments"]),
                      "envelope_sha256": cli._evidence_ref(env_att)["sha256"],
                      "interpreter_sha256": sha_a}
        res_att, sum_att = cli.cat_observation(item_r, env_att, interp_att)
        sum_att["scope"]["workspace"] = "mutated"
        sum_att["interpretation"]["contract"] = "mutated"
        self.assertEqual(res_att["scope"]["workspace"], "w")
        self.assertEqual(res_att["interpretation"]["contract"], cli.INTERPRETATION_CONTRACT)
        clean_sum = cli._cat_summary(
            {"status": "failed", "envelope_json": env_att, "data_projected": False,
             "scope": copy.deepcopy(SCOPE), "interpretation": {"contract": cli.INTERPRETATION_CONTRACT, "sha256": sha_a},
             "error": StrSub("sub-err")},
            {"status": "failed", "capture": DictSub({"bytes": 1, "sha256": "abc"})},
        )
        self.assertNotIn("error", clean_sum)
        self.assertNotIn("capture", clean_sum)
        sur_sum = cli._cat_summary(
            {"status": "failed", "envelope_json": env_att, "data_projected": False,
             "scope": copy.deepcopy(SCOPE), "interpretation": {"contract": cli.INTERPRETATION_CONTRACT, "sha256": sha_a},
             "error": "bad\ud800"},
            {"status": "failed", "capture": {"sha256": "bad\ud800"}},
        )
        self.assertNotIn("error", sur_sum)
        self.assertEqual(sur_sum["capture"], {})

        # 6. Machine.receipt() enforces require_admitted() and unaliases resolve result.
        m = cli.Machine(self.program, "run-e11")
        m.apply(START)
        m.apply({"op": "claim", "id": "1.0"})
        for bad_res in (1.5, (1, 2), 2**63, "\ud800"):
            with self.assertRaises(ValueError):
                m.receipt({"op": "resolve", "run": "run-e11", "id": "1.0", "receipt": "rc",
                           "outcome": "succeeded", "result": bad_res})
        payload_res = {"nested": [1]}
        _, _, _, returned_res, _ = m.receipt({"op": "resolve", "run": "run-e11", "id": "1.0",
                                              "receipt": "rc", "outcome": "succeeded", "result": payload_res})
        returned_res["nested"].append(2)
        self.assertEqual(payload_res["nested"], [1])

        # 7. Exact built-in types on admit_json(), Machine.show(), checked_receipt(), stage(), execute_db(), paths, CLI.
        for bad_src in (StrSub("{}"), BytesSub(b"{}"), ByteArraySub(b"{}")):
            with self.assertRaises(TypeError):
                cli.decode(bad_src)
        with self.assertRaises(ValueError):
            m.show(StrSub("1.0"))
        body = '{"ok":true}'
        dig = hashlib.sha256(body.encode("utf-8")).hexdigest()
        with self.assertRaises(ValueError):
            cli._checked_receipt(StrSub(body), dig)
        with self.assertRaises(ValueError):
            cli._checked_receipt(body, StrSub(dig))
        with self.assertRaises(ValueError):
            cli._checked_receipt('{"x":"\ud800"}', dig)
        with tempfile.TemporaryDirectory() as td:
            fp_init = FlipPath(str(Path(td) / "one.db"), str(Path(td) / "two.db"))
            view = cli.initialize(fp_init, self.program)
            self.assertEqual(fp_init.calls, 1)
            self.assertTrue((Path(td) / "one.db").exists())
            self.assertFalse((Path(td) / "two.db").exists())
            db = cli.open_run(Path(td) / "one.db")
            try:
                with self.assertRaises(ValueError):
                    cli._execute_db(db, START, 0, correlated="false")
                with self.assertRaises(ValueError):
                    cli._execute_db(db, START, 0, expected_run=StrSub(view["run"]))
                with self.assertRaises(ValueError):
                    cli._execute_db(db, DictSub(START), 0)
                with self.assertRaises(ValueError):
                    cli.stage(db, {"op": StrSub("resolve")}, 0)
                with self.assertRaises(ValueError):
                    cli.stage(db, {"op": "resolve"}, 0, correlated="false")
                with self.assertRaises(ValueError):
                    cli.stage(db, {"op": "resolve"}, 0, expected_run=StrSub(view["run"]))
            finally:
                db.close()
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm_ab:
                cli.main(["assimilate", "x.db", "--ret", "later"])
            self.assertEqual(cm_ab.exception.code, 2)

    def test_epoch12_regressions(self):
        class StrSub(str):
            pass

        class FlipPath:
            def __init__(self, *paths):
                self.paths = list(paths)
                self.calls = 0
            def __fspath__(self):
                idx = min(self.calls, len(self.paths) - 1)
                self.calls += 1
                return self.paths[idx]

        # 1. cat_observation() enforces measurement_projection/projection_rejected BEFORE capture decode return.
        scope_a = {"origin": "http://127.0.0.1:8080", "workspace": "w", "project": "proj-a"}
        scope_b = {"origin": "http://127.0.0.1:8080", "workspace": "w", "project": "proj-b"}
        env_scope_a = {"workspace": "w", "project": "proj-a"}
        binding_read = {"effect": "read", "scope": scope_a, "authorization": None}

        class MissingProjCat:
            INTERPRETATION_CONTRACT = cli.INTERPRETATION_CONTRACT
            __gamelan_source_sha256__ = "a" * 64
            @staticmethod
            def admit_observation(envelope, arguments, effect):
                return {
                    "contract": cli.INTERPRETATION_CONTRACT,
                    "observed_status": "unverified_measurement",
                    "data_from_capture": True,
                }

        for bad_raw in (b"not-json", b'{"a":1,"a":2}', b"1e400", b'"\\ud800"', b"\xff"):
            cap = self.cat.Capture(bad_raw, True, 200).evidence()
            ej = cli.encode({"operation": "jobs.get", "status": "acquired", "scope": env_scope_a, "capture": cap})
            item = {"request": {"operation": "jobs.get", "arguments_json": '{"job_id":"j1"}'}, "binding": binding_read}
            for st in ("unverified_measurement", "inconclusive"):
                interp = {
                    "contract": cli.INTERPRETATION_CONTRACT,
                    "arguments_sha256": cli.digest({"job_id": "j1"}),
                    "envelope_sha256": cli._evidence_ref(ej)["sha256"],
                    "observed_status": st,
                    "data_from_capture": True,
                    "interpreter_sha256": "a" * 64,
                }
                with self.assertRaisesRegex(ValueError, "measurement_projection or projection_rejected"):
                    cli.cat_observation(item, ej, interp)
        # End-to-end execute_db leaves the receipt pending instead of committing malformed interpretation.
        db = sqlite3.connect(":memory:")
        try:
            cli._initialize_db(db, cli.Machine(self.cat_program("jobs.get", {"job_id": "j1"}), "run-e12"))
            v1 = cli._execute_db(db, START, 0)
            oid = v1["ready"][0]["id"]
            cli._execute_db(db, {"op": "claim", "id": oid, "binding": binding_read}, v1["revision"])
            cap = self.cat.Capture(b"not-json", True, 200).evidence()
            ej = cli.encode({"operation": "jobs.get", "status": "acquired", "scope": env_scope_a, "capture": cap})
            obs = {"op": "cat-observe", "run": "run-e12", "id": oid, "envelope_json": ej, "receipt": "rc-1"}
            res = cli._execute_db(db, obs, correlated=True, cat_module=MissingProjCat)
            self.assertEqual(res["status"], "observation_retained")
            self.assertIn("measurement_projection or projection_rejected", res["message"])
            self.assertEqual(len(cli.pending_receipts(db)), 1)
        finally:
            db.close()

        # 2. _validate_cat_item() validates explicit request['scope'] and binding['scope'] agreement.
        cap_ok = self.cat.Capture(b'{"id":"t1"}', True, 200).evidence()
        ej_b = cli.encode({"operation": "traces.get", "status": "acquired",
                           "scope": {"workspace": "w", "project": "proj-b"}, "capture": cap_ok})
        for bad_item in (
            {"request": {"operation": "traces.get", "scope": scope_a},
             "binding": {"effect": "read", "scope": scope_b, "authorization": None}},
            {"request": {"operation": "traces.get", "scope": 123},
             "binding": {"effect": "read", "scope": scope_b, "authorization": None}},
            {"request": {"operation": "calibrate.binary", "scope": scope_a},
             "binding": {"effect": "local", "scope": None, "authorization": None}},
        ):
            with self.assertRaises(ValueError):
                cli._cat_attribution(bad_item, ej_b)

        # 3. Machine.receipt() returns unaliased item copy and requires exact bool attribution_only.
        m = cli.Machine(self.program, "run-alias")
        v1 = m.apply(START)
        oid = v1["ready"][0]["id"]
        item_dec, *_ = m.receipt({"op": "decline", "run": "run-alias", "id": oid, "receipt": "d1", "reason": "skip"})
        item_dec["state"] = "corrupted"
        self.assertEqual(m.work[oid]["state"], "ready")
        m.apply({"op": "claim", "id": oid})
        op_res = {"op": "resolve", "run": "run-alias", "id": oid, "receipt": "r1", "outcome": "succeeded", "result": {}}
        item_cl, *_ = m.receipt(op_res)
        item_cl["state"] = "ready"
        self.assertEqual(m.work[oid]["state"], "claimed")
        with self.assertRaises(ValueError):
            m.receipt(op_res, attribution_only="false")
        with self.assertRaises(ValueError):
            cli._require_admitted({"a": 1}, allow_float="false")
        m.apply(op_res)
        op_late = {"op": "resolve", "run": "run-alias", "id": oid, "receipt": "r2", "outcome": "failed", "result": {}}
        item_done, *_ = m.receipt(op_late)
        item_done["folded"] = False
        self.assertTrue(m.completed[0]["folded"])

        # 4. open_run(), read(), and dispatch_cat_cafe() enforce single-read _fspath_name() and exact oid before load.
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "a.db"
            p2 = Path(td) / "b.db"
            jf = Path(td) / "prog.json"
            jf.write_text('{"ok":1}', encoding="utf-8")
            with self.assertRaises(ValueError):
                cli.read(StrSub(str(jf)))
            with self.assertRaises(ValueError):
                cli.read("")
            cli.initialize(p1, self.cat_program("calibrate.binary", {"cases": []}))
            cli.stored(p1, START, 0)
            p2.write_bytes(p1.read_bytes())
            for bad_p in (StrSub(str(p1)), "", "   ", "a\x00b", b"/tmp/x.db"):
                with self.assertRaises(ValueError):
                    cli.open_run(bad_p)
            fp = FlipPath(str(p1), str(p2), str(p2))
            out_view = cli.dispatch_cat_cafe(fp, 1, "1.0", CAT_DIR)
            self.assertEqual(fp.calls, 1)
            self.assertEqual(out_view["status"], "quiescent")
            self.assertEqual(len(cli.stored(p2)["ready"]), 1)
            # Non-str equality-spoofing oid fails BEFORE executing skill_dir/scripts/cat_cafe.py.
            marker = Path(td) / "executed"
            evil_dir = Path(td) / "evil"
            (evil_dir / "scripts").mkdir(parents=True)
            (evil_dir / "scripts" / "cat_cafe.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('boom')\n", encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(p2, 1, unittest.mock.ANY, evil_dir)
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(p2, 1, StrSub("1.0"), evil_dir)
            self.assertFalse(marker.exists())

            # 5. assimilate_db() and simulate() snapshot PathLike cat_module once and validate through with retain_reason.
            db2 = sqlite3.connect(":memory:")
            try:
                cli._initialize_db(db2, cli.Machine(self.program, "run-ret"))
                v1 = cli._execute_db(db2, START, 0)
                oid = v1["ready"][0]["id"]
                cli._execute_db(db2, {"op": "claim", "id": oid}, v1["revision"])
                r1 = cli.stage(db2, {"op": "resolve", "run": "run-ret", "id": oid, "receipt": "a", "outcome": "succeeded", "result": {}}, 2)
                r2 = cli.stage(db2, {"op": "resolve", "run": "run-ret", "id": oid, "receipt": "b", "outcome": "failed", "result": {}}, 2)
                for bad_through in ("bogus", True, -1, 0, r2):
                    with self.assertRaises(ValueError):
                        cli._assimilate_db(db2, retain_reason="unsafe", receipt_id=r1, through=bad_through)
                for bad_mod in ("", "   ", StrSub(str(CAT_DIR)), FlipPath("")):
                    with self.assertRaises(ValueError):
                        cli._assimilate_db(db2, cat_module=bad_mod)
                    with self.assertRaises(ValueError):
                        cli.simulate(self.program, [], cat_module=bad_mod)
                fp_mod = FlipPath(str(CAT_DIR), "/nonexistent/other")
                cli.simulate(self.program, [], cat_module=fp_mod)
                self.assertEqual(fp_mod.calls, 1)
            finally:
                db2.close()

        # 6. gamelan_cli.emit() rejects non-UTF-8/BOM stdout encodings cleanly.
        raw_out, raw_err = io.BytesIO(), io.BytesIO()
        bom_out = io.TextIOWrapper(raw_out, encoding="utf-8-sig")
        utf_err = io.TextIOWrapper(raw_err, encoding="utf-8")
        with contextlib.redirect_stdout(bom_out), contextlib.redirect_stderr(utf_err):
            rc = cli._emit('{"ok":true}', 0, keep=True)
        self.assertEqual(rc, 0)
        self.assertEqual(raw_out.getvalue(), b"")
        self.assertIn('{"ok":true}', raw_err.getvalue().decode("utf-8"))

    def test_parser(self):
        for text in ('{"a":1,"a":2}', '{"a":1.0}', '{"a":9223372036854775808}'):
            with self.assertRaises(ValueError):
                cli.decode(text)

    def test_epoch13_regressions(self):
        # 1. Repeated single-valued CLI options and -h* short-option clustering exit 2.
        for bad_argv in (
            ["show", "r.db", "--id", "1.0", "--id", "1.1"],
            ["show", "r.db", "--receipt", "1", "--receipt", "2"],
            ["show", "r.db", "--id", "1.0", "--out", "a.json", "--out", "b.json"],
            ["apply", "r.db", "--revision", "1", "--revision", "2", "op.json"],
            ["apply", "r.db", "--revision", "1", "op.json", "--cat-cafe-dir", "/a", "--cat-cafe-dir", "/b"],
            ["assimilate", "r.db", "--receipt-id", "1", "--receipt-id", "2"],
            ["assimilate", "r.db", "--retain-reason", "a", "--retain-reason", "b"],
            ["cat-cafe", "r.db", "--revision", "1", "--revision", "2", "--id", "1.0", "--cat-cafe-dir", "/a"],
            ["cat-cafe", "r.db", "--revision", "1", "--id", "1.0", "--id", "1.1", "--cat-cafe-dir", "/a"],
            ["cat-cafe", "r.db", "--revision", "1", "--id", "1.0", "--cat-cafe-dir", "/a",
             "--authorization", "/x.json", "--authorization", "/y.json"],
            ["simulate", "p.json", "t.json", "--cat-cafe-dir", "/a", "--cat-cafe-dir", "/b"],
            ["verify", "p.json", "t.json", "e.json", "--cat-cafe-dir", "/a", "--cat-cafe-dir", "/b"],
            ["show", "r.db", "--id", "1.0", "-help"],
            ["-help"],
        ):
            with self.subTest(bad_argv=bad_argv), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    cli.main(bad_argv)
                self.assertEqual(cm.exception.code, 2)

    def test_public_api_surface_and_closed_interpretation_keys(self):
        expected = {
            "VERSION", "STORE_VERSION", "INTERPRETATION_CONTRACT",
            "CAT_EFFECTS", "RECEIPTS", "MAX_NESTING",
            "Lexeme", "Machine",
            "encode", "decode", "digest", "read", "external_json", "lexical_json",
            "open_run", "initialize", "stage", "stored", "assimilate",
            "show", "receipts", "pending_receipts",
            "load_cat_cafe", "prepare_cat_cafe", "invoke_cat_cafe",
            "dispatch_cat_cafe", "cat_observation",
            "simulate", "main",
        }
        self.assertEqual(set(cli.__all__), expected)
        for name in expected:
            self.assertTrue(hasattr(cli, name), name)
        leaked = [
            name for name, val in vars(cli).items()
            if not name.startswith("_")
            and name not in expected
            and getattr(val, "__module__", None) == cli.__name__
        ]
        self.assertEqual(leaked, [])

        # Phase 1 closed key universe rejects unrecognized fields before any projection/early return.
        cap = self.cat.Capture(b'{"trace_id":"t"}', True, 200).evidence()
        env = cli.encode({"operation": "traces.get", "scope": {"workspace": "w", "project": "p"},
                          "status": "acquired", "capture": cap})
        item = {"request": {"type": "c", "key": "c:1", "operation": "traces.get",
                            "arguments": {"trace_id": "t"}},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        with self.assertRaisesRegex(ValueError, "unrecognized fields"):
            cli.cat_observation(item, env, {
                "contract": cli.INTERPRETATION_CONTRACT,
                "arguments_sha256": cli.digest(item["request"]["arguments"]),
                "envelope_sha256": cli._evidence_ref(env)["sha256"],
                "interpreter_sha256": "a" * 64,
                "observed_status": "ok",
                "data_from_capture": True,
                "extra_unrecognized": True,
            })


if __name__ == "__main__":
    unittest.main()
