import asyncio
import http.client
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cat_cafe import Client, ContractError, RemoteError, execute, plan
from gamelan_tools import build_tools


class FakeClient:
    project = "p"
    workspace = "w"

    def __init__(self, result):
        self.result = result
        self.calls = []

    def request(self, *args):
        self.calls.append(args)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class Tests(unittest.TestCase):
    def test_scope_and_coverage(self):
        client = FakeClient({"traces": [], "has_more": True, "next_cursor": "next"})
        result = execute("traces.search", {"limit": 10}, client)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(client.calls, [("GET", "/api/projects/p/traces", {"limit": 10}, None)])
        client.result = {"traces": [], "has_more": False, "incomplete": True}
        self.assertEqual(execute("traces.search", {"limit": 5}, client)["status"], "partial")
        # An unbounded enumeration is not admissible, so `{}` cannot stand in
        # for malformed tool arguments.
        with self.assertRaises(ContractError):
            execute("traces.search", {}, client)
        for args in ({}, {"experiment_a": "", "experiment_b": "b"}):
            with self.assertRaises(ContractError):
                execute("experiments.compare", args, client)
        self.assertEqual(len(client.calls), 2)

    def test_local_rejections_precede_io(self):
        client = FakeClient({})
        for name, args in (("rules.backfill", {"rule_id": "r", "body": {"to": "b", "limit": 1}}),
                           ("calibrate.binary", {"cases": [{"id": "", "reference": "pass",
                                                            "candidate": "pass"}]})):
            with self.assertRaises(ContractError):
                plan(name, args, client)
        self.assertFalse(client.calls)

    def test_uninterpretable_response_is_retained(self):
        response = {"id": "job-777", "status": "queued"}
        effect = execute("jobs.submit", {"body": {"trace_id": "t"}}, FakeClient(response),
                         lambda *_: True)
        self.assertEqual((effect["status"], effect["data"]), ("effect_unknown", response))
        read = execute("jobs.get", {"job_id": "job-777"}, FakeClient(response))
        self.assertEqual((read["status"], read["data"]), ("failed", response))

    def test_truncated_response_is_a_remote_failure(self):
        client = Client("https://example.invalid", "w", "p")
        with patch("urllib.request.OpenerDirector.open",
                   side_effect=http.client.IncompleteRead(b"{")):
            self.assertEqual(execute("traces.search", {"limit": 1}, client)["status"], "failed")
            self.assertEqual(execute("jobs.submit", {"body": {}}, client,
                                     lambda *_: True)["status"], "effect_unknown")

    def test_refuse_scope_override_and_bad_path(self):
        client = FakeClient({})
        for args in ({"trace_id": "../x"}, {"trace_id": ".."}, {"trace_id": "t", "project": "other"}):
            with self.assertRaises(ContractError):
                execute("traces.get", args, client)
        self.assertFalse(client.calls)

    def test_effect_authorization_and_ambiguity(self):
        client = FakeClient(RemoteError("lost response"))
        args = {"body": {"trace_id": "t", "evaluator_template_id": "e"}}
        with self.assertRaises(ContractError):
            execute("jobs.submit", args, client)
        self.assertFalse(client.calls)
        result = execute("jobs.submit", args, client, lambda name, scope, payload:
                         name == "jobs.submit" and scope["project"] == "p" and payload == args)
        self.assertEqual(result["status"], "effect_unknown")
        self.assertEqual(len(client.calls), 1)

    def test_preview_cannot_mutate(self):
        client = FakeClient({"complete": True, "incomplete": False})
        args = {"rule_id": "r", "body": {"from": "a", "to": "b", "limit": 1, "dry_run": False}}
        execute("rules.preview", args, client)
        self.assertIs(client.calls[0][3]["dry_run"], True)
        self.assertIs(args["body"]["dry_run"], False)
        with self.assertRaises(ContractError):
            execute("rules.preview", {"rule_id": "r", "body": {}}, client)

    def test_measurement_is_not_transport_success(self):
        for payload, status in [
            ({"id": "j", "status": "pending"}, "pending"),
            ({"id": "j", "status": "failed"}, "measurement_failed"),
            ({"id": "j", "status": "completed"}, "inconclusive"),
            ({"id": "j", "status": "completed", "scores": [{"score": 0}]}, "unverified_measurement"),
        ]:
            self.assertEqual(execute("jobs.get", {"job_id": "j"}, FakeClient(payload))["status"], status)
        result = execute("evaluators.test", {"body": {}}, FakeClient({"error": {"kind": "timeout"}}), lambda *_: True)
        self.assertEqual(result["status"], "measurement_failed")

    def test_local_calibration_and_fingerprint(self):
        cases = [{"id": "a", "reference": "fail", "candidate": "pass"},
                 {"id": "b", "reference": "pass", "candidate": "inconclusive"}]
        result = execute("calibrate.binary", {"cases": cases})["data"]
        self.assertEqual(result["counts"]["false_pass"], 1)
        self.assertEqual(result["counts"]["inconclusive"], 1)
        with self.assertRaises(ContractError):
            execute("calibrate.binary", {"cases": cases * 2})
        a = execute("datasets.fingerprint", {"examples": [{"b": 2, "a": 1}]})["data"]
        b = execute("datasets.fingerprint", {"examples": [{"a": 1, "b": 2}]})["data"]
        self.assertEqual(a, b)
        self.assertEqual(a["coverage"], "supplied_examples_only")

    def test_client_refuses_insecure_credentials(self):
        with self.assertRaises(ContractError):
            Client("http://example.com", "w", "p", "token")
        with self.assertRaises(ContractError):
            Client("https://example.com/path", "w", "p")

    def test_native_registration_contract(self):
        class ToolSource:
            def __init__(self):
                self.tools = {}
            def register_raw(self, name, description, schema, handler):
                self.tools[name] = handler

        with patch.dict(sys.modules, {"gamelan": type("Gamelan", (), {"ToolSource": ToolSource})}):
            client = FakeClient({"traces": [], "has_more": False})
            tools = build_tools(client)
            self.assertNotIn("cat_cafe_jobs_submit", tools.tools)
            result = asyncio.run(tools.tools["cat_cafe_traces_search"]({"limit": 1}))
            self.assertEqual(json.loads(result)["status"], "ok")
            with self.assertRaises(ContractError):
                build_tools(client, operations=["jobs.submit"])
            tools = build_tools(client, operations=["jobs.submit"], authorize=lambda *_: False)
            with self.assertRaises(ContractError):
                asyncio.run(tools.tools["cat_cafe_jobs_submit"]({"body": {}}))
            self.assertEqual(len(client.calls), 1)


if __name__ == "__main__":
    unittest.main()
