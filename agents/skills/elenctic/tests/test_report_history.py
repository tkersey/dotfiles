"""Cross-version behavior of the renderer and the saved progress it consumes."""
from copy import deepcopy
import hashlib
import json
import unittest

import test_report as suite


class ReportHistoryTests(unittest.TestCase):
    def test_no_complete_file_cannot_support_even_scoped_approval(self):
        raw = suite.sample()
        raw["findings"] = []
        raw["identity"].update(verdict="APPROVE", selected_scope_coverage="complete",
                               whole_pr_coverage="not-established")
        with self.assertRaises(ValueError):
            suite.report.prepare(raw)
        raw["identity"]["whole_pr_coverage"] = "partial"
        self.assertEqual(suite.report.prepare(raw)["identity"]["verdict"], "APPROVE")

    def test_malformed_history_cannot_transfer_progress(self):
        raw = suite.sample()
        previous = suite.report.prepare(raw)
        old = previous["findings"][0]
        for rows in (None, {}, [{}], [{"id": []}], [old, old]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                suite.report.prepare(raw, previous={**previous, "findings": rows})

    @unittest.skipUnless(suite.NODE, "Node unavailable")
    def test_older_source_order_retains_only_verified_same_evidence(self):
        driver = suite.ScriptBehaviorTests()
        raw = suite.sample()
        finding = raw["findings"][0]
        finding["sources"] = [{"label": key, "url": "https://example.org/" + key} for key in ("z", "a")]
        # The previous v1 digest used the displayed source order before numbering.
        encoded = json.dumps(finding, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        legacy = hashlib.sha256(encoded.encode()).hexdigest()
        finding["number"] = 7
        previous = suite.report.prepare(raw)
        previous["findings"][0] = {**deepcopy(finding), "fingerprint": legacy}
        finding["sources"].reverse()
        local = driver.progress_entry(raw, fingerprint=legacy, note="Verified")
        canonical = suite.report.prepare(raw)["findings"][0]["fingerprint"]
        self.assertNotEqual(legacy, canonical)
        regenerated = suite.report.prepare(raw, previous=previous)
        for history in (previous, regenerated):
            out = driver.run_rendered(raw, previous=history, local=local)
            saved = json.loads(out["local"][previous["report_key"] + ":handling"])
            self.assertEqual(saved["entries"]["f-cancel"]["fingerprint"], canonical)
            self.assertTrue(out["findingStates"]["f-cancel"]["checked"])
            self.assertTrue(out["findingStates"]["f-cancel"]["changedHidden"])
        for change in ("evidence", "prior-body", "prior-fingerprint", "other-progress"):
            current, prior, progress = deepcopy(raw), deepcopy(previous), local
            if change == "evidence":
                current["findings"][0]["detail"] += " A supported case now fails."
            elif change == "prior-body":
                prior["findings"][0]["sources"][0]["label"] = "Different evidence"
            elif change == "prior-fingerprint":
                prior["findings"][0]["fingerprint"] = "unverified"
            else:
                progress = driver.progress_entry(raw, fingerprint="unrelated", note="Verified")
            with self.subTest(change=change):
                view = driver.run_rendered(current, previous=prior, local=progress)["findingStates"]["f-cancel"]
                self.assertFalse(view["checked"])
                self.assertFalse(view["changedHidden"])
                self.assertEqual(view["note"], "Verified")
