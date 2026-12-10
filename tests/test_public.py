import sys
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.cases import make_a1_case, make_a2_case, make_a3_case, make_all_pilot_cases
from blindchess2.cooperation import make_b1_case
from blindchess2.team import make_b2_case
from blindchess2.capstone import make_capstone_case
from blindchess2.events import text
from blindchess2.public import (
    audit_leakage, audit_public_packets, packet_matrix, render_public_packet,
)


class RenderTests(unittest.TestCase):
    def test_a1_packet_has_text_state_not_fen(self):
        case = make_a1_case(0, 0)
        packet = render_public_packet(case, "stream")
        blob = text(packet)
        for fen in case["initial_fens"].values():
            self.assertNotIn(fen, blob)
        self.assertIn("Every unlisted square is empty", blob)
        self.assertNotIn("memory_cut", packet)
        self.assertIn("memory_cut", render_public_packet(case, "summary"))

    def test_a3_plan_only_in_given_plan_conditions(self):
        case = make_a3_case(0)
        self.assertNotIn("provided_plan", render_public_packet(case, "full"))
        self.assertNotIn("provided_plan", render_public_packet(case, "plan_only"))
        self.assertEqual(render_public_packet(case, "given_plan")["provided_plan"], case["plan"])

    def test_b1_coordinator_sees_directory_not_views(self):
        case = make_b1_case()
        packet = render_public_packet(case, "autonomous")
        self.assertEqual(packet["role"], "coordinator")
        self.assertIn("directory", packet)
        self.assertNotIn("views", packet)

    def test_b1_no_communication_has_neither(self):
        packet = render_public_packet(make_b1_case(), "no_communication")
        self.assertNotIn("directory", packet)
        self.assertNotIn("views", packet)

    def test_b1_worker_sees_only_own_view_and_no_query(self):
        case = make_b1_case()
        packet = render_public_packet(case, "autonomous", role="archive-1")
        self.assertEqual(set(packet["views"]), {"archive-1"})
        self.assertNotIn("final_query", packet)

    def test_b2_peer_needs_role_and_sees_own_view(self):
        case = make_b2_case(0)
        with self.assertRaises(ValueError):
            render_public_packet(case, "peer_team")
        a = render_public_packet(case, "peer_team", role="agent-a")
        self.assertEqual(set(a["views"]), {"agent-a"})
        solo = render_public_packet(case, "matched_solo")
        self.assertEqual(set(solo["views"]), {"agent-a", "agent-b"})

    def test_unknown_condition_rejected(self):
        with self.assertRaises(ValueError):
            render_public_packet(make_a1_case(0, 0), "gold_state")


class LeakageTests(unittest.TestCase):
    def test_whole_pilot_matrix_is_clean(self):
        report = audit_public_packets(make_all_pilot_cases(a1_pairs=2, capstone=1))
        self.assertTrue(report["passed"], report["errors"])
        self.assertGreater(report["packets"], 50)

    def test_detects_injected_answer(self):
        case = make_b1_case()
        packet = render_public_packet(case, "autonomous")
        packet["hint"] = case["expected"]
        report = audit_leakage(packet, case)
        self.assertFalse(report["passed"])

    def test_detects_forbidden_nested_key(self):
        case = make_a3_case(1)
        packet = render_public_packet(case, "full")
        packet["budgets"]["plan"] = "x"
        self.assertFalse(audit_leakage(packet, case)["passed"])

    def test_detects_raw_fen(self):
        case = make_a1_case(0, 0)
        packet = render_public_packet(case, "stream")
        packet["rules"] += " " + list(case["initial_fens"].values())[0]
        self.assertFalse(audit_leakage(packet, case)["passed"])

    def test_detects_terminal_state(self):
        case = make_a2_case()
        packet = render_public_packet(case, "stream")
        from blindchess2.events import State
        state = State(case["initial_fens"])
        for event in case["events"]:
            state.apply(event)
        packet["rules"] += " " + state.boards["A"].fen()
        self.assertFalse(audit_leakage(packet, case)["passed"])

    def test_detects_a3_target_position(self):
        case = make_a3_case(2)
        packet = render_public_packet(case, "full")
        packet["rules"] += " " + case["target_fen"].split()[0]
        self.assertFalse(audit_leakage(packet, case)["passed"])

    def test_detects_plan_in_full_condition(self):
        case = make_a3_case(0)
        packet = render_public_packet(case, "full")
        packet["provided_plan"] = deepcopy(case["plan"])
        self.assertFalse(audit_leakage(packet, case)["passed"])

    def test_detects_cross_role_view(self):
        case = make_b2_case(1)
        packet = render_public_packet(case, "peer_team", role="agent-a")
        packet["views"]["agent-b"] = deepcopy(case["views"]["agent-b"])
        self.assertFalse(audit_leakage(packet, case)["passed"])

    def test_detects_worker_with_query(self):
        case = make_b1_case()
        packet = render_public_packet(case, "autonomous", role="registry-2")
        packet["final_query"] = deepcopy(case["final_query"])
        self.assertFalse(audit_leakage(packet, case)["passed"])

    def test_capstone_recurses_into_checkpoints(self):
        case = make_capstone_case(0)
        packet = render_public_packet(case, "integration_full")
        self.assertEqual(set(packet["checkpoints"]), {"C1", "C2", "C3", "C4"})
        self.assertTrue(audit_leakage(packet, case)["passed"])
        packet["checkpoints"]["C4"]["hint"] = case["cases"]["C4"]["expected"]
        self.assertFalse(audit_leakage(packet, case)["passed"])

    def test_matrix_covers_every_domain(self):
        for case in make_all_pilot_cases(a1_pairs=1, capstone=1):
            self.assertTrue(packet_matrix(case), case["domain"])


if __name__ == "__main__":
    unittest.main()
