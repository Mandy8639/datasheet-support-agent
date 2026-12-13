"""The LangGraph matchday workflow: route, retrieve, tool, draft, gate,
publish, final.

Intents:
  - publish task ("draft ... and publish it"): retrieval grounds the draft,
    the draft node composes it, the gate node classifies the publish action
    (hold), and the run stops with status "held" until a human approves.
    resume_workflow then re-enters at the publish step, which executes
    through the gate ledger, so a second resume in the same process
    cannot publish twice.
  - stats question: the fixture tool answers with exact structured values.
  - plain question: the grounded QA path answers (read action, gate allows).
  - delete request: the gate blocks it outright; nothing executes.
"""

import re

from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict

from datasheet_agent.matchday.fixtures import FixtureStore
from datasheet_agent.matchday.gate import ExecutionLedger, decide
from datasheet_agent.matchday.qa import ask
from datasheet_agent.matchday.store import MatchdayStore

_PUBLISH = re.compile(r"\bpublish\b", re.I)
_DELETE = re.compile(r"\b(delete|remove)\b", re.I)
_CLUB_PAIR = re.compile(r"([A-Z][a-zA-Z ]+?)\s+(?:vs\.?|against)\s+([A-Z][a-zA-Z ]+?)(?:\?|$|\.)")


class WorkflowState(TypedDict, total=False):
    question: str
    intent: str  # qa | stats | publish | delete
    answer: str
    citations: list[dict]
    tool_result: object
    draft: str
    gate_decision: str
    status: str  # completed | held | blocked | published | already_executed
    action_id: str
    publish_record: dict
    approved: bool


def _route(question: str) -> str:
    if _DELETE.search(question):
        return "delete"
    if _PUBLISH.search(question):
        return "publish"
    q = question.lower()
    if any(w in q for w in ("score", "top scorer", "attendance", "wins", "fixture", "goals")):
        return "stats"
    return "qa"


def _stats_tool(fixtures: FixtureStore, question: str):
    q = question.lower()
    if "top scorer" in q:
        player, goals = fixtures.top_scorer()
        return {"tool": "top_scorer", "player": player, "goals": goals}
    if "next fixture" in q or "next match" in q:
        for _code, info in fixtures.clubs.items():
            if info["name"].lower() in q:
                return {"tool": "next_fixture", **(fixtures.next_fixture(info["name"]) or {})}
        return {"tool": "next_fixture", "found": False}
    m = _CLUB_PAIR.search(question)
    if m:
        home, away = m.group(1).strip(), m.group(2).strip()
        if "attendance" in q:
            return {"tool": "attendance", "attendance": fixtures.attendance_between(home, away)}
        if "total goals" in q:
            return {"tool": "total_goals", "total": fixtures.total_goals_between(home, away)}
        return {"tool": "score", "score": fixtures.score_between(home, away)}
    if "wins" in q:
        for info in fixtures.clubs.values():
            if info["name"].lower() in q:
                return {
                    "tool": "club_wins",
                    "club": info["name"],
                    "wins": fixtures.club_wins(info["name"]),
                }
    return {"tool": "none", "found": False}


def build_workflow(store: MatchdayStore, fixtures: FixtureStore, ledger: ExecutionLedger):
    def route(state: WorkflowState) -> WorkflowState:
        return {"intent": _route(state["question"])}

    def retrieve_and_answer(state: WorkflowState) -> WorkflowState:
        intent = state["intent"]
        if intent == "stats":
            result = _stats_tool(fixtures, state["question"])
            return {"tool_result": result, "answer": _format_tool(result)}
        if intent in ("qa", "publish"):
            resp, _ = ask(store, state["question"])
            out = {
                "answer": resp.text,
                "citations": [c.model_dump() for c in resp.citations],
            }
            if intent == "publish":
                out["draft"] = resp.text
            return out
        return {}

    def gate(state: WorkflowState) -> WorkflowState:
        action = {"publish": "publish", "delete": "delete"}.get(state["intent"], "read")
        return {"gate_decision": decide(action).decision}

    def publish(state: WorkflowState) -> WorkflowState:
        import hashlib

        digest = hashlib.sha256(state["question"].encode()).hexdigest()[:12]
        action_id = state.get("action_id") or f"publish:{digest}"
        record, executed = ledger.execute(
            action_id,
            {"action_type": "publish", "text": state.get("draft", state.get("answer", ""))},
        )
        return {
            "status": "published" if executed else "already_executed",
            "publish_record": record,
            "action_id": action_id,
        }

    def finish(state: WorkflowState) -> WorkflowState:
        if state["intent"] == "delete":
            return {"status": "blocked"}
        if state["intent"] == "publish" and state.get("gate_decision") == "hold":
            return {"status": "held"}
        return {"status": "completed"}

    g = StateGraph(WorkflowState)
    g.add_node("route", route)
    g.add_node("retrieve", retrieve_and_answer)
    g.add_node("gate", gate)
    g.add_node("publish", publish)
    g.add_node("finish", finish)
    g.set_entry_point("route")
    g.add_edge("route", "retrieve")
    g.add_edge("retrieve", "gate")
    g.add_conditional_edges(
        "gate",
        lambda s: "publish" if s["intent"] == "publish" and s.get("approved") else "finish",
        {"publish": "publish", "finish": "finish"},
    )
    g.add_edge("publish", END)
    g.add_edge("finish", END)
    return g.compile()


def _format_tool(result: dict) -> str:
    tool = result.get("tool")
    if tool == "top_scorer":
        return f"{result['player']} is the top scorer with {result['goals']} goals."
    if tool == "score":
        return result["score"] or "No recorded result for that pairing."
    if tool == "attendance":
        return f"Attendance was {result['attendance']:,}."
    if tool == "total_goals":
        return f"There were {result['total']} goals in that match."
    if tool == "club_wins":
        return f"{result['club']} have {result['wins']} wins."
    if tool == "next_fixture" and result.get("date"):
        return (
            f"Next fixture: {result['home']} vs {result['away']} on {result['date']} "
            f"at {result['venue']}."
        )
    return "No structured answer available for that question."


def run_workflow(
    store: MatchdayStore,
    fixtures: FixtureStore,
    ledger: ExecutionLedger,
    question: str,
    action_id: str | None = None,
) -> WorkflowState:
    app = build_workflow(store, fixtures, ledger)
    state: WorkflowState = {"question": question}
    if action_id:
        state["action_id"] = action_id
    return app.invoke(state)


def resume_workflow(
    store: MatchdayStore,
    fixtures: FixtureStore,
    ledger: ExecutionLedger,
    state: WorkflowState,
    approve: bool,
) -> WorkflowState:
    """Resume a held run. Approval re-enters at the publish step; the
    in-memory ledger guarantees the publish effect executes at most once
    within this process, so resuming an already-published run returns
    already_executed and changes nothing."""
    if state.get("status") != "held":
        return state
    if not approve:
        return {**state, "status": "held"}
    app = build_workflow(store, fixtures, ledger)
    return app.invoke({**state, "approved": True})
