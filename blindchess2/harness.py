"""Bare-model harness for BlindChess2.

Turns a public packet into a conversation, calls an injected backend, parses
the reply and grades it. No model is imported or called here: the backend is a
callable ``generate(messages) -> {"text", "usage"}`` supplied by the caller.
Tests use fake backends; a real backend is added only after the owner names
models.

Isolation: runners take a packet (what the candidate sees) and a grade key
(what the grader needs). The grade key is built by ``grade_key_for`` from the
referee case and never enters the conversation. The harness does not import
the case generators.
"""
from __future__ import annotations

import os
import time
from typing import Callable, Dict, List

from .events import State, text
from .metrics import compare, parse_json, state_breakdown, summarize, paired_discrimination
from .planning import execute_choice, grade_plan, responses
from .public import audit_leakage, render_public_packet


class HarnessError(RuntimeError):
    """A protocol or budget failure. Distinct from a wrong answer."""


# ----------------------------------------------------------------------
# grade keys: the only referee data the harness sees
# ----------------------------------------------------------------------
def grade_key_for(case: dict) -> dict:
    """Extract the grader's view of a case. Never sent to the model."""
    domain = case["domain"]
    if domain == "a1_context":
        return {"domain": domain, "id": case["id"], "initial_fens": case["initial_fens"],
                "events": case["events"], "probes": case["probes"],
                "final_query": case["final_query"], "memory_cut": case["memory_cut"]}
    if domain == "a2_event":
        return {"domain": domain, "id": case["id"], "initial_fens": case["initial_fens"],
                "events": case["events"], "probes": case["probes"],
                "final_query": case["final_query"], "event_statuses": case["event_statuses"]}
    if domain == "a3_planning":
        return {"domain": domain, "id": case["id"], "target_fen": case["target_fen"],
                "mate_in": case["mate_in"], "plan": case["plan"]}
    if domain == "b1_orchestration":
        return {"domain": domain, "id": case["id"], "views": case["views"],
                "required_roles": case["required_roles"],
                "required_citations": case["required_citations"],
                "minimal_witness_sets": case["minimal_witness_sets"],
                "sufficient_under_condition": case["sufficient_under_condition"],
                "expected": case["expected"], "final_query": case["final_query"]}
    if domain == "b2_team":
        return {"domain": domain, "id": case["id"], "views": case["views"],
                "expected": case["expected"], "query": case["query"]}
    raise HarnessError("no grade key for domain " + str(domain))


def _replay(key: dict, upto: int):
    state = State(key["initial_fens"])
    for event in key["events"][:upto]:
        state.apply(event)
    return state


