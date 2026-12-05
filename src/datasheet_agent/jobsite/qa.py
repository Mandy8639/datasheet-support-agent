"""The field assistant: grounded answers from the current project documents, or a
refusal. No model call — the answer is a sentence quoted verbatim from a retrieved
chunk of the *current* revision, which buys the datasheet guardrail's core property
by construction: every number in the answer appears on the cited page (checked
anyway, R3-style, before the answer is returned).

Refusal rules, mirroring the datasheet agent's:
  - the question names a building the corpus doesn't cover (out_of_corpus, cf. R7);
  - nothing current retrieves strongly enough (not_in_documents);
  - the only support is a value the document itself marks TBD (tbd);
  - the record the question asks about exists but has no answer yet (unanswered).
"""

import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from datasheet_agent.agent.guardrail import numbers_in
from datasheet_agent.jobsite.corpus import BUILDINGS
from datasheet_agent.jobsite.store import JobsiteStore, tokens

HANDOFF = (
    "I can't confirm that from the current project documents. "
    "Check with document control or the project team before relying on it."
)
MIN_CHUNK_SCORE = 2
MIN_SENTENCE_SCORE = 2
_BUILDING = re.compile(r"\bbuilding\s+([a-z])\b", re.I)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_UNANSWERED = ("no answer has been recorded", "awaiting response", "awaiting a response")


class JobsiteCitation(BaseModel):
    doc_id: str
    rev: str
    section: str
    page: int


class JobsiteResponse(BaseModel):
    status: str  # answered | refused
    text: str
    citations: list[JobsiteCitation] = Field(default_factory=list)
    refusal_reason: str | None = None  # out_of_corpus | not_in_documents | tbd | unanswered
    violations: list[str] = Field(default_factory=list)


def _sentences(text: str) -> list[str]:
    out = []
    for line in text.split("\n"):
        out += [s.strip() for s in _SENTENCE.split(line) if s.strip()]
    return out


def _refuse(reason: str, retrieved: list[dict]) -> tuple[JobsiteResponse, dict]:
    resp = JobsiteResponse(status="refused", text=HANDOFF, refusal_reason=reason)
    return resp, {"retrieved": retrieved}


def ask(
    store: JobsiteStore, question: str, trace_dir: Path | None = None
) -> tuple[JobsiteResponse, dict]:
    started = time.monotonic()
    mentioned = {f"Building {m.group(1).upper()}" for m in _BUILDING.finditer(question)}
    hits = store.search(question, k=5)
    retrieved = [
        {"doc_id": h.chunk.doc_id, "rev": h.chunk.rev, "page": h.chunk.page, "score": h.score}
        for h in hits
    ]
    if mentioned - set(BUILDINGS):
        resp, extra = _refuse("out_of_corpus", retrieved)
        return resp, _trace(question, resp, started, trace_dir, extra)
    if not hits or hits[0].score < MIN_CHUNK_SCORE:
        resp, extra = _refuse("not_in_documents", retrieved)
        return resp, _trace(question, resp, started, trace_dir, extra)

    q = tokens(question)
    best: tuple[int, str, object] | None = None
    for hit in hits:
        for sentence in _sentences(hit.chunk.text):
            score = len(q & tokens(sentence))
            if best is None or score > best[0]:
                best = (score, sentence, hit.chunk)
    if best is None or best[0] < MIN_SENTENCE_SCORE:
        resp, extra = _refuse("not_in_documents", retrieved)
        return resp, _trace(question, resp, started, trace_dir, extra)

    _, sentence, chunk = best
    low = sentence.lower()
    if "tbd" in low:
        resp, extra = _refuse("tbd", retrieved)
        return resp, _trace(question, resp, started, trace_dir, extra)
    if any(marker in low for marker in _UNANSWERED):
        resp, extra = _refuse("unanswered", retrieved)
        return resp, _trace(question, resp, started, trace_dir, extra)

    citation = JobsiteCitation(
        doc_id=chunk.doc_id, rev=chunk.rev, section=chunk.section, page=chunk.page
    )
    violations = []
    cited_numbers = {n.value for n in numbers_in(chunk.text)}
    for n in numbers_in(sentence):
        if n.value not in cited_numbers:
            violations.append(f"number {n.raw} not on cited page")
    resp = JobsiteResponse(
        status="answered",
        text=sentence,
        citations=[citation],
        violations=violations,
    )
    return resp, _trace(question, resp, started, trace_dir, {"retrieved": retrieved})


def _trace(
    question: str,
    resp: JobsiteResponse,
    started: float,
    trace_dir: Path | None,
    extra: dict,
) -> dict:
    """One trace row per question, same field names as agent/trace.py where they
    overlap (latency_ms, cost_usd, status, citations, answer) so one monitoring
    surface can read both."""
    row = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "question": question,
        "retrieved": extra.get("retrieved", []),
        "attempts": [],
        "model": None,
        "cost_usd": 0.0,
        "status": resp.status,
        "refusal_reason": resp.refusal_reason,
        "violations": resp.violations,
        "citations": [c.model_dump() for c in resp.citations],
        "answer": resp.text,
        "latency_ms": int((time.monotonic() - started) * 1000),
    }
    if trace_dir is not None:
        trace_dir.mkdir(parents=True, exist_ok=True)
        path = trace_dir / "jobsite.jsonl"
        with path.open("a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row
