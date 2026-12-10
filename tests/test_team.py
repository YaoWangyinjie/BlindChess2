import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.team import audit_b2, make_b2_cases, run_b2


class TeamTests(unittest.TestCase):
    def test_audit(self):
        for case in make_b2_cases():
            report = audit_b2(case)
            self.assertTrue(report["passed"], report["errors"])

    def test_peer_team_passes(self):
        for case in make_b2_cases():
            result = run_b2(case, "peer_team")
            self.assertTrue(result["team_pass"], result)
            self.assertTrue(result["consensus_correct"])
            self.assertGreater(result["communication_bytes"], 0)

    def test_matched_solo_and_review_pass(self):
        for condition in ("matched_solo", "repeated_review"):
            for case in make_b2_cases():
                result = run_b2(case, condition)
                self.assertTrue(result["team_pass"], (condition, result))

    def test_partitioned_no_comm_fails(self):
        for case in make_b2_cases():
            result = run_b2(case, "partitioned_no_comm")
            self.assertFalse(result["team_pass"])
            self.assertFalse(result["fact_passed"])

    def test_dropout_fails(self):
        for case in make_b2_cases():
            result = run_b2(case, "dropout")
            self.assertFalse(result["team_pass"])


if __name__ == "__main__":
    unittest.main()