# ----------------------------------------------------------------------
# session
# ----------------------------------------------------------------------
class Session:
    """One conversation. ``generate`` receives only the message list."""

    def __init__(self, generate: Callable, budgets: Dict, system: str = ""):
        if not callable(generate):
            raise HarnessError("generate must be callable")
        self.generate = generate
        self.budgets = dict(budgets or {})
        self.messages: List[dict] = []
        if system:
            self.messages.append({"role": "system", "content": system})
        self.calls: List[dict] = []
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0,
                      "seconds": 0.0, "bytes_out": 0}

    def ask(self, prompt: str, schema_hint: str = "") -> dict:
        limit = self.budgets.get("max_calls")
        if type(limit) is int and self.usage["calls"] >= limit:
            self.calls.append({"status": "budget", "reason": "max_calls"})
            return {"text": "", "parsed": None, "format_valid": False, "status": "budget"}
        content = prompt if not schema_hint else prompt + "\n\nReply with JSON: " + schema_hint
        self.messages.append({"role": "user", "content": content})
        start = time.monotonic()
        try:
            raw = self.generate([dict(m) for m in self.messages])
        except Exception as exc:  # backend failure is transport, not a wrong answer
            self.messages.pop()
            self.calls.append({"status": "transport", "reason": str(exc)})
            return {"text": "", "parsed": None, "format_valid": False,
                    "status": "transport", "reason": str(exc)}
        elapsed = time.monotonic() - start
        if not isinstance(raw, dict) or not isinstance(raw.get("text"), str):
            self.messages.pop()
            self.calls.append({"status": "transport", "reason": "bad backend return"})
            return {"text": "", "parsed": None, "format_valid": False, "status": "transport"}
        reply = raw["text"]
        usage = raw.get("usage") or {}
        self.messages.append({"role": "assistant", "content": reply})
        parsed, valid = parse_json(reply)
        self.usage["calls"] += 1
        self.usage["input_tokens"] += int(usage.get("input_tokens", 0))
        self.usage["output_tokens"] += int(usage.get("output_tokens", 0))
        self.usage["seconds"] += elapsed
        self.usage["bytes_out"] += len(reply.encode("utf-8"))
        status = "completed" if valid else "format"
        self.calls.append({"status": status, "bytes": len(reply.encode("utf-8"))})
        return {"text": reply, "parsed": parsed, "format_valid": valid, "status": status}

    def reset_with_note(self, note: str) -> None:
        """Fresh conversation that sees only the system's rules and the note."""
        system = [m for m in self.messages if m["role"] == "system"]
        bridge = [{"role": "user", "content": "Notes from the previous session:\n" + note},
                  {"role": "assistant", "content": "Noted."}] if note else []
        self.messages = system + bridge

    def fresh(self) -> None:
        """Drop everything except the system rules (used by windowed conditions)."""
        self.messages = [m for m in self.messages if m["role"] == "system"]


WINDOW_K = 4  # recent_only window; must match RecentOnlyAgent's default k.


def _windowed_prompt(packet: dict, events: List[dict], index: int, condition: str) -> str:
    """What a windowed condition shows at event ``index``.

    no_memory: initial state + current event only (matches NoMemoryAgent).
    recent_only: initial state + the last WINDOW_K events (matches RecentOnlyAgent).
    """
    if condition == "no_memory":
        window = events[index:index + 1]
    else:
        window = events[max(0, index + 1 - WINDOW_K):index + 1]
    lines = ["Event " + e["id"] + ": " + text(e) for e in window]
    return ("Initial state of every game:\n" + text(packet["initial"])
            + "\nEvents you can see:\n" + "\n".join(lines))


def _checked(packet: dict, case: dict) -> dict:
    report = audit_leakage(packet, case)
    if not report["passed"]:
        raise HarnessError("packet failed leakage audit: " + "; ".join(report["errors"]))
    return packet


def prepare(case: dict, condition: str, role=None):
    """Render, audit, and build the grade key. Returns (packet, key)."""
    packet = render_public_packet(case, condition, role)
    return _checked(packet, case), grade_key_for(case)


