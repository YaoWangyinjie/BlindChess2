import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.metrics import compare, state_breakdown, paired_discrimination


class MetricTests(unittest.TestCase):
    def test_exact_type_and_value(self):
        self.assertTrue(compare({"a": True}, {"a": True})["passed"])
        self.assertFalse(compare({"a": True}, {"a": 1})["passed"])
        self.assertFalse(compare({"a": {"b": 1}}, {"a": {}})["passed"])

    def test_state_breakdown(self):
        expected = {"A": {
            "turn": "white", "version": 0,
            "pieces": {"a1": "R", "a2": ".", "h1": "R", "h2": "."},
            "castling": "KQ", "castle_legal": {"e1g1": True, "e8g8": False},
        }}
        got = {"A": {
            "turn": "white", "version": 0,
            "pieces": {"a1": "R", "a2": ".", "h1": ".", "h2": "."},
            "castling": "KQ", "castle_legal": {"e1g1": False, "e8g8": False},
        }}
        row = state_breakdown(expected, got)["A"]
        self.assertFalse(row["exact"])
        self.assertEqual(row["occupied_total"], 2)
        self.assertEqual(row["occupied_correct"], 1)
        self.assertEqual(row["empty_total"], 2)
        self.assertEqual(row["empty_correct"], 2)
        self.assertTrue(row["rights_correct"])
        self.assertTrue(row["turn_correct"])
        self.assertTrue(row["version_correct"])

    def test_paired_discrimination(self):
        a = {"passed": True, "answer": {"A": {"castling": "Qkq"}}}
        b = {"passed": True, "answer": {"A": {"castling": "Kkq"}}}
        self.assertTrue(paired_discrimination([a, b]))
        self.assertFalse(paired_discrimination([a, a]))
        a_bad = {"passed": False, "answer": {"A": {"castling": "Qkq"}}}
        self.assertFalse(paired_discrimination([a_bad, b]))


if __name__ == "__main__":
    unittest.main()
