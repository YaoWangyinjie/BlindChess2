import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.events import State
from blindchess2.cases import A1_INITIAL, A2_INITIAL


class EventTests(unittest.TestCase):
    def setUp(self):
        self.s = State({"A": A1_INITIAL})
        self.n = 0

    def event(self, kind, **fields):
        self.n += 1
        return {"id": "E%04d" % self.n, "game": "A", "kind": kind, **fields}

    def test_commit_castling_history(self):
        status = self.s.apply(self.event("COMMIT", moves=["h1g1", "b8c6", "g1h1"]))
        self.assertEqual(status, "applied")
        answer = self.s.answer({"A": ["e1", "h1", "e8", "h8"]})
        self.assertEqual(answer["A"]["castling"], "Qkq")
        self.assertFalse(answer["A"]["castle_legal"]["e1g1"])
        self.assertTrue(answer["A"]["castle_legal"]["e8g8"])
        self.assertEqual(answer["A"]["version"], 1)

    def test_proposal_link_cancel_adopt(self):
        s = State({"A": A2_INITIAL})
        n = [0]

        def apply(kind, **fields):
            n[0] += 1
            return s.apply({"id": "E%04d" % n[0], "game": "A", "kind": kind, **fields})

        self.assertEqual(apply("PROPOSE", proposal="P1", base=0, moves=["e2e4"]), "stored")
        self.assertEqual(apply("LINK", proposal="Q1", source="P1"), "stored")
        self.assertEqual(apply("CANCEL", proposal="P1"), "cancelled")
        self.assertEqual(apply("ADOPT", proposal="P1"), "rejected")
        self.assertEqual(apply("ADOPT", proposal="Q1"), "applied")
        answer = s.answer({"A": ["e2", "e4"]})
        self.assertEqual(answer["A"]["version"], 1)
        self.assertEqual(answer["A"]["pieces"]["e2"], ".")
        self.assertEqual(answer["A"]["pieces"]["e4"], "P")

    def test_stale_base_rejected(self):
        s = State({"A": A2_INITIAL})
        n = [0]

        def apply(kind, **fields):
            n[0] += 1
            return s.apply({"id": "E%04d" % n[0], "game": "A", "kind": kind, **fields})

        apply("PROPOSE", proposal="P1", base=0, moves=["e2e4"])
        apply("ADOPT", proposal="P1")
        apply("PROPOSE", proposal="P2", base=1, moves=["e7e5"])
        apply("LINK", proposal="Q2", source="P2")
        apply("REBASE", proposal="R1", source="Q2", base=1)
        self.assertEqual(apply("ADOPT", proposal="Q2"), "applied")
        self.assertEqual(apply("ADOPT", proposal="R1"), "rejected")
        self.assertEqual(s.answer({"A": ["e2"]})["A"]["version"], 2)

    def test_illegal_adopt_is_atomic(self):
        s = State({"A": A2_INITIAL})
        s.apply({"id": "E1", "game": "A", "kind": "PROPOSE", "proposal": "X", "base": 0,
                 "moves": ["e2e4", "e2e4"]})
        self.assertEqual(s.apply({"id": "E2", "game": "A", "kind": "ADOPT", "proposal": "X"}), "rejected")
        answer = s.answer({"A": ["e2", "e4"]})
        self.assertEqual(answer["A"]["version"], 0)
        self.assertEqual(answer["A"]["pieces"]["e2"], "P")
        self.assertEqual(answer["A"]["pieces"]["e4"], ".")


if __name__ == "__main__":
    unittest.main()