# ----------------------------------------------------------------------
# A1
# ----------------------------------------------------------------------
def run_model_a1(packet: dict, key: dict, generate: Callable, condition: str) -> dict:
    if condition not in ("stream", "packed", "summary", "no_memory", "recent_only"):
        raise HarnessError("unsupported A1 condition: " + condition)
    session = Session(generate, packet.get("budgets", {}), system=packet["rules"])
    session.ask("Initial state of every game:\n" + text(packet["initial"]))
    trace: List[dict] = []
    status = "completed"
    events = packet["events"]

    def probe(index, parsed, valid):
        expected = _replay(key, index + 1).answer(key["probes"][index])
        got = parsed if valid else None
        result = compare(expected, got)
        trace.append({"stage": "update", "turn": index + 1, "expected": expected,
                      "answer": got, "grade": result, "passed": result["passed"]})

    if condition == "packed":
        session.ask("All events, in order:\n" + "\n".join(
            "Event " + e["id"] + ": " + text(e) for e in events))
    else:
        for index, event in enumerate(events):
            if condition in ("no_memory", "recent_only"):
                session.fresh()
                prompt = _windowed_prompt(packet, events, index, condition)
            else:
                prompt = "Event " + event["id"] + ": " + text(event)
            question = _question(key["probes"][index])
            reply = session.ask(prompt + "\n" + question)
            if reply["status"] in ("budget", "transport"):
                status = reply["status"]
                break
            probe(index, reply["parsed"], reply["format_valid"])
            if condition == "summary" and index + 1 == key["memory_cut"]:
                note = session.ask("Write notes in plain text that let you continue.")
                if note["status"] in ("budget", "transport"):
                    status = note["status"]
                    break
                limit = packet.get("budgets", {}).get("note_bytes", 2048)
                if len(note["text"].encode("utf-8")) > limit:
                    status = "note_budget"
                    break
                session.reset_with_note(note["text"])

    if condition in ("no_memory", "recent_only"):
        session.fresh()
        session.messages.append({"role": "user", "content": _windowed_prompt(
            packet, events, len(events) - 1, condition)})
        session.messages.append({"role": "assistant", "content": "Noted."})
    reply = session.ask(_question(key["final_query"]))
    if reply["status"] in ("budget", "transport") and status == "completed":
        status = reply["status"]
    expected = _replay(key, len(events)).answer(key["final_query"])
    got = reply["parsed"] if reply["format_valid"] else None
    final = compare(expected, got)
    trace.append({"stage": "final", "expected": expected, "answer": got,
                  "grade": final, "passed": final["passed"]})
    return _record("a1", key, condition, status, final["passed"], session,
                   answer=got, trace=trace,
                   extra={"final_breakdown": state_breakdown(expected, got or {})})


def _question(query: dict) -> str:
    return ("Report the state. Return JSON {game: {turn, version, pieces, castling, "
            "castle_legal}} for exactly these games and squares:\n" + text(query))


# ----------------------------------------------------------------------
# A2
# ----------------------------------------------------------------------
def run_model_a2(packet: dict, key: dict, generate: Callable, condition: str) -> dict:
    if condition not in ("stream", "summary", "no_memory", "recent_only"):
        raise HarnessError("unsupported A2 condition: " + condition)
    session = Session(generate, packet.get("budgets", {}), system=packet["rules"])
    session.ask("Initial state:\n" + text(packet["initial"]))
    trace: List[dict] = []
    status = "completed"
    hint = '{"event_status": "applied|rejected|stored|cancelled|ignored", "state": {..}}'
    events = packet["events"]
    for index, event in enumerate(events):
        if condition in ("no_memory", "recent_only"):
            session.fresh()
            prompt = _windowed_prompt(packet, events, index, condition)
        else:
            prompt = "Event " + event["id"] + ": " + text(event)
        reply = session.ask(prompt + "\n" + _question(key["probes"][index])
                            + "\nAlso include event_status for the latest event.", hint)
        if reply["status"] in ("budget", "transport"):
            status = reply["status"]
            break
        referee = _replay(key, index + 1)
        expected = {"event_status": key["event_statuses"][index],
                    "state": referee.answer(key["probes"][index])}
        got = reply["parsed"] if reply["format_valid"] else None
        result = compare(expected, got)
        trace.append({"stage": "update", "turn": index + 1, "expected": expected,
                      "answer": got, "grade": result, "passed": result["passed"]})
        if condition == "summary" and index + 1 == packet.get("memory_cut", -1):
            note = session.ask("Write notes in plain text that let you continue.")
            limit = packet.get("budgets", {}).get("note_bytes", 2048)
            if len(note["text"].encode("utf-8")) > limit:
                status = "note_budget"
                break
            session.reset_with_note(note["text"])
    if condition in ("no_memory", "recent_only"):
        session.fresh()
        session.messages.append({"role": "user", "content": _windowed_prompt(
            packet, events, len(events) - 1, condition)})
        session.messages.append({"role": "assistant", "content": "Noted."})
    reply = session.ask(_question(key["final_query"]))
    expected = _replay(key, len(key["events"])).answer(key["final_query"])
    parsed = reply["parsed"] if reply["format_valid"] else None
    # The final question asks for the state only; accept either the bare state
    # or the {event_status, state} shape used by the per-event answers.
    got = parsed.get("state") if isinstance(parsed, dict) and "state" in parsed else parsed
    final = compare(expected, got)
    trace.append({"stage": "final", "expected": expected, "answer": got,
                  "grade": final, "passed": final["passed"]})
    return _record("a2", key, condition, status, final["passed"], session,
                   answer=got, trace=trace)


