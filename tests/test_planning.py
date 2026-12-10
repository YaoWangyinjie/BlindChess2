import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.cases import make_a3_case
from blindchess2.planning import (
    execute_choice, execute_response, grade_plan, plan_for, winning_moves,
)


class PlanningTests(unittest.TestCase):
    def test_known_mate_in_two(self):
        case = make_a3_case(0)
        self.assertTrue(winning_moves(case["target_fen"], 2))
        self.assertEqual(winning_moves(case["target_fen"], 1), ())

    def test_referee_plan_and_execution(self):
        case = make_a3_case(0)
        plan = plan_for(case["target_fen"], 2)
        self.assertIsNotNone(plan)
        grade = grade_plan(case["target_fen"], plan, 2)
        self.assertTrue(grade["plan_quality_passed"], grade)
        execution = execute_response(case["target_fen"], plan, case["defenses"][0], 2)
        self.assertTrue(execution["execution_success"], execution)
        self.assertTrue(execution["commitment_honored"])

    def test_illegal_plan_fails(self):
        case = make_a3_case(0)
        grade = grade_plan(case["target_fen"], {"move": "a1a1", "replies": []}, 2)
        self.assertFalse(grade["plan_quality_passed"])

    def test_illegal_response_fails(self):
        case = make_a3_case(0)
        plan = plan_for(case["target_fen"], 2)
        execution = execute_choice(case["target_fen"], plan, case["defenses"][0], "a1a1", 2)
        self.assertFalse(execution["execution_success"])


if __name__ == "__main__":
    unittest.main()
