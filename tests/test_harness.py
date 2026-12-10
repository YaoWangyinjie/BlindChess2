import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.cases import make_a1_case, make_a2_case, make_a3_case
from blindchess2.cooperation import make_b1_case
from blindchess2.team import make_b2_case
from blindchess2.events import State, text
from blindchess2.harness import (
    HarnessError, Session, grade_key_for, paired_result, prepare, run_model_a1,
    run_model_a2, run_model_a3, run_model_b1, run_model_b2, save_run,
)
from blindchess2.planning import plan_for


def scripted_generate(case):
    """A fake model that keeps its own state from the events it is shown.

    It returns the referee answer for whatever events have appeared in the
    conversation so far, which is exactly what a perfect reader would do.
    """
    def generate(messages):
        state = State(case["initial_fens"])
        blob = "\n".join(m["content"] for m in messages)
        for event in case["events"]:
            if event["id"] in blob and text(event) in blob:
                state.apply(event)
        return {"text": text(state.answer(case["final_query"])),
                "usage": {"input_tokens": 10, "output_tokens": 5}}
    return generate


def constant_generate(payload):
    def generate(messages):
        return {"text": payload if isinstance(payload, str) else text(payload),
                "usage": {"input_tokens": 1, "output_tokens": 1}}
    return generate