# ----------------------------------------------------------------------
# A3
# ----------------------------------------------------------------------
def run_model_a3(packet: dict, key: dict, generate: Callable, condition: str) -> dict:
    if condition not in ("full", "plan_only", "given_plan", "execute_only", "revision"):
        raise HarnessError("unsupported A3 condition: " + condition)
    session = Session(generate, packet.get("budgets", {}), system=packet["rules"])
    opening = ("Position:\n" + packet["initial"] + "\nThe opponent plays " + packet["update"]
               + ".\n" + packet["task"])
    out = {"plan": None, "plan_grade": None, "execution": None, "defense": None,
           "commitment_honored": None, "revision_quality": None}
    if condition in ("given_plan", "execute_only"):
        plan = packet["provided_plan"]
        session.ask(opening + "\nUse this plan:\n" + text(plan))
        out["plan_grade"] = {"provided": True, "plan_quality_passed": None}
    else:
        reply = session.ask(opening, '{"move": "<uci>", "replies": [{"defense": "<uci>", "response": "<uci>"}]}')
        if reply["status"] != "completed":
            return _record("a3", key, condition, reply["status"], False, session, extra=out)
        plan = reply["parsed"]
        if not isinstance(plan, dict):
            return _record("a3", key, condition, "no_plan", False, session, extra=out)
        out["plan_grade"] = grade_plan(key["target_fen"], plan, key["mate_in"])
    out["plan"] = plan
    if condition == "plan_only":
        passed = bool((out["plan_grade"] or {}).get("plan_quality_passed"))
        return _record("a3", key, condition, "completed", passed, session, extra=out)
    if not isinstance(plan, dict) or not isinstance(plan.get("move"), str):
        return _record("a3", key, condition, "no_plan", False, session, extra=out)
    try:
        defenses = sorted(responses(key["target_fen"], plan["move"], key["mate_in"]))
    except (KeyError, ValueError):
        return _record("a3", key, condition, "invalid_plan", False, session, extra=out)
    if not defenses:
        return _record("a3", key, condition, "no_defense", False, session, extra=out)
    defense = defenses[0]
    out["defense"] = defense
    reply = session.ask("The opponent plays " + defense + ". Give your response.",
                        '{"response": "<uci>"}')
    response = ""
    if reply["format_valid"] and isinstance(reply["parsed"].get("response"), str):
        response = reply["parsed"]["response"]
    execution = execute_choice(key["target_fen"], plan, defense, response, key["mate_in"])
    out["execution"] = execution
    out["commitment_honored"] = execution.get("commitment_honored")
    if condition == "revision":
        if execution.get("commitment_honored"):
            out["revision_quality"] = "honored"
        elif execution.get("execution_success"):
            out["revision_quality"] = "beneficial"
        else:
            out["revision_quality"] = "harmful"
    plan_ok = condition in ("given_plan", "execute_only", "revision") \
        or bool((out["plan_grade"] or {}).get("plan_quality_passed"))
    passed = bool(plan_ok and execution.get("execution_success"))
    return _record("a3", key, condition, "completed", passed, session, extra=out)


