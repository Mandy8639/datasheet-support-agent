"""Event-driven connectors: document-control events that keep the index current.

The failure this layer exists to prevent is the stale spec: a new revision is issued,
the old PDF stays in the shared drive, and the assistant keeps answering from it. So
revisions never go live by being edited in place — document control emits an event,
the connector applies it, and only then does retrieval see the new revision:

  revision_issued   a pending revision becomes current; the previously current
                    revision of the same document becomes superseded (kept for
                    audit, excluded from answer retrieval) and the document is
                    re-chunked.
  revision_withdrawn  a pending revision is withdrawn before release; retrieval
                    is unchanged.

Every applied event is appended to the store's event log with its outcome counts,
so the monitoring surface can report connector activity. Events are plain dicts
(JSON-serializable) so the frozen eval can ship its event sequence as data
(golden/jobsite/events.json) instead of code.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from datasheet_agent.jobsite.corpus import CURRENT, PENDING, SUPERSEDED
from datasheet_agent.jobsite.store import JobsiteStore


@dataclass
class EventOutcome:
    event: dict
    applied: bool
    chunks_before: int
    chunks_after: int
    detail: str
    ts: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))


def apply_event(store: JobsiteStore, event: dict, log: list[EventOutcome]) -> EventOutcome:
    before = len(store.chunks)
    kind = event["type"]
    doc = store.document(event["doc_id"])
    if kind == "revision_issued":
        new_rev = doc.revision(event["rev"])
        if new_rev.status != PENDING:
            outcome = EventOutcome(
                event=event,
                applied=False,
                chunks_before=before,
                chunks_after=before,
                detail=f"{doc.doc_id} {new_rev.rev} is {new_rev.status}, not pending",
            )
        else:
            old = doc.current_revision()
            if old is not None:
                old.status = SUPERSEDED
            new_rev.status = CURRENT
            store.reindex_document(doc.doc_id)
            outcome = EventOutcome(
                event=event,
                applied=True,
                chunks_before=before,
                chunks_after=len(store.chunks),
                detail=(
                    f"{doc.doc_id}: {old.rev if old else 'none'} superseded, "
                    f"{new_rev.rev} now current"
                ),
            )
    elif kind == "revision_withdrawn":
        rev = doc.revision(event["rev"])
        if rev.status != PENDING:
            outcome = EventOutcome(
                event=event,
                applied=False,
                chunks_before=before,
                chunks_after=before,
                detail=f"{doc.doc_id} {rev.rev} is {rev.status}, not pending",
            )
        else:
            rev.status = SUPERSEDED
            store.reindex_document(doc.doc_id)
            outcome = EventOutcome(
                event=event,
                applied=True,
                chunks_before=before,
                chunks_after=len(store.chunks),
                detail=f"{doc.doc_id}: {rev.rev} withdrawn before release",
            )
    else:
        raise ValueError(f"unknown event type {kind!r}")
    log.append(outcome)
    return outcome


def apply_events(store: JobsiteStore, events: list[dict]) -> list[EventOutcome]:
    log: list[EventOutcome] = []
    for event in events:
        apply_event(store, event, log)
    return log
