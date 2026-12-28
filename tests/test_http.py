import json
import subprocess
import sys
import unittest

from fhir_lab.__main__ import EXPECTED, running
from fhir_lab.probe import probe


class HttpTests(unittest.TestCase):
    def test_fault_matrix(self):
        for scenario, expected in EXPECTED.items():
            with self.subTest(scenario=scenario), running(scenario) as port:
                self.assertEqual(probe(port, .5, 120).reason, expected)

    def test_cli_healthy(self):
        with running("healthy") as port:
            p = subprocess.run([sys.executable, "-m", "fhir_lab", "monitor", "--port",
                                str(port), "--samples", "3"], capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, 0, p.stderr)
        events = [json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual(events[-1]["success_percent"], 100.0)
        self.assertTrue(events[-1]["within_target"])

    def test_cli_failure_returns_nonzero(self):
        with running("wrong_patient") as port:
            p = subprocess.run([sys.executable, "-m", "fhir_lab", "monitor", "--port",
                                str(port), "--samples", "2"], capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, 2, p.stderr)
        events = [json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual(events[-1]["failed_by_reason"], {"subject_mismatch": 2})

    def test_invalid_interval(self):
        p = subprocess.run([sys.executable, "-m", "fhir_lab", "monitor", "--interval", "-1"],
                           capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode, 2)
        self.assertIn("Interval must", p.stderr)

    def test_probe_rejects_invalid_config(self):
        with self.assertRaises(ValueError):
            probe(0, .5, 120)


if __name__ == "__main__":
    unittest.main()
