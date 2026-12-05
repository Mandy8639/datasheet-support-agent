"""The jobsite corpus and its ingestion through the datasheet pipeline's chunker."""

from datasheet_agent.jobsite.corpus import CURRENT, PENDING, SUPERSEDED, corpus
from datasheet_agent.jobsite.store import JobsiteStore


def store() -> JobsiteStore:
    return JobsiteStore(documents=corpus())


def test_corpus_documents_and_kinds():
    docs = {d.doc_id: d for d in corpus()}
    assert set(docs) == {
        "SPEC-033000",
        "SPEC-260519",
        "SUB-042000-01",
        "RFI-LOG",
        "LOG-2026-11-30",
        "SAF-001",
        "DWG-A301",
    }
    assert docs["SPEC-033000"].kind == "spec"
    assert docs["RFI-LOG"].kind == "rfi_log"


def test_initial_revision_states_are_the_messy_ones():
    docs = {d.doc_id: d for d in corpus()}
    concrete = docs["SPEC-033000"]
    assert concrete.revision("Rev 1").status == CURRENT
    assert concrete.revision("Rev 2").status == PENDING  # released only by the event
    electrical = docs["SPEC-260519"]
    assert electrical.revision("Rev 1").status == SUPERSEDED
    assert electrical.current_revision().rev == "Rev 2"


def test_chunks_carry_revision_status_and_pages():
    s = store()
    assert s.chunks, "corpus produced no chunks"
    for chunk in s.chunks:
        assert chunk.status in {CURRENT, SUPERSEDED, PENDING}
        assert chunk.page >= 1
        assert chunk.section
    # Sections in this corpus sit on one page each, and the page-bounded chunker
    # keeps it that way: every chunk's text comes from its own page only.
    curing = [c for c in s.chunks if c.doc_id == "SPEC-033000" and c.section == "3.2 Curing"]
    assert {c.rev for c in curing} == {"Rev 1", "Rev 2"}
    assert all(c.page == 2 for c in curing)


def test_search_never_returns_superseded_or_pending_by_default():
    s = store()
    hits = s.search("What is the maximum conduit fill for three or more conductors?")
    assert hits
    assert all(h.chunk.status == CURRENT for h in hits)
    assert hits[0].chunk.doc_id == "SPEC-260519"
    assert "40 percent" in hits[0].chunk.text


def test_search_can_see_superseded_when_asked():
    s = store()
    hits = s.search("conduit fill", current_only=False)
    revs = {h.chunk.rev for h in hits if h.chunk.doc_id == "SPEC-260519"}
    assert revs == {"Rev 1", "Rev 2"}


def test_pending_revision_is_not_searchable_as_current():
    s = store()
    hits = s.search("minimum moist curing period")
    assert hits
    assert all(h.chunk.rev != "Rev 2" for h in hits if h.chunk.doc_id == "SPEC-033000")
