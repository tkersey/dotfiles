"""Live end-to-end run through Gamelan against a real local CAT Cafe server.

Opt in with CAT_CAFE_LIVE=1. The server comes from the cat-cafe skill's
scripts/server.py (pinned release via gh, or CAT_CAFE_ARCHIVE) on free loopback
ports with a temporary data directory. Run with the pinned Gamelan SDK:
CAT_CAFE_LIVE=1 uv run --with gamelan==0.0.11 python -m unittest discover -s tests -p 'test_live.py'
"""
import importlib.util
import json
import os
import secrets
import socket
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
CAT_DIR = ROOT.parent / "cat-cafe"
LIVE = os.environ.get("CAT_CAFE_LIVE") == "1"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cli = load("gamelan_live_cli", ROOT / "scripts/gamelan_cli.py")
server = load("cat_cafe_live_server", CAT_DIR / "scripts/server.py")


def lit(value):
    kind = {bool: "Bool", int: "Int", str: "Str"}[type(value)]
    return {"op": "Lit", "value": {"type": kind, "value": value}}


def rec(**fields):
    return {"op": "Rec", "fields": [{"key": k, "val_expr": v} for k, v in fields.items()]}


def field(key, kind="TStr"):
    return {"op": "MGet", "map": {"op": "Ref", "name": "result"}, "key": lit(key), "type_ann": kind}


def free_ports():
    sockets = [socket.socket() for _ in server.PORTS]
    try:
        for s in sockets:
            s.bind(("127.0.0.1", 0))
        return {label: s.getsockname()[1] for label, s in zip(server.PORTS, sockets)}
    finally:
        for s in sockets:
            s.close()


@unittest.skipUnless(LIVE, "set CAT_CAFE_LIVE=1 to run Gamelan against a real local CAT Cafe server")
class LiveGamelanTests(unittest.TestCase):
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
        cls.cat = cli.load_cat_cafe(CAT_DIR)
        client = cls.cat.Client(cls.server["url"], "default", "default",
                                managed_data=str(cls.data), store_id=cls.server["store_id"])
        cls.trace_id, now = secrets.token_hex(16), time.time_ns()
        body = {"resourceSpans": [{"resource": {"attributes": [
            {"key": "service.name", "value": {"stringValue": "gamelan-skill-live"}}]},
            "scopeSpans": [{"scope": {"name": "live"}, "spans": [{
                "traceId": cls.trace_id, "spanId": secrets.token_hex(8), "name": "chat",
                "kind": 3, "startTimeUnixNano": str(now - 50_000_000),
                "endTimeUnixNano": str(now), "attributes": [
                    {"key": "gen_ai.request.temperature", "value": {"doubleValue": 0.7}}]}]}]}]}
        with build_opener(ProxyHandler({})).open(
                Request(cls.server["otlp_http"] + "/v1/traces", data=json.dumps(body).encode(),
                        headers={"Content-Type": "application/json"}, method="POST"),
                timeout=10) as response:
            assert response.status == 200
        for _ in range(80):
            page = cls.cat.execute("traces.search", {"limit": 50}, client)
            if any(t.get("traceID") == cls.trace_id for t in page["data"]["traces"]):
                break
            time.sleep(0.25)
        else:
            raise AssertionError("ingested trace never became searchable")
        template = cls.cat.execute("evaluators.publish", {"body": {
            "name": "fast", "kind": "builtin", "created_by": "gamelan-skill-live",
            "config": {"check": "latency_budget", "params": {"max_duration_ms": 1000}}}},
            client, lambda *_: True)
        cls.template_id = template["data"]["id"]

    def test_program_reads_a_trace_and_polls_a_job_to_completion(self):
        poll = rec(type=lit("Poll"), key=lit("Poll:job"), operation=lit("jobs.get"),
                   arguments=rec(job_id=field("id")), scope=field("scope", "TMap"))
        status_is = lambda value: {"op": "Eq", "left": field("status"), "right": lit(value)}
        job_body = rec(trace_id=lit(self.trace_id), evaluator_template_id=lit(self.template_id))
        program = {
            "version": 1, "stimuli": ["Start"], "complete": "done",
            "routes": {"Read": "Read_", "Submit": "Submitted", "Poll": "Polled"},
            "transducers": [{"name": "live", "slots": [
                {"name": "done", "initial": {"type": "Bool", "value": False}}], "rules": [
                {"on": "Start", "guard": lit(True), "updates": [], "emits": [
                    rec(type=lit("Read"), key=lit("Read:trace"), operation=lit("traces.get"),
                        arguments=rec(trace_id=lit(self.trace_id))),
                    rec(type=lit("Submit"), key=lit("Submit:job"), operation=lit("jobs.submit"),
                        arguments=rec(body=job_body))]},
                {"on": "Read_", "guard": lit(True), "updates": [], "emits": []},
                {"on": "Submitted", "guard": status_is("pending"), "updates": [], "emits": [poll]},
                {"on": "Polled", "guard": status_is("pending"), "updates": [], "emits": [poll]},
                {"on": "Polled", "guard": status_is("unverified_measurement"),
                 "updates": [{"slot": "done", "expr": lit(True)}], "emits": []}]}]}
        scope = {"origin": self.server["url"], "workspace": "default", "project": "default",
                 "store_id": self.server["store_id"]}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, self.server["env"]):
            path = Path(tmp) / "run.sqlite"
            run = cli.initialize(path, program)["run"]
            view = cli.stored(path, {"op": "event", "tag": "Start", "data": {}}, 0)
            view = cli.dispatch_cat_cafe(path, view["revision"], "1.0", CAT_DIR)
            grant = {"run": run, "occurrence": "1.1", "operation": "jobs.submit", "scope": scope,
                     "arguments": {"body": {"trace_id": self.trace_id,
                                            "evaluator_template_id": self.template_id}}}
            view = cli.dispatch_cat_cafe(path, view["revision"], "1.1", CAT_DIR, grant)
            for _ in range(120):
                if not view["ready"]:
                    break
                time.sleep(0.25)
                view = cli.dispatch_cat_cafe(path, view["revision"], view["ready"][0]["id"], CAT_DIR)
            self.assertEqual(view["status"], "complete")
            trace = cli.show(path, "1.0")["result"]
            self.assertTrue(trace["capture_verified"])
            self.assertIn({"path": ["all_nodes", 0, "raw_attributes", "gen_ai.request.temperature"],
                           "text": "0.7"}, trace["data_exact"]["numbers"])
            last_poll = cli.show(path, view["completed"][-1]["id"])["result"]
            self.assertEqual(last_poll["status"], "unverified_measurement")
            metric = last_poll["measurement_projection"]["metrics"]["fast"]
            self.assertEqual((metric["status"], metric["value"]["text"]), ("numeric", "1"))
            self.assertEqual(view, cli.stored(path))


if __name__ == "__main__":
    unittest.main()
