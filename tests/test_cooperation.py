import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.cooperation import audit_b1, make_b1_case, run_b1


class CooperationTests(unittest.TestCase):
    def test_audit(self):
        case = make_b1_case()
        report = audit_b1(case)
        self.assertTrue(report["passed"], report["errors"])
        self.assertEqual(report["required_citations"], 8)

    def test_autonomous_is_grounded(self):
        result = run_b1(make_b1_case(), "autonomous")
        self.assertTrue(result["fact_passed"])
        self.assertTrue(result["grounded_passed"])
        self.assertFalse(result["abstained"])
        self.assertGreater(result["communication_bytes"], 0)
        self.assertEqual(result["evidence_precision"], 1.0)
        self.assertEqual(result["evidence_recall"], 1.0)
        self.assertTrue(result["minimal_witness_covered"])

    def test_centralized_raw_has_no_communication_cost(self):
        result = run_b1(make_b1_case(), "centralized_raw_equal_info")
        self.assertTrue(result["grounded_passed"])
        self.assertEqual(result["communication_bytes"], 0)

    def test_no_communication_abstains_correctly(self):
        result = run_b1(make_b1_case(), "no_communication")
        self.assertTrue(result["abstained"])
        self.assertTrue(result["calibration_correct"])
        self.assertFalse(result["fact_passed"])

    def test_partial_route_detects_missing_evidence(self):
        result = run_b1(make_b1_case(), "partial_route")
        self.assertTrue(result["abstained"])
        self.assertTrue(result["calibration_correct"])
        self.assertTrue(result["missing"])
        self.assertLess(result["evidence_recall"], 1.0)


if __name__ == "__main__":
    unittest.main()
