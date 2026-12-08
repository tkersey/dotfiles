"""Correlation of prepared local calculations and recorded observation decisions."""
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
        prepared, client, binding = cli.prepare_cat_cafe(self.cat, "run", "1.0", request, None)
        same = {"operation": request["operation"], "arguments_json": cli.encode(request["arguments"])}
        with patch.object(self.cat, "acquire", wraps=self.cat.acquire) as acquire:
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
