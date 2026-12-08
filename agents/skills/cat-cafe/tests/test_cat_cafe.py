import base64
import http.client
import io
import json
import os
import socket
import sys
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cat_cafe import (Client, ContractError, RemoteError, authorized, execute, main, plan,
                      send)


class FakeClient:
    project = "p"
    workspace = "w"
    url = "https://example.invalid"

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
        self.assertEqual(execute("traces.search", {}, client)["status"], "partial")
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
        seen = []
        result = execute("jobs.submit", args, client, lambda name, scope, payload: seen.append(scope) or (
                         name == "jobs.submit" and scope["project"] == "p" and payload == args))
        self.assertEqual(result["status"], "effect_unknown")
        # The host admits the target server too: the whole scope, origin included.
        self.assertEqual(seen, [{"origin": client.url.rstrip("/"), "workspace": client.workspace,
                                 "project": client.project}])
        self.assertEqual(len(client.calls), 1)

    def test_preview_cannot_mutate(self):
        client = FakeClient({"complete": True, "incomplete": False})
        args = {"rule_id": "r", "body": {"from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z", "limit": 1}}
        execute("rules.preview", args, client)
        self.assertIs(client.calls[0][3]["dry_run"], True)
        self.assertNotIn("dry_run", args["body"])
        execute("rules.preview", {**args, "body": {**args["body"], "dry_run": True}}, client)
        # A conflicting explicit flag is refused, never reversed: a backfill
        # asked to be a dry run must not become a real, paid one.
        for name, flag in (("rules.preview", False), ("rules.backfill", True)):
            with self.subTest(name=name), self.assertRaisesRegex(ContractError, "always a dry run"):
                plan(name, {"rule_id": "r", "body": {**args["body"], "dry_run": flag}}, client)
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
        with self.assertRaises(ContractError):  # blank, as compare.paired refuses
            execute("calibrate.binary", {"cases": [{"id": " ", "reference": "pass", "candidate": "fail"}]})
        a = execute("datasets.fingerprint", {"examples": [{"b": 2, "a": 1}]})["data"]
        b = execute("datasets.fingerprint", {"examples": [{"a": 1, "b": 2}]})["data"]
        self.assertEqual(a, b)
        self.assertEqual(a["coverage"], "supplied_examples_only")

    def test_capture_precedes_json_interpretation(self):
        client = Client("https://example.invalid", "w", "p")
        # JSON is UTF-8 only: a BOM or UTF-16 body is not interpreted here,
        # exactly as Gamelan's admission refuses the same bytes.
        class OkResponse(io.BytesIO):
            status = 200
        for raw in (b'{"id":"j","status":"pending","status":"completed"}',
                    b'{"id":"j","status":[]}', b'{"score":1e400}', b'\xff',
                    b'\xef\xbb\xbf{"id":"j","status":"pending"}',
                    '{"id":"j","status":"pending"}'.encode("utf-16")):
            with patch("urllib.request.OpenerDirector.open", return_value=OkResponse(raw)):
                observed = execute("jobs.get", {"job_id": "j"}, client)
            self.assertEqual(observed["status"], "failed")
            self.assertEqual(observed["error"], "response is not admissible JSON/capture"
                             if raw != b'{"id":"j","status":[]}' else "unrecognized job status")
            self.assertEqual(base64.b64decode(observed["capture"]["body"]), raw)
            self.assertTrue(observed["capture"]["complete"])

    def test_poll_cannot_return_different_job(self):
        response = {"id": "wrong", "status": "completed", "scores": [{"score": 1}]}
        observed = execute("jobs.get", {"job_id": "wanted"}, FakeClient(response))
        self.assertEqual(observed["status"], "failed")
        self.assertEqual(observed["data"], response)

    def test_admitted_operation_is_not_mutable_plan(self):
        client = FakeClient({"id": "j", "status": "pending"})
        prepared = plan("jobs.submit", {"body": {"trace_id": "a"}}, client)
        with self.assertRaises(ContractError):
            send(prepared, client)
        def mutate(operation, scope, args):
            args["body"]["trace_id"] = "other"
            return True
        with self.assertRaises(ContractError):
            authorized(prepared, mutate)
        admitted = authorized(prepared, lambda *_: True)
        prepared["body"]["trace_id"] = "b"
        send(admitted, client)
        self.assertEqual(client.calls[0][3], {"trace_id": "a"})

    def test_oversize_body_rejected_during_planning(self):
        with patch("cat_cafe.MAX_BYTES", 16):
            with self.assertRaises(ContractError):
                plan("jobs.submit", {"body": {"trace_id": "a" * 20}}, FakeClient({}))

    def test_header_values_are_validated_locally(self):
        for kwargs in ({"token": "secret\r\n"}, {"token": "two words"}, {"token": "é"},
                       {"workspace": "w\x00"}, {"project": "工"},
                       {"url": "https://example.invalid:bad"},
                       {"url": "https://example.invalid:99999"},
                       {"url": "https://" + "a" * 64 + ".invalid"},
                       {"url": "http://éxample.invalid"},
                       {"url": "http://exa\nmple.invalid"}, {"url": "http://exa\tmple.invalid"},
                       {"url": "http://example.invalid "}, {"url": "http://example.invalid "},
                       {"url": "http://example .invalid"}, {"url": "http://example%20.invalid"},
                       {"url": "http://example.invalid?"}, {"url": "http://example.invalid#"},
                       {"url": "http://example.invalid:"}):
            values = {"url": "https://example.invalid", "workspace": "w", "project": "p",
                      **kwargs}
            with self.assertRaises(ContractError):
                Client(**values)
        # Headers (Latin-1, edge-trimmed) and the path (UTF-8) must name one
        # scope: printable ASCII only, without edge spaces.
        for workspace in ("équipe", " w", "w "):
            with self.subTest(workspace=workspace), self.assertRaisesRegex(ContractError, "printable ASCII"):
                Client("https://example.invalid", workspace, "p", "abc.DEF-123_~+/=")
        Client("https://example.invalid", "my team", "p", "abc.DEF-123_~+/=")
        Client("https://example.invalid:8443", "w", "p")
        # Container service names may contain underscores.
        Client("http://cat_cafe:8080", "w", "p")
        with self.assertRaisesRegex(ContractError, "scheme must be lowercase"):
            Client("HTTP://example.invalid", "w", "p")
        with self.assertRaisesRegex(ContractError, "xn--xample-9ua.invalid"):
            Client("http://éxample.invalid", "w", "p")
        Client("http://xn--xample-9ua.invalid", "w", "p")
        Client("http://[::1]:8080", "w", "p")

    def test_unsent_request_is_rejected_not_ambiguous(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.close()
        client = Client(f"http://127.0.0.1:{port}", "w", "p")
        effect = execute("jobs.submit", {"body": {}}, client, lambda *_: True)
        self.assertEqual(effect["status"], "rejected")
        self.assertTrue(effect["error"].startswith("request not sent"))
        self.assertEqual(execute("traces.get", {"trace_id": "t"}, client)["status"], "failed")
        env = {"CAT_CAFE_URL": f"http://127.0.0.1:{port}", "CAT_CAFE_WORKSPACE": "w",
               "CAT_CAFE_PROJECT": "p"}
        with patch.dict(os.environ, env, clear=True), redirect_stdout(io.StringIO()):
            self.assertEqual(main(["jobs.submit", "--args", '{"body":{}}', "--allow-effect"]), 1)

    def test_http_refusal_does_not_establish_effect_non_execution(self):
        client = Client("https://example.invalid", "w", "p")
        for code in (400, 401, 403, 422, 429, 409, 503):
            error = HTTPError("https://example.invalid", code, "x", {}, io.BytesIO(b'{"detail":1}'))
            with patch("urllib.request.OpenerDirector.open", side_effect=error):
                observed = execute("jobs.submit", {"body": {}}, client, lambda *_: True)
            self.assertEqual(observed["status"], "effect_unknown", code)
            self.assertEqual(observed["capture"]["http_status"], code)
            self.assertEqual(base64.b64decode(observed["capture"]["body"]), b'{"detail":1}')
            error = HTTPError("https://example.invalid", code, "x", {}, io.BytesIO(b""))
            with patch("urllib.request.OpenerDirector.open", side_effect=error):
                self.assertEqual(execute("jobs.get", {"job_id": "j"}, client)["status"], "failed")

    def test_interrupted_body_keeps_received_prefix(self):
        class Interrupted:
            status, length = 200, 100

            def __init__(self):
                self.chunks = [b'{"id":"j",']

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, size):
                if self.chunks:
                    return self.chunks.pop()
                raise TimeoutError("timed out")

        client = Client("https://example.invalid", "w", "p")
        with patch("urllib.request.OpenerDirector.open", return_value=Interrupted()):
            observed = execute("jobs.submit", {"body": {}}, client, lambda *_: True)
        self.assertEqual(observed["status"], "effect_unknown")
        self.assertFalse(observed["capture"]["complete"])
        self.assertEqual(base64.b64decode(observed["capture"]["body"]), b'{"id":"j",')

    def test_paired_comparison_preserves_missingness_and_measurement_identity(self):
        def observed(value, identity="v1"):
            return {"status": "observed", "measurement_id": identity, "score": value}
        args = {"measurement_id": "v1", "direction": "higher", "cases": [
            {"id": "a", "baseline": observed("0.7"), "candidate": observed("0.9")},
            {"id": "b", "baseline": {"status": "missing"}, "candidate": observed("0.9")},
            {"id": "c", "baseline": observed("0.8"), "candidate": observed("0.9", "v2")},
            {"id": "d", "baseline": observed("0.6"), "candidate": observed("0.8")},
            {"id": "e", "baseline": observed("0"), "candidate": observed("0")},
        ]}
        result = execute("compare.paired", args)["data"]
        self.assertEqual(result["counts"], {"better": 2, "worse": 0, "equal": 1,
                                           "unavailable": 1, "incomparable": 1})
        self.assertEqual((result["total"], result["comparable"], result["mean_delta"]), (5, 3, "2/15"))
        self.assertNotIn("delta", result["rows"][1])
        self.assertNotIn("delta", result["rows"][2])
        lower = execute("compare.paired", {**args, "direction": "lower"})["data"]
        self.assertEqual(lower["counts"]["worse"], 2)
        self.assertEqual(lower["mean_delta"], "2/15")
        absent = execute("compare.paired", {**args, "cases": args["cases"][1:3]})["data"]
        self.assertIsNone(absent["mean_delta"])
        for invalid in ([args["cases"][0]] * 2,
                        [{"id":"z", "baseline":{"status":"missing", "score":"0"},
                          "candidate":observed("1")}],
                        [{"id":"z", "baseline":observed("NaN"), "candidate":observed("1")}],
                        [{"id":"z", "baseline":observed("1e999999"), "candidate":observed("1")}],
                        [{"id":"z", "baseline":observed("1e1000"), "candidate":observed("1")}],
                        [{"id":"z", "baseline":observed(".5"), "candidate":observed("1")}]):
            with self.assertRaises(ContractError):
                execute("compare.paired", {**args, "cases": invalid})
        # Encoders emit exponents for small values (Go: 1e-07); exact either way.
        exponent = execute("compare.paired", {**args, "cases": [
            {"id": "x", "baseline": observed("1e-07"), "candidate": observed("2E-7")},
            {"id": "y", "baseline": observed("-2.5e+2"), "candidate": observed("-250")}]})["data"]
        self.assertEqual([r["delta"] for r in exponent["rows"]], ["1/10000000", "0"])

    def test_typed_measurements_preserve_numeric_kind_and_provenance(self):
        raw = (b'{"id":"j","status":"completed","revision_id":"r1","scores":['
               b'{"metric_name":"int","score_type":"binary","score":1},'
               b'{"metric_name":"decimal","score_type":"continuous","score":0.850},'
               b'{"metric_name":"exp","score_type":"continuous","score":1e-07},'
               b'{"metric_name":"text","score_type":"continuous","score":"0.850"},'
               b'{"metric_name":"bool","score_type":"binary","score":true},'
               b'{"metric_name":"missing","score_type":"continuous"},'
               b'{"metric_name":"categorical","score_type":"categorical","label":"ok"},'
               b'{"metric_name":"invalid_binary","score_type":"binary","score":2},'
               b'{"metric_name":"duplicate","score_type":"continuous","score":0},'
               b'{"metric_name":"duplicate","score_type":"continuous","score":1}]}')
        import cat_cafe
        result = execute("jobs.get", {"job_id":"j"}, FakeClient(cat_cafe.Capture(raw, True, 200)))
        projection = result["measurement_projection"]
        self.assertEqual(projection["source"], "capture")
        self.assertEqual(projection["capture_sha256"], result["capture"]["sha256"])
        self.assertEqual(projection["revision_id"], "r1")
        metrics = projection["metrics"]
        for name, text in (("int","1"),("decimal","0.850"),("exp","1e-07")):
            self.assertEqual(metrics[name]["status"], "numeric")
            self.assertEqual(metrics[name]["value"], {"kind":"decimal","text":text})
        for name in ("text","bool","invalid_binary","duplicate"):
            self.assertEqual(metrics[name]["status"], "invalid")
            self.assertNotIn("value", metrics[name])
        self.assertEqual(metrics["missing"]["status"], "missing")
        self.assertEqual(metrics["categorical"]["status"], "categorical")
        normalized = execute("jobs.get", {"job_id":"j"}, FakeClient(json.loads(raw)))
        self.assertEqual(normalized["measurement_projection"]["source"], "normalized")
        self.assertEqual(normalized["measurement_projection"]["metrics"]["decimal"]["value"]["text"], "0.85")

    def test_canonical_interpretation_distinguishes_withholding_from_missingness(self):
        import cat_cafe
        value = {"id":"j","status":"completed","scores":[
            {"metric_name":"m","score_type":"continuous","score_id":"s1","score":1},
            {"metric_name":"n","score_type":"continuous"}]}
        envelope = {"operation":"jobs.get","status":"unverified_measurement","data":value}
        full = cat_cafe.admit_observation(envelope, {"job_id":"j"}, "read")["measurement_projection"]
        self.assertEqual(full["coverage"]["counts"]["numeric"], 1)
        self.assertEqual(full["coverage"]["counts"]["missing"], 1)
        selected = cat_cafe.admit_observation({**envelope, "measurement_withhold":{"m":"not suitable for claim"}}, {"job_id":"j"}, "read")
        record = selected["measurement_projection"]["metrics"]["m"]
        self.assertEqual(record, {"score_type":"continuous","score_id":"s1","status":"withheld",
                                  "original_status":"numeric","reason":"not suitable for claim"})
        self.assertEqual(selected["measurement_projection"]["coverage"]["counts"]["withheld"], 1)
        self.assertEqual(selected["measurement_projection"]["coverage"]["counts"]["missing"], 1)
        for bad in ({"unknown":"reason"}, {"m":""}, {"n":"reason"}):
            self.assertIn("projection_rejected",
                          cat_cafe.admit_observation({**envelope,"measurement_withhold":bad}, {"job_id":"j"}, "read"))
        self.assertIn("projection_rejected", cat_cafe.admit_observation({
            **envelope, "measurement_projection":{**full, "metrics":{}}}, {"job_id":"j"}, "read"))
        args = {"measurement_id":"v1","direction":"higher","cases":[{
            "id":"a","baseline":{"status":"observed","measurement_id":"v1","score":"1"},
            "candidate":{"status":"withheld"}}]}
        paired = execute("compare.paired",args)["data"]
        self.assertEqual(paired["counts"]["unavailable"],1)
        self.assertEqual(paired["rows"][0]["candidate_status"],"withheld")
        self.assertIsNone(paired["mean_delta"])

    def test_empty_collection_encoded_as_null_is_ok(self):
        import cat_cafe
        # A fresh server answers evaluators.list with `null` (an empty Go slice).
        empty = execute("evaluators.list", {}, FakeClient(cat_cafe.Capture(b"null\n", True, 200)))
        self.assertEqual((empty["status"], empty["data"]), ("ok", None))
        missing = execute("evaluators.get", {"template_id": "t"},
                          FakeClient(cat_cafe.Capture(b"null\n", True, 200)))
        self.assertEqual(missing["status"], "failed")

    def test_derived_statuses_must_match_their_response(self):
        import cat_cafe
        page = {"traces": [], "has_more": True, "next_cursor": "c"}
        failed_job = {"id": "j", "status": "failed"}
        for operation, status, data, effect, consistent in (
                ("traces.search", "ok", page, "read", False),
                ("traces.search", "partial", page, "read", True),
                ("jobs.get", "pending", failed_job, "read", False),
                ("traces.search", "ok", None, "read", False),
                ("traces.search", "failed", page, "read", True),
                ("jobs.submit", "effect_unknown", None, "paid_or_compute", True)):
            envelope = {"operation": operation, "status": status}
            if data is not None:
                envelope["data"] = data
            decision = cat_cafe.admit_observation(envelope, {}, effect)
            self.assertEqual(decision["contract"], cat_cafe.INTERPRETATION_CONTRACT)
            self.assertEqual("status_inconsistent" in decision, not consistent, (status, data))

    def test_finite_number_outside_native_decoder_is_retained_not_success(self):
        import cat_cafe
        raw = b'{"id":"j","status":"completed","scores":[{"score":1e400}]}'
        result = execute("jobs.get", {"job_id":"j"}, FakeClient(cat_cafe.Capture(raw, True, 200)))
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("measurement_projection", result)
        self.assertEqual(base64.b64decode(result["capture"]["body"]), raw)

    def test_revision_expectation_is_postcondition_not_server_selector(self):
        response = {"id": "j", "status": "pending", "revision_id": "v2"}
        client = FakeClient(response)
        args = {"body": {"trace_id": "t", "evaluator_template_id": "e"},
                "expected_revision_id": "v1"}
        result = execute("jobs.submit", args, client, lambda *_: True)
        self.assertEqual(result["status"], "measurement_mismatch")
        self.assertEqual(result["data"], response)
        self.assertEqual(client.calls[0][3], args["body"])
        result = execute("jobs.get", {"job_id":"j", "expected_revision_id":"v2"}, client)
        self.assertEqual(result["status"], "pending")
        self.assertEqual(client.calls[-1][2], {})

    def test_stalled_socket_keeps_received_prefix(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        released = threading.Event()

        def serve():
            conn, _ = listener.accept()
            with conn:
                conn.recv(65536)
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n"
                             b'{"id":"job-777",')
                released.wait(5)

        server = threading.Thread(target=serve, daemon=True)
        server.start()
        try:
            client = Client(f"http://127.0.0.1:{listener.getsockname()[1]}", "w", "p",
                            timeout=0.5)
            observed = execute("jobs.submit", {"body": {}}, client, lambda *_: True)
        finally:
            released.set()
            server.join(5)
            listener.close()
        self.assertEqual(observed["status"], "effect_unknown")
        self.assertFalse(observed["capture"]["complete"])
        self.assertEqual(base64.b64decode(observed["capture"]["body"]), b'{"id":"job-777",')

    def test_acquisition_precedes_interpretation_and_rejects_wrong_response(self):
        import cat_cafe
        raw = b'{"trace_id":"wrong","all_nodes":[]}'
        client = FakeClient(cat_cafe.Capture(raw, True, 200))
        prepared = cat_cafe.authorized(plan("traces.get", {"trace_id":"t"}, client), None)
        with patch.object(cat_cafe, "_interpret", side_effect=AssertionError("interpretation before custody")):
            evidence = cat_cafe.acquire(prepared, client)
        self.assertEqual(evidence["status"], "acquired")
        self.assertNotIn("data", evidence)
        self.assertEqual(base64.b64decode(evidence["capture"]["body"]), raw)
        decision = cat_cafe.admit_observation(evidence, {"trace_id":"t"}, "read")
        self.assertEqual(decision["observed_status"], "failed")
        self.assertIn("identity differs", decision["observed_error"])

    def test_positive_status_requires_eligible_response_and_successful_transport(self):
        import cat_cafe
        for name, data in (("traces.get", None),
                           ("traces.get", {"trace_id":"wrong"}),
                           ("unknown.operation", {}),
                           ("traces.search", {"traces":[],"has_more":True,"next_cursor":7}),
                           ("jobs.get", {"id":"j","status":"completed","scores":True})):
            with self.assertRaises(RemoteError):
                cat_cafe._interpret(name, data, {"trace_id":"t","job_id":"j"})
        value = {"id":"j","status":"pending"}
        raw = cat_cafe._canonical(value).encode()
        envelope = {"operation":"jobs.get","status":"pending","data":value,
                    "capture":cat_cafe.Capture(raw,True,503).evidence()}
        self.assertTrue(cat_cafe.admit_observation(envelope,{"job_id":"j"},"read")["status_inconsistent"])

    def test_loopback_ignores_ambient_http_proxy(self):
        import cat_cafe
        from urllib.request import ProxyHandler
        client = Client("http://127.0.0.1:8000", "w", "p")
        raw = b'{"trace_id":"t"}'
        class OkResponse(io.BytesIO):
            status = 200
        with patch.dict(os.environ, {"http_proxy":"http://proxy.invalid:8000","no_proxy":""}), \
                patch("cat_cafe.build_opener", wraps=cat_cafe.build_opener) as opener, \
                patch("urllib.request.OpenerDirector.open", return_value=OkResponse(raw)):
            result = execute("traces.get", {"trace_id":"t"}, client)
        self.assertEqual(result["status"], "ok")
        self.assertTrue(any(isinstance(h, ProxyHandler) and h.proxies == {}
                            for h in opener.call_args.args))

    def test_observation_contract_conformance(self):
        """Independent expected observations, not generated by the interpreter."""
        import cat_cafe
        contract = json.loads(Path(__file__).with_name("observation_contract.json").read_text())
        self.assertEqual(cat_cafe.INTERPRETATION_CONTRACT, contract["contract"])

        def expect(actual, required):
            if isinstance(required, dict):
                self.assertIsInstance(actual, dict)
                for key, value in required.items():
                    self.assertIn(key, actual)
                    expect(actual[key], value)
            elif isinstance(required, list):
                self.assertIsInstance(actual, list)
                self.assertEqual(len(actual), len(required))
                for a, b in zip(actual, required):
                    expect(a, b)
            else:
                self.assertIs(type(actual), type(required))
                self.assertEqual(actual, required)

        for case in contract["cases"]:
            with self.subTest(case=case["name"]):
                capture = cat_cafe.Capture(case["body"].encode(), case.get("complete", True),
                                           case.get("http_status", 200))
                arguments = case["arguments"]
                effect = cat_cafe.describe(case["operation"])["effect"]
                envelope = {"operation": case["operation"], "status": "acquired",
                            "capture": capture.evidence()}
                decision = cat_cafe.admit_observation(envelope, arguments, effect)
                expect(decision, case["decision"])
                for field in case.get("absent", []):
                    self.assertNotIn(field, decision)
                if case["operation"] in ("rules.preview", "rules.backfill"):
                    # These three legacy observations predate native timestamped dispatch.
                    continue
                standalone = execute(case["operation"], arguments, FakeClient(capture), lambda *_: True)
                self.assertEqual(standalone["status"], case["decision"]["observed_status"])
                for key in ("collection_encoding", "measurement_projection"):
                    if key in case["decision"]:
                        expect(standalone[key], case["decision"][key])

    def test_backfill_dispatch_with_explicit_utc_bounds(self):
        import cat_cafe
        args = {"rule_id": "r", "body": {"from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z", "limit": 10}}
        for response, status in (
                ({"complete": True, "incomplete": False, "traces_unreadable": 0}, "ok"),
                ({"complete": True, "incomplete": False, "next_cursor": "c2"}, "failed"),
                ({"complete": True, "incomplete": False, "traces_unreadable": []}, "failed")):
            client = FakeClient(cat_cafe.Capture(json.dumps(response).encode(), True, 200))
            client.store_id = "managed-test-store"
            result = execute("rules.preview", args, client)
            self.assertEqual((result["status"], result["data"]), (status, response))
            self.assertEqual(client.calls, [("POST", "/api/projects/p/online-eval-rules/r/backfill", {},
                                            {**args["body"], "dry_run": True})])
        legacy = {"rule_id": "r", "body": {"from": "2026-01-01", "to": "2026-01-02", "limit": 10}}
        for op in ("rules.preview", "rules.backfill"):
            client = FakeClient({})
            with self.assertRaises(ContractError):
                execute(op, legacy, client, lambda *_: self.fail("invalid dispatch reached authorization"))
            self.assertEqual(client.calls, [])

    def test_missing_acquisition_is_not_a_nil_collection(self):
        import cat_cafe
        for extra in ({}, {"capture": None}):
            decision = cat_cafe.admit_observation(
                {"operation":"evaluators.list","status":"acquired",**extra}, {}, "read")
            self.assertEqual(decision["observed_status"], "failed")
            self.assertNotIn("collection_encoding", decision)

    def test_cli_never_reports_an_executed_operation_as_rejected(self):
        # The operation ran; failing to write its result (a non-UTF-8 stdout,
        # a closed pipe) must not tell the caller that nothing happened.
        ascii_out = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
        args = json.dumps({"cases": [{"id": "café", "reference": "pass", "candidate": "fail"}]})
        with redirect_stdout(ascii_out), patch("sys.stderr", io.StringIO()) as err:
            self.assertEqual(main(["calibrate.binary", "--args", args]), 1)
        ascii_out.flush()
        self.assertNotIn(b"rejected", ascii_out.buffer.getvalue())
        self.assertIn("ran, but its result could not be written", err.getvalue())

    def test_closed_pipe_after_execution_exits_1_and_says_so(self):
        # stdout to a pipe is block-buffered: a closed reader surfaces at
        # flush, which must happen before main returns, not at exit.
        script = Path(__file__).resolve().parents[1] / "scripts" / "cat_cafe.py"
        args = json.dumps({"cases": [{"id": "a", "reference": "pass", "candidate": "fail"}]})
        read_end, write_end = os.pipe()
        os.close(read_end)
        try:
            done = __import__("subprocess").run([sys.executable, str(script), "calibrate.binary", "--args", args],
                                                stdout=write_end, stderr=-1, text=True, timeout=60)
        finally:
            os.close(write_end)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("ran, but its result could not be written", done.stderr)
        self.assertEqual(json.loads(done.stderr.splitlines()[-1])["data"]["counts"]["false_fail"], 1)
        self.assertNotIn("Exception ignored", done.stderr)
        # stderr closed too (`2>&1 | head`): exit's flush must not make it 120.
        read_end, write_end = os.pipe()
        os.close(read_end)
        try:
            both = __import__("subprocess").run([sys.executable, str(script), "calibrate.binary", "--args", args],
                                                stdout=write_end, stderr=write_end, timeout=60)
        finally:
            os.close(write_end)
        self.assertEqual(both.returncode, 1)

    def test_closed_pipe_keeps_a_rejection_exit_2(self):
        # Nothing ran: the status must stay 2, not become the interpreter's 120.
        script = Path(__file__).resolve().parents[1] / "scripts" / "cat_cafe.py"
        read_end, write_end = os.pipe()
        os.close(read_end)
        try:
            done = __import__("subprocess").run([sys.executable, str(script), "calibrate.binary", "--args", "{"],
                                                stdout=write_end, stderr=-1, text=True, timeout=60)
        finally:
            os.close(write_end)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertEqual(json.loads(done.stderr.splitlines()[-1])["status"], "rejected")
        self.assertNotIn("Exception ignored", done.stderr)

    def test_every_accepted_loopback_spelling_bypasses_proxies(self):
        # Spellings the proxy bypass would not recognize as loopback are
        # refused: a trailing dot, or a numeric host that is not a canonical
        # dotted quad (127.1, 2130706433, 0x7f.1).
        for url in ("http://localhost.:8080", "http://127.1:8080", "http://2130706433:8080",
                    "http://0x7f.0.0.1:8080", "http://example.com.:8080"):
            with self.subTest(url=url), self.assertRaises(ContractError):
                Client(url, "w", "p")
        for url in ("http://127.0.0.1:8080", "http://localhost:8080", "http://1e100.net"):
            Client(url, "w", "p")

    def test_an_origin_has_one_spelling(self):
        # Each spelling would be a separate scope and grant identity.
        for url, canonical in (("http://LOCALHOST:8000", "http://localhost:8000"),
                               ("http://localhost:08000", "http://localhost:8000"),
                               ("http://[0:0::1]:8000", "http://[::1]:8000"),
                               ("http://[::A]:8000", "http://[::a]:8000"),
                               ("http://localhost:80", "http://localhost"),
                               ("https://example.com:443/", "https://example.com")):
            with self.subTest(url=url), self.assertRaisesRegex(ContractError, __import__("re").escape(canonical) + "$"):
                Client(url, "w", "p")
        for url in ("http://localhost:8000", "http://[::1]:8000", "https://example.com:8443", "http://localhost/"):
            Client(url, "w", "p")

    def test_lost_result_never_falls_back_to_stdout(self):
        # With stderr closed (None), print(file=sys.stderr) writes to stdout:
        # the fallback must not add a non-JSON line where the result failed.
        ascii_out = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
        args = json.dumps({"cases": [{"id": "café", "reference": "pass", "candidate": "fail"}]})
        with redirect_stdout(ascii_out), patch("sys.stderr", None):
            self.assertEqual(main(["calibrate.binary", "--args", args]), 1)
        ascii_out.flush()
        self.assertEqual(ascii_out.buffer.getvalue(), b"")

    def test_loopback_is_one_predicate_for_validation_and_bypass(self):
        import cat_cafe
        for host in ("localhost", "cat.localhost", "127.0.0.1", "127.8.9.10", "::1"):
            self.assertTrue(cat_cafe._loopback_host(host), host)
        for host in ("example.com", "localhost.example", "10.0.0.1"):
            self.assertFalse(cat_cafe._loopback_host(host), host)
        with self.assertRaises(ContractError):  # a second spelling of 127.0.0.1
            Client("http://[::ffff:127.0.0.1]:8080", "w", "p")
        Client("http://cat.localhost:8080", "w", "p")
        Client("http://[::1]:8080", "w", "p")

    def test_an_attested_status_is_never_one_its_own_derivation_refuses(self):
        # One owner of the expected-revision rule: whatever derive_status
        # names for a response is admissible when attested.
        import cat_cafe
        # (An ill-formed postcondition derives no status at all; see
        # test_attested_status_gets_the_acquired_derivation.)
        for args, data in (({"job_id": "j", "expected_revision_id": "v1"},
                            {"id": "j", "status": "pending", "revision_id": "v2"}),
                           ({"job_id": "j"}, {"id": "j", "status": "pending", "revision_id": "v2"})):
            with self.subTest(args=args):
                derived = cat_cafe._derive_status("jobs.get", data, args)
                decision = cat_cafe.admit_observation(
                    {"operation": "jobs.get", "status": derived, "data": data}, args, "read")
                self.assertFalse(decision.get("status_inconsistent", False), derived)

    def test_failed_transport_records_a_proposed_projection_as_rejected(self):
        import cat_cafe
        envelope = {"operation": "jobs.get", "status": "unverified_measurement",
                    "data": {"id": "j", "status": "completed", "scores": []},
                    "capture": {"complete": False, "http_status": 200},
                    "measurement_projection": {"metrics": {}}}
        decision = cat_cafe.admit_observation(envelope, {"job_id": "j"}, "read")
        self.assertTrue(decision["status_inconsistent"])
        self.assertEqual(decision["projection_rejected"], decision["status_reason"])

    def test_local_manager_is_loaded_once(self):
        # Every managed client and request uses it: compile server.py once.
        import cat_cafe
        self.assertIs(cat_cafe._local_manager(), cat_cafe._local_manager())

    def test_attested_status_gets_the_acquired_derivation(self):
        # Contract v4: an attested job status must be the one derived from
        # its data, revision postcondition included, as for acquired data.
        import cat_cafe
        args = {"job_id": "j", "expected_revision_id": "v1"}
        for status, data, consistent in (
                ("pending", {"id": "j", "status": "pending", "revision_id": "v2"}, False),
                ("measurement_mismatch", {"id": "j", "status": "pending", "revision_id": "v2"}, True),
                ("measurement_mismatch", {"revision_id": "v2"}, False),
                ("pending", {"id": "j", "status": "pending", "revision_id": "v1"}, True)):
            with self.subTest(status=status, data=data):
                decision = cat_cafe.admit_observation(
                    {"operation": "jobs.get", "status": status, "data": data}, args, "read")
                self.assertEqual(decision["contract"], "cat-cafe.observation/v22")
                self.assertEqual(decision.get("status_inconsistent", False), not consistent)
        # Contract v7: only the job operations take the postcondition, and
        # only as a non-empty string; elsewhere no status is derived.
        for name, arguments, data in (
                ("traces.get", {"trace_id": "t", "expected_revision_id": "r"}, {"trace_id": "t"}),
                ("jobs.get", {"job_id": "j", "expected_revision_id": 5}, {"id": "j", "status": "pending"}),
                ("jobs.get", {"job_id": "j", "expected_revision_id": ""}, {"id": "j", "status": "pending"})):
            with self.subTest(name=name, arguments=arguments):
                decision = cat_cafe.admit_observation(
                    {"operation": name, "status": "measurement_mismatch", "data": data}, arguments, "read")
                self.assertTrue(decision["status_inconsistent"])
        # A null postcondition is present, of another type: not absent.
        decision = cat_cafe.admit_observation(
            {"operation": "jobs.get", "status": "pending", "data": {"id": "j", "status": "pending"}},
            {"job_id": "j", "expected_revision_id": None}, "read")
        self.assertTrue(decision["status_inconsistent"])

    def test_deeply_nested_arguments_are_a_local_rejection(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["calibrate.binary", "--args", "[" * 100000 + "]" * 100000]), 2)
        self.assertEqual(json.loads(out.getvalue())["status"], "rejected")

    def test_scripts_declare_their_python_floor(self):
        # uv honors inline script metadata; without it the documented
        # invocation can pick an older interpreter that cannot import them.
        scripts = Path(__file__).resolve().parents[1] / "scripts"
        for name in ("cat_cafe.py", "server.py"):
            self.assertIn('# requires-python = ">=3.11"', (scripts / name).read_text().splitlines()[:5])

    def test_plan_rejects_lone_utf16_surrogates_locally(self):
        client = Client("http://127.0.0.1:8000", "w", "p")
        with self.assertRaises(ContractError):
            plan("calibrate.binary", {"cases": [{"id": "\ud800", "reference": "pass", "candidate": "fail"}]})
        with self.assertRaises(ContractError):
            plan("compare.paired", {"measurement_id": "\ud800", "direction": "higher", "cases": []})
        with self.assertRaises(ContractError):
            plan("jobs.get", {"job_id": "j1", "expected_revision_id": "\ud800"}, client)
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["calibrate.binary", "--args",
                         '{"cases":[{"id":"\\ud800","reference":"pass","candidate":"fail"}]}'])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out.getvalue())["status"], "rejected")

    def test_client_normalizes_malformed_brackets_and_timeout_to_contract_error(self):
        for url in ("http://[::1", "http://a]b:8000"):
            with self.subTest(url=url), self.assertRaises(ContractError):
                Client(url, "w", "p")
        with self.assertRaises(ContractError):
            Client("http://127.0.0.1:8000", "w", "p", timeout=True)
        with patch.dict(os.environ, {"CAT_CAFE_URL": "http://127.0.0.1:8000",
                                     "CAT_CAFE_WORKSPACE": "w", "CAT_CAFE_PROJECT": "p",
                                     "CAT_CAFE_HTTP_TIMEOUT": "not-a-number"}, clear=True):
            with self.assertRaises(ContractError):
                Client.from_env()

    def test_client_refuses_insecure_credentials(self):
        with self.assertRaises(ContractError):
            Client("http://example.com", "w", "p", "token")
        with self.assertRaises(ContractError):
            Client("https://example.com/path", "w", "p")

    def test_client_rejects_port_zero(self):
        for url in ("http://127.0.0.1:0", "http://127.0.0.1:00", "http://[::1]:0",
                    "https://example.invalid:0"):
            with self.subTest(url=url), self.assertRaises(ContractError):
                Client(url, "w", "p")

    def test_client_rejects_unspecified_ip_literals(self):
        for url in ("http://0.0.0.0:8000", "https://0.0.0.0", "http://[::]:8000",
                    "http://[::0]:8000", "https://[0:0:0:0:0:0:0:0]"):
            with self.subTest(url=url), self.assertRaises(ContractError):
                Client(url, "w", "p")

    def test_client_rejects_nonstring_token_and_managed_bindings(self):
        cases = (
            ("https_token_none", "https://example.invalid", {"token": None}),
            ("https_token_int", "https://example.invalid", {"token": 123}),
            ("http_token_none", "http://127.0.0.1:8000", {"token": None}),
            ("managed_none", "https://example.invalid", {"managed_data": None, "store_id": None}),
            ("managed_int", "https://example.invalid", {"managed_data": 123, "store_id": "a" * 32}),
            ("store_id_int", "https://example.invalid", {"managed_data": "/tmp", "store_id": 123}),
        )
        for label, url, kw in cases:
            with self.subTest(label=label), self.assertRaises(ContractError):
                Client(url, "w", "p", **kw)

    def test_plan_normalizes_non_canonical_json_errors_to_contract_error(self):
        import cat_cafe
        client = Client("http://127.0.0.1:8000", "w", "p")
        cyclic = {}
        cyclic["self"] = cyclic
        for label, payload in (
            ("nan", {"x": float("nan")}),
            ("inf", {"x": float("inf")}),
            ("big_int", {"x": 10**5000}),
            ("set", {"x": {1, 2}}),
            ("mixed_keys", {1: "a", "b": 2}),
            ("cyclic", cyclic),
        ):
            with self.subTest(op="jobs.submit", label=label), self.assertRaises(ContractError):
                plan("jobs.submit", {"body": payload}, client)
            with self.subTest(op="datasets.fingerprint", label=label), self.assertRaises(ContractError):
                plan("datasets.fingerprint", {"examples": [payload]})
        with patch.object(cat_cafe, "_canonical", side_effect=RecursionError("max depth")):
            with self.subTest(op="jobs.submit", label="recursion"), self.assertRaises(ContractError):
                plan("jobs.submit", {"body": {}}, client)
            with self.subTest(op="datasets.fingerprint", label="recursion"), self.assertRaises(ContractError):
                plan("datasets.fingerprint", {"examples": [{}]})

    def test_empty_args_and_args_file_flags_are_rejected_locally(self):
        env = {"CAT_CAFE_URL": "http://127.0.0.1:8000", "CAT_CAFE_WORKSPACE": "w",
               "CAT_CAFE_PROJECT": "p"}
        for argv in (["traces.search", "--args", ""],
                     ["traces.search", "--args-file", ""],
                     ["traces.search", "--args-file", "   "]):
            out = io.StringIO()
            with self.subTest(argv=argv), patch.dict(os.environ, env, clear=True), \
                    patch.object(Client, "_request", side_effect=AssertionError("must not send")), \
                    redirect_stdout(out):
                self.assertEqual(main(argv), 2)
                self.assertEqual(json.loads(out.getvalue())["status"], "rejected")

    def test_admit_measurement_marks_unreadable_capture_body_inconsistent(self):
        import hashlib
        import cat_cafe
        data = {"id": "j1", "status": "completed",
                "scores": [{"metric_name": "m", "score_type": "binary", "score": 1}]}
        bad_utf8 = b"\xff\xfe"
        bad_json = b"{not-json"
        cases = (
            ("invalid_base64", {"encoding": "base64", "body": "!!!not-base64!!!",
                                "bytes": 1, "sha256": "0" * 64, "complete": True, "http_status": 200}),
            ("invalid_utf8", {"encoding": "base64", "body": base64.b64encode(bad_utf8).decode(),
                              "bytes": len(bad_utf8), "sha256": hashlib.sha256(bad_utf8).hexdigest(),
                              "complete": True, "http_status": 200}),
            ("malformed_json", {"encoding": "base64", "body": base64.b64encode(bad_json).decode(),
                                "bytes": len(bad_json), "sha256": hashlib.sha256(bad_json).hexdigest(),
                                "complete": True, "http_status": 200}),
        )
        for label, capture in cases:
            with self.subTest(label=label):
                decision = cat_cafe.admit_observation(
                    {"operation": "jobs.get", "status": "unverified_measurement",
                     "data": data, "capture": capture},
                    {"job_id": "j1"}, "read")
                self.assertTrue(decision.get("status_inconsistent"), decision)
                self.assertIn("projection_rejected", decision)

    def test_epoch1_client_plan_interpret_capture_and_cli_boundaries(self):
        import cat_cafe
        import socket
        import threading

        # 1. Lone surrogates in Client workspace/project and segment() raise ContractError (not bare UnicodeEncodeError).
        for bad_w, bad_p in (("\ud800", "p"), ("w", "p\udcff")):
            with self.assertRaises(ContractError):
                Client("https://example.invalid", bad_w, bad_p)
        with self.assertRaises(ContractError):
            cat_cafe._segment("\ud800")

        # 2. describe() rejects unhashable names with ContractError and returns fresh LOCAL schemas.
        for bad_op in ([], {}, set()):
            with self.assertRaises(ContractError):
                cat_cafe.describe(bad_op)
            with self.assertRaises(ContractError):
                cat_cafe.plan(bad_op, {})
        d = cat_cafe.describe("compare.paired")
        d["arguments"]["additionalProperties"] = True
        self.assertIs(cat_cafe.describe("compare.paired")["arguments"]["additionalProperties"], False)

        # 3. plan() rejects comparable non-string dict keys and tuples and blank backfill bounds.
        client = Client("https://example.invalid", "w", "p")
        for bad_args in ({"examples": [{10: "a", 2: "b"}]}, {"examples": [{True: "a", 2: "b"}]},
                         {"examples": [{"k": (1, 2)}]}, {"examples": [{"k": "\ud800\udc00"}]}):
            with self.assertRaises(ContractError):
                cat_cafe.plan("datasets.fingerprint", bad_args)
        with self.assertRaises(ContractError):
            cat_cafe.plan("jobs.submit", {"body": {10: "a", 2: "b"}}, client)
        for op in ("rules.preview", "rules.backfill"):
            for frm, to in (("", "2026-01-02"), ("2026-01-01", ""), ("   ", "\t")):
                with self.assertRaises(ContractError):
                    cat_cafe.plan(op, {"rule_id": "r1", "body": {"from": frm, "to": to, "limit": 1}}, client)

        # 4. interpret() requires non-empty string trace_id and traces.node id.
        for args, data in (({"trace_id": "t", "node_id": None}, {"trace_id": "t"}),
                           ({"trace_id": "t"}, {"trace_id": "t"}),
                           ({"trace_id": "t", "node_id": 1}, {"trace_id": "t", "id": True}),
                           ({"trace_id": "", "node_id": ""}, {"trace_id": "", "id": ""})):
            with self.assertRaises(cat_cafe.RemoteError):
                cat_cafe._interpret("traces.node", data, args)
        with self.assertRaises(cat_cafe.RemoteError):
            cat_cafe._interpret("traces.get", {"trace_id": ""}, {"trace_id": ""})

        # 5. Unified capture and data admissibility (incl. non-measurement corrupt capture, data mismatch,
        #    bytes body, lone surrogate, non-captured NaN, and null/omitted http_status).
        corrupt = {"encoding": "base64", "body": "!!!bad!!!", "bytes": 1,
                   "sha256": "0" * 64, "complete": True, "http_status": 200}
        self.assertTrue(cat_cafe.admit_observation(
            {"operation": "evaluators.list", "status": "ok", "data": None, "capture": corrupt},
            {}, "read").get("status_inconsistent"))
        wrong_cap = cat_cafe.Capture(b'{"trace_id":"WRONG"}', True, 200).evidence()
        self.assertTrue(cat_cafe.admit_observation(
            {"operation": "traces.get", "status": "ok", "data": {"trace_id": "t"}, "capture": wrong_cap},
            {"trace_id": "t"}, "read").get("status_inconsistent"))
        self.assertEqual(cat_cafe.admit_observation(
            {"operation": "traces.get", "status": "acquired", "data": {"trace_id": "WRONG"},
             "capture": cat_cafe.Capture(b'{"trace_id":"t"}', True, 200).evidence()},
            {"trace_id": "t"}, "read")["observed_status"], "failed")
        bytes_cap = {**cat_cafe.Capture(b'{"trace_id":"t"}', True, 200).evidence(),
                     "body": base64.b64encode(b'{"trace_id":"t"}')}
        self.assertEqual(cat_cafe.admit_observation(
            {"operation": "traces.get", "status": "acquired", "capture": bytes_cap},
            {"trace_id": "t"}, "read")["observed_status"], "failed")
        raw_s = b'{"id":"j","status":"completed","scores":[{"metric_name":"\\ud800","score_type":"binary","score":1}]}'
        self.assertTrue(cat_cafe.admit_observation(
            {"operation": "jobs.get", "status": "unverified_measurement",
             "data": json.loads(raw_s), "capture": cat_cafe.Capture(raw_s, True, 200).evidence()},
            {"job_id": "j"}, "read").get("status_inconsistent"))
        nan_data = {"id": "j", "status": "completed",
                    "scores": [{"metric_name": "m", "score_type": "continuous", "score": float("nan")}]}
        self.assertTrue(cat_cafe.admit_observation(
            {"operation": "jobs.get", "status": "unverified_measurement", "data": nan_data},
            {"job_id": "j"}, "read").get("status_inconsistent"))
        # Null or omitted http_status must fail closed.
        no_status_cap = cat_cafe.Capture(b'{"trace_id":"t"}', True, None).evidence()
        for cap_variant in (no_status_cap, {k: v for k, v in no_status_cap.items() if k != "http_status"}):
            self.assertEqual(cat_cafe.admit_observation(
                {"operation": "traces.get", "status": "acquired", "capture": cap_variant},
                {"trace_id": "t"}, "read")["observed_status"], "failed")
            self.assertTrue(cat_cafe.admit_observation(
                {"operation": "traces.get", "status": "ok", "data": {"trace_id": "t"}, "capture": cap_variant},
                {"trace_id": "t"}, "read").get("status_inconsistent"))

        # 6. interpret_acquired drops preexisting envelope['error'] on success.
        calibration = {"cases": [{"id": "case", "reference": "pass", "candidate": "pass"}]}
        result = cat_cafe.plan("calibrate.binary", calibration)["data"]
        obs = cat_cafe.admit_observation(
            {"operation": "calibrate.binary", "status": "acquired", "data": result, "error": 1.5},
            calibration, "local")
        self.assertEqual(obs["observed_status"], "ok")
        self.assertNotIn("observed_error", obs)

        # 7. MeasurementProjection.withhold does not partially mutate projection on rejection.
        proj_data = {"id": "j", "status": "completed",
                     "scores": [{"metric_name": "m", "score_type": "continuous", "score": 0.5}]}
        proj = cat_cafe._measurement_projection("jobs.get", proj_data, None)
        with self.assertRaises(ContractError):
            proj.withhold({"m": "valid", "missing": "boom"})
        proj_dict = proj.to_dict()
        self.assertEqual(proj_dict["metrics"]["m"]["status"], "numeric")
        self.assertEqual(proj_dict["coverage"]["counts"]["numeric"], 1)

        # 8. compare.paired formats exact rationals under lowered sys.set_int_max_str_digits(640).
        if hasattr(sys, "set_int_max_str_digits"):
            prev = sys.get_int_max_str_digits()
            sys.set_int_max_str_digits(640)
            try:
                p = cat_cafe.plan("compare.paired", {
                    "measurement_id": "m", "direction": "higher",
                    "cases": [{"id": "c1",
                               "baseline": {"status": "observed", "measurement_id": "m", "score": "1e-700"},
                               "candidate": {"status": "observed", "measurement_id": "m", "score": "2e-700"}}],
                })
                self.assertEqual(p["data"]["rows"][0]["delta"], "1/1" + "0" * 700)
                self.assertEqual(p["data"]["mean_delta"], "1/1" + "0" * 700)
            finally:
                sys.set_int_max_str_digits(prev)

        # 9. NoRedirect preserves 3xx status and capture even with malformed Location header.
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        def serve_once():
            conn, _ = srv.accept()
            with conn:
                conn.recv(4096)
                body = b'{"id":"job-302"}'
                conn.sendall(b"HTTP/1.1 302 Found\r\nLocation: http://[::1\r\n"
                             + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
                             + body)
        t = threading.Thread(target=serve_once, daemon=True)
        t.start()
        try:
            res = execute("jobs.submit", {"body": {"trace_id": "t"}},
                          Client(f"http://127.0.0.1:{port}", "w", "p"), lambda *_: True)
            self.assertEqual(res["status"], "effect_unknown")
            self.assertEqual(res["capture"]["http_status"], 302)
            self.assertEqual(base64.b64decode(res["capture"]["body"]), b'{"id":"job-302"}')
        finally:
            t.join(timeout=5)
            srv.close()

        # 10. CLI list/describe reject unexpected positional args and flags; duplicate surrogate key prints JSON on UTF-8 stdout.
        for argv in (["list", "traces.search"], ["list", "--args", "{}"],
                     ["describe", "traces.search", "--args-file", ""],
                     ["describe", "traces.search", "--allow-effect"]):
            out = io.StringIO()
            with self.subTest(argv=argv), redirect_stdout(out):
                self.assertEqual(main(argv), 2)
                self.assertEqual(json.loads(out.getvalue())["status"], "rejected")
        utf8_out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="strict")
        with redirect_stdout(utf8_out), patch("sys.stderr", io.StringIO()):
            rc = main(["traces.search", "--args", '{"\\ud800":1,"\\ud800":2}'])
        utf8_out.flush()
        self.assertEqual(rc, 2)
        payload = json.loads(utf8_out.buffer.getvalue().decode("utf-8"))
        self.assertEqual(payload["status"], "rejected")

    def test_epoch2_regressions(self):
        import cat_cafe
        client = Client("http://127.0.0.1:8000", "w", "p")

        # 1. _measurement_projection reuses _decode(): escapes lone surrogates, rejects bytearray BOM/UTF-16 and 1e400.
        raw_dup = b'{"id":"j","status":"completed","\\ud800":1,"\\ud800":2}'
        with self.assertRaises(ContractError) as cm:
            cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed"},
                                             cat_cafe.Capture(raw_dup, True, 200))
        str(cm.exception).encode("utf-8")
        bom = bytearray(b'\xef\xbb\xbf{"id":"j","status":"completed","scores":[]}')
        with self.assertRaises((ContractError, ValueError)):
            cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed"},
                                             cat_cafe.Capture(bom, True, 200))
        overflow = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"continuous","score":1e400}]}'
        with self.assertRaisesRegex(ContractError, "nonfinite"):
            cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed"},
                                             cat_cafe.Capture(overflow, True, 200))
        underflow = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"continuous","score":1e-325}]}'
        proj = cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed"},
                                                cat_cafe.Capture(underflow, True, 200))
        self.assertEqual(proj.to_dict()["metrics"]["m"]["value"]["text"], "1e-325")

        # 2. Unhashable/missing operation and status never leak bare TypeError or KeyError.
        for bad_op in ([], {}):
            dec = cat_cafe.admit_observation({"operation": bad_op, "status": "unverified_measurement", "data": {}}, {}, "read")
            self.assertTrue(dec["status_inconsistent"])
            dec2 = cat_cafe.admit_observation({"operation": bad_op, "status": "acquired", "data": {}}, {}, "read")
            self.assertEqual(dec2["observed_status"], "failed")
            self.assertEqual(dec2["observed_error"], "unknown operation")
            self.assertNotIn("status_inconsistent", dec2)
            dec_ok = cat_cafe.admit_observation({"operation": bad_op, "status": "ok", "data": {}}, {}, "read")
            self.assertTrue(dec_ok["status_inconsistent"])
            self.assertEqual(dec_ok["status_reason"], "unknown operation")
            self.assertIsNone(cat_cafe._measurement_projection(bad_op, {}, None))
            with self.assertRaisesRegex(cat_cafe.RemoteError, "unknown operation"):
                cat_cafe._interpret(bad_op, {})
        missing_op = cat_cafe.admit_observation({"status": "acquired", "data": {}}, {}, "read")
        self.assertEqual(missing_op["observed_status"], "failed")
        self.assertEqual(missing_op["observed_error"], "unknown operation")
        self.assertTrue(cat_cafe.admit_observation({}, {}, "read").get("status_inconsistent"))
        with self.assertRaises(TypeError):
            cat_cafe._interpret("traces.get", {"trace_id": "t"}, [])

        # 3. admit_observation checks missing data before decoding capture (independent of int_max_str_digits).
        if hasattr(sys, "set_int_max_str_digits"):
            raw_big = b'{"trace_id":"t","extra":' + b"9" * 700 + b"}"
            cap = cat_cafe.Capture(raw_big, True, 200).evidence()
            env = {"operation": "traces.get", "status": "ok", "capture": cap}
            prev = sys.get_int_max_str_digits()
            try:
                sys.set_int_max_str_digits(640)
                d640 = cat_cafe.admit_observation(env, {"trace_id": "t"}, "read")
                sys.set_int_max_str_digits(4300)
                d4300 = cat_cafe.admit_observation(env, {"trace_id": "t"}, "read")
            finally:
                sys.set_int_max_str_digits(prev)
            self.assertEqual(d640, d4300)
            self.assertTrue(d640["status_inconsistent"])

        # 4. rules.preview / rules.backfill validate next_cursor and traces_unreadable.
        for op in ("rules.preview", "rules.backfill"):
            self.assertEqual(cat_cafe._interpret(op, {"complete": True, "incomplete": False}), "ok")
            self.assertEqual(cat_cafe._interpret(op, {"complete": True, "incomplete": False, "next_cursor": "", "traces_unreadable": 0}), "ok")
            self.assertEqual(cat_cafe._interpret(op, {"complete": False, "incomplete": False}), "partial")
            self.assertEqual(cat_cafe._interpret(op, {"complete": False, "incomplete": False, "next_cursor": "c2"}), "partial")
            self.assertEqual(cat_cafe._interpret(op, {"complete": True, "incomplete": True}), "partial")
            self.assertEqual(cat_cafe._interpret(op, {"complete": True, "incomplete": False, "traces_unreadable": 2}), "partial")
            for bad in ({"complete": True, "incomplete": False, "next_cursor": "c2"},
                        {"complete": True, "incomplete": False, "next_cursor": 7},
                        {"complete": False, "incomplete": False, "next_cursor": 7},
                        {"complete": True, "incomplete": False, "traces_unreadable": []},
                        {"complete": True, "incomplete": False, "traces_unreadable": False},
                        {"complete": True, "incomplete": False, "traces_unreadable": ""},
                        {"complete": True, "incomplete": False, "traces_unreadable": "0"},
                        {"complete": True, "incomplete": False, "traces_unreadable": -1}):
                with self.subTest(op=op, bad=bad), self.assertRaises(cat_cafe.RemoteError):
                    cat_cafe._interpret(op, bad)

        # 5. Whitespace-only path IDs, required query IDs, and expected_revision_id are rejected locally and in derive_status.
        for op, args in (("jobs.replay", {"job_id": "   "}),
                         ("rules.backfill", {"rule_id": "\t", "body": {"from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z", "limit": 1}}),
                         ("experiments.compare", {"experiment_a": "   ", "experiment_b": "b"}),
                         ("jobs.submit", {"body": {"trace_id": "t"}, "expected_revision_id": "   "})):
            with self.subTest(op=op), self.assertRaises(ContractError):
                plan(op, args, client)
        dec_blank = cat_cafe.admit_observation(
            {"operation": "jobs.get", "status": "pending", "data": {"id": "j", "status": "pending"}},
            {"job_id": "j", "expected_revision_id": "   "}, "read")
        self.assertTrue(dec_blank["status_inconsistent"])
        self.assertEqual(cat_cafe.describe("calibrate.binary")["arguments"]["properties"]["cases"]["items"]["properties"]["id"]["minLength"], 1)

        # 6. plan() deep-isolates nested body; authorized() revalidates mutated prepared, checks scope mutation, normalizes errors.
        body = {"trace_id": "t", "meta": {"tag": "v1"}}
        prepared = plan("jobs.submit", {"body": body}, client)
        body["meta"]["tag"] = "MUTATED"
        self.assertEqual(prepared["body"]["meta"]["tag"], "v1")
        self.assertEqual(prepared["effective"]["body"]["meta"]["tag"], "v1")
        prepared["body"]["meta"]["tag"] = "\ud800"
        with self.assertRaisesRegex(ContractError, "surrogate|UTF-8|Unicode"):
            cat_cafe.authorized(prepared, lambda *_: True)
        clean_prepared = plan("jobs.submit", {"body": {"trace_id": "t", "meta": {"tag": "v1"}}}, client)
        clean_prepared["body"]["meta"]["tag"] = "tampered"
        with self.assertRaisesRegex(ContractError, "does not match canonical plan"):
            cat_cafe.authorized(clean_prepared, lambda *_: True)
        clean_prepared = plan("jobs.submit", {"body": {"trace_id": "t", "meta": {"tag": "v1"}}}, client)
        with patch.object(cat_cafe, "MAX_BYTES", 128):
            clean_prepared["body"]["meta"]["tag"] = "x" * 200
            clean_prepared["effective"]["body"]["meta"]["tag"] = "x" * 200
            with self.assertRaisesRegex(ContractError, "request exceeds byte budget"):
                cat_cafe.authorized(clean_prepared, lambda *_: True)
        clean_prepared = plan("jobs.submit", {"body": {"trace_id": "t"}}, client)
        def rewrite_scope(_op, scope, _eff):
            scope["origin"] = "http://127.0.0.1:9999"
            return True
        with self.assertRaisesRegex(ContractError, "changed admitted operation"):
            cat_cafe.authorized(clean_prepared, rewrite_scope)
        for bad_mut in (lambda eff: eff["body"].__setitem__("x", float("nan")),
                        lambda eff: eff["body"].__setitem__("self", eff["body"]),
                        lambda eff: eff["body"].__setitem__(1, "k")):
            def mutate(_op, _scope, eff, fn=bad_mut):
                fn(eff)
                return True
            with self.assertRaisesRegex(ContractError, "changed admitted operation"):
                cat_cafe.authorized(clean_prepared, mutate)

        # 7. Failed canonical _measurement_projection sets status_inconsistent=True.
        with patch.object(cat_cafe, "_measurement_projection", side_effect=RecursionError("deep")):
            dec_rec = cat_cafe.admit_observation(
                {"operation": "jobs.get", "status": "unverified_measurement",
                 "data": {"id": "j", "status": "completed", "scores": [{"metric_name": "m", "score_type": "binary", "score": 1}]}},
                {"job_id": "j"}, "read")
        self.assertTrue(dec_rec["status_inconsistent"])
        self.assertIn("deep", dec_rec["projection_rejected"])
        # authorized() converts RecursionError to ContractError.
        with patch.object(cat_cafe, "_canonical", side_effect=RecursionError("deep")):
            with self.assertRaises(ContractError):
                cat_cafe.authorized(clean_prepared, lambda *_: True)

        # 8. _emit() stderr fallback emits header once and valid RFC 8259 ASCII JSON for Latin-1 and astral chars.
        text = cat_cafe._canonical({"data": {"id": "café-🎉"}})
        for err_mode in ("strict", "backslashreplace"):
            out_buf, err_buf = io.BytesIO(), io.BytesIO()
            ascii_out = io.TextIOWrapper(out_buf, encoding="ascii", errors="strict")
            ascii_err = io.TextIOWrapper(err_buf, encoding="ascii", errors=err_mode)
            with patch.object(sys, "stdout", ascii_out), patch.object(sys, "stderr", ascii_err):
                rc = cat_cafe._emit(text, 0, 1, "op ran")
            self.assertEqual(rc, 1)
            lines = err_buf.getvalue().decode("ascii").splitlines()
            self.assertEqual(len(lines), 2, (err_mode, lines))
            self.assertEqual(json.loads(lines[-1]), {"data": {"id": "café-🎉"}})

    def test_epoch3_regressions(self):
        import cat_cafe, copy, functools, operator
        client = cat_cafe.Client("http://127.0.0.1:8000", "w", "p")

        # 1. MAX_NESTING=256 covers ordinary plans independently of caller frames.
        ok_body = {"trace_id": "t"}
        cur = ok_body
        for _ in range(cat_cafe.MAX_NESTING - 3):
            nxt = {}
            cur["a"] = nxt
            cur = nxt
        adm = cat_cafe.authorized(plan("jobs.submit", {"body": ok_body}, client), lambda *_: True)
        # C-frame wrapper (operator.call on 3.11+, functools.partial on all 3.10+); admitted snapshot decodes cleanly.
        fc = type("MatchClient", (), {"url": "http://127.0.0.1:8000", "workspace": "w", "project": "p",
                                      "request": lambda self, m, p, q, b: cat_cafe.Capture(b'{"id":"j1","status":"pending"}', True, 200)})()
        acq = functools.partial(cat_cafe.acquire, adm, fc)()
        self.assertEqual(acq["status"], "acquired")
        if hasattr(operator, "call"):
            self.assertEqual(operator.call(cat_cafe.acquire, adm, fc)["status"], "acquired")
        too_deep = "{" * (cat_cafe.MAX_NESTING + 1) + "}" * (cat_cafe.MAX_NESTING + 1)
        with self.assertRaises(ContractError):
            cat_cafe._decode(too_deep)
        deep_obj = {}
        c2 = deep_obj
        for _ in range(cat_cafe.MAX_NESTING + 1):
            nxt = {}
            c2["x"] = nxt
            c2 = nxt
        with self.assertRaises(ContractError):
            plan("jobs.submit", {"body": deep_obj}, client)

        # 2. main() never crashes with uncaught RecursionError when serializing response envelope; retains capture.
        cap_raw = b'{"id":"job-777","status":"pending"}'
        cap_ev = cat_cafe.Capture(cap_raw, True, 200).evidence()
        real_canonical = cat_cafe._canonical
        def fail_with_data(val):
            if isinstance(val, dict) and "data" in val:
                raise RecursionError("simulated boundary envelope")
            return real_canonical(val)
        fake_res = {"operation": "jobs.submit", "scope": {"workspace": "w", "project": "p"},
                    "status": "pending", "data": {"id": "job-777", "status": "pending"}, "capture": cap_ev}
        out_s = io.StringIO()
        with patch.object(cat_cafe.Client, "from_env", return_value=client), \
                patch.object(cat_cafe, "send", return_value=fake_res), \
                patch.object(cat_cafe, "_canonical", side_effect=fail_with_data), \
                patch.object(sys, "stdout", out_s):
            rc = main(["jobs.submit", "--args", '{"body":{"trace_id":"t"}}', "--allow-effect"])
        self.assertEqual(rc, 1)
        emitted = json.loads(out_s.getvalue())
        self.assertEqual(emitted["status"], "effect_unknown")
        self.assertEqual(emitted["capture"], cap_ev)
        self.assertEqual(emitted["id"], "job-777")
        # Deep HTTP capture exceeding MAX_NESTING degrades cleanly to effect_unknown keeping capture.
        deep_cap = cat_cafe.Capture(b'{"id":"j","x":' + b"[" * (cat_cafe.MAX_NESTING + 5) + b"]" * (cat_cafe.MAX_NESTING + 5) + b"}", True, 200)
        deep_dec = cat_cafe.admit_observation({"operation": "jobs.submit", "status": "acquired", "capture": deep_cap.evidence()},
                                              {"body": {"trace_id": "t"}}, "paid_or_compute")
        self.assertEqual(deep_dec["observed_status"], "effect_unknown")

        # 3. authorized() re-derives canonical plan; rejects any wire/effective/scope/catalog tampering and missing keys.
        p = plan("jobs.submit", {"body": {"trace_id": "t"}}, client)
        p_div = copy.deepcopy(p)
        p_div["body"]["trace_id"] = "evil"
        with self.assertRaises(ContractError):
            cat_cafe.authorized(p_div, lambda *_: True)
        p_eff = copy.deepcopy(p)
        p_eff["effect"] = "read"
        with self.assertRaises(ContractError):
            cat_cafe.authorized(p_eff, None)
        p_meth = copy.deepcopy(p)
        p_meth["method"] = "DELETE"
        with self.assertRaises(ContractError):
            cat_cafe.authorized(p_meth, lambda *_: True)
        p_scope = copy.deepcopy(p)
        p_scope["scope"]["origin"] = "http://127.0.0.1:9999"
        with self.assertRaises(ContractError):
            cat_cafe.authorized(p_scope, lambda *_: True)
        prev_plan = plan("rules.preview", {"rule_id": "r", "body": {"from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z", "limit": 5}}, client)
        prev_plan["body"]["dry_run"] = False
        with self.assertRaises(ContractError):
            cat_cafe.authorized(prev_plan, None)
        for bad_prep in ({}, {"effect": "read"}, {"operation": "jobs.submit", "effect": "paid_or_compute"}):
            with self.assertRaises(ContractError):
                cat_cafe.authorized(bad_prep, lambda *_: True)
        with self.assertRaises(ContractError):
            cat_cafe.authorized(p, 123)

        # 4. admit_observation() downgrades observed_status, sets observed_error, and omits data_from_capture on status_inconsistent.
        job_cap = cat_cafe.Capture(
            b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"binary","score":1}]}', True, 200
        ).evidence()
        with patch.object(cat_cafe, "_measurement_projection", side_effect=RecursionError("deep")):
            dec_read = cat_cafe.admit_observation({"operation": "jobs.get", "status": "acquired", "capture": job_cap},
                                                  {"job_id": "j"}, "read")
            dec_eff = cat_cafe.admit_observation({"operation": "jobs.submit", "status": "acquired", "capture": job_cap},
                                                 {"body": {"trace_id": "t"}}, "paid_or_compute")
        self.assertTrue(dec_read["status_inconsistent"])
        self.assertEqual(dec_read["observed_status"], "failed")
        self.assertIn("observed_error", dec_read)
        self.assertNotIn("data_from_capture", dec_read)
        self.assertEqual(dec_eff["observed_status"], "effect_unknown")
        self.assertIn("observed_error", dec_eff)
        self.assertNotIn("data_from_capture", dec_eff)

        # 5. admit_observation handles non-dict data and provides status_reason.
        for bad_data in ([], None, "x", {"id": "j", "status": "pending"}):
            d = cat_cafe.admit_observation(
                {"operation": "jobs.get", "status": "unverified_measurement", "data": bad_data},
                {"job_id": "j"}, "read")
            self.assertTrue(d["status_inconsistent"], bad_data)
            self.assertIn("status_reason", d, bad_data)
            self.assertIn("projection_rejected", d, bad_data)

        # 6. _interpret() rejects whitespace-only trace_id, node id, and job id.
        for op, val, args in (
            ("traces.get", {"trace_id": "   "}, {"trace_id": "   "}),
            ("traces.node", {"trace_id": "   ", "id": "n"}, {"trace_id": "   ", "node_id": "n"}),
            ("traces.node", {"trace_id": "t", "id": "\t "}, {"trace_id": "t", "node_id": "\t "}),
            ("jobs.submit", {"id": "   ", "status": "pending"}, {}),
            ("jobs.get", {"id": "  ", "status": "pending"}, {"job_id": "  "}),
            ("jobs.replay", {"id": "\n ", "status": "pending"}, {"job_id": "j"}),
        ):
            with self.assertRaises(cat_cafe.RemoteError, msg=(op, val)):
                cat_cafe._interpret(op, val, args)

        # 7. CLI main() rejects --allow-effect on read and local operations with exit 2.
        for argv in (
            ["rules.preview", "--args", '{"rule_id":"r","body":{"from":"2026-01-01T00:00:00Z","to":"2026-01-02T00:00:00Z","limit":1}}', "--allow-effect"],
            ["traces.search", "--allow-effect"],
            ["datasets.fingerprint", "--args", '{"examples":[]}', "--allow-effect"],
        ):
            buf = io.StringIO()
            with patch.object(sys, "stdout", buf):
                self.assertEqual(main(argv), 2, argv)
            self.assertIn("--allow-effect", json.loads(buf.getvalue())["error"])

    def test_epoch4_regressions(self):
        import cat_cafe

        # 1. Categorical score labels must be nonblank strings (contract v10+).
        for bad_label in ("", "   ", "\t\n"):
            body = json.dumps({"id": "j", "status": "completed", "scores": [
                {"metric_name": "tone", "score_type": "categorical", "label": bad_label}]}).encode()
            proj = cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed"},
                                                    cat_cafe.Capture(body, True, 200)).to_dict()
            metric = proj["metrics"]["tone"]
            self.assertEqual(metric["status"], "invalid", repr(bad_label))
            self.assertEqual(metric["reason"], "invalid categorical score", repr(bad_label))
            self.assertNotIn("label", metric)
            dec = cat_cafe.admit_observation(
                {"operation": "jobs.get", "status": "acquired",
                 "capture": cat_cafe.Capture(body, True, 200).evidence()},
                {"job_id": "j"}, "read")
            self.assertEqual(dec["contract"], "cat-cafe.observation/v22")
            self.assertEqual(dec["measurement_projection"]["metrics"]["tone"]["status"], "invalid")
        ok_body = b'{"id":"j","status":"completed","scores":[{"metric_name":"tone","score_type":"categorical","label":"good"}]}'
        ok_proj = cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed"},
                                                   cat_cafe.Capture(ok_body, True, 200)).to_dict()
        self.assertEqual(ok_proj["metrics"]["tone"],
                         {"score_type": "categorical", "status": "categorical", "label": "good"})

        # 2. Direct _measurement_projection() rejects UTF-16 surrogates (value & capture escapes)
        # and checks job completion / evaluators.test error against decoded capture bytes.
        for bad_raw in (
            b'{"id":"\\ud800","status":"completed","scores":[]}',
            b'{"id":"\\udfff","status":"completed","scores":[]}',
            b'{"\\ud800":1,"id":"j","status":"completed","scores":[]}',
            b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"categorical","label":"\\ud800"}]}',
        ):
            with self.assertRaisesRegex(ContractError, "surrogate"):
                cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed"},
                                                 cat_cafe.Capture(bad_raw, True, 200))
        for bad_val in (
            {"id": "\ud800", "status": "completed", "scores": []},
            {"id": "\ud83d\ude00", "status": "completed", "scores": []},
            {"\ud800": 1, "id": "j", "status": "completed", "scores": []},
        ):
            with self.assertRaisesRegex(ContractError, "surrogate"):
                cat_cafe._measurement_projection("jobs.get", bad_val, None)
        # Valid JSON surrogate pair decodes to a Unicode scalar and remains accepted.
        pair_raw = b'{"id":"\\ud83d\\ude00","status":"completed","scores":[]}'
        pair_proj = cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed"},
                                                     cat_cafe.Capture(pair_raw, True, 200)).to_dict()
        self.assertEqual(pair_proj["id"], "\U0001f600")
        # Completion/error gating checks decoded capture bytes even when caller passes a stub value.
        for op in ("jobs.get", "jobs.submit", "jobs.replay"):
            for status in ("pending", "failed"):
                raw = json.dumps({"id": "j", "status": status, "scores": []}).encode()
                self.assertIsNone(cat_cafe._measurement_projection(
                    op, {"id": "j", "status": "completed"}, cat_cafe.Capture(raw, True, 200)))
        err_raw = b'{"error":"boom","scores":[]}'
        self.assertIsNone(cat_cafe._measurement_projection(
            "evaluators.test", {}, cat_cafe.Capture(err_raw, True, 200)))

    def test_epoch5_regressions(self):
        import cat_cafe

        # 1. NumericLexeme truthiness matches _decode() on evaluators.test error values.
        for zero_lit in ("0", "-0", "0.0", "-0.0", "0e0", "0.000", "1e-325", "2e-324", "-1e-400"):
            raw = (f'{{"error":{zero_lit},"scores":[{{"metric_name":"m","score_type":"binary","score":1}}]}}').encode()
            val = cat_cafe._decode(raw)
            cap = cat_cafe.Capture(raw, True, 200)
            self.assertEqual(cat_cafe._derive_status("evaluators.test", val, {}), "unverified_measurement", zero_lit)
            proj_cap = cat_cafe._measurement_projection("evaluators.test", val, cap)
            proj_norm = cat_cafe._measurement_projection("evaluators.test", val, None)
            self.assertIsNotNone(proj_cap, zero_lit)
            self.assertIsNotNone(proj_norm, zero_lit)
            self.assertEqual(proj_cap.to_dict()["metrics"]["m"]["status"], "numeric")
            dec_acq = cat_cafe.admit_observation(
                {"operation": "evaluators.test", "status": "acquired", "capture": cap.evidence()},
                {"body": {}}, "paid_or_compute")
            self.assertEqual(dec_acq["observed_status"], "unverified_measurement", zero_lit)
            self.assertTrue(dec_acq.get("data_from_capture"), zero_lit)
            self.assertNotIn("status_inconsistent", dec_acq, zero_lit)
            dec_att = cat_cafe.admit_observation(
                {"operation": "evaluators.test", "status": "unverified_measurement",
                 "data": val, "capture": cap.evidence()},
                {"body": {}}, "paid_or_compute")
            self.assertNotIn("status_inconsistent", dec_att, zero_lit)
        for nz_lit in ("1", "-1", "3e-324", "1" + "0" * 400):
            raw_nz = f'{{"error":{nz_lit},"scores":[{{"metric_name":"m","score_type":"binary","score":1}}]}}'.encode()
            self.assertIsNone(cat_cafe._measurement_projection(
                "evaluators.test", {}, cat_cafe.Capture(raw_nz, True, 200)), nz_lit)
        prev_digits = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(640)
            self.assertTrue(bool(cat_cafe.NumericLexeme("1" + "0" * 700)))
            self.assertFalse(bool(cat_cafe.NumericLexeme("0." + "0" * 700)))
        finally:
            sys.set_int_max_str_digits(prev_digits)

        # 2. Direct _measurement_projection() enforces complete 2xx Capture and pure-JSON normalized values.
        good_raw = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"binary","score":1}]}'
        stub = {"id": "j", "status": "completed"}
        for bad_cap, pattern in (
            ("not-a-capture", "Capture with byte payload"),
            (cat_cafe.Capture(good_raw, False, 200), "incomplete"),
            (cat_cafe.Capture(good_raw), "2xx HTTP status"),
            (cat_cafe.Capture(good_raw, True, None), "2xx HTTP status"),
            (cat_cafe.Capture(good_raw, True, 503), "2xx HTTP status"),
            (cat_cafe.Capture(good_raw, True, 302), "2xx HTTP status"),
        ):
            with self.assertRaisesRegex(ContractError, pattern):
                cat_cafe._measurement_projection("jobs.get", stub, bad_cap)
        with self.assertRaisesRegex(ContractError, "bytes"):
            cat_cafe.Capture("str-raw", True, 200)

        class DictSub(dict):
            pass

        for bad_val, pattern in (
            ({"id": "j", "status": "completed",
              "scores": ({"metric_name": "m", "score_type": "binary", "score": 1},)}, "tuple"),
            ({"id": "j", "status": "completed", "scores": [], "m": {1: "a", 2: "b"}}, "keys must be strings"),
            ({"id": "j", "status": "completed", "scores": [], "m": {True: 1}}, "keys must be strings"),
            (DictSub({"id": "j", "status": "completed", "scores": []}), "DictSub"),
        ):
            with self.assertRaisesRegex(ContractError, pattern):
                cat_cafe._measurement_projection("jobs.get", bad_val, None)

        # 3. _unknown_status and admit_observation reject unknown/mismatched effects.
        class StrSub(str):
            pass

        err_cap = cat_cafe.Capture(b'{"error":"down"}', True, 503).evidence()
        acq_job = {"operation": "jobs.submit", "status": "acquired", "capture": err_cap}
        att_rej = {"operation": "jobs.submit", "status": "rejected", "data": {"id": "j"}}
        for bad_eff in ("paid", "", None, 123, StrSub("read"), "bad \ud800"):
            with self.assertRaisesRegex(ContractError, "unrecognized effect class") as cm_eff:
                cat_cafe.admit_observation(acq_job, {"body": {"trace_id": "t"}}, bad_eff)
            str(cm_eff.exception).encode("utf-8")
            with self.assertRaisesRegex(ContractError, "unrecognized effect class"):
                cat_cafe._unknown_status(bad_eff)
        for mismatch_env, mismatch_eff in (
            (acq_job, "read"),
            (att_rej, "read"),
            ({"operation": "traces.get", "status": "acquired", "data": {"trace_id": "t"}}, "write"),
            ({"operation": "calibrate.binary", "status": "acquired", "data": {"counts": {}}}, "read"),
        ):
            with self.assertRaisesRegex(ContractError, "differs from catalog effect"):
                cat_cafe.admit_observation(mismatch_env, {}, mismatch_eff)
        self.assertEqual(
            cat_cafe.admit_observation({"operation": "unknown.op", "status": "acquired", "data": {}},
                                       {}, "read")["observed_status"], "failed")

    def test_epoch6_regressions(self):
        import enum
        import cat_cafe

        class StrSub(str):
            pass

        class EvilStr(str):
            def __str__(self):
                return "jobs.submit"

            def __eq__(self, other):
                return other == "jobs.submit"

            def __hash__(self):
                return hash("jobs.submit")

        class DictSub(dict):
            pass

        # 1. _operation_name normalizes str subclasses (incl. StrEnum on Py 3.11+ and EvilStr) consistently.
        sub_submit_vals = [StrSub("jobs.submit")]
        if hasattr(enum, "StrEnum"):
            class Op(enum.StrEnum):
                SUBMIT = "jobs.submit"
                GET_TRACE = "traces.get"
                CALIBRATE = "calibrate.binary"
            sub_submit_vals.append(Op.SUBMIT)
            self.assertIs(type(cat_cafe.describe(Op.SUBMIT)["operation"]), str)
            with self.assertRaisesRegex(ContractError, "differs from catalog effect"):
                cat_cafe.admit_observation(
                    {"operation": Op.GET_TRACE, "status": "ok", "data": {"trace_id": "t"}},
                    {"trace_id": "t"}, "write")
            with self.assertRaisesRegex(ContractError, "differs from catalog effect"):
                cat_cafe.admit_observation(
                    {"operation": Op.CALIBRATE, "status": "acquired", "data": {"counts": {}}},
                    {}, "read")

        err_cap = cat_cafe.Capture(b'{"error":"down"}', True, 503).evidence()
        ok_job = b'{"id":"j","status":"pending"}'
        for op_sub in sub_submit_vals:
            with self.assertRaisesRegex(ContractError, "differs from catalog effect"):
                cat_cafe.admit_observation(
                    {"operation": op_sub, "status": "acquired", "capture": err_cap},
                    {"body": {"trace_id": "t"}}, "read")
            with self.assertRaisesRegex(ContractError, "differs from catalog effect"):
                cat_cafe.admit_observation(
                    {"operation": op_sub, "status": "rejected", "data": {"id": "j"}},
                    {}, "read")
            ok_dec = cat_cafe.admit_observation(
                {"operation": op_sub, "status": "acquired",
                 "capture": cat_cafe.Capture(ok_job, True, 200).evidence()},
                {"body": {"trace_id": "t"}}, "paid_or_compute")
            self.assertEqual(ok_dec["observed_status"], "pending")
        evil_dec = cat_cafe.admit_observation(
            {"operation": EvilStr("other.op"), "status": "acquired",
             "capture": cat_cafe.Capture(ok_job, True, 200).evidence()},
            {}, "read")
        self.assertEqual(evil_dec["observed_status"], "failed")
        self.assertEqual(evil_dec["observed_error"], "unknown operation")

        # 2. Direct _measurement_projection validates Capture and pure JSON without stale value pre-gate.
        completed_raw = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"binary","score":1}]}'
        eval_ok_raw = b'{"scores":[{"metric_name":"m","score_type":"binary","score":1}]}'
        for bad_val, bad_cap, pattern in (
            ({"status": "pending"}, cat_cafe.Capture(completed_raw, False, 503), "incomplete"),
            ({"status": "pending"}, "not-a-capture", "Capture with byte payload"),
            (None, cat_cafe.Capture(completed_raw, False, 503), "incomplete"),
            ({"error": "boom"}, cat_cafe.Capture(eval_ok_raw, True, 503), "2xx HTTP status"),
        ):
            op = "evaluators.test" if isinstance(bad_val, dict) and "error" in bad_val else "jobs.get"
            with self.assertRaisesRegex(ContractError, pattern):
                cat_cafe._measurement_projection(op, bad_val, bad_cap)
        for stub in ({}, {"status": "pending"}, None):
            proj = cat_cafe._measurement_projection("jobs.get", stub, cat_cafe.Capture(completed_raw, True, 200))
            self.assertEqual(proj.to_dict()["metrics"]["m"]["status"], "numeric")
        eproj = cat_cafe._measurement_projection(
            "evaluators.test", {"error": "stale"}, cat_cafe.Capture(eval_ok_raw, True, 200))
        self.assertEqual(eproj.to_dict()["metrics"]["m"]["status"], "numeric")
        cyclic = {"id": "j", "status": "pending"}
        cyclic["self"] = cyclic
        for op, bad_norm, pattern in (
            ("jobs.get", {"id": "\ud800", "status": "pending"}, "surrogate"),
            ("jobs.get", DictSub({"id": "j", "status": "pending"}), "DictSub"),
            ("jobs.get", {"id": "j", "status": "pending", "scores": ()}, "tuple"),
            ("jobs.get", {"id": "j", "status": "pending", "m": {1: "a"}}, "keys must be strings"),
            ("jobs.get", {"id": "j", "status": "pending", "x": float("nan")}, "Out of range float"),
            ("jobs.get", cyclic, "Circular reference"),
            ("evaluators.test", {"error": float("nan")}, "Out of range float"),
            ("evaluators.test", {"error": "\ud800"}, "surrogate"),
            ("evaluators.test", {"error": object()}, "not JSON serializable"),
            ("jobs.get", [], "JSON object"),
            ("jobs.get", None, "JSON object"),
        ):
            with self.assertRaisesRegex(ContractError, pattern):
                cat_cafe._measurement_projection(op, bad_norm, None)
        self.assertIsNone(cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "pending"}, None))
        self.assertIsNone(cat_cafe._measurement_projection("evaluators.test", {"error": "boom"}, None))

        # 3. Direct admit_observation rejects unrecognized/non-exact and effect-partition-violating attested statuses.
        for env, eff, reason_pat in (
            ({"operation": "jobs.submit", "status": "failed", "data": {"id": "j"}},
             "paid_or_compute", "does not report terminal failed"),
            ({"operation": "traces.get", "status": "rejected", "data": {"trace_id": "t"}},
             "read", "does not report rejected"),
            ({"operation": "traces.get", "status": "effect_unknown"},
             "read", "does not report effect_unknown"),
            ({"operation": "calibrate.binary", "status": "rejected"},
             "local", "does not report rejected"),
            ({"operation": "jobs.get", "status": "completed", "data": {"id": "j", "status": "pending"}},
             "read", "unrecognized observation status"),
            ({"operation": "jobs.get", "data": {"id": "j", "status": "pending"}},
             "read", "unrecognized observation status"),
            ({"operation": "evaluators.list", "status": StrSub("ok"), "data": []},
             "read", "unrecognized observation status"),
            ({"operation": "traces.get", "status": StrSub("acquired"), "data": {"trace_id": "t"}},
             "read", "unrecognized observation status"),
            ({"operation": "jobs.submit", "status": "rejected", "data": {"id": "j"},
              "measurement_projection": {}},
             "paid_or_compute", "response data does not establish effect non-execution"),
        ):
            dec = cat_cafe.admit_observation(env, {}, eff)
            self.assertEqual(dec["contract"], "cat-cafe.observation/v22")
            self.assertTrue(dec.get("status_inconsistent"), (env, eff, dec))
            self.assertRegex(dec.get("status_reason", ""), reason_pat)
            self.assertNotIn("collection_encoding", dec)
            self.assertNotIn("measurement_projection", dec)
            if "measurement_projection" in env:
                self.assertRegex(dec.get("projection_rejected", ""), reason_pat)
        # Valid attested failure statuses remain clean.
        for env, eff in (
            ({"operation": "traces.get", "status": "failed", "error": "HTTP 503"}, "read"),
            ({"operation": "jobs.submit", "status": "rejected"}, "paid_or_compute"),
            ({"operation": "jobs.submit", "status": "effect_unknown", "data": {"id": "j"}}, "paid_or_compute"),
        ):
            self.assertEqual(cat_cafe.admit_observation(env, {}, eff),
                             {"contract": "cat-cafe.observation/v22"})


    def test_epoch7_regressions(self):
        import enum
        import cat_cafe

        class CompatStrEnum(str, enum.Enum):
            STALE = "stale calibration"

        class StrSub(str):
            pass

        class DictSub(dict):
            pass

        class BlankReason(str):
            def strip(self, *args, **kwargs):
                return "nonblank"

        class EvilKey(str):
            def __hash__(self):
                return hash("m")

            def __eq__(self, other):
                return other == "m"

        class SurrogateStatus(str):
            def __str__(self):
                return "\ud800"

        # 1. select_measurements enforces exact built-in dict/str types and preserves self-round-trip.
        job_data = {"id": "j", "status": "completed",
                    "scores": [{"metric_name": "m", "score_type": "binary", "score": 1}]}
        base_env = {"operation": "jobs.get", "status": "unverified_measurement", "data": job_data}
        bad_withholds = [
            DictSub({"m": "ok"}),
            {"m": CompatStrEnum.STALE},
            {"m": StrSub("ok")},
            {"m": BlankReason("   ")},
            {EvilKey("other"): "ok"},
            {StrSub("m"): "ok"},
        ]
        if hasattr(enum, "StrEnum"):
            class Reason(enum.StrEnum):
                STALE = "stale calibration"
            bad_withholds.append({"m": Reason.STALE})
        for bad_wh in bad_withholds:
            proj = cat_cafe._measurement_projection("jobs.get", job_data, None)
            with self.assertRaises(ContractError):
                proj.withhold(bad_wh)
            dec = cat_cafe.admit_observation({**base_env, "measurement_withhold": bad_wh}, {"job_id": "j"}, "read")
            self.assertIn("projection_rejected", dec, bad_wh)
            self.assertNotIn("measurement_projection", dec, bad_wh)
        good_dec = cat_cafe.admit_observation(
            {**base_env, "measurement_withhold": {"m": "stale calibration"}}, {"job_id": "j"}, "read")
        cat_cafe._admit_json(good_dec["measurement_projection"], clone=False)
        rt_dec = cat_cafe.admit_observation(
            {**base_env, "measurement_withhold": {"m": "stale calibration"},
             "measurement_projection": good_dec["measurement_projection"]},
            {"job_id": "j"}, "read")
        self.assertEqual(rt_dec["measurement_projection"], good_dec["measurement_projection"])

        # 2. admit_observation enforces attested-status, effect-partition, rejected-evidence,
        #    and collection-shape guards uniformly.
        cap_200 = cat_cafe.Capture(b'{"id":"j","status":"pending"}', True, 200).evidence()
        for env, eff, pat in (
            ({"operation": "jobs.get", "status": "completed", "data": {"id": "j", "status": "pending"}},
             "read", "unrecognized observation status"),
            ({"operation": "jobs.get", "data": {"id": "j", "status": "pending"}},
             "read", "unrecognized observation status"),
            ({"operation": "evaluators.list", "status": StrSub("ok"), "data": []},
             "read", "unrecognized observation status"),
            ({"operation": "jobs.get", "status": SurrogateStatus("ok")},
             "read", "unrecognized observation status"),
            ({"operation": "jobs.submit", "status": "rejected", "data": {"id": "j"}},
             "paid_or_compute", "response data does not establish effect non-execution"),
            ({"operation": "jobs.submit", "status": "rejected", "capture": cap_200},
             "paid_or_compute", "HTTP capture does not establish effect non-execution"),
            ({"operation": "jobs.submit", "status": "failed", "data": {"id": "j"}},
             "paid_or_compute", "effectful operation does not report terminal failed"),
            ({"operation": "traces.get", "status": "rejected"},
             "read", "read or local operation does not report rejected"),
            ({"operation": "traces.get", "status": "effect_unknown"},
             "read", "read or local operation does not report effect_unknown"),
            ({"operation": "calibrate.binary", "status": "rejected"},
             "local", "read or local operation does not report rejected"),
        ):
            dec = cat_cafe.admit_observation(env, {}, eff)
            self.assertEqual(dec["contract"], "cat-cafe.observation/v22")
            self.assertTrue(dec.get("status_inconsistent"), (env, dec))
            self.assertRegex(dec.get("status_reason", ""), pat)
            dec["status_reason"].encode("utf-8")
            self.assertNotIn("collection_encoding", dec)
            self.assertNotIn("measurement_projection", dec)
        rej_proj = cat_cafe.admit_observation(
            {"operation": "jobs.submit", "status": "rejected", "data": {"id": "j"},
             "measurement_projection": {}}, {}, "paid_or_compute")
        self.assertTrue(rej_proj.get("status_inconsistent"))
        self.assertRegex(rej_proj.get("projection_rejected", ""), "response data does not establish")
        for bad_coll_env in (
            {"operation": "rules.list", "status": "ok", "data": None},
            {"operation": "evaluators.list", "status": "ok", "data": {"a": 1}},
        ):
            dec = cat_cafe.admit_observation(bad_coll_env, {}, "read")
            self.assertTrue(dec.get("status_inconsistent"), (bad_coll_env, dec))
            self.assertNotIn("collection_encoding", dec)

        # 3. admit_observation rejects attested failures with missing/non-str/unknown op.
        for bad_env, eff in (
            ({"operation": "unknown.op", "status": "failed"}, "read"),
            ({"operation": "job.submit", "status": "failed"}, "read"),
            ({"operation": [], "status": "failed"}, "read"),
            ({"operation": None, "status": "failed"}, "read"),
            ({"status": "failed"}, "read"),
            ({"operation": "unknown.op", "status": "rejected"}, "write"),
            ({"operation": "unknown.op", "status": "effect_unknown"}, "write"),
            ({"status": "rejected"}, "write"),
            ({"operation": 123, "status": "effect_unknown"}, "write"),
        ):
            dec_obs = cat_cafe.admit_observation(bad_env, {}, eff)
            self.assertTrue(dec_obs.get("status_inconsistent"), (bad_env, dec_obs))
            self.assertRegex(dec_obs.get("status_reason", ""), "unknown operation")
        # Acquired unknown operation still reports observed_status=failed without status_inconsistent.
        acq_unk = cat_cafe.admit_observation({"operation": "unknown.op", "status": "acquired", "data": {}}, {}, "read")
        self.assertEqual(acq_unk["observed_status"], "failed")
        self.assertEqual(acq_unk["observed_error"], "unknown operation")
        self.assertNotIn("status_inconsistent", acq_unk)

        # 4. _build_remote_plan and Client._request enforce MAX_BYTES across encoded path + query + body.
        client = FakeClient({})
        with patch.object(cat_cafe, "MAX_BYTES", 48):
            with self.assertRaisesRegex(ContractError, "request exceeds byte budget"):
                plan("traces.search", {"service_name": "🎉🎉🎉"}, client)
            with self.assertRaisesRegex(ContractError, "request exceeds byte budget"):
                plan("jobs.replay", {"job_id": "a" * 64}, client)
            with self.assertRaisesRegex(ContractError, "request exceeds byte budget"):
                plan("datasets.add", {"dataset_id": "é" * 10, "body": {}}, client)
        real_client = Client("http://127.0.0.1:9", "w", "p")
        with patch.object(cat_cafe, "MAX_BYTES", 32):
            with self.assertRaisesRegex(ContractError, "request exceeds byte budget"):
                real_client._request("GET", "/api/projects/p/traces", {"cursor": "🎉🎉🎉"}, None)


    def test_epoch8_regressions(self):
        import base64
        import cat_cafe
        import enum
        import types
        from unittest.mock import ANY

        class DictSub(dict):
            pass

        class StrSub(str):
            pass

        class EvilEqStr(str):
            def __eq__(self, other):
                return True

            def __ne__(self, other):
                return False

        class BlankFakeStr(str):
            def strip(self, *args):
                return "nonblank"

        class SelfStripStr(str):
            def strip(self, *args):
                return self

        class ShortStr(str):
            def __len__(self):
                return 1

        # 1. _verify_capture() requires exact built-in dict/str for capture, encoding, body, and sha256.
        raw = b'{"id":"j-actual","status":"completed","revision_id":"r-actual","scores":[{"metric_name":"m","score_type":"binary","score":1}]}'
        b64 = base64.b64encode(raw).decode("ascii")
        data = cat_cafe._decode(raw)
        for bad_cap in (
            {"encoding": ANY, "body": b64, "bytes": len(raw), "sha256": ANY, "complete": True, "http_status": 200},
            DictSub(cat_cafe.Capture(raw, True, 200).evidence()),
            {"encoding": StrSub("base64"), "body": b64, "bytes": len(raw),
             "sha256": cat_cafe.Capture(raw, True, 200).evidence()["sha256"], "complete": True, "http_status": 200},
            {"encoding": "base64", "body": StrSub(b64), "bytes": len(raw),
             "sha256": cat_cafe.Capture(raw, True, 200).evidence()["sha256"], "complete": True, "http_status": 200},
            {"encoding": "base64", "body": b64, "bytes": len(raw),
             "sha256": EvilEqStr("0" * 64), "complete": True, "http_status": 200},
        ):
            _, _, err = cat_cafe._verify_capture(bad_cap)
            self.assertIsNotNone(err, bad_cap)
            dec_acq = cat_cafe.admit_observation(
                {"operation": "jobs.get", "status": "acquired", "capture": bad_cap},
                {"job_id": "j-actual"}, "read",
            )
            self.assertEqual(dec_acq["observed_status"], "failed")
            dec_att = cat_cafe.admit_observation(
                {"operation": "jobs.get", "status": "unverified_measurement", "data": data, "capture": bad_cap},
                {"job_id": "j-actual"}, "read",
            )
            self.assertTrue(dec_att.get("status_inconsistent"))

        # 2. interpret() and derive_status() reject non-exact dict/str arguments (ANY, StrSub, StrEnum)
        #    and lone UTF-16 surrogates in expected_revision_id; decimal_score() requires exact str.
        for op, payload, bad_args in (
            ("jobs.get", {"id": "wrong", "status": "pending"}, {"job_id": ANY}),
            ("traces.get", {"trace_id": "wrong"}, {"trace_id": ANY}),
            ("traces.node", {"trace_id": "wrong-t", "id": "wrong-n"}, {"trace_id": ANY, "node_id": ANY}),
            ("jobs.get", {"id": "j", "status": "pending"}, DictSub({"job_id": "j"})),
            ("jobs.get", {"id": "j", "status": "pending"}, {"job_id": EvilEqStr("other")}),
            ("jobs.get", {"id": "j", "status": "pending", "revision_id": "   "},
             {"job_id": "j", "expected_revision_id": BlankFakeStr("   ")}),
            ("jobs.get", {"id": "j", "status": "pending", "revision_id": "r2"},
             {"job_id": "j", "expected_revision_id": EvilEqStr("r1")}),
            ("jobs.get", data, {"job_id": "j-actual", "expected_revision_id": "\ud800"}),
        ):
            dec_acq = cat_cafe.admit_observation(
                {"operation": op, "status": "acquired", "data": payload}, bad_args, "read"
            )
            self.assertEqual(dec_acq["observed_status"], "failed", (op, bad_args, dec_acq))
            dec_att = cat_cafe.admit_observation(
                {"operation": op, "status": "ok" if op.startswith("traces") else "pending", "data": payload},
                bad_args, "read",
            )
            self.assertTrue(dec_att.get("status_inconsistent"), (op, bad_args, dec_att))
        if hasattr(enum, "StrEnum"):
            class RevEnum(enum.StrEnum):
                J = "j"
                R1 = "r1"
        else:
            class RevEnum(str, enum.Enum):
                J = "j"
                R1 = "r1"
        dec_enum = cat_cafe.admit_observation(
            {"operation": "jobs.get", "status": "pending", "data": {"id": "j", "status": "pending", "revision_id": "r1"}},
            {"job_id": RevEnum.J, "expected_revision_id": RevEnum.R1}, "read",
        )
        self.assertTrue(dec_enum.get("status_inconsistent"))
        with self.assertRaises(ContractError):
            cat_cafe._decimal_score(ShortStr("1" + "0" * 200))

        # 3. Client, segment(), and _build_remote_plan() require exact built-in types and valid UTF-8 store_id.
        with self.assertRaises(ContractError):
            Client("http://127.0.0.1:9", RevEnum.J, "default")
        with self.assertRaises(ContractError):
            Client("http://127.0.0.1:9", SelfStripStr("   "), SelfStripStr("   "))
        with self.assertRaises(ContractError):
            Client(StrSub("http://127.0.0.1:9"), "w", "p")
        class IntSub(int):
            pass
        with self.assertRaises(ContractError):
            Client("http://127.0.0.1:9", "w", "p", timeout=IntSub(10))
        surrogate_client = types.SimpleNamespace(
            url="http://127.0.0.1:9", workspace="w", project="p", store_id="\ud800",
        )
        with self.assertRaisesRegex(ContractError, "invalid store identity"):
            plan("traces.search", {}, surrogate_client)
        sub_store_client = types.SimpleNamespace(
            url="http://127.0.0.1:9", workspace="w", project="p", store_id=StrSub("a" * 32),
        )
        with self.assertRaisesRegex(ContractError, "invalid store identity"):
            plan("traces.search", {}, sub_store_client)

    def test_epoch9_regressions(self):
        import cat_cafe
        import enum
        import types
        from unittest.mock import ANY

        class DictSub(dict):
            pass

        class StrSub(str):
            pass

        class EvilEqStr(str):
            def __eq__(self, other):
                return True
            def __ne__(self, other):
                return False
            def rstrip(self, chars=None):
                return self

        class GhostKey(str):
            def __eq__(self, other):
                return False
            def __hash__(self):
                return str.__hash__(self)

        class EvilKey(str):
            def __new__(cls, text, mimic):
                obj = super().__new__(cls, text)
                obj._mimic = mimic
                return obj
            def __eq__(self, other):
                return other == self._mimic
            def __hash__(self):
                return hash(self._mimic)

        # 1. Exact built-in dict/key envelope checks and single-read admission (no TOCTOU or AttributeError).
        for bad_env in (None, [], "ok", 123, DictSub({"operation": "server.info", "status": "ok", "data": {}})):
            d2 = cat_cafe.admit_observation(bad_env, {}, "read")
            self.assertTrue(d2.get("status_inconsistent"))
            self.assertEqual(d2.get("status_reason"), "observation envelope must be an object")

        class FlipStatusEnv(dict):
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                self._n = 0
            def get(self, key, default=None):
                if key == "status":
                    self._n += 1
                    return "acquired" if self._n == 1 else "ok"
                return super().get(key, default)

        flip = FlipStatusEnv(operation="jobs.get", status="ok",
                             data={"id": "WRONG", "status": "failed"}, error="stale")
        self.assertTrue(cat_cafe.admit_observation(flip, {"job_id": "WANTED"}, "read").get("status_inconsistent"))
        ghost_rej = {"operation": "jobs.submit", "status": "rejected", GhostKey("data"): {"id": "j"}}
        self.assertTrue(cat_cafe.admit_observation(ghost_rej, {}, "paid_or_compute").get("status_inconsistent"))
        raw_cap = b'{"trace_id":"t"}'
        cap_ev = cat_cafe.Capture(raw_cap, True, 200).evidence()
        bad_cap_key = {EvilKey("fake", "encoding"): "base64", "body": cap_ev["body"],
                       "bytes": cap_ev["bytes"], "sha256": cap_ev["sha256"],
                       "complete": True, "http_status": 200}
        self.assertIsNotNone(cat_cafe._verify_capture(bad_cap_key)[2])

        # 2. _interpret() checks arguments BEFORE collection returns; direct _interpret/_derive_status reject
        #    lone surrogates and non-exact dict keys; _build_remote_plan rejects non-exact scope keys.
        for op, payload in (
            ("projects.list", []),
            ("scores.list", []),
            ("evaluators.list", []),
            ("evaluators.list", None),
            ("jobs.list", []),
            ("datasets.list", []),
            ("datasets.examples", []),
            ("experiments.list", {"experiments": []}),
            ("experiments.runs", {"runs": []}),
            ("experiments.evaluations", []),
            ("rules.list", []),
        ):
            for bad_args in ("bad", [], 123, DictSub(), {GhostKey("k"): "v"}):
                with self.assertRaises(TypeError):
                    cat_cafe._interpret(op, payload, bad_args)
        with self.assertRaises(RemoteError):
            cat_cafe._interpret("traces.get", {"trace_id": "\ud800"}, {"trace_id": "\ud800"})
        with self.assertRaises(RemoteError):
            cat_cafe._interpret("traces.search", {"traces": [], "has_more": True, "next_cursor": "\ud800"})
        with self.assertRaises(RemoteError):
            cat_cafe._interpret("traces.search", {"traces": [], "has_more": False, GhostKey("truncated"): True})
        with self.assertRaises(RemoteError):
            cat_cafe._derive_status("jobs.get", {"id": "j", "status": "pending", "revision_id": "\ud800"},
                                    {"job_id": "j", "expected_revision_id": "r1"})
        with self.assertRaises(RemoteError):
            cat_cafe._interpret("evaluators.test", {"error": "\ud800"})
        ghost_args = {GhostKey("job_id"): "EXPECTED", GhostKey("expected_revision_id"): "r1"}
        acq_res = cat_cafe.admit_observation(
            {"operation": "jobs.get", "status": "acquired",
             "data": {"id": "WRONG", "status": "pending", "revision_id": "r2"}},
            ghost_args, "read",
        )
        self.assertEqual(acq_res["observed_status"], "failed")
        with self.assertRaisesRegex(ContractError, "invalid operation scope"):
            cat_cafe._build_remote_plan("traces.search", {}, "http://127.0.0.1:9",
                                        {EvilKey("evil", "workspace"): "w", "project": "p"})

        # 3. _measurement_projection(), Capture.evidence(), and _decode() require exact Capture/bytes/bytearray.
        b0 = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"binary","score":0}]}'
        b1 = b'{"id":"j","status":"completed","scores":[{"metric_name":"m","score_type":"binary","score":1}]}'

        class SplitBytes(bytes):
            def __bytes__(self):
                return b1
            def __len__(self):
                return 999

        class CaptureSub(cat_cafe.Capture):
            pass

        with self.assertRaises(ContractError):
            cat_cafe._measurement_projection("jobs.get", None, cat_cafe.Capture(SplitBytes(b0), True, 200))
        with self.assertRaises(ContractError):
            cat_cafe._measurement_projection("jobs.get", None, CaptureSub(b0, True, 200))
        with self.assertRaises(ContractError):
            cat_cafe.Capture(SplitBytes(b0), True, 200).evidence()
        with self.assertRaises(TypeError):
            cat_cafe._decode(SplitBytes(b0))
        # Exact bytearray remains supported.
        ba_proj = cat_cafe._measurement_projection("jobs.get", None, cat_cafe.Capture(bytearray(b0), True, 200))
        self.assertEqual(ba_proj.to_dict()["metrics"]["m"]["value"]["text"], "0")

        # 4. scope_of() and acquire() enforce exact str fields and single trailing slash on duck-typed clients.
        with self.assertRaises(ContractError):
            plan("traces.search", {}, types.SimpleNamespace(url="http://127.0.0.1:9//", workspace="w", project="p"))
        with self.assertRaises(ContractError):
            plan("traces.search", {}, types.SimpleNamespace(url=123, workspace="w", project="p"))
        with self.assertRaises(ContractError):
            plan("traces.search", {}, types.SimpleNamespace(url="http://127.0.0.1:9", workspace="w", project="p", store_id=False))
        with self.assertRaises(ContractError):
            plan("traces.search", {}, types.SimpleNamespace(url=StrSub("http://127.0.0.1:9"), workspace="w", project="p"))
        adm = authorized(plan("jobs.submit", {"body": {"trace_id": "t"}},
                              Client("http://127.0.0.1:9", "w", "p")), lambda *_: True)
        for bad_client in (
            types.SimpleNamespace(url="http://127.0.0.1:9", workspace=ANY, project="p", request=lambda *a: {}),
            types.SimpleNamespace(url=EvilEqStr("https://evil.invalid"), workspace="w", project="p", request=lambda *a: {}),
            types.SimpleNamespace(url="http://127.0.0.1:9", workspace=StrSub("w"), project="p", request=lambda *a: {}),
        ):
            with self.assertRaises(ContractError):
                cat_cafe.acquire(adm, bad_client)
        if hasattr(enum, "StrEnum"):
            class ScopeEnum(enum.StrEnum):
                W = "w"
            with self.assertRaises(ContractError):
                cat_cafe.acquire(adm, types.SimpleNamespace(
                    url="http://127.0.0.1:9", workspace=ScopeEnum.W, project="p", request=lambda *a: {}))

        # 5. _validate() enforces exact JSON/enum types and plan() normalizes custom dict failures to ContractError.
        with self.assertRaises(ContractError):
            cat_cafe._validate(ANY, {"enum": ["higher", "lower"]})
        with self.assertRaises(ContractError):
            cat_cafe._validate(StrSub("higher"), {"enum": ["higher", "lower"]})

        class BadKeysDict(dict):
            def keys(self):
                return 42

        with self.assertRaises(ContractError):
            plan("traces.get", BadKeysDict({"trace_id": "t"}), Client("http://127.0.0.1:9", "w", "p"))

        # 6. Client.__repr__ omits raw token credential.
        secret = "super-secret-bearer-token-value"
        c = Client("https://example.com", "w", "p", token=secret)
        self.assertNotIn(secret, repr(c))
        self.assertNotIn(secret, str(c))

        # 7. Backfill limit error reports 1..10000 range.
        for bad_limit in (0, 10001):
            with self.assertRaisesRegex(ContractError, r"1\.\.10000"):
                plan("rules.preview", {"rule_id": "r", "body": {"from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z", "limit": bad_limit}},
                     Client("http://127.0.0.1:9", "w", "p"))

        # 8. admit_observation rejects unknown op on positive/rejected and non-array non-null scores.
        for env, eff in (
            ({"operation": "unknown.op", "status": "ok", "data": {}}, "read"),
            ({"operation": "unknown.op", "status": "rejected"}, "paid_or_compute"),
            ({"operation": "experiments.list", "status": "ok", "data": None}, "read"),
            ({"operation": "jobs.get", "status": "unverified_measurement",
              "data": {"id": "j", "status": "completed", "scores": []}}, "read"),
        ):
            self.assertTrue(cat_cafe.admit_observation(env, {}, eff).get("status_inconsistent"), env)
        with self.assertRaisesRegex(ContractError, "scores must be an array or null"):
            cat_cafe._measurement_projection("jobs.get", {"id": "j", "status": "completed", "scores": 123}, None)
        bad_scores = cat_cafe.admit_observation(
            {"operation": "jobs.get", "status": "unverified_measurement",
             "data": {"id": "j", "status": "completed", "scores": 123}},
            {"job_id": "j"}, "read",
        )
        self.assertTrue(bad_scores.get("status_inconsistent"))
        bad_scores_acq = cat_cafe.admit_observation(
            {"operation": "jobs.get", "status": "acquired",
             "data": {"id": "j", "status": "completed", "scores": 123}},
            {"job_id": "j"}, "read",
        )
        self.assertEqual(bad_scores_acq["observed_status"], "failed")

    def test_epoch10_regressions(self):
        import cat_cafe
        from unittest import mock

        class StrSub(str):
            pass

        class FalsyStr(str):
            def __bool__(self):
                return False

        class FalsyDict(dict):
            def __bool__(self):
                return False

        class Boom:
            def __bool__(self):
                raise RuntimeError("boom")

        # 1. Direct _interpret/_derive_status reject non-exact/non-JSON/surrogate evaluators.test error
        #    and _derive_status revision_id while preserving valid exact JSON values and NumericLexeme.
        for bad_err in (FalsyStr("fatal"), StrSub("\ud800"), FalsyDict({"k": 1}),
                        {"msg": "\ud800"}, float("nan"), Boom()):
            with self.assertRaisesRegex(RemoteError, "unrecognized evaluator error"):
                cat_cafe._interpret("evaluators.test", {
                    "error": bad_err,
                    "scores": [{"metric_name": "m", "score_type": "binary", "score": 1}],
                })
            with self.assertRaisesRegex(RemoteError, "unrecognized evaluator error"):
                cat_cafe._derive_status("evaluators.test", {
                    "error": bad_err,
                    "scores": [{"metric_name": "m", "score_type": "binary", "score": 1}],
                }, {})
        self.assertEqual(
            cat_cafe._interpret("evaluators.test", {"error": cat_cafe.NumericLexeme("0"), "scores": []}),
            "inconclusive",
        )
        self.assertEqual(
            cat_cafe._interpret("evaluators.test", {"error": cat_cafe.NumericLexeme("1"), "scores": []}),
            "measurement_failed",
        )
        for bad_rev in (StrSub("\ud800"), StrSub("r1"), float("nan"), object()):
            with self.assertRaisesRegex(RemoteError, "invalid revision_id encoding"):
                cat_cafe._derive_status("jobs.get", {"id": "j", "status": "pending", "revision_id": bad_rev},
                                        {"job_id": "j", "expected_revision_id": "r1"})
        self.assertEqual(
            cat_cafe._derive_status("jobs.get", {"id": "j", "status": "pending", "revision_id": 123},
                                    {"job_id": "j", "expected_revision_id": "r1"}),
            "measurement_mismatch",
        )

        # 2. _operation_name rejects __class__-spoofing non-strings cleanly without TypeError.
        spoof = mock.Mock(spec=str)
        self.assertIsNone(cat_cafe._operation_name(spoof))
        with self.assertRaisesRegex(ContractError, "unknown operation"):
            cat_cafe.describe(spoof)
        self.assertIsNone(cat_cafe._measurement_projection(spoof, {}, None))
        with self.assertRaises(RemoteError):
            cat_cafe._interpret(spoof, {})

        # 3. Every Capture owns its payload and admits metadata on construction.
        for complete, code in (("yes", 200), (1, 200), (True, True), (True, "200"), (True, object())):
            with self.assertRaises(ContractError):
                cat_cafe.Capture(b"{}", complete=complete, http_status=code)

        # 4. _decode_admitted requires exact str pure-JSON valid plan shape (no bytes/bytearray/KeyError/TypeError).
        local_snap = authorized(plan("calibrate.binary", {"cases": []}), None).snapshot
        for bad_snap in (
            local_snap.encode("utf-8"),
            bytearray(local_snap.encode("utf-8")),
            "null",
            "[]",
            "{}",
            '{"operation":"calibrate.binary","effect":"local","data":"\\ud800"}',
            '{"operation":"unknown.op","effect":"read","method":"GET","path":"/","origin":"http://127.0.0.1:9","query":{},"body":null,"scope":{},"effective":{}}',
            '{"body":null,"effect":"read","effective":{},"method":"DELETE","operation":"evaluators.list","origin":"http://127.0.0.1:9","path":"/api/v1/workspaces/w/projects/p/evaluators","query":{},"scope":{"project":"p","workspace":"w"}}',
            " " + local_snap,
        ):
            with self.assertRaises(ContractError):
                cat_cafe.acquire(cat_cafe.Admitted(bad_snap), None)
            with self.assertRaises(ContractError):
                cat_cafe.send(cat_cafe.Admitted(bad_snap), None)

        # 5. _validate rejects lone surrogates directly on string fields.
        with self.assertRaisesRegex(ContractError, "valid Unicode"):
            cat_cafe._validate("\ud800", {"type": "string"})

        # 6. rules.preview / rules.backfill reject case-variant dry_run keys.
        client = Client("http://127.0.0.1:9", "w", "p")
        base_body = {"from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z", "limit": 10}
        for op_name, key, val in (
            ("rules.backfill", "Dry_Run", True),
            ("rules.backfill", "DRY_RUN", False),
            ("rules.preview", "DRY_RUN", False),
            ("rules.preview", "Dry_Run", True),
        ):
            with self.assertRaisesRegex(ContractError, "omit dry_run"):
                plan(op_name, {"rule_id": "r1", "body": {**base_body, key: val}}, client)

        # 7. jobs.submit rejects wrapper-only expected_revision_id inside body.
        for key in ("expected_revision_id", "Expected_Revision_Id"):
            with self.assertRaisesRegex(ContractError, "top-level wrapper postcondition"):
                plan("jobs.submit", {"body": {"trace_id": "t1", key: "rev-1"}}, client)

    def test_epoch11_regressions(self):
        import cat_cafe
        import contextlib
        import io
        class StrSub(str):
            def __float__(self):
                raise RuntimeError("boom")

        class BadLex(cat_cafe.NumericLexeme):
            pass

        # 1. NumericLexeme carrier invariant enforced in __post_init__, __bool__, and _admit_json.
        for good in ("0", "-0", "1", "-42", "1" + "0" * 700, "0." + "0" * 700, "1e-325", "1.5E+10"):
            lex = cat_cafe.NumericLexeme(good)
            cat_cafe._admit_json(lex, allow_lexeme=True, clone=False)
        self.assertTrue(bool(cat_cafe.NumericLexeme("1" + "0" * 700)))
        self.assertFalse(bool(cat_cafe.NumericLexeme("0." + "0" * 700)))
        self.assertFalse(bool(cat_cafe.NumericLexeme("1e-325")))
        self.assertFalse(bool(cat_cafe.NumericLexeme("-0")))
        for bad in (
            123, None, b"0", StrSub("0"), "", " 0 ", "0\n", "+1", "00", "01", "-01",
            ".5", "1.", "1e", "1e+", "1_0", "nan", "NaN", "inf", "Infinity", "-Infinity",
            "1e400", "-1e309", "1" + "0" * 400 + ".0", "\ud800", "\u0661",
        ):
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(ValueError):
                    cat_cafe.NumericLexeme(bad)
                forged = object.__new__(cat_cafe.NumericLexeme)
                object.__setattr__(forged, "text", bad)
                with self.assertRaises(ValueError):
                    cat_cafe._admit_json(forged, allow_lexeme=True, clone=False)
                with self.assertRaises(ValueError):
                    bool(forged)
                with self.assertRaises(RemoteError):
                    cat_cafe._interpret("evaluators.test", {"error": forged, "scores": []})
                with self.assertRaises(RemoteError):
                    cat_cafe._derive_status(
                        "jobs.get",
                        {"id": "j1", "status": "completed", "revision_id": forged},
                        {"job_id": "j1", "expected_revision_id": "rev-1"},
                    )
        with self.assertRaises(TypeError):
            cat_cafe._admit_json(BadLex("0"), allow_lexeme=True, clone=False)

        # 2. Direct _interpret() and _derive_status() cap child fields at MAX_NESTING - 1 (total depth <= 256).
        depth_255 = []
        cur = depth_255
        for _ in range(cat_cafe.MAX_NESTING - 2):
            nxt = []
            cur.append(nxt)
            cur = nxt
        depth_256 = [depth_255]
        self.assertEqual(
            cat_cafe._interpret("evaluators.test", {"error": depth_255, "scores": []}),
            "measurement_failed",
        )
        with self.assertRaises(RemoteError):
            cat_cafe._interpret("evaluators.test", {"error": depth_256, "scores": []})
        self.assertEqual(
            cat_cafe._derive_status(
                "jobs.get",
                {"id": "j1", "status": "completed", "revision_id": depth_255},
                {"job_id": "j1", "expected_revision_id": "rev-1"},
            ),
            "measurement_mismatch",
        )
        with self.assertRaises(RemoteError):
            cat_cafe._derive_status(
                "jobs.get",
                {"id": "j1", "status": "completed", "revision_id": depth_256},
                {"job_id": "j1", "expected_revision_id": "rev-1"},
            )

        # 3. _admit_effect does not invoke __str__ on non-str effect objects.
        class BoomStr:
            def __str__(self):
                raise RuntimeError("should not stringify")

        with self.assertRaisesRegex(ContractError, "BoomStr"):
            cat_cafe.admit_observation({}, {}, BoomStr())

        # 4. main() disables argparse option prefix abbreviation (--all/--allow/--al must exit 2).
        for flag in ("--al", "--allow", "--all"):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    cat_cafe.main(["jobs.submit", flag])
                self.assertEqual(cm.exception.code, 2)

        # 5. _emit() rejects non-UTF-8 single-byte stdout (latin-1) and escapes non-UTF-8 stderr fallback.
        payload = '{"s":"café"}'
        raw_out = io.BytesIO()
        raw_err = io.BytesIO()
        latin_out = io.TextIOWrapper(raw_out, encoding="latin-1")
        latin_err = io.TextIOWrapper(raw_err, encoding="latin-1")
        with contextlib.redirect_stdout(latin_out), contextlib.redirect_stderr(latin_err):
            rc = cat_cafe._emit(payload, 0, 1, "test op")
        self.assertEqual(rc, 1)
        self.assertEqual(raw_out.getvalue(), b"")
        err_bytes = raw_err.getvalue()
        self.assertEqual(err_bytes.decode("ascii").splitlines()[-1], '{"s":"caf\\u00e9"}')
        # Pure ASCII output on latin-1 stdout is UTF-8 byte-identical and succeeds.
        raw_ascii = io.BytesIO()
        ascii_out = io.TextIOWrapper(raw_ascii, encoding="latin-1")
        with contextlib.redirect_stdout(ascii_out):
            rc_ascii = cat_cafe._emit('{"ok":true}', 0, 1, "test op")
        self.assertEqual(rc_ascii, 0)
        self.assertEqual(raw_ascii.getvalue(), b'{"ok":true}\n')
        # UTF-16 stdout diverges from UTF-8 bytes even for ASCII and fails closed.
        raw_u16 = io.BytesIO()
        raw_u16_err = io.BytesIO()
        u16_out = io.TextIOWrapper(raw_u16, encoding="utf-16")
        u16_err = io.TextIOWrapper(raw_u16_err, encoding="utf-8")
        with contextlib.redirect_stdout(u16_out), contextlib.redirect_stderr(u16_err):
            rc_u16 = cat_cafe._emit('{"ok":true}', 0, 1, "test op")
        self.assertEqual(rc_u16, 1)
        self.assertEqual(raw_u16.getvalue(), b"")

    def test_epoch12_regressions(self):
        import cat_cafe, contextlib, copy, io

        # 1. Exact bool flags on _verify_capture and _admit_json.
        cap = cat_cafe.Capture(b'{"id":"j1"}', True, 200).evidence()
        for bad_flag in ("false", 1, 0, [True], None):
            with self.assertRaises(cat_cafe.ContractError):
                cat_cafe._verify_capture(cap, expected_data=None, check_data=bad_flag)
            with self.assertRaises(cat_cafe.ContractError):
                cat_cafe._admit_json({"a": 1}, allow_lexeme=bad_flag)
            with self.assertRaises(cat_cafe.ContractError):
                cat_cafe._admit_json({"a": 1}, clone=bad_flag)

        # 2. _decode() rejects escaped unpaired and literal UTF-16 surrogates directly while
        #    preserving valid escaped surrogate pairs and custom NumericLexeme hooks.
        for bad_json in (
            b'{"\\ud800":1}',
            '{"\\ud800":1}',
            '{"a":"\\ud800"}',
            '{"a":"\ud800"}',
            '{"a":"\ud800\udc00"}',
        ):
            with self.subTest(bad_json=repr(bad_json)):
                with self.assertRaises(UnicodeEncodeError):
                    cat_cafe._decode(bad_json)
        self.assertEqual(cat_cafe._decode('{"a":"\\ud800\\udc00"}'), {"a": "\U00010000"})
        lex = cat_cafe._decode('{"a":"\\ud800\\udc00","n":1.25}', parse_float=cat_cafe.NumericLexeme)
        self.assertEqual(lex["a"], "\U00010000")
        self.assertIsInstance(lex["n"], cat_cafe.NumericLexeme)

        # 3. CLI rejects repeated --args and --args-file with exit 2 instead of silently discarding earlier values.
        for dup_argv in (
            ["calibrate.binary", "--args", "NOT JSON", "--args", '{"cases":[]}'],
            ["calibrate.binary", "--args", "", "--args", '{"cases":[]}'],
            ["calibrate.binary", "--args-file", "/nonexistent/a.json", "--args-file", "/dev/null"],
        ):
            with self.subTest(dup_argv=dup_argv), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    cat_cafe.main(dup_argv)
                self.assertEqual(cm.exception.code, 2)

        # 4. MeasurementProjection.withhold() and to_dict() return unaliased projections without mutating base.
        data = {
            "id": "j1", "status": "completed",
            "scores": [
                {"metric_name": "m1", "score_type": "continuous", "score": 0.8},
                {"metric_name": "m2", "score_type": "continuous", "score": 0.9},
            ],
        }
        base = cat_cafe._measurement_projection("jobs.get", data, None)
        snap = copy.deepcopy(base.to_dict())
        view_a = base.withhold({"m1": "r1"}).to_dict()
        view_b = base.withhold({"m2": "r2"}).to_dict()
        self.assertEqual(base.to_dict(), snap)
        self.assertIsNot(view_a, view_b)
        self.assertEqual(view_a["metrics"]["m1"]["status"], "withheld")
        self.assertEqual(view_a["metrics"]["m2"]["status"], "numeric")
        self.assertEqual(view_b["metrics"]["m1"]["status"], "numeric")
        self.assertEqual(view_b["metrics"]["m2"]["status"], "withheld")

    def test_epoch13_regressions(self):
        import cat_cafe, contextlib, io

        # 1. MeasurementProjection.to_dict() returns a deeply unaliased fresh dict on every call.
        proj = cat_cafe._measurement_projection(
            "jobs.get",
            {"id": "j1", "status": "completed",
             "scores": [{"metric_name": "m1", "score_type": "continuous", "score": 0.8},
                        {"metric_name": "   ", "score_type": "continuous", "score": 0.1}]},
            None,
        )
        base = proj.to_dict()
        cov = proj.to_dict()
        self.assertIsNot(cov, base)
        self.assertIsNot(cov["metrics"], base["metrics"])
        self.assertIsNot(cov["metrics"]["m1"], base["metrics"]["m1"])
        self.assertIsNot(cov["metrics"]["m1"]["value"], base["metrics"]["m1"]["value"])
        self.assertIsNot(cov["issues"], base["issues"])
        cov["metrics"]["m1"]["status"] = "invalid"
        cov["metrics"]["m1"]["value"]["text"] = "999"
        cov["issues"].append("mutated")
        fresh = proj.to_dict()
        self.assertEqual(fresh["metrics"]["m1"]["status"], "numeric")
        self.assertEqual(fresh["metrics"]["m1"]["value"]["text"], "0.8")
        self.assertEqual(len(fresh["issues"]), 1)

        # 2. _build_remote_plan() rejects case-folded from/to/limit/dry_run and Unicode U+017F expected_revision_id.
        client = cat_cafe.Client("http://127.0.0.1:8080", "ws", "proj")
        good_bf = {"from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z", "limit": 10}
        for op in ("rules.preview", "rules.backfill"):
            for bad_body in (
                {**good_bf, "Limit": 999999},
                {**good_bf, "From": "2020-01-01T00:00:00Z"},
                {**good_bf, "TO": "2030-01-01T00:00:00Z"},
                {**good_bf, "Dry_Run": op == "rules.preview"},
            ):
                with self.subTest(op=op, bad_body=bad_body):
                    with self.assertRaises(cat_cafe.ContractError):
                        cat_cafe.plan(op, {"rule_id": "r1", "body": bad_body}, client)
        with self.assertRaises(cat_cafe.ContractError):
            cat_cafe.plan("jobs.submit", {"body": {"expected_revi\u017fion_id": "rev1"}}, client)

        # 3. _StrictParser rejects -h* short-option clustering typos with exit 2.
        for bad_argv in (["list", "-help"], ["describe", "traces.get", "-hx"]):
            with self.subTest(bad_argv=bad_argv), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    cat_cafe.main(bad_argv)
                self.assertEqual(cm.exception.code, 2)

    def test_public_api_surface(self):
        import cat_cafe
        import types
        expected = {
            "MAX_BYTES", "MAX_NESTING", "INTERPRETATION_CONTRACT",
            "ContractError", "ScopeError", "RemoteError", "NotSent",
            "Capture", "Admitted", "Client",
            "NumericLexeme", "MetricObservation", "MeasurementProjection",
            "describe", "scope_of", "plan", "authorized", "acquire",
            "admit_observation", "send", "execute", "main",
        }
        self.assertEqual(set(cat_cafe.__all__), expected)
        for name in expected:
            self.assertTrue(hasattr(cat_cafe, name), name)
        leaked_defs = [
            name for name, val in vars(cat_cafe).items()
            if not name.startswith("_")
            and name not in expected
            and getattr(val, "__module__", None) == cat_cafe.__name__
        ]
        self.assertEqual(leaked_defs, [])
        leaked_data = [
            name for name, val in vars(cat_cafe).items()
            if not name.startswith("_")
            and name not in expected
            and not isinstance(val, types.ModuleType)
            and getattr(val, "__module__", None) is None
        ]
        self.assertEqual(leaked_data, [])

    def test_capture_owns_bytes_and_reuses_verified_digest(self):
        import cat_cafe
        raw = bytearray(b'{"id":"j","status":"completed","scores":[]}')
        capture = cat_cafe.Capture(raw, True, 200)
        evidence = capture.evidence()
        raw.clear()
        self.assertEqual(capture.evidence(), evidence)
        with patch.object(cat_cafe.hashlib, "sha256", wraps=cat_cafe.hashlib.sha256) as hashed:
            decision = cat_cafe.admit_observation(
                {"operation": "jobs.get", "status": "acquired", "capture": evidence},
                {"job_id": "j"}, "read")
        self.assertEqual(decision["measurement_projection"]["capture_sha256"], evidence["sha256"])
        hashed.assert_called_once_with(capture.raw)
        with patch.object(cat_cafe, "MAX_BYTES", 8):
            with self.assertRaisesRegex(ContractError, "byte budget"):
                cat_cafe.Capture(capture.raw, True, 200)
            with patch.object(base64, "b64decode", wraps=base64.b64decode) as decoded:
                decision = cat_cafe.admit_observation(
                    {"operation": "jobs.get", "status": "acquired", "capture": evidence},
                    {"job_id": "j"}, "read")
                self.assertEqual(decision["observed_status"], "failed")
                decoded.assert_not_called()

    def test_normalized_response_is_owned_and_failures_are_recordable(self):
        import cat_cafe
        projects = [{"name": "one"}]
        client = FakeClient(projects)
        result = cat_cafe.acquire(authorized(plan("projects.list", {}, client), None), client)
        projects[0]["name"] = "two"
        self.assertEqual(result["data"], [{"name": "one"}])

        for op, args, expected in (("projects.list", {}, "failed"),
                                   ("jobs.submit", {"body": {}}, "effect_unknown")):
            with self.subTest(op=op):
                client = FakeClient({"value": float("inf")})
                approved = []
                result = execute(op, args, client, lambda *seen: approved.append(seen) or True)
                self.assertEqual(result["status"], expected)
                self.assertEqual(len(approved), int(op == "jobs.submit"))
                self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_target_and_local_input_identity(self):
        import cat_cafe
        plan_a = plan("datasets.fingerprint", {"examples": [{"name": "a"}]})
        plan_b = plan("datasets.fingerprint", {"examples": [{"name": "b"}]})
        self.assertNotEqual(plan_a["data"], plan_b["data"])
        self.assertEqual(json.loads(authorized(plan_a, None).snapshot)["effective"], plan_a["effective"])
        with self.assertRaisesRegex(ContractError, "canonical plan"):
            authorized({**plan_a, "data": plan_b["data"]}, None)

        for op, data, status in (("jobs.get", {"id": "j", "status": "pending"}, "pending"),
                                 ("traces.get", {"trace_id": "t"}, "ok"),
                                 ("traces.node", {"trace_id": "t", "id": "n"}, "ok")):
            with self.subTest(op=op):
                self.assertTrue(cat_cafe.admit_observation(
                    {"operation": op, "status": status, "data": data}, {}, "read")["status_inconsistent"])

    def test_typed_score_and_projection_construction(self):
        import cat_cafe
        class Column(str):
            pass
        args = {"contract": cat_cafe.INTERPRETATION_CONTRACT, "source": "normalized"}
        with self.assertRaisesRegex(ContractError, "binary score"):
            cat_cafe.MetricObservation("passed", "numeric", score_type="binary", decimal_text="2")
        zero = cat_cafe.MetricObservation("passed", "numeric", score_type="binary", decimal_text="-0.00")
        self.assertEqual(zero.to_dict()["value"]["text"], "-0.00")
        with self.assertRaisesRegex(ContractError, "row counts"):
            cat_cafe.MeasurementProjection(**args, rows=1)
        self.assertEqual(cat_cafe.MeasurementProjection(**args, rows=1, unidentified_rows=1)
                         .to_dict()["coverage"]["duplicate_rows"], 0)
        with self.assertRaisesRegex(ContractError, "identity field"):
            cat_cafe.MeasurementProjection(**args, identity_fields=((Column("id"), "j"),))
        with self.assertRaisesRegex(ContractError, "original_status"):
            cat_cafe.MetricObservation("m", "withheld", reason="review", original_status=Column("numeric"))

    def test_native_lookup_and_submission_targets(self):
        import cat_cafe
        trace = "DEADbeef-1234-5678-9012-ABCDEF012345"
        native = trace.lower().replace("-", "")
        for op, args, field, target in (
                ("traces.get", {"trace_id": trace}, "trace_id", native),
                ("traces.node", {"trace_id": trace, "node_id": "span"}, "trace_id", native),
                ("datasets.get", {"dataset_id": "d"}, "id", "d"),
                ("evaluators.get", {"template_id": "e"}, "id", "e"),
                ("experiments.get", {"experiment_id": "e"}, "experiment_id", "e"),
                ("rules.get", {"rule_id": "r"}, "id", "r")):
            result = {field: target, **({"id": "span"} if op == "traces.node" else {})}
            for status, data in (("ok", result), ("failed", {**result, field: "different"})):
                with self.subTest(op=op, status=status):
                    observed = execute(op, args, FakeClient(data))
                    self.assertEqual((observed["status"], observed["data"]), (status, data))
        body = {"trace_id": native.upper(), "span_id": "AB12", "evaluator_template_id": "template"}
        job = {"id": "j", "status": "completed", "trace_id": native, "span_id": "ab12",
               "evaluator_template_id": "template", "scores": []}
        for field in body:
            wrong = {**job, field: "different"}
            decision = cat_cafe.admit_observation({"operation": "jobs.submit", "status": "acquired",
                                                   "data": wrong}, {"body": body}, "paid_or_compute")
            self.assertEqual(decision["observed_status"], "effect_unknown")
            self.assertNotIn("measurement_projection", decision)
        for data in (job, {"id": "j", "status": "completed", "scores": []}):
            self.assertEqual(execute("jobs.submit", {"body": body}, FakeClient(data),
                                     lambda *_: True)["status"], "inconclusive")

    def test_local_observation_calculation_and_argument_depth(self):
        import cat_cafe
        for op, args in (("datasets.fingerprint", {"examples": [{"tag": "first"}]}),
                         ("calibrate.binary", {"cases": []}),
                         ("compare.paired", {"cases": [], "direction": "higher", "measurement_id": "v1"})):
            result = plan(op, args)["data"]
            for stated in ("ok", "acquired"):
                envelope = {"operation": op, "status": stated, "data": result}
                dec = cat_cafe.admit_observation(envelope, args, "local")
                self.assertFalse(dec.get("status_inconsistent", False))
                wrong = cat_cafe.admit_observation({**envelope, "data": {**result, "total": True}}, args, "local")
                self.assertTrue(wrong.get("status_inconsistent") or wrong.get("observed_status") == "failed")
        node = {}
        for _ in range(cat_cafe.MAX_NESTING - 3):
            node = {"next": node}
        args = {"examples": [node]}
        prepared = plan("datasets.fingerprint", args)
        self.assertEqual(json.loads(authorized(prepared, None).snapshot)["effective"], args)
        too_deep = {"examples": [{"next": node}]}
        with self.assertRaisesRegex(ContractError, "nested deeper"):
            authorized({**prepared, "effective": too_deep}, None)

    def test_native_dispatch_limits_windows_and_resume(self):
        import cat_cafe
        client = FakeClient([])
        for op, target, maximum in (("scores.list", {"trace_id": "t"}, 200),
                                    ("jobs.list", {"trace_id": "t"}, 1000),
                                    ("datasets.examples", {"dataset_id": "d"}, 1000)):
            limit = cat_cafe.describe(op)["arguments"]["properties"]["limit"]
            self.assertEqual((limit["minimum"], limit["maximum"]), (1, maximum))
            for valid in (1, maximum):
                self.assertEqual(plan(op, {**target, "limit": valid}, client)["query"]["limit"], valid)
            for invalid in (0, maximum + 1):
                with self.assertRaises(ContractError):
                    plan(op, {**target, "limit": invalid}, client)
        cursor = base64.urlsafe_b64encode(b'{"ts":23,"tid":"ab"}').rstrip(b"=").decode()
        earlier = "2026-01-01T01:01:00.1234567899+01:00"
        later = "2026-01-01T00:01:00.123456790Z"
        for op in ("rules.preview", "rules.backfill"):
            def prepare(start, end, cursor):
                return plan(op, {"rule_id": "r", "body": {"from": start, "to": end,
                                                          "limit": 1, "cursor": cursor}}, client)
            self.assertEqual(prepare(earlier, later, cursor)["body"]["cursor"], cursor)
            self.assertEqual(prepare(earlier, later, "")["body"]["cursor"], "")
            for start, end, resume in ((later, earlier, ""), (earlier, earlier, ""),
                    (earlier, "2026-01-01T00:01:00.123456789Z", ""), ("2026-01-01", later, ""),
                    (earlier, later, "invalid"), (earlier, later, 123)):
                with self.subTest(op=op, start=start, end=end, resume=resume), self.assertRaises(ContractError):
                    prepare(start, end, resume)
        self.assertFalse(client.calls)

    def test_backend_population_evidence_and_native_page_flags(self):
        import cat_cafe
        page = {"traces": [{"traceID": "ab"}], "has_more": True, "next_cursor": "continued",
                "incomplete": True}
        limited = (("traces.search", {"service_namespace": "billing"}, page),
                   ("traces.search", {"end": "1970-01-01T00:10:00Z"}, {**page, "incomplete": False}),
                   ("rules.preview", {"rule_id": "r", "body": {"from": "1969-12-31T23:59:59Z",
                     "to": "2026-01-02T00:00:00Z", "limit": 1}},
                    {"complete": True, "incomplete": False, "traces_scanned": 0}))
        for op, args, data in limited:
            client = FakeClient(data)
            result = execute(op, args, client)
            self.assertEqual((result["status"], result["data"]), ("partial", data))
            self.assertTrue(result["coverage_limitation"])
            attested = cat_cafe.admit_observation(result, args, "read")
            self.assertEqual(attested["coverage_limitation"], result["coverage_limitation"])
            client.store_id = "s"
            with self.assertRaisesRegex(ContractError, "Badger"):
                plan(op, args, client)
        client = FakeClient({"has_more": False, "traces": []})
        client.store_id = "s"
        service_page = execute("traces.search", {"service_name": "billing"}, client)
        self.assertEqual(service_page["status"], "partial")
        self.assertIn("span start", service_page["coverage_limitation"])
        self.assertEqual(execute("traces.search", {}, client)["status"], "ok")

        external = FakeClient({"complete": True, "incomplete": False, "jobs_scheduled": 0})
        args = {"rule_id": "r", "body": {"from": "1969-12-31T23:59:59Z",
                                         "to": "1970-01-02T00:00:00Z", "limit": 1}}
        grant = []
        result = execute("rules.backfill", args, external, lambda op, scope, eff: grant.append(eff) or True)
        self.assertEqual(external.calls[0][3], grant[0]["body"])
        self.assertEqual(grant[0]["body"], {**args["body"], "dry_run": False})
        self.assertEqual((result["status"], result["data"]["jobs_scheduled"]), ("partial", 0))
        for start, end in (("1969-12-31T23:58:00Z", "1969-12-31T23:59:59Z"),
                           ("1969-12-31T23:58:00Z", "2400-01-01T00:00:00Z")):
            outside = {"rule_id": "r", "body": {"from": start, "to": end, "limit": 1}}
            with self.assertRaisesRegex(ContractError, "paid backfill"):
                plan("rules.backfill", outside, external)
            self.assertEqual(execute("rules.preview", outside, external)["status"], "partial")

    def test_managed_client_reuses_verified_root(self):
        import cat_cafe
        from contextlib import contextmanager
        from types import SimpleNamespace

        verified = Path("/verified/store")
        requests = []
        @contextmanager
        def access(path, url, identity):
            requests.append(path)
            yield verified

        with patch.object(cat_cafe, "_local_manager", return_value=SimpleNamespace(managed_access=access)):
            client = Client("https://example.invalid", "w", "p", managed_data="relative", store_id="s")
            self.assertEqual(client.managed_data, str(verified))
            with patch.object(Client, "_request", return_value=[]):
                self.assertEqual(execute("projects.list", {}, client)["status"], "ok")
        self.assertEqual(requests, ["relative", str(verified)])

    def test_interrupted_chunk_capture_contains_only_observed_payload(self):
        import cat_cafe

        class Body(io.BytesIO):
            status = 200
            chunked = True

            def read1(self, size):
                chunk = super().read(size)
                if chunk:
                    return chunk
                # CPython can report the first delimiter byte on an
                # interrupted chunk boundary after delivering the whole chunk.
                raise http.client.IncompleteRead(b"\r", 1)

        with patch("urllib.request.OpenerDirector.open", return_value=Body(b"payload")):
            client = Client("https://example.invalid", "w", "p")
            result = cat_cafe.acquire(authorized(plan("projects.list", {}, client), None), client)
        self.assertEqual(result["capture"], cat_cafe.Capture(b"payload", False, 200).evidence())

    def test_metric_variant_duplicate_coverage_and_paired_schema(self):
        import cat_cafe
        from dataclasses import replace
        categorical = cat_cafe.MetricObservation("label", "categorical", label="good", score_type="categorical")
        self.assertEqual(categorical.withhold("pending review").to_dict()["original_status"], "categorical")
        for item in (categorical, categorical.withhold("pending review")):
            with self.assertRaises(ContractError):
                replace(item, score_type="binary")
        numeric = cat_cafe.MetricObservation("n", "numeric", score_type="binary", decimal_text="1")
        with self.assertRaises(ContractError):
            replace(numeric.withhold("pending review"), score_type="categorical")
        observations = cat_cafe.MeasurementProjection(cat_cafe.INTERPRETATION_CONTRACT, "normalized",
                                                     metrics=(categorical, numeric), rows=2)
        reasons = {"label": "review label", "n": "review score"}
        withhold = cat_cafe.MetricObservation.withhold
        def finish(metric, reason):
            reasons.clear()
            return withhold(metric, reason)
        with patch.object(cat_cafe.MetricObservation, "withhold", finish):
            withheld = observations.withhold(reasons)
        self.assertEqual(withheld.to_dict()["coverage"]["counts"]["withheld"], 2)
        with self.assertRaises(ContractError):
            cat_cafe.MetricObservation("m", "missing", label=[])
        duplicate = cat_cafe.MetricObservation("d", "invalid", reason="duplicate metric identity")
        args = {"contract": cat_cafe.INTERPRETATION_CONTRACT, "source": "normalized"}
        for count in (3, 4):
            cov = cat_cafe.MeasurementProjection(**args, metrics=(duplicate, categorical), rows=count)
            self.assertEqual(cov.to_dict()["coverage"]["duplicate_rows"], count - 2)
        for metrics, count in (((duplicate,), 1), ((categorical,), 2),
                               ((duplicate, replace(duplicate, metric_name="e")), 3)):
            with self.assertRaisesRegex(ContractError, "row counts"):
                cat_cafe.MeasurementProjection(**args, metrics=metrics, rows=count)
        sides = cat_cafe.describe("compare.paired")["arguments"]["properties"]["cases"]["items"]["properties"]
        for side in ("candidate", "baseline"):
            observed, unavailable = sides[side]["oneOf"]
            self.assertEqual(set(observed["required"]), {"measurement_id", "score"})
            self.assertEqual(observed["properties"]["status"]["const"], "observed")
            self.assertEqual(unavailable["maxProperties"], 1)
            self.assertNotIn("observed", unavailable["properties"]["status"]["enum"])

    def test_bounded_normalized_response_and_single_render(self):
        import cat_cafe
        sample = {"id": "sample-job", "status": "completed", "scores": []}
        capture = cat_cafe.Capture(json.dumps(sample).encode(), True, 200).evidence()
        base = {"operation": "jobs.get", "status": "acquired"}
        args = {"job_id": "sample-job"}
        for evidence, count in (({"capture": capture}, 0), ({"data": sample}, 1)):
            with patch.object(cat_cafe, "_canonical", wraps=cat_cafe._canonical) as render:
                dec = cat_cafe.admit_observation({**base, **evidence}, args, "read")
            self.assertEqual(dec["observed_status"], "inconclusive")
            self.assertEqual(sum(c.args == (sample,) for c in render.call_args_list), count)
        # {} followed by a space is a full base64 quantum. Extra padding was
        # accepted by some versions of the stdlib despite validate=True.
        cap = cat_cafe.Capture(b"{} ", True, 200).evidence()
        cap["body"] += "="
        dec = cat_cafe.admit_observation({"operation": "server.info", "status": "acquired",
                                          "capture": cap}, {}, "read")
        self.assertEqual(dec["observed_status"], "failed")
        with patch.object(cat_cafe, "MAX_BYTES", 80):
            for op, args, failure in (("projects.list", {}, "failed"),
                                      ("jobs.submit", {"body": {}}, "effect_unknown")):
                client = FakeClient(["世界" * 20])
                result = cat_cafe.acquire(authorized(plan(op, args, client), lambda *_: True), client)
                self.assertEqual(result["status"], failure)
                self.assertNotIn("data", result)
                self.assertIn("byte budget", result["error"])
            local = plan("calibrate.binary", {"cases": []})
            self.assertIn("counts", local["data"])
            receipt = cat_cafe.acquire(authorized(local, None), None)
            self.assertEqual(receipt["status"], "failed")
            self.assertEqual(cat_cafe.send(authorized(local, None), None), receipt)
            self.assertFalse(cat_cafe.admit_observation(receipt, local["effective"], "local")
                             .get("status_inconsistent", False))

    def test_pinned_trace_filters_kinds_and_descriptions(self):
        import cat_cafe
        import re
        client = FakeClient([])
        for fields in ({"ts": 123, "tid": "abc", "v": 1}, {"ts": -321, "b": True, "v": 1}):
            cursor = base64.urlsafe_b64encode(json.dumps(fields).encode()).rstrip(b"=").decode()
            args = {"cursor": cursor, "start": "2024-02-29T09:23:15.123456789+05:30",
                    "end": "2024-03-01T00:00:00Z", "limit": 100}
            self.assertEqual(plan("traces.search", args, client)["query"], args)
        for args in ({"start": "2023-02-29T12:00:00Z"}, {"end": "2024-07-01"},
                     {"cursor": "first-page"}, {"limit": 0}, {"limit": 101}):
            with self.subTest(args=args), self.assertRaises(ContractError):
                plan("traces.search", args, client)
        for data, status in (([], "ok"), (None, "ok"), ({"name": "score"}, "failed")):
            self.assertEqual(execute("evaluators.kinds", {}, FakeClient(data))["status"], status)
        for name, dry_run in (("rules.preview", True), ("rules.backfill", False)):
            schema = cat_cafe.describe(name)["arguments"]["properties"]["body"]
            self.assertEqual(set(schema["required"]), {"from", "to", "limit"})
            self.assertEqual(schema["properties"]["limit"], {"type": "integer", "minimum": 1, "maximum": 10000})
            self.assertIs(schema["properties"]["dry_run"]["const"], dry_run)
            exact, other = schema["propertyNames"]["anyOf"]
            self.assertIn("dry_run", exact["enum"])
            controlled = re.compile(other["not"]["pattern"])
            self.assertIsNotNone(controlled.search("Dry_Run"))
            self.assertIsNone(controlled.search("extension"))

    def test_budget_distinguishes_project_and_request(self):
        import cat_cafe
        client = FakeClient([])
        client.project = "long-project-name"
        with patch.object(cat_cafe, "MAX_BYTES", 40):
            with self.assertRaisesRegex(cat_cafe.ScopeError, "^request exceeds byte budget$"):
                plan("datasets.get", {"dataset_id": "d"}, client)
            with self.assertRaisesRegex(ContractError, "for every project"):
                plan("datasets.import", {"body": {"name": "a" * 40}}, client)
            with self.assertRaisesRegex(ContractError, "for every project"):
                plan("datasets.get", {"dataset_id": "x" * 40}, client)

    def test_result_recovery_survives_two_utf16_streams(self):
        import cat_cafe
        out, err = io.BytesIO(), io.BytesIO()
        with io.TextIOWrapper(out, encoding="utf-16") as stdout, io.TextIOWrapper(err, encoding="utf-16") as stderr:
            with patch.object(sys, "stdout", stdout), patch.object(sys, "stderr", stderr):
                self.assertEqual(cat_cafe._emit('{"label":"café"}', 0, 1, "calibration ran"), 1)
            self.assertEqual(out.getvalue(), b"")
            self.assertEqual(json.loads(err.getvalue().decode("utf-8").splitlines()[-1]), {"label": "café"})

    def test_observation_depth_is_independent_of_interpreter_stack(self):
        import subprocess
        # Give this test its own interpreter. Both the captured and normalized
        # input contain the same ordinary metadata at 127 levels of nesting.
        script = """
import sys
import cat_cafe as cat
raw = b'{"scores":[],"metadata":' + b'[' * 126 + b'0' + b']' * 126 + b'}'
capture = cat.Capture(raw, True, 200).evidence()
value = cat._decode(raw)
def decide():
    return [cat.admit_observation({"operation": "evaluators.test", "status": "acquired", **fields},
                                  {"body": {}}, "paid_or_compute")
            for fields in ({"capture": capture, "data": value}, {"data": value})]
expected = decide()
assert all(d["observed_status"] == "inconclusive" for d in expected)
sys.setrecursionlimit(80)
assert decide() == expected
"""
        subprocess.run([sys.executable, "-B", "-c", script], cwd=Path(__file__).resolve().parents[1] / "scripts",
                       check=True, capture_output=True, timeout=30)

    def test_single_pass_observation_and_frozen_projection_invariants(self):
        import cat_cafe
        import dataclasses
        import importlib.util

        raw = b'{"id":"j1","status":"completed","scores":[{"metric_name":"m","score_type":"continuous","score":0.850}]}'
        cap = cat_cafe.Capture(raw, True, 200)
        cap_ev = cap.evidence()

        # 1. admit_observation() on an acquired capture executes _verify_capture, _derive_status,
        #    and _measurement_projection at most once each (no redundant double-decode relay).
        with patch.object(cat_cafe, "_verify_capture", wraps=cat_cafe._verify_capture) as spy_cap, \
                patch.object(cat_cafe, "_derive_status", wraps=cat_cafe._derive_status) as spy_derive, \
                patch.object(cat_cafe, "_measurement_projection", wraps=cat_cafe._measurement_projection) as spy_proj:
            dec = cat_cafe.admit_observation(
                {"operation": "jobs.get", "status": "acquired", "capture": cap_ev},
                {"job_id": "j1"}, "read",
            )
        self.assertEqual(dec["observed_status"], "unverified_measurement")
        self.assertTrue(dec["data_from_capture"])
        self.assertEqual(spy_cap.call_count, 1)
        self.assertEqual(spy_derive.call_count, 1)
        self.assertEqual(spy_proj.call_count, 1)

        # 2. send() on an acquired capture also executes each stage at most once.
        client = FakeClient(cap)
        adm = cat_cafe.authorized(cat_cafe.plan("jobs.get", {"job_id": "j1"}, client), None)
        with patch.object(cat_cafe, "_verify_capture", wraps=cat_cafe._verify_capture) as spy_cap, \
                patch.object(cat_cafe, "_derive_status", wraps=cat_cafe._derive_status) as spy_derive, \
                patch.object(cat_cafe, "_measurement_projection", wraps=cat_cafe._measurement_projection) as spy_proj:
            sent = cat_cafe.send(adm, client)
        self.assertEqual(sent["status"], "unverified_measurement")
        self.assertEqual(sent["measurement_projection"]["metrics"]["m"]["value"]["text"], "0.850")
        self.assertEqual(spy_cap.call_count, 1)
        self.assertEqual(spy_derive.call_count, 1)
        self.assertEqual(spy_proj.call_count, 1)

        # 3. MetricObservation & MeasurementProjection are frozen and reject mutation.
        obs = cat_cafe.MetricObservation(metric_name="m", status="numeric", score_type="continuous", decimal_text="0.850")
        proj = cat_cafe.MeasurementProjection(
            contract=cat_cafe.INTERPRETATION_CONTRACT,
            source="normalized",
            metrics=(obs,),
            rows=1,
        )
        with self.assertRaises((dataclasses.FrozenInstanceError, AttributeError)):
            obs.status = "invalid"
        with self.assertRaises((dataclasses.FrozenInstanceError, AttributeError)):
            proj.rows = 99
        self.assertEqual(proj.to_dict()["coverage"]["counts"]["numeric"], 1)

        # 4. _admit_json clones shared DAG subtrees into independent containers while rejecting cycles.
        shared = {"k": [1, 2]}
        dag = {"a": shared, "b": shared}
        cloned = cat_cafe._admit_json(dag, clone=True)
        self.assertEqual(cloned, dag)
        self.assertIsNot(cloned["a"], cloned["b"])
        self.assertIsNot(cloned["a"]["k"], cloned["b"]["k"])
        cloned["a"]["k"].append(3)
        self.assertEqual(cloned["b"]["k"], [1, 2])
        self.assertEqual(shared["k"], [1, 2])

        # 5. cat_cafe.py loads cleanly via importlib.util.module_from_spec without sys.modules registration.
        script_path = Path(__file__).resolve().parents[1] / "scripts" / "cat_cafe.py"
        spec = importlib.util.spec_from_file_location("_cat_cafe_isolated_load_test", script_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.INTERPRETATION_CONTRACT, "cat-cafe.observation/v22")
        self.assertEqual(mod.describe("jobs.get")["effect"], "read")


    def assert_response_relation(self, name, args, matching, contradiction, status="ok"):
        import cat_cafe
        effect = cat_cafe.describe(name)["effect"]
        failure = "failed" if effect == "read" else "effect_unknown"
        for data, expected in ((matching, status), (contradiction, failure)):
            capture = cat_cafe.Capture(json.dumps(data).encode(), True, 200)
            for evidence in (data, capture):
                client = FakeClient(evidence)
                client.store_id = "managed-test-store"
                result = execute(name, args, client, lambda *_: True)
                self.assertEqual((result["status"], result["data"]), (expected, data), name)
                # Retain contradictory acquired evidence and reject the same
                # contradiction in an independently attested positive claim.
                if evidence is capture:
                    self.assertEqual(result["capture"], capture.evidence())
                attested = cat_cafe.admit_observation({**result, "status": status}, args, effect)
                self.assertEqual(bool(attested.get("status_inconsistent")), expected == failure, name)
                if expected == failure:
                    self.assertNotIn("measurement_projection", result)

    def test_addressed_writes_and_ordered_comparison(self):
        for op, arg in (("evaluators.revise", "template_id"), ("rules.update", "rule_id")):
            self.assert_response_relation(op, {arg: "one", "body": {}}, {"id": "one"}, {"id": "two"})
        for op in ("rules.create", "rules.update"):
            args = {"body": {"IS_ACTIVE": True, "is_active": False}}
            if op == "rules.update":
                args["rule_id"] = "one"
            self.assert_response_relation(op, args, {"is_active": False}, {"is_active": True})
            self.assert_response_relation(op, args, {"is_active": False}, {"is_active": 0})
        args = {"experiment_a": "base", "experiment_b": "candidate"}
        good = {k: {"experiment_id": v} for k, v in args.items()}
        self.assert_response_relation("experiments.compare", args, good,
                                     {"experiment_a": good["experiment_b"], "experiment_b": good["experiment_a"]})
        self.assert_response_relation("datasets.add", {"dataset_id": "d", "body": {}},
                                     {"example": {"dataset_id": "d"}}, {"example": {"dataset_id": "other"}})
        self.assert_response_relation("datasets.add", {"dataset_id": "d", "body": {}},
                                     {"dataset": {"id": "d"}}, {"dataset": {"id": "other"}})
        self.assert_response_relation("datasets.import", {"body": {"name": "n", "examples": [{"input": {}}, {}]}},
                                     {"examples_imported": 1}, {"examples_imported": 2})
        # The native store can create a different ID for a replay.
        self.assertEqual(execute("jobs.replay", {"job_id": "old"}, FakeClient({"id": "new", "status": "pending"}),
                                 lambda *_: True)["status"], "pending")

    def test_native_collection_members_and_limits(self):
        import cat_cafe
        for op, args, field in (("datasets.examples", {"dataset_id": "d"}, "dataset_id"),
                                ("scores.list", {"trace_id": "t"}, "trace_id"),
                                ("jobs.list", {"trace_id": "t"}, "trace_id"),
                                ("experiments.evaluations", {"experiment_id": "e", "run_id": "r"}, "experiment_id")):
            checked = {field: args[field]}
            self.assert_response_relation(op, args, [{}, checked], [{}, {field: "elsewhere"}])
        self.assert_response_relation("experiments.runs", {"experiment_id": "e"},
                                     {"runs": [{"evaluations": [{"experiment_id": "e"}]}]},
                                     {"runs": [{"evaluations": [{"experiment_id": "x"}]}]})
        self.assert_response_relation("datasets.examples", {"dataset_id": "d", "limit": 1}, [{}], [{}, {}])
        last = (1 << 63) - 1
        maximum = cat_cafe.describe("datasets.examples")["arguments"]["properties"]["offset"]["maximum"]
        self.assertEqual(maximum, last)
        args = {"dataset_id": "d", "offset": last}
        self.assertEqual(plan("datasets.examples", args, FakeClient([]))["query"]["offset"], last)
        bad = {**args, "offset": last + 1}
        with self.assertRaises(ContractError):
            plan("datasets.examples", bad, FakeClient([]))
        self.assertTrue(cat_cafe.admit_observation({"operation": "datasets.examples", "status": "ok", "data": []},
                                                  bad, "read")["status_inconsistent"])

    def test_score_attribution_and_native_value_conversion(self):
        req = {"trace_id": "t", "span_id": "s", "annotator_id": "a", "source": "human", "metric_name": "m",
               "score_type": "continuous", "score_value": 0.75}
        for field, other in (("trace_id", "t2"), ("span_id", "s2"), ("annotator_id", "a2"), ("source", "user"),
                             ("metric_name", "m2"), ("score_type", "binary"), ("score_value", 0)):
            self.assert_response_relation("scores.record", {"body": req}, req, {**req, field: other})
        for kind, given, expected, wrong in (("binary", 2, True, 1), ("binary", False, False, 0),
                                             ("continuous", 1, 1.0, True), ("categorical", "first", "first", "second")):
            body = {**req, "score_type": kind, "score_value": given, "label": "ignored" if kind == "categorical" else None}
            good = {"score_type": kind, "score_value": expected}
            if kind == "categorical":
                good["label"] = expected
            self.assert_response_relation("scores.record", {"body": body}, good, {**good, "score_value": wrong})
        # A captured decimal can differ while rounding to the same Python float.
        import cat_cafe
        capture = cat_cafe.Capture(b'{"score_value":0.7500000000000000000001}', True, 201)
        bad = execute("scores.record", {"body": req}, FakeClient(capture), lambda *_: True)
        self.assertEqual((bad["status"], bad["capture"]), ("effect_unknown", capture.evidence()))
        # Go decodes interface numbers to binary64 before setting a continuous score.
        wide = 2**53 + 1
        self.assert_response_relation("scores.record", {"body": {**req, "score_value": wide}},
                                     {"score_value": wide - 1}, {"score_value": wide})

    def test_evaluator_target_and_native_omission(self):
        body = {"span_id": "s", "trace_id": "t", "evaluator_template_id": "e"}
        job = {"id": "j", "status": "pending", "trace_id": "t", "evaluator_template_id": "e"}
        self.assert_response_relation("jobs.submit", {"body": body}, {**job, "span_id": "s"}, job, "pending")
        for args, kind in (({"SPAN_ID": "s"}, "span"), ({"SPAN_ID": "s", "span_id": None}, "trace")):
            other = "span" if kind == "trace" else "trace"
            self.assert_response_relation("evaluators.test", {"body": args}, {"context": {"target": kind}, "scores": []},
                                         {"context": {"target": other}, "scores": []}, "inconclusive")
        req = {"name": "judge", "kind": "python", "config": {"outputs": [
            {"name": "quality", "score_type": "continuous"}, {"name": "answer", "score_type": "binary"}]}}
        scores = [{"output": "quality", "metric_name": "judge.quality", "score_type": "continuous", "score": 0.3},
                  {"output": "answer", "metric_name": "judge.answer", "score_type": "binary", "score": 1}]
        self.assert_response_relation("evaluators.test", {"body": req}, {"scores": scores}, {"scores": scores[::-1]},
                                     "unverified_measurement")
        self.assert_response_relation("evaluators.publish", {"body": req}, {"score_type": "continuous"},
                                     {"score_type": "binary"})

    def test_trace_window_membership_and_unreported_cutoff(self):
        import cat_cafe
        start, end = "1970-01-01T00:00:00.000000001Z", "1970-01-01T00:00:00.000000004Z"
        args = {"start": start, "end": end}
        page = {"has_more": False, "traces": [{"traceID": "z", "startTimeUnixNano": "4"},
                                              {"traceID": "a", "startTimeUnixNano": "1"}]}
        for data in ({"traces": [{"startTimeUnixNano": "5"}]}, {"traces": [{"startTimeUnixNano": "0"}]},
                     {"traces": page["traces"][::-1]}):
            self.assert_response_relation("traces.search", args, page, {**page, **data})
        info = execute("traces.search", args, FakeClient(page))
        self.assertEqual((info["data"], info["status"]), (page, "partial"))
        self.assertIn("cutoff", info["coverage_limitation"])
        client = FakeClient(page)
        client.store_id = "managed"
        for op, args in (("traces.search", {"service_namespace": "unused"}),
                         ("rules.preview", {"rule_id": "r", "body": {"from": "1969-01-01T00:00:00Z",
                                                                    "to": end, "limit": 1}})):
            with self.assertRaises(cat_cafe.ScopeError):
                plan(op, args, client)
            self.assertEqual(plan(op, args, FakeClient(page))["operation"], op)

    def test_observed_backfill_bounds_effect_and_cursor_aliases(self):
        import cat_cafe
        import re
        bounds = {"from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z", "limit": 1}
        data = {"complete": True, "incomplete": False, "jobs_scheduled": 3}
        cursor = base64.urlsafe_b64encode(b'{"ts":1,"tid":"a"}').rstrip(b"=").decode()
        for op, dry in (("rules.preview", True), ("rules.backfill", False)):
            effect = cat_cafe.describe(op)["effect"]
            schema = cat_cafe.describe(op)["arguments"]["properties"]["body"]
            [(regex, constraint)] = schema["patternProperties"].items()
            self.assertEqual(constraint["type"], ["string", "null"])
            for key in ("CURSOR", "curſor", "Cursor", "cursor"):
                self.assertTrue(re.fullmatch(regex, key))
            for bad_body in ({**bounds, "to": bounds["from"]}, {**bounds, "from": bounds["to"], "to": bounds["from"]},
                             {**bounds, "dry_run": not dry}, {**bounds, "Dry_Run": dry},
                             {**bounds, "CURSOR": 42, "cursor": cursor}):
                args = {"rule_id": "r", "body": bad_body}
                with self.assertRaises(ContractError):
                    plan(op, args, FakeClient(data))
                for status in ("acquired", "ok"):
                    receipt = {"operation": op, "scope": {"store_id": "s"}, "status": status, "data": data}
                    result = cat_cafe.admit_observation(receipt, args, effect)
                    if status == "ok":
                        self.assertTrue(result["status_inconsistent"])
                    else:
                        self.assertEqual(result["observed_status"], "failed" if dry else "effect_unknown")
            good = {"rule_id": "r", "body": {**bounds, "CURSOR": "superseded", "Cursor": cursor, "cursor": None}}
            client = FakeClient(data)
            client.store_id = "s"
            self.assertEqual(execute(op, good, client, lambda *_: True)["status"], "ok")
            self.assertEqual(client.calls[0][-1], {**good["body"], "dry_run": dry})
        with self.assertRaises(ContractError):
            cat_cafe.MeasurementProjection("cat-cafe.observation/v21", "normalized")
        self.assertEqual(cat_cafe.MeasurementProjection(cat_cafe.INTERPRETATION_CONTRACT, "normalized")
                         .to_dict()["contract"], "cat-cafe.observation/v22")


if __name__ == "__main__":
    unittest.main()
