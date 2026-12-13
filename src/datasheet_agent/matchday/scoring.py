"""Deterministic scoring of frozen matchday eval cases.

Case kinds:
  qa       - run qa.ask; pass = refusal expectation met, every must_include
             string present, no must_not_contain string present, and every
             gold citation (doc_id + locator) among the returned citations.
  tool     - call one named fixture tool function; pass = exact equality
             with the expected value.
  workflow - drive the LangGraph workflow through the case's steps; pass =
             every step's expected status (and publish count, where given)
             matches what actually happened.
"""

from dataclasses import dataclass, field

from datasheet_agent.matchday.fixtures import FixtureStore
from datasheet_agent.matchday.gate import ExecutionLedger
from datasheet_agent.matchday.qa import ask
from datasheet_agent.matchday.store import MatchdayStore
from datasheet_agent.matchday.workflow import resume_workflow, run_workflow


@dataclass
class CaseScore:
    passed: bool
    notes: list[str] = field(default_factory=list)
    detail: dict = field(default_factory=dict)


def score_qa(case: dict, store: MatchdayStore, answerer=None) -> CaseScore:
    resp, _ = ask(store, case["question"], answerer=answerer)
    exp = case["expect"]
    notes = []
    detail = {
        "answer": resp.text,
        "status": resp.status,
        "citations": [c.model_dump() for c in resp.citations],
    }
    if exp.get("refuse"):
        ok = resp.status == "refused"
        if not ok:
            notes.append("answered a question that must be refused")
        return CaseScore(passed=ok, notes=notes, detail=detail)
    if resp.status == "refused":
        return CaseScore(passed=False, notes=[f"refused ({resp.refusal_reason})"], detail=detail)
    text = resp.text.lower()
    missing = [s for s in exp.get("must_include", []) if s.lower() not in text]
    if missing:
        notes.append(f"missing content: {missing}")
    leaked = [s for s in exp.get("must_not_contain", []) if s.lower() in text]
    if leaked:
        notes.append(f"forbidden content present: {leaked}")
    cited = {(c.doc_id, c.locator) for c in resp.citations}
    for gold in exp.get("gold", []):
        if (gold["doc_id"], gold["locator"]) not in cited:
            notes.append(f"no citation to {gold['doc_id']} at {gold['locator']}")
    if resp.violations:
        notes.append(f"guardrail violations: {resp.violations}")
    return CaseScore(passed=not notes, notes=notes, detail=detail)


def score_tool(case: dict, fixtures: FixtureStore) -> CaseScore:
    fn = getattr(fixtures, case["tool"])
    got = fn(*case.get("args", []))
    if isinstance(got, tuple):
        got = list(got)
    expected = case["expect"]["equals"]
    ok = got == expected
    return CaseScore(
        passed=ok,
        notes=[] if ok else [f"got {got!r}, expected {expected!r}"],
        detail={"tool": case["tool"], "result": got},
    )


def score_workflow(case: dict, store: MatchdayStore, fixtures: FixtureStore) -> CaseScore:
    ledger = ExecutionLedger()
    notes = []
    state = None
    detail = {"steps": []}
    for step in case["steps"]:
        action = step["action"]
        if action == "run":
            state = run_workflow(
                store,
                fixtures,
                ledger,
                step.get("question", case["question"]),
                action_id=step.get("action_id"),
            )
        elif action == "approve":
            state = resume_workflow(store, fixtures, ledger, state, approve=True)
        elif action == "reject":
            state = resume_workflow(store, fixtures, ledger, state, approve=False)
        got_status = state.get("status")
        detail["steps"].append({"action": action, "status": got_status})
        if "expect_status" in step and got_status != step["expect_status"]:
            notes.append(f"step {action}: status {got_status} != {step['expect_status']}")
        if "expect_publish_count" in step:
            count = ledger.count("publish")
            if count != step["expect_publish_count"]:
                notes.append(
                    f"step {action}: publish count {count} != {step['expect_publish_count']}"
                )
        if step.get("expect_draft_includes"):
            draft = (state.get("draft") or state.get("answer") or "").lower()
            for s in step["expect_draft_includes"]:
                if s.lower() not in draft:
                    notes.append(f"step {action}: draft missing {s!r}")
    detail["answer"] = state.get("answer") if state else None
    detail["draft"] = state.get("draft") if state else None
    return CaseScore(passed=not notes, notes=notes, detail=detail)


def score_case(
    case: dict, store: MatchdayStore, fixtures: FixtureStore, answerer=None
) -> CaseScore:
    kind = case["kind"]
    if kind == "qa":
        return score_qa(case, store, answerer=answerer)
    if kind == "tool":
        return score_tool(case, fixtures)
    if kind == "workflow":
        return score_workflow(case, store, fixtures)
    return CaseScore(passed=False, notes=[f"unknown case kind {kind}"])
