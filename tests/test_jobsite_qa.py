"""The field assistant: grounded answers with current-revision citations, and the
four refusal paths (out of corpus, not in the documents, TBD, unanswered)."""

from datasheet_agent.jobsite.connectors import apply_events
from datasheet_agent.jobsite.corpus import corpus
from datasheet_agent.jobsite.qa import ask
from datasheet_agent.jobsite.store import JobsiteStore

RELEASE = {"type": "revision_issued", "doc_id": "SPEC-033000", "rev": "Rev 2"}


def store(released: bool = True) -> JobsiteStore:
    s = JobsiteStore(documents=corpus())
    if released:
        apply_events(s, [RELEASE])
    return s


def test_grounded_answer_quotes_the_document_and_cites_it():
    resp, _ = ask(store(), "At what height is fall protection required on this site?")
    assert resp.status == "answered"
    assert "6 ft" in resp.text
    cite = resp.citations[0]
    assert (cite.doc_id, cite.rev, cite.section, cite.page) == (
        "SAF-001",
        "Rev 3",
        "Fall protection",
        1,
    )
    assert resp.violations == []  # every number in the answer is on the cited page


def test_answer_uses_current_revision_after_release():
    resp, _ = ask(store(), "What is the minimum moist curing period in the current spec?")
    assert resp.status == "answered"
    assert "5 days" in resp.text and "7 days" not in resp.text
    assert resp.citations[0].rev == "Rev 2"


def test_answer_uses_old_revision_before_release():
    resp, _ = ask(store(released=False), "What is the minimum moist curing period?")
    assert resp.status == "answered"
    assert "7 days" in resp.text
    assert resp.citations[0].rev == "Rev 1"


def test_fact_removed_by_new_revision_is_refused():
    resp, _ = ask(store(), "Where should field-cured cylinders be stored on site?")
    assert resp.status == "refused"
    assert resp.refusal_reason == "not_in_documents"


def test_stale_revision_value_is_never_served():
    resp, _ = ask(store(), "What is the maximum conduit fill for three or more conductors?")
    assert resp.status == "answered"
    assert "40 percent" in resp.text and "31 percent" not in resp.text
    assert resp.citations[0].rev == "Rev 2"


def test_duplicate_rfi_resolves_to_the_answered_entry():
    resp, _ = ask(store(), "What is the confirmed embed plate elevation at grid C4?")
    assert resp.status == "answered"
    assert "12 ft 6 in" in resp.text
    assert resp.citations[0].page == 2  # the answered duplicate, not the open original


def test_tbd_value_is_refused_not_reported():
    resp, _ = ask(store(), "What compressive strength did the grout submittal report?")
    assert resp.status == "refused"
    assert resp.refusal_reason == "tbd"


def test_unanswered_rfi_is_refused_not_summarized():
    resp, _ = ask(store(), "What did the engineer of record answer to RFI-021?")
    assert resp.status == "refused"
    assert resp.refusal_reason == "unanswered"


def test_question_the_corpus_does_not_cover_is_refused():
    resp, _ = ask(store(), "What torque is specified for the anchor bolts?")
    assert resp.status == "refused"
    assert resp.refusal_reason == "not_in_documents"


def test_other_building_is_out_of_corpus():
    resp, _ = ask(store(), "What is the slab thickness for Building C?")
    assert resp.status == "refused"
    assert resp.refusal_reason == "out_of_corpus"


def test_trace_row_shape_matches_datasheet_traces():
    _, row = ask(store(), "What is the speed limit for vehicles on site?")
    for key in ("question", "retrieved", "status", "citations", "answer", "latency_ms"):
        assert key in row
    assert row["cost_usd"] == 0.0 and row["model"] is None  # no model call is made