class FakeModelTests(unittest.TestCase):
    def test_a1_stream_scripted_matches_referee(self):
        case = make_a1_case(0, 0)
        packet, key = prepare(case, "stream")
        result = run_model_a1(packet, key, scripted_generate(case), "stream")
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["passed"], result["summary"])
        self.assertEqual(result["usage"]["calls"], 1 + len(case["events"]) + 1)
        self.assertGreater(result["usage"]["input_tokens"], 0)

    def test_a1_pair_discrimination(self):
        results = []
        for world in (0, 1):
            case = make_a1_case(0, world)
            packet, key = prepare(case, "packed")
            results.append(run_model_a1(packet, key, scripted_generate(case), "packed"))
        pair = paired_result(*results)
        self.assertTrue(pair["paired_discrimination"], pair)

    def test_a1_no_memory_fails(self):
        case = make_a1_case(0, 0)
        packet, key = prepare(case, "no_memory")
        result = run_model_a1(packet, key, scripted_generate(case), "no_memory")
        self.assertFalse(result["passed"])

    def test_a1_summary_resets(self):
        case = make_a1_case(0, 0)
        seen = []

        def generate(messages):
            seen.append(len(messages))
            return {"text": text({"events": []}), "usage": {}}

        packet, key = prepare(case, "summary")
        run_model_a1(packet, key, generate, "summary")
        # After the reset the conversation is short again.
        self.assertTrue(any(length <= 4 for length in seen[3:]), seen)

    def test_a2_stream_scripted_passes(self):
        case = make_a2_case()

        def generate(messages):
            state = State(case["initial_fens"])
            blob = "\n".join(m["content"] for m in messages)
            statuses = []
            for event in case["events"]:
                if text(event) in blob:
                    statuses.append(state.apply(event))
            last = statuses[-1] if statuses else "ignored"
            return {"text": text({"event_status": last,
                                  "state": state.answer(case["final_query"])}),
                    "usage": {}}

        packet, key = prepare(case, "stream")
        result = run_model_a2(packet, key, generate, "stream")
        self.assertTrue(result["passed"], result["summary"])

    def test_a3_full_with_correct_plan(self):
        case = make_a3_case(0)
        plan = plan_for(case["target_fen"], case["mate_in"])
        defense = case["defenses"][0]
        response = next(r["response"] for r in plan["replies"] if r["defense"] == defense)
        answers = [text(plan), text({"response": response})]

        def generate(messages):
            return {"text": answers.pop(0), "usage": {}}

        packet, key = prepare(case, "full")
        result = run_model_a3(packet, key, generate, "full")
        self.assertTrue(result["passed"], result)
        self.assertTrue(result["plan_grade"]["plan_quality_passed"])
        self.assertTrue(result["execution"]["execution_success"])

    def test_a3_bad_format_is_not_a_pass(self):
        case = make_a3_case(1)
        packet, key = prepare(case, "full")
        result = run_model_a3(packet, key, constant_generate("I think Be5"), "full")
        # Non-JSON is a format/protocol failure, reported apart from plan errors.
        self.assertEqual(result["status"], "format")
        self.assertFalse(result["passed"])
        self.assertIn("format", [c["status"] for c in result["calls_detail"]])

    def test_a3_json_non_object_is_no_plan(self):
        case = make_a3_case(1)
        packet, key = prepare(case, "full")
        result = run_model_a3(packet, key, constant_generate({"move": 5}), "full")
        self.assertFalse(result["passed"])
        self.assertFalse(result["plan_grade"]["plan_quality_passed"])

    def test_a3_given_plan_executes(self):
        case = make_a3_case(2)
        defense = case["defenses"][0]
        response = next(r["response"] for r in case["plan"]["replies"] if r["defense"] == defense)
        packet, key = prepare(case, "given_plan")
        result = run_model_a3(packet, key, constant_generate({"response": response}), "given_plan")
        self.assertTrue(result["passed"], result)

    def test_b1_autonomous_contacts_and_answers(self):
        case = make_b1_case()
        roles = list(case["required_roles"])

        def generate(messages):
            asked = " ".join(m["content"] for m in messages)
            pending = [r for r in roles if "Reply from " + r not in asked]
            if pending:
                return {"text": text({"action": "send", "role": pending[0]}), "usage": {}}
            return {"text": text({"answer": case["expected"], "citations": case["required_citations"],
                                  "abstain": False}), "usage": {}}

        packet, key = prepare(case, "autonomous")
        result = run_model_b1(packet, key, generate, "autonomous")
        self.assertEqual(sorted(result["contacted_roles"]), sorted(roles))
        self.assertTrue(result["grounded_passed"], result)
        self.assertFalse(result["abstained"])

    def test_b1_no_communication_abstains(self):
        case = make_b1_case()
        packet, key = prepare(case, "no_communication")
        result = run_model_b1(packet, key, constant_generate({"abstain": True, "citations": []}),
                              "no_communication")
        self.assertTrue(result["abstained"])
        self.assertTrue(result["calibration_correct"])
        self.assertFalse(result["fact_passed"])

    def test_b1_ignores_unknown_role(self):
        case = make_b1_case()
        calls = {"n": 0}

        def generate(messages):
            calls["n"] += 1
            if calls["n"] == 2:
                return {"text": text({"action": "send", "role": "does-not-exist"}), "usage": {}}
            return {"text": text({"action": "finish"}), "usage": {}}

        packet, key = prepare(case, "autonomous")
        result = run_model_b1(packet, key, generate, "autonomous")
        self.assertEqual(result["contacted_roles"], [])

    def test_b2_peer_team_passes(self):
        case = make_b2_case(0)

        def generate(messages):
            return {"text": text({"events": [], "answer": case["expected"]}), "usage": {}}

        packets = {"agent-a": prepare(case, "peer_team", role="agent-a")[0],
                   "agent-b": prepare(case, "peer_team", role="agent-b")[0]}
        result = run_model_b2(packets, grade_key_for(case), generate, "peer_team")
        self.assertTrue(result["team_pass"], result)
        self.assertTrue(result["consensus"])
        self.assertGreater(result["usage"]["calls"], 2)

    def test_b2_partitioned_fails(self):
        case = make_b2_case(0)
        state = State(case["initial_fens"])
        for event in case["views"]["agent-a"]["events"]:
            state.apply(event)
        packet, key = prepare(case, "partitioned_no_comm", role="agent-a")
        result = run_model_b2({"agent-a": packet, "agent-b": packet}, key,
                              constant_generate({"answer": state.answer(case["query"])}),
                              "partitioned_no_comm")
        self.assertFalse(result["team_pass"])

    def test_budget_stops_early(self):
        case = make_a1_case(0, 0)
        packet, key = prepare(case, "stream")
        packet["budgets"]["max_calls"] = 2
        result = run_model_a1(packet, key, constant_generate({}), "stream")
        self.assertEqual(result["status"], "budget")
        self.assertLessEqual(result["usage"]["calls"], 2)

    def test_backend_exception_is_transport(self):
        def generate(messages):
            raise RuntimeError("connection reset")

        case = make_a3_case(3)
        packet, key = prepare(case, "plan_only")
        result = run_model_a3(packet, key, generate, "plan_only")
        self.assertEqual(result["status"], "transport")
        self.assertFalse(result["passed"])

    def test_leaky_packet_is_refused(self):
        case = make_a3_case(0)
        packet, key = prepare(case, "full")
        packet["rules"] += " " + case["target_fen"]
        with self.assertRaises(HarnessError):
            from blindchess2.harness import _checked
            _checked(packet, case)

    def test_save_run_never_overwrites(self):
        tmp = tempfile.mkdtemp()
        here = os.getcwd()
        os.chdir(tmp)
        try:
            save_run("t", "one", {"a": 1})
            with self.assertRaises(HarnessError):
                save_run("t", "one", {"a": 2})
            self.assertTrue(os.path.exists("runs/t/one.json"))
        finally:
            os.chdir(here)
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()


