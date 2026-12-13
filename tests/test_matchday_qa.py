from datasheet_agent.matchday.qa import ask
from datasheet_agent.matchday.store import MatchdayStore

STORE = MatchdayStore()


def test_grounded_answer_with_citation():
    resp, _ = ask(STORE, "When do gates open before a match?")
    assert resp.status == "answered"
    assert "90 minutes before kickoff" in resp.text
    assert resp.citations[0].doc_id == "FAQ-001"
    assert resp.violations == []


def test_multimodal_answer_carries_two_citations():
    resp, _ = ask(
        STORE,
        "What did the Harbor City coach say about Dario Venn, and what does the "
        "clip show on his winning goal?",
    )
    assert resp.status == "answered"
    cited = {(c.doc_id, c.kind) for c in resp.citations}
    assert ("TRN-M06", "transcript") in cited
    assert ("CLP-M06", "clip") in cited
    assert "cuts inside from the left wing" in resp.text


def test_refuses_real_world_club():
    resp, _ = ask(STORE, "How many goals did Inter Miami score this season?")
    assert resp.status == "refused"
    assert resp.refusal_reason == "out_of_corpus"


def test_refuses_unsupported_question():
    resp, _ = ask(STORE, "What is the salary cap for next season?")
    assert resp.status == "refused"
    assert resp.refusal_reason == "not_in_documents"
