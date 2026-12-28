import unittest

from fhir_lab.probe import Result, contract_issue, summarize
from fhir_lab.service import search_bundle


class ContractTests(unittest.TestCase):
    def test_healthy(self):
        self.assertIsNone(contract_issue(search_bundle("healthy")))

    def test_wrong_subject(self):
        self.assertEqual(contract_issue(search_bundle("wrong_patient")), "subject_mismatch")

    def test_duplicate(self):
        self.assertEqual(contract_issue(search_bundle("duplicate")), "duplicate_id")

    def test_missing_fixture(self):
        self.assertEqual(contract_issue(search_bundle("empty")), "fixture_missing")

    def test_invalid_content(self):
        self.assertEqual(contract_issue(search_bundle("invalid_content")), "invalid_document")

    def test_wrong_type(self):
        self.assertEqual(contract_issue({"resourceType": "Patient"}), "invalid_bundle")

    def test_malformed_entry(self):
        b = search_bundle("healthy")
        b["entry"] = [None]
        self.assertEqual(contract_issue(b), "invalid_resource")

    def test_count_mismatch(self):
        b = search_bundle("healthy")
        b["total"] = 0
        self.assertEqual(contract_issue(b), "count_mismatch")

    def test_noncanonical_count(self):
        b = search_bundle("healthy")
        b["total"] = True
        self.assertEqual(contract_issue(b), "count_mismatch")

    def test_summary_fail_closed(self):
        s = summarize([Result(True, "ok", 15), Result(False, "timeout", 500)], 99)
        self.assertEqual(s["success_percent"], 50.0)
        self.assertEqual(s["p95_latency_ms"], 500)
        self.assertFalse(s["within_target"])
        self.assertEqual(s["allowed_failures_at_target"], 0)
        self.assertEqual(s["failed_by_reason"], {"timeout": 1})

    def test_window_error_budget(self):
        observed = [Result(True, "ok", 10)] * 99 + [Result(False, "http_503", 100)]
        self.assertEqual(summarize(observed)["allowed_failures_at_target"], 1)
        self.assertTrue(summarize(observed)["within_target"])

    def test_summary_empty(self):
        with self.assertRaises(ValueError):
            summarize([])

    def test_summary_invalid_slo(self):
        with self.assertRaises(ValueError):
            summarize([Result(True, "ok", 2)], float("nan"))
