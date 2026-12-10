import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.capstone import (
    audit_capstone, make_capstone_case, make_capstone_cases, run_capstone,
)


class CapstoneTests(unittest.TestCase):
    def test_audit(self):
        for case in make_capstone_cases(2):
            report = audit_capstone(case)
            self.assertTrue(report["passed"], report["errors"])

    def test_integration_full_all_true(self):
        result = run_capstone(make_capstone_case(0), "integration_full")
        self.assertTrue(result["passed"], result)
        self.assertTrue(all(result["profile"].values()))

    def test_history_removed_profile(self):
        result = run_capstone(make_capstone_case(0), "history_removed")
        self.assertTrue(result["passed"], result)
        self.assertFalse(result["profile"]["C1"])
        self.assertFalse(result["profile"]["C2"])
        self.assertTrue(result["profile"]["C3"])
        self.assertTrue(result["profile"]["C4"])
        self.assertFalse(result["profile"]["C5"])

    def test_communication_removed_profile(self):
        result = run_capstone(make_capstone_case(0), "communication_removed")
        self.assertTrue(result["passed"], result)
        self.assertFalse(result["profile"]["C4"])
        self.assertTrue(result["profile"]["C1"])

    def test_gold_and_matched_solo_all_true(self):
        for condition in ("gold_checkpoints", "matched_solo", "planning_given"):
            result = run_capstone(make_capstone_case(0), condition)
            self.assertTrue(result["passed"], (condition, result))
            self.assertTrue(all(result["profile"].values()))


if __name__ == "__main__":
    unittest.main()
