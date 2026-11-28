"""Run with the pinned Gamelan SDK: uv run --with gamelan==0.0.11 python -m unittest discover -s tests."""
import copy
import importlib.util
from pathlib import Path
import sqlite3
import os
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gamelan_skill_cli", ROOT / "scripts/gamelan_cli.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.program = cli.read(ROOT / "assets/two-researchers.json")
        self.trace = cli.read(ROOT / "assets/two-researchers.trace.json")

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
            cli.initialize(path, self.program)
            for rev, op in enumerate(self.trace):
                view = cli.stored(path, op, rev)
                self.assertEqual(view, cli.stored(path))
                self.assertEqual(view, cli.simulate(self.program, self.trace[:rev+1]))
                with self.assertRaises(ValueError):
                    cli.stored(path, op, rev)
                self.assertEqual(view, cli.stored(path))
            with self.assertRaises(FileExistsError):
                cli.initialize(path, self.program)

    def test_failed_operation_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            view = cli.stored(path, self.trace[0], 0)
            with self.assertRaises(ValueError):
                cli.stored(path, self.trace[-1], 1)
            self.assertEqual(view, cli.stored(path))

    def test_replay_detects_divergence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.program)
            cli.stored(path, self.trace[0], 0)
            with sqlite3.connect(path) as db:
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

    def cat_program(self, operation="calibrate.binary", args=None):
        p = copy.deepcopy(self.program)
        if args is None:
            args = {"cases": [{"id": "a", "reference": "pass", "candidate": "fail"}]}
        emit = p["transducers"][0]["rules"][0]["emits"][0]
        emit["fields"] = emit["fields"][:2] + [
            {"key": "operation", "val_expr": {"op": "Lit",
             "value": {"type": "Str", "value": operation}}},
            {"key": "arguments_json", "val_expr": {"op": "Lit",
             "value": {"type": "Str", "value": cli.encode(args)}}},
        ]
        p["transducers"][0]["rules"][0]["emits"] = [emit]
        return p

    def test_cat_cafe_observation_is_not_success(self):
        p = self.cat_program()
        trace = [
            self.trace[0],
            {"op": "claim", "id": "1.0", "binding": {"effect": "local", "scope": None}},
            {"op": "cat-observe", "id": "1.0", "receipt": "simulation",
             "envelope_json": '{"operation":"calibrate.binary","status":"ok","data":{"score":0.125}}'},
        ]
        result = cli.simulate(p, trace)
        item = result["completed"][0]
        self.assertEqual(item["outcome"], "observed")
        self.assertFalse(item["result"]["data_projected"])
        self.assertIn("0.125", item["result"]["envelope_json"])
        self.assertEqual(result["status"], "quiescent")
        self.assertEqual(result["state"]["successes"], 0)

    def test_cat_cafe_unknown_stays_claimed_and_cannot_be_resolved_generically(self):
        p = self.cat_program("jobs.submit", {"body": {}})
        claim = {"op": "claim", "id": "1.0", "binding": {
            "effect": "paid_or_compute", "scope": {
                "origin": "https://example.invalid", "workspace": "w", "project": "p"}}}
        observation = {"op": "cat-observe", "id": "1.0", "receipt": "simulation",
                       "envelope_json": cli.encode({"operation": "jobs.submit",
                           "scope": {"workspace": "w", "project": "p"},
                           "status": "effect_unknown"})}
        trace = [self.trace[0], claim, observation]
        result = cli.simulate(p, trace)
        self.assertEqual(result["claimed"][0]["observations"][0]["result"]["status"],
                         "effect_unknown")
        self.assertEqual(result["status"], "awaiting_effects")
        self.assertFalse(result["ready"])
        with self.assertRaises(ValueError):
            cli.simulate(p, trace + [claim])
        with self.assertRaises(ValueError):
            cli.simulate(p, trace + [{"op":"resolve","id":"1.0",
                                      "outcome":"succeeded","result":{},"receipt":"forged"}])
        bad = {**observation, "envelope_json": cli.encode({
            "operation":"jobs.submit","scope":{"workspace":"w","project":"other"},
            "status":"ok"})}
        with self.assertRaises(ValueError):
            cli.simulate(p, trace + [bad])

    def test_cat_cafe_local_integration(self):
        cat_dir = ROOT.parent / "cat-cafe"
        self.assertTrue((cat_dir / "scripts/cat_cafe.py").is_file(),
                        "install CAT Cafe alongside Gamelan to run integration tests")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, self.cat_program())
            cli.stored(path, self.trace[0], 0)
            result = cli.dispatch_cat_cafe(path, 1, "1.0", cat_dir)
            self.assertEqual(result["completed"][0]["outcome"], "observed")
            data = result["completed"][0]["result"]["data"]
            self.assertEqual(data["counts"]["false_fail"], 1)
            self.assertEqual(result, cli.stored(path))
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, result["revision"], "1.0", cat_dir)

    def test_native_cat_cafe_effect_authorization_and_pending_job(self):
        module = cli.load_cat_cafe(ROOT.parent / "cat-cafe")
        p = self.cat_program("jobs.submit", {
            "body": {"trace_id": "t", "evaluator_template_id": "e"}})
        env = {"CAT_CAFE_URL": "https://example.invalid",
               "CAT_CAFE_WORKSPACE": "w", "CAT_CAFE_PROJECT": "p"}
        authorization = {"operation": "jobs.submit",
                         "scope": {"origin": env["CAT_CAFE_URL"],
                                   "workspace": "w", "project": "p"},
                         "arguments": {"body": {"trace_id": "t",
                                                "evaluator_template_id": "e"}}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, env, clear=True), \
                patch.object(cli, "load_cat_cafe", return_value=module), \
                patch.object(module.Client, "request",
                             return_value={"id": "job-1", "status": "pending"}) as remote:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, p)
            ready = cli.stored(path, self.trace[0], 0)
            for grant in (None, {**authorization, "scope": {
                    **authorization["scope"], "project": "wrong"}},
                    {**authorization, "arguments": {"body": {"trace_id": "wrong"}}}):
                with self.assertRaises(ValueError):
                    cli.dispatch_cat_cafe(path, 1, "1.0", ROOT.parent / "cat-cafe", grant)
                self.assertEqual(cli.stored(path), ready)
                remote.assert_not_called()
            result = cli.dispatch_cat_cafe(path, 1, "1.0",
                                           ROOT.parent / "cat-cafe", authorization)
            remote.assert_called_once_with("POST", "/api/projects/p/eval-jobs", {},
                                           authorization["arguments"]["body"])
            observation = result["completed"][0]["result"]
            self.assertEqual(observation["status"], "pending")
            self.assertEqual(observation["id"], "job-1")
            self.assertEqual(result["status"], "quiescent")
            self.assertFalse(result["state"]["done"])

    def test_native_cat_cafe_ambiguous_effect_is_not_reissued(self):
        module = cli.load_cat_cafe(ROOT.parent / "cat-cafe")
        p = self.cat_program("jobs.submit", {"body": {"trace_id": "t"}})
        env = {"CAT_CAFE_URL": "https://example.invalid",
               "CAT_CAFE_WORKSPACE": "w", "CAT_CAFE_PROJECT": "p"}
        grant = {"operation": "jobs.submit",
                 "scope": {"origin": env["CAT_CAFE_URL"], "workspace": "w", "project": "p"},
                 "arguments": {"body": {"trace_id": "t"}}}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, env, clear=True), \
                patch.object(cli, "load_cat_cafe", return_value=module), \
                patch.object(module.Client, "request",
                             side_effect=module.RemoteError("simulated connection loss")) as remote:
            path = Path(tmp) / "run.sqlite"
            cli.initialize(path, p)
            cli.stored(path, self.trace[0], 0)
            result = cli.dispatch_cat_cafe(path, 1, "1.0", ROOT.parent / "cat-cafe", grant)
            self.assertEqual(result["claimed"][0]["observations"][0]["result"]["status"],
                             "effect_unknown")
            with self.assertRaises(ValueError):
                cli.dispatch_cat_cafe(path, result["revision"], "1.0",
                                      ROOT.parent / "cat-cafe", grant)
            remote.assert_called_once()
            self.assertEqual(cli.stored(path), result)

    def test_parser(self):
        for text in ('{"a":1,"a":2}', '{"a":1.0}', '{"a":9223372036854775808}'):
            with self.assertRaises(ValueError):
                cli.decode(text)


if __name__ == "__main__":
    unittest.main()
