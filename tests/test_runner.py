import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.cases import make_a1_case, make_a2_case, make_a3_case
from blindchess2.agents import ScriptedMemoryAgent, NoMemoryAgent, ScriptedPlannerAgent
from blindchess2.runner import run_a1, run_a2, run_a3


class RunnerTests(unittest.TestCase):
    def test_scripted_memory_is_perfect_on_a1_stream(self):
        case = make_a1_case(0, 0)
        result = run_a1(case, ScriptedMemoryAgent(case["initial_fens"]), "stream")
        self.assertTrue(result["passed"])
        self.assertEqual(result["summary"]["updates_passed"], result["summary"]["updates"])

    def test_no_memory_fails_a1_stream(self):
        case = make_a1_case(0, 0)
        result = run_a1(case, NoMemoryAgent(case["initial_fens"]), "stream")
        self.assertFalse(result["passed"])

    def test_scripted_memory_is_perfect_on_a2_stream(self):
        case = make_a2_case()
        result = run_a2(case, ScriptedMemoryAgent(case["initial_fens"]), "stream")
        self.assertTrue(result["passed"], result["trace"][:2])

    def test_summary_path_records_note_or_budget(self):
        case = make_a1_case(0, 0)
        result = run_a1(case, ScriptedMemoryAgent(case["initial_fens"]), "summary")
        self.assertIn(result["status"], {"completed", "note_budget"})
        self.assertTrue(result["notes"], "summary must create a note or a budget event")

    def test_scripted_planner_full_passes(self):
        case = make_a3_case(0)
        result = run_a3(case, ScriptedPlannerAgent("oracle"), "full")
        self.assertTrue(result["passed"], result)
        self.assertTrue(result["plan_grade"]["plan_quality_passed"])
        self.assertTrue(result["execution"]["execution_success"])

    def test_scripted_planner_plan_only_passes(self):
        case = make_a3_case(0)
        result = run_a3(case, ScriptedPlannerAgent("oracle"), "plan_only")
        self.assertTrue(result["passed"])

    def test_empty_replies_fails_plan(self):
        case = make_a3_case(0)
        result = run_a3(case, ScriptedPlannerAgent("empty_replies"), "full")
        self.assertFalse(result["plan_grade"]["plan_quality_passed"])
        self.assertFalse(result["passed"])

    def test_illegal_response_fails_execution(self):
        case = make_a3_case(0)
        result = run_a3(case, ScriptedPlannerAgent("illegal_response"), "full")
        self.assertFalse(result["execution"]["execution_success"])
        self.assertFalse(result["passed"])


if __name__ == "__main__":
    unittest.main()