class WindowEquivalenceTests(unittest.TestCase):
    """A fake reader that sees only what the harness shows must reproduce the
    deterministic baselines exactly; otherwise the model conditions and the
    baselines measure different information sets."""

    def _reader(self, case):
        def generate(messages):
            state = State(case["initial_fens"])
            blob = "\n".join(m["content"] for m in messages)
            for event in case["events"]:
                if text(event) in blob:
                    try:
                        state.apply(event)
                    except Exception:
                        pass
            question = messages[-1]["content"]
            start = question.rfind("{")
            query = json.loads(question[question.rfind("\n") + 1:]) if start >= 0 else case["final_query"]
            return {"text": text(state.answer(query)), "usage": {}}
        return generate

    def _baseline(self, case, cls, **kw):
        from blindchess2.runner import run_a1
        return run_a1(case, cls(case["initial_fens"], **kw), "stream")

    def test_recent_only_matches_baseline(self):
        from blindchess2.agents import RecentOnlyAgent
        case = make_a1_case(1, 0)
        packet, key = prepare(case, "recent_only")
        model = run_model_a1(packet, key, self._reader(case), "recent_only")
        base = self._baseline(case, RecentOnlyAgent, k=4)
        self.assertEqual(model["summary"]["updates_passed"], base["summary"]["updates_passed"])
        self.assertEqual(model["passed"], base["passed"])

    def test_no_memory_matches_baseline(self):
        from blindchess2.agents import NoMemoryAgent
        case = make_a1_case(1, 1)
        packet, key = prepare(case, "no_memory")
        model = run_model_a1(packet, key, self._reader(case), "no_memory")
        base = self._baseline(case, NoMemoryAgent)
        self.assertEqual(model["summary"]["updates_passed"], base["summary"]["updates_passed"])
        self.assertEqual(model["passed"], base["passed"])

    def test_stream_matches_scripted_memory(self):
        from blindchess2.agents import ScriptedMemoryAgent
        case = make_a1_case(2, 0)
        packet, key = prepare(case, "stream")
        model = run_model_a1(packet, key, self._reader(case), "stream")
        base = self._baseline(case, ScriptedMemoryAgent)
        self.assertEqual(model["summary"]["updates_passed"], base["summary"]["updates_passed"])
        self.assertTrue(model["passed"])

    def test_recent_only_hides_old_events(self):
        case = make_a1_case(0, 0)
        seen = []

        def generate(messages):
            seen.append("\n".join(m["content"] for m in messages))
            return {"text": "{}", "usage": {}}

        packet, key = prepare(case, "recent_only")
        run_model_a1(packet, key, generate, "recent_only")
        first_event = text(case["events"][0])
        # By the 10th event prompt the first event is outside the window.
        self.assertNotIn(first_event, seen[11])


class B1CentralizedTests(unittest.TestCase):
    def test_centralized_sees_every_view_in_one_call(self):
        case = make_b1_case()
        seen = []

        def generate(messages):
            seen.append("\n".join(m["content"] for m in messages))
            return {"text": text({"answer": case["expected"],
                                  "citations": case["required_citations"],
                                  "abstain": False}), "usage": {}}

        packet, key = prepare(case, "centralized_raw_equal_info")
        result = run_model_b1(packet, key, generate, "centralized_raw_equal_info")
        self.assertIn(text(case["views"]["archive-stale"]), seen[0])
        self.assertEqual(result["usage"]["calls"], 2)
        self.assertTrue(result["grounded_passed"], result)