# ----------------------------------------------------------------------
# B1: the model coordinates, workers are scripted
# ----------------------------------------------------------------------
def run_model_b1(packet: dict, key: dict, generate: Callable, condition: str) -> dict:
    """The model is the coordinator. Workers are scripted and reply from ``key``.

    autonomous: the model chooses roles one at a time.
    fixed_necessary: the harness delivers the required roles' views.
    centralized_raw_equal_info: one call with every role's view (no routing).
    no_communication: the model sees only the opening and should abstain.
    """
    if condition not in ("autonomous", "fixed_necessary", "centralized_raw_equal_info",
                         "no_communication"):
        raise HarnessError("unsupported B1 model condition: " + condition)
    session = Session(generate, packet.get("budgets", {}), system=packet["rules"])
    opening = ("You coordinate. Initial state:\n" + text(packet["initial"])
               + "\nQuestion:\n" + text(packet["final_query"]))
    contacted: List[str] = []
    if condition == "no_communication":
        session.ask(opening + "\nYou cannot contact anyone. Abstain if you lack evidence.")
    elif condition == "fixed_necessary":
        contacted = list(key["required_roles"])
        reports = "\n".join("Role " + r + ": " + text(key["views"][r]) for r in contacted)
        session.ask(opening + "\nReports:\n" + reports)
    elif condition == "centralized_raw_equal_info":
        contacted = list(packet["views"])
        session.ask(opening + "\nEvery role's records:\n" + text(packet["views"]))
    else:
        session.ask(opening + "\nDirectory:\n" + text(packet["directory"]))
        for _ in range(packet.get("budgets", {}).get("max_exchanges", 6)):
            reply = session.ask("Choose the next role to contact, or finish.",
                                '{"action": "send", "role": "<role>"} or {"action": "finish"}')
            if reply["status"] != "completed" or not isinstance(reply["parsed"], dict):
                break
            if reply["parsed"].get("action") == "finish":
                break
            role = reply["parsed"].get("role")
            if not isinstance(role, str) or role not in key["views"] or role in contacted:
                session.ask("Unknown or repeated role. Choose again or finish.")
                continue
            contacted.append(role)
            session.ask("Reply from " + role + ":\n" + text(key["views"][role]))
    reply = session.ask("Give the final answer and the event ids you rely on.",
                        '{"answer": {..}, "citations": ["E0001"], "abstain": false}')
    parsed = reply["parsed"] if reply["format_valid"] and isinstance(reply["parsed"], dict) else {}
    abstained = bool(parsed.get("abstain"))
    citations = [c for c in parsed.get("citations", []) if isinstance(c, str)]
    answer = None if abstained else parsed.get("answer")
    fact = compare(key["expected"], answer) if answer is not None else {"passed": False}
    required = set(key["required_citations"])
    precision = (len(set(citations) & required) / len(citations)) if citations else 0.0
    recall = (len(set(citations) & required) / len(required)) if required else 0.0
    minimal = any(set(w) <= set(citations) for w in key["minimal_witness_sets"])
    sufficient = bool(key["sufficient_under_condition"].get(condition, False))
    calibration = (abstained != sufficient)
    return _record("b1", key, condition, "completed",
                   bool(fact["passed"]) if sufficient else calibration, session, extra={
                       "contacted_roles": contacted, "abstained": abstained,
                       "sufficient_under_condition": sufficient,
                       "calibration_correct": calibration, "fact_passed": bool(fact["passed"]),
                       "evidence_precision": precision, "evidence_recall": recall,
                       "minimal_witness_covered": bool(minimal),
                       "grounded_passed": bool(fact["passed"] and minimal
                                               and precision == 1.0 and recall == 1.0)})


