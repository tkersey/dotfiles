"""Correlation of prepared local calculations and recorded observation decisions."""
import json
import unittest
from unittest.mock import patch

from test_gamelan import CAT_DIR, SCOPE, cli


class ObservationBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = cli.load_cat_cafe(CAT_DIR)

    def test_prepared_local_calculation_identifies_its_inputs(self):
        cases = [{"id": "a", "reference": "pass", "candidate": "fail"}]
        request = {"operation": "calibrate.binary", "arguments": {"cases": cases}}
        same = {"operation": request["operation"], "arguments_json": cli.encode(request["arguments"])}
        with patch.object(self.cat, "acquire", wraps=self.cat.acquire) as acquire:
            prepared, client, binding = cli.prepare_cat_cafe(self.cat, "run", "1.0", request, None)
            text = cli.invoke_cat_cafe(self.cat, same, prepared, client, binding)
            self.assertEqual(cli.external_json(text)["data"]["counts"]["false_fail"], 1)
            with self.assertRaisesRegex(ValueError, "does not identify this request"):
                cli.invoke_cat_cafe(self.cat, {**request, "arguments": {"cases": []}},
                                    prepared, client, binding)
            acquire.assert_called_once()

    def test_recorded_job_decision_identifies_the_requested_revision(self):
        args = {"job_id": "j", "expected_revision_id": "one"}
        item = {"request": {"operation": "jobs.get", "arguments": args},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        data = {"id": "j", "status": "pending", "revision_id": "one"}
        capture = self.cat.Capture(cli.encode(data).encode(), True, 200).evidence()
        text = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                           "status": "acquired", "data": data, "capture": capture})
        obs = {"op": "cat-observe", "envelope_json": text}
        decision = cli._derive_interpretation(obs, item, self.cat)
        self.assertEqual(cli.cat_observation(item, text, decision)[0]["status"], "pending")
        revised = {**item, "request": {"operation": "jobs.get",
                                       "arguments": {**args, "expected_revision_id": "two"}}}
        revised_decision = cli._derive_interpretation(obs, revised, self.cat)
        self.assertEqual(cli.cat_observation(revised, text, revised_decision)[0]["status"],
                         "measurement_mismatch")
        missing_digest = {k: v for k, v in decision.items() if k != "arguments_sha256"}
        invalid_request = {**item, "request": {**item["request"], "arguments_json": "{}"}}
        with patch.object(cli, "_capture_matches_data", wraps=cli._capture_matches_data) as compare:
            for caller, recorded, error in (
                    (revised, decision, "does not identify the request arguments"),
                    (item, missing_digest, "does not identify the request arguments"),
                    (item, {**decision, "collection_encoding": 1}, "collection_encoding"),
                    (invalid_request, decision, "exactly one")):
                with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                    cli.cat_observation(caller, text, recorded)
            compare.assert_not_called()

    def test_preparation_binds_callable_and_retains_serialized_adapter_data(self):
        request = {"operation": "calibrate.binary", "arguments": {"cases": []}}
        with patch.object(self.cat, "acquire", None), self.assertRaisesRegex(ValueError, "acquisition"):
            cli.prepare_cat_cafe(self.cat, "run", "1.0", request, None)
        nested = 5
        for _ in range(cli.MAX_NESTING):
            nested = [nested]
        observed = {"operation": request["operation"], "status": "acquired",
                    "data": {"id": "first-job", "value": nested}}
        with patch.object(self.cat, "acquire", return_value=observed) as original:
            prepared, client, binding = cli.prepare_cat_cafe(self.cat, "run", "1.0", request, None)
        with patch.object(self.cat, "acquire", side_effect=AssertionError("changed adapter")):
            result = cli.external_json(cli.invoke_cat_cafe(self.cat, request, prepared, client, binding))
        original.assert_called_once()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["uninterpretable_envelope_json"], cli.encode(observed))

    def test_reported_inconsistency_precedes_the_effect_partition(self):
        for name, effect, observed, expected in (
                ("traces.get", "read", "rejected", "failed"),
                ("jobs.submit", "paid_or_compute", "failed", "effect_unknown")):
            args = {"trace_id": "t"} if effect == "read" else {"body": {"trace_id": "t"}}
            item = {"request": {"operation": name, "arguments": args},
                    "binding": {"scope": SCOPE, "effect": effect,
                                "authorization": None if effect == "read" else "a" * 64}}
            text = cli.encode({"operation": name, "status": "acquired",
                               "scope": {"project": "p", "workspace": "w"}, "data": {"id": "t"}})
            base = {"contract": cli.INTERPRETATION_CONTRACT, "envelope_sha256": cli._evidence_ref(text)["sha256"],
                    "arguments_sha256": cli.digest(args), "observed_status": observed}
            for marked in (False, True):
                decision = {**base, "status_inconsistent": marked}
                if marked:
                    decision["status_reason"] = "response contradicts the requested target"
                result, summary = cli.cat_observation(item, text, decision)
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["envelope_json"], text)
                self.assertEqual(result["error"], summary["error"])
                if marked:
                    self.assertEqual(result["error"], decision["status_reason"])
                else:
                    self.assertIn("interpreter reported", result["error"])

    def test_verified_capture_is_decoded_once(self):
        args = {"job_id": "j"}
        item = {"request": {"operation": "jobs.get", "arguments": args},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        data = {"id": "j", "status": "pending"}
        capture = self.cat.Capture(cli.encode(data).encode(), True, 200).evidence()
        text = cli.encode({"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                           "status": "acquired", "capture": capture})
        decision = cli._derive_interpretation({"op": "cat-observe", "envelope_json": text}, item, self.cat)
        with patch.object(cli.base64, "b64decode", wraps=cli.base64.b64decode) as decode:
            result, _ = cli.cat_observation(item, text, decision)
        self.assertEqual(result["data_exact"]["value"], data)
        decode.assert_called_once()

    def test_projected_decision_and_digest_describe_one_snapshot(self):
        item = {"request": {"operation": "jobs.get", "arguments": {"job_id": "j"}},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        env = {"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
               "status": "unverified_measurement", "data": {"id": "j"}}
        text = cli.encode(env)
        metric = {"review": {"score": 1}}
        decision = {"contract": cli.INTERPRETATION_CONTRACT, "interpreter_sha256": "b" * 64,
                    "envelope_sha256": cli._evidence_ref(text)["sha256"],
                    "arguments_sha256": cli.digest(item["request"]["arguments"]),
                    "measurement_projection": {"source": "normalized", "metrics": metric}}
        expected = cli.digest(decision)
        digest = cli.digest

        def change_source(value):
            if isinstance(value, dict) and "envelope_sha256" in value:
                metric["review"]["score"] = 2
            return digest(value)

        with patch.object(cli, "digest", side_effect=change_source):
            result, _ = cli.cat_observation(item, text, decision)
        self.assertEqual(result["measurement_projection"]["metrics"]["review"]["score"], 1)
        self.assertEqual(result["interpretation"]["sha256"], expected)

    def test_partial_trace_population_carries_limitation_and_original_page(self):
        args = {"service_namespace": "payments"}
        item = {"request": {"operation": "traces.search", "arguments": args},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        data = {"traces": [], "has_more": True, "next_cursor": "page2"}
        for status in ("acquired", "partial"):
            env = {"operation": "traces.search", "scope": {"workspace": "w", "project": "p"},
                   "status": status, "data": data}
            text = cli.encode(env)
            decision = cli._derive_interpretation({"op": "cat-observe", "envelope_json": text},
                                                  item, self.cat)
            result, summary = cli.cat_observation(item, text, decision)
            self.assertEqual(result["status"], "partial")
            self.assertEqual(result["data_exact"]["value"], data)
            self.assertIn("service_namespace", result["coverage_limitation"])
            self.assertEqual(summary["coverage_limitation"], result["coverage_limitation"])
            for invalid in (" ", 3, None):
                with self.assertRaisesRegex(ValueError, "coverage_limitation"):
                    cli.cat_observation(item, text, {**decision, "coverage_limitation": invalid})
        env = {**env, "status": "failed"}
        text = cli.encode(env)
        decision = cli._derive_interpretation({"op": "cat-observe", "envelope_json": text}, item, self.cat)
        with self.assertRaisesRegex(ValueError, "evaluated partial"):
            cli.cat_observation(item, text, {**decision, "coverage_limitation": "incidental"})

    def test_attested_failed_measurement_carries_its_error(self):
        args = {"job_id": "j"}
        item = {"request": {"operation": "jobs.get", "arguments": args},
                "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
        for status, data in (("failed", None), ("measurement_failed", {"id": "j", "status": "failed"})):
            env = {"operation": "jobs.get", "scope": {"workspace": "w", "project": "p"},
                   "status": status, "error": "source unavailable"}
            if data is not None:
                env["data"] = data
            text = cli.encode(env)
            decision = cli._derive_interpretation({"op": "cat-observe", "envelope_json": text},
                                                  item, self.cat)
            result, summary = cli.cat_observation(item, text, decision)
            self.assertEqual(result["status"], status)
            self.assertEqual(result["error"], env["error"])
            self.assertEqual(summary["error"], env["error"])

    def test_historical_backfill_receipts_replay_the_recorded_observations(self):
        cases = json.loads((CAT_DIR / "tests/observation_contract.json").read_text())["cases"]
        seen = []
        for case in cases:
            if case["operation"] != "rules.preview" or case["arguments"]["body"]["from"] != "2026-01-01":
                continue
            item = {"request": {"operation": case["operation"], "arguments": case["arguments"]},
                    "binding": {"effect": "read", "scope": SCOPE, "authorization": None}}
            text = cli.encode({"operation": case["operation"], "scope": {"workspace": "w", "project": "p"},
                               "status": "acquired",
                               "capture": self.cat.Capture(case["body"].encode(), True, 200).evidence()})
            decision = cli._derive_interpretation({"op": "cat-observe", "envelope_json": text},
                                                  item, self.cat)
            with patch.object(cli, "load_cat_cafe", side_effect=AssertionError("replay loaded CAT Cafe")):
                result, _ = cli.cat_observation(item, text, decision)
            self.assertEqual(result["status"], case["decision"]["observed_status"], case["name"])
            seen.append(case["name"])
        self.assertEqual(len(seen), 3)
