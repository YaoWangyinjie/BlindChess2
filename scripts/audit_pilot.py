#!/usr/bin/env python3
"""Offline audit for all Phase 0.5 pilot cases and the Track C composed pilot.

No model calls. Exits nonzero if any implemented path fails its audit.
Covers:
- referee-side case audits for A1/A2/A3/B1/B2 and the C1-C5 composed capstone;
- public packets: every (condition, role) packet in the pilot matrix is
  rendered by blindchess2/public.py and checked for leakage (raw/terminal FEN,
  answers, plans, private labels, seeds, other roles' views).
The shared long-episode capstone generator is reported in
`pending_capabilities`; it is NOT audited because it does not exist yet.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.cases import make_all_pilot_cases
from blindchess2.audit import audit_cases, witness_bytes
from blindchess2.public import audit_public_packets


def main():
    cases = make_all_pilot_cases(a1_pairs=4, capstone=2)
    report = audit_cases(cases)
    with_events = [case for case in cases
                   if case.get("domain") in ("a1_context", "a2_event")]
    report["witness"] = [witness_bytes(case) for case in with_events[:2] + with_events[-1:]]
    packets = audit_public_packets(cases)
    report["public_packets"] = packets
    report["errors"] = report["errors"] + packets["errors"]
    report["passed"] = report["passed"] and packets["passed"]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
