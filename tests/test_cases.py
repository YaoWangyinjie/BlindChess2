import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.cases import (
    PILOT_DOMAINS, make_a1_pairs, make_a2_case, make_a3_cases,
    make_all_pilot_cases, make_b1_case, make_b2_case,
)
from blindchess2.audit import audit_cases, audit_a2, audit_a3, terminal_state
from blindchess2.events import text


class CaseTests(unittest.TestCase):
    def test_a1_pairs_audit(self):
        cases = make_a1_pairs(2)
        report = audit_cases(cases)
        self.assertTrue(report["passed"], report["errors"])
        self.assertEqual(len(report["a1"]["pairs"]), 2)

    def test_a1_pair_truth_differs(self):
        a, b = make_a1_pairs(1)
        sa, sb = terminal_state(a), terminal_state(b)
        self.assertEqual(
            {g: sa.boards[g].board_fen() for g in a["initial_fens"]},
            {g: sb.boards[g].board_fen() for g in b["initial_fens"]},
        )
        self.assertNotEqual(text(sa.answer(a["final_query"])), text(sb.answer(b["final_query"])))

    def test_a2_audit(self):
        case = make_a2_case()
        report = audit_a2(case)
        self.assertTrue(report["passed"], report["errors"])
        self.assertIn("rejected", report["statuses"])
        self.assertIn("applied", report["statuses"])

    def test_a3_audit(self):
        for case in make_a3_cases():
            report = audit_a3(case)
            self.assertTrue(report["passed"], report["errors"])
            self.assertTrue(report["winning_first_moves"])
            self.assertGreaterEqual(report["defenses"], 1)

    def test_single_entry_point_covers_every_domain(self):
        cases = make_all_pilot_cases(a1_pairs=2, capstone=1)
        domains = {case["domain"] for case in cases}
        self.assertEqual(domains, set(PILOT_DOMAINS))
        report = audit_cases(cases)
        self.assertTrue(report["passed"], report["errors"])

    def test_b1_b2_wrappers_are_not_stubs(self):
        self.assertEqual(make_b1_case()["domain"], "b1_orchestration")
        self.assertEqual(make_b2_case(0)["domain"], "b2_team")

    def test_five_blocks_without_capstone(self):
        domains = {case["domain"] for case in make_all_pilot_cases(a1_pairs=1, capstone=0)}
        self.assertNotIn("c3_capstone", domains)
        self.assertEqual(len(domains), 5)


if __name__ == "__main__":
    unittest.main()
