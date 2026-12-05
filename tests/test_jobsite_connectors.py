"""Event-driven connectors: a revision goes live only when document control's
event releases it, and the previously current revision stops being retrievable."""

import pytest

from datasheet_agent.jobsite.connectors import apply_event, apply_events
from datasheet_agent.jobsite.corpus import corpus
from datasheet_agent.jobsite.store import JobsiteStore

RELEASE = {"type": "revision_issued", "doc_id": "SPEC-033000", "rev": "Rev 2"}


def store() -> JobsiteStore:
    return JobsiteStore(documents=corpus())


def test_release_flips_statuses_and_reindexes():
    s = store()
    log: list = []
    outcome = apply_event(s, RELEASE, log)
    assert outcome.applied
    doc = s.document("SPEC-033000")
    assert doc.revision("Rev 1").status == "superseded"
    assert doc.current_revision().rev == "Rev 2"
    hits = s.search("minimum moist curing period")
    assert hits[0].chunk.rev == "Rev 2"
    assert "5 days" in hits[0].chunk.text


def test_before_release_the_old_revision_answers():
    s = store()
    hits = s.search("minimum moist curing period")
    assert hits[0].chunk.rev == "Rev 1"
    assert "7 days" in hits[0].chunk.text


def test_releasing_twice_is_rejected_not_applied():
    s = store()
    log: list = []
    apply_event(s, RELEASE, log)
    second = apply_event(s, RELEASE, log)
    assert not second.applied
    assert "not pending" in second.detail
    assert len(log) == 2  # both attempts are on the record


def test_withdraw_pending_revision_keeps_current_untouched():
    s = store()
    log: list = []
    outcome = apply_event(
        s, {"type": "revision_withdrawn", "doc_id": "SPEC-033000", "rev": "Rev 2"}, log
    )
    assert outcome.applied
    doc = s.document("SPEC-033000")
    assert doc.current_revision().rev == "Rev 1"
    assert doc.revision("Rev 2").status == "superseded"


def test_unknown_event_type_raises():
    s = store()
    with pytest.raises(ValueError, match="unknown event type"):
        apply_event(s, {"type": "teleport", "doc_id": "SPEC-033000", "rev": "Rev 2"}, [])


def test_event_for_unknown_document_raises():
    s = store()
    with pytest.raises(StopIteration):
        apply_event(s, {"type": "revision_issued", "doc_id": "NOPE", "rev": "Rev 9"}, [])


def test_apply_events_sequence_from_frozen_file_shape():
    s = store()
    outcomes = apply_events(s, [RELEASE])
    assert [o.applied for o in outcomes] == [True]
    assert "Rev 1 superseded" in outcomes[0].detail