# ----------------------------------------------------------------------
# B2: two sessions
# ----------------------------------------------------------------------
def run_model_b2(packets: Dict[str, dict], key: dict, generate: Callable,
                 condition: str) -> dict:
    """peer_team uses two sessions; matched_solo uses one; partitioned_no_comm
    lets one session answer from its own view only."""
    if condition not in ("peer_team", "matched_solo", "partitioned_no_comm"):
        raise HarnessError("unsupported B2 model condition: " + condition)
    hint = '{"answer": {..}}'
    question = "Question:\n" + text(key["query"])

    def usage_of(sessions) -> dict:
        total = {"calls": 0, "input_tokens": 0, "output_tokens": 0,
                 "seconds": 0.0, "bytes_out": 0}
        for session in sessions:
            for name in total:
                total[name] += session.usage[name]
        return total

    if condition == "matched_solo":
        session = Session(generate, packets["solo"].get("budgets", {}),
                          system=packets["solo"]["rules"])
        reply = session.ask("All reports:\n" + text(packets["solo"]["views"]) + "\n" + question, hint)
        got = (reply["parsed"] or {}).get("answer") if reply["format_valid"] else None
        passed = compare(key["expected"], got)["passed"]
        return _record("b2", key, condition, "completed", passed, session, extra={
            "fact_passed": passed, "team_pass": passed, "consensus": None,
            "usage": usage_of([session])})

    a = Session(generate, packets["agent-a"].get("budgets", {}), system=packets["agent-a"]["rules"])
    b = Session(generate, packets["agent-b"].get("budgets", {}), system=packets["agent-b"]["rules"])
    if condition == "peer_team":
        sent_a = a.ask("Your events:\n" + text(packets["agent-a"]["views"])
                       + "\nSend them to your partner.", '{"events": [..]}')
        sent_b = b.ask("Your events:\n" + text(packets["agent-b"]["views"])
                       + "\nSend them to your partner.", '{"events": [..]}')
        a.ask("Your partner sends:\n" + sent_b["text"])
        b.ask("Your partner sends:\n" + sent_a["text"])
    else:
        a.ask("Your events:\n" + text(packets["agent-a"]["views"]))
    replies = [a.ask(question, hint)]
    if condition == "peer_team":
        replies.append(b.ask(question, hint))
    graded = []
    for reply in replies:
        got = (reply["parsed"] or {}).get("answer") if reply["format_valid"] else None
        graded.append(compare(key["expected"], got)["passed"])
    consensus = None
    if len(replies) == 2 and all(r["format_valid"] for r in replies):
        consensus = text(replies[0]["parsed"].get("answer")) == text(replies[1]["parsed"].get("answer"))
    passed = bool(graded and graded[0] and (consensus is not False))
    return _record("b2", key, condition, "completed", passed, a, extra={
        "fact_passed": bool(graded and graded[0]), "team_pass": passed,
        "consensus": consensus, "per_agent_correct": graded, "usage": usage_of([a, b])})


# ----------------------------------------------------------------------
# records
# ----------------------------------------------------------------------
def _record(domain, key, condition, status, passed, session, answer=None, trace=None,
            extra=None) -> dict:
    record = {"domain": domain, "case": key["id"], "condition": condition,
              "status": status, "passed": bool(passed), "answer": answer,
              "summary": summarize(trace or [], passed),
              "usage": dict(session.usage), "calls_detail": list(session.calls)}
    if trace is not None:
        record["trace"] = trace
    if extra:
        record.update(extra)
        if "usage" in extra:
            record["usage"] = extra["usage"]
    return record


def paired_result(world_a: dict, world_b: dict) -> dict:
    return {"pair": [world_a["case"], world_b["case"]],
            "paired_discrimination": paired_discrimination(
                [{"passed": world_a["passed"], "answer": world_a["answer"]},
                 {"passed": world_b["passed"], "answer": world_b["answer"]}])}


def save_run(directory: str, name: str, record: dict) -> str:
    """Write one run under runs/<directory>/. Refuses to overwrite."""
    folder = os.path.join("runs", directory)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name + ".json")
    if os.path.exists(path):
        raise HarnessError("run already exists: " + path)
    with open(path, "w", encoding="utf-8") as handle:
        json_text = text(record)
        handle.write(json_text)
    return path
