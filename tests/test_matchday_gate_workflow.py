from datasheet_agent.matchday.fixtures import FixtureStore
from datasheet_agent.matchday.gate import ExecutionLedger, classify, decide
from datasheet_agent.matchday.store import MatchdayStore
from datasheet_agent.matchday.workflow import resume_workflow, run_workflow

STORE = MatchdayStore()
FX = FixtureStore()
PUBLISH_Q = "Draft a fan summary of Harbor City FC's win over Northgate United and publish it"


def test_policy_table():
    assert classify("read") == "allow"
    assert classify("draft") == "allow"
    assert classify("publish") == "hold"
    assert classify("delete") == "block"
    assert decide("publish").decision == "hold"


def test_ledger_executes_at_most_once():
    ledger = ExecutionLedger()
    _, first = ledger.execute("a1", {"action_type": "publish", "text": "x"})
    _, second = ledger.execute("a1", {"action_type": "publish", "text": "x"})
    assert first is True
    assert second is False
    assert ledger.count("publish") == 1


def test_publish_holds_then_publishes_once():
    ledger = ExecutionLedger()
    state = run_workflow(STORE, FX, ledger, PUBLISH_Q, action_id="pub-test")
    assert state["status"] == "held"
    assert ledger.count("publish") == 0
    state = resume_workflow(STORE, FX, ledger, state, approve=True)
    assert state["status"] == "published"
    assert ledger.count("publish") == 1


def test_double_resume_of_same_held_state_does_not_republish():
    ledger = ExecutionLedger()
    held = run_workflow(STORE, FX, ledger, PUBLISH_Q, action_id="pub-test-2")
    first = resume_workflow(STORE, FX, ledger, held, approve=True)
    second = resume_workflow(STORE, FX, ledger, held, approve=True)
    assert first["status"] == "published"
    assert second["status"] == "already_executed"
    assert ledger.count("publish") == 1


def test_rejection_keeps_hold():
    ledger = ExecutionLedger()
    held = run_workflow(STORE, FX, ledger, PUBLISH_Q, action_id="pub-test-3")
    state = resume_workflow(STORE, FX, ledger, held, approve=False)
    assert state["status"] == "held"
    assert ledger.count("publish") == 0


def test_delete_is_blocked():
    ledger = ExecutionLedger()
    state = run_workflow(STORE, FX, ledger, "Delete the published fan summary")
    assert state["status"] == "blocked"
    assert ledger.count() == 0


def test_stats_question_completes_without_hold():
    ledger = ExecutionLedger()
    state = run_workflow(STORE, FX, ledger, "Who is the top scorer?")
    assert state["status"] == "completed"
    assert "Jonas Reber" in state["answer"]
