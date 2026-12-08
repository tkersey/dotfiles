"""Live tests against a real local CAT Cafe server started by scripts/server.py.

Opt in with CAT_CAFE_LIVE=1. The pinned release is downloaded with gh (or taken
from CAT_CAFE_ARCHIVE) and runs on free loopback ports with a temporary data
directory; nothing outside this machine is contacted except the download.
"""
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import ProxyHandler, Request, build_opener

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import server
from cat_cafe import Client, execute

LIVE = os.environ.get("CAT_CAFE_LIVE") == "1"
ALLOW = lambda *_: True  # noqa: E731 - a local disposable server


def free_ports():
    sockets = [socket.socket() for _ in server.PORTS]
    try:
        for s in sockets:
            s.bind(("127.0.0.1", 0))
        return {label: s.getsockname()[1] for label, s in zip(server.PORTS, sockets)}
    finally:
        for s in sockets:
            s.close()


def send_trace(otlp_http, client):
    """Send one GenAI span over OTLP/HTTP and wait until search lists it."""
    trace_id, now = secrets.token_hex(16), time.time_ns()
    body = {"resourceSpans": [{"resource": {"attributes": [
        {"key": "service.name", "value": {"stringValue": "cat-cafe-skill-live"}}]},
        "scopeSpans": [{"scope": {"name": "live"}, "spans": [{
            "traceId": trace_id, "spanId": secrets.token_hex(8), "name": "chat gpt-test",
            "kind": 3, "startTimeUnixNano": str(now - 120_000_000), "endTimeUnixNano": str(now),
            "attributes": [
                {"key": "gen_ai.operation.name", "value": {"stringValue": "chat"}},
                {"key": "gen_ai.request.temperature", "value": {"doubleValue": 0.7}}]}]}]}]}
    request = Request(otlp_http + "/v1/traces", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
    with build_opener(ProxyHandler({})).open(request, timeout=10) as response:
        assert response.status == 200
    for _ in range(80):
        page = execute("traces.search", {"limit": 50}, client)
        if any(t.get("traceID") == trace_id for t in page["data"]["traces"]):
            return trace_id
        time.sleep(0.25)
    raise AssertionError("ingested trace never became searchable")


@unittest.skipUnless(LIVE, "set CAT_CAFE_LIVE=1 to test against a real local CAT Cafe server")
class LiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        # Keep endpoint reservations out of the user's real state root.
        state = patch.dict(os.environ, {"XDG_STATE_HOME": str(Path(cls.tmp.name) / "state")})
        state.start()
        cls.addClassCleanup(state.stop)
        cls.data = Path(cls.tmp.name) / "server"
        cls.addClassCleanup(server.stop, cls.data)
        cls.server = server.start(cls.data, free_ports(), os.environ.get("CAT_CAFE_ARCHIVE"),
                                  timeout=90)
        cls.client = Client(cls.server["url"], "default", "default",
                            managed_data=str(cls.data), store_id=cls.server["store_id"])
        # Before any test publishes a template: the server answers `null`.
        cls.fresh_evaluators = execute("evaluators.list", {}, cls.client)
        cls.trace_id = send_trace(cls.server["otlp_http"], cls.client)

    def test_two_managed_stores_can_run_together(self):
        data = self.data.parent / "second"
        self.addCleanup(server.stop, data)
        second = server.start(data, free_ports(), os.environ.get("CAT_CAFE_ARCHIVE"), timeout=90)
        self.assertNotEqual(self.server["store_id"], second["store_id"])
        self.assertTrue(set(server.read_state(self.data).ports.values()).isdisjoint(
            server.read_state(data).ports.values()))
        self.assertEqual((server.status(self.data)["status"], server.status(data)["status"]),
                         ("running", "running"))
        self.assertEqual(server.stop(data)["status"], "stopped")
        self.assertEqual(server.status(self.data)["status"], "running")

    def test_fresh_server_lists_no_evaluators(self):
        self.assertEqual(self.fresh_evaluators["status"], "ok")
        self.assertIsNone(self.fresh_evaluators["data"])
        self.assertEqual(self.fresh_evaluators["collection_encoding"], "null")

    def test_trace_round_trip(self):
        tree = execute("traces.get", {"trace_id": self.trace_id}, self.client)
        self.assertEqual(tree["status"], "ok")
        node = tree["data"]["all_nodes"][0]
        self.assertEqual(node["raw_attributes"]["gen_ai.request.temperature"], 0.7)
        detail = execute("traces.node", {"trace_id": self.trace_id, "node_id": node["id"]},
                         self.client)
        self.assertEqual(detail["status"], "ok")
        self.assertTrue(tree["capture"]["complete"])

    def test_builtin_evaluator_test_is_a_typed_measurement(self):
        result = execute("evaluators.test", {"body": {
            "name": "fast-enough", "kind": "builtin", "trace_id": self.trace_id,
            "config": {"check": "latency_budget", "params": {"max_duration_ms": 1000}}}},
            self.client, ALLOW)
        self.assertEqual(result["status"], "unverified_measurement")
        projection = result["measurement_projection"]
        self.assertEqual(projection["source"], "capture")
        self.assertEqual(projection["metrics"]["fast-enough"]["value"],
                         {"kind": "decimal", "text": "1"})

    def test_published_evaluator_job_round_trip(self):
        template = execute("evaluators.publish", {"body": {
            "name": "fast-enough-job", "kind": "builtin", "created_by": "cat-cafe-skill-live",
            "config": {"check": "latency_budget", "params": {"max_duration_ms": 1000}}}},
            self.client, ALLOW)
        self.assertEqual(template["status"], "ok")
        submitted = execute("jobs.submit", {"body": {
            "trace_id": self.trace_id, "evaluator_template_id": template["data"]["id"]}},
            self.client, ALLOW)
        self.assertEqual(submitted["status"], "pending")
        job, revision = submitted["data"]["id"], submitted["data"]["revision_id"]
        for _ in range(120):
            polled = execute("jobs.get", {"job_id": job, "expected_revision_id": revision},
                             self.client)
            if polled["status"] != "pending":
                break
            time.sleep(0.25)
        self.assertEqual(polled["status"], "unverified_measurement")
        metric = polled["measurement_projection"]["metrics"]["fast-enough-job"]
        self.assertEqual((metric["status"], metric["value"]["text"]), ("numeric", "1"))
        mismatch = execute("jobs.get", {"job_id": job, "expected_revision_id": "another"},
                           self.client)
        self.assertEqual(mismatch["status"], "measurement_mismatch")

    def test_cli_reads_the_running_server(self):
        env = {**os.environ, **self.server["env"]}
        done = subprocess.run([sys.executable, str(SCRIPTS / "cat_cafe.py"), "server.info"],
                              capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(json.loads(done.stdout)["data"]["version"], server.VERSION)


if __name__ == "__main__":
    unittest.main()
