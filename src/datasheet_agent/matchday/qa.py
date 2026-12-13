"""Grounded answers over the unified matchday index, or a refusal.

The default answerer is extractive, like the jobsite field assistant: the
answer is one or two sentences quoted verbatim from retrieved chunks, so
every number in the answer appears in a cited chunk (checked anyway before
returning). When the best evidence spans two documents (for example a coach
quote in a transcript plus a frame caption in a clip record), the answer
carries one sentence from each, with a citation per sentence.

A generative answerer (local_llm.LocalModelAnswerer) can be swapped in
behind the same interface; retrieval, refusal thresholds and citations are
unchanged, only the wording of the answer comes from the model.

Refusal rules:
  - the question names a real-world club outside this synthetic corpus
    (out_of_corpus);
  - nothing retrieves strongly enough (not_in_documents).
"""

import re
import time
from pathlib import Path

from pydantic import BaseModel, Field

from datasheet_agent.agent.guardrail import numbers_in
from datasheet_agent.jobsite.store import tokens
from datasheet_agent.matchday.store import MatchdayStore

HANDOFF = (
    "I can't confirm that from the matchday documents. "
    "Check with the league media team before relying on it."
)
MIN_CHUNK_SCORE = 3
MIN_SENTENCE_SCORE = 3
SECOND_SENTENCE_MIN = 2
_SENTENCE = re.compile(r"(?<=[.!?])\s+")

# Real-world clubs a question might name that this synthetic corpus does
# not cover. Naming one is an out-of-corpus refusal, never an invitation
# to answer from general knowledge.
REAL_WORLD_MARKERS = (
    "inter miami", "lafc", "la galaxy", "seattle sounders", "atlanta united",
    "toronto fc", "new york city fc", "red bulls", "real madrid", "barcelona",
    "manchester united", "liverpool", "arsenal", "chelsea",
)  # fmt: skip


class Citation(BaseModel):
    doc_id: str
    kind: str
    section: str
    locator: str


class MatchdayResponse(BaseModel):
    status: str  # answered | refused
    text: str
    citations: list[Citation] = Field(default_factory=list)
    refusal_reason: str | None = None  # out_of_corpus | not_in_documents
    violations: list[str] = Field(default_factory=list)


class ExtractiveAnswerer:
    """Default answerer: returns the selected evidence sentences verbatim."""

    name = "extractive"

    def compose(self, question: str, sentences: list[str]) -> str:
        return " ".join(sentences)


# Question keywords that point at one section of a document: a "who scored"
# question wants the Goals section, not the attendance line that happens to
# share the club names.
_SECTION_HINTS = {
    "scored": "Goals",
    "attendance": "Match facts",
    "caption": "Frame caption",
}


def _match_key(doc_id: str) -> str | None:
    m = re.match(r"^(?:RPT|TRN|CLP)-(M\d+)$", doc_id)
    return m.group(1) if m else None


def _sentences(text: str) -> list[str]:
    out = []
    for line in text.split("\n"):
        out += [s.strip() for s in _SENTENCE.split(line) if s.strip()]
    return out


def _refuse(reason: str, retrieved: list[dict]) -> tuple[MatchdayResponse, dict]:
    resp = MatchdayResponse(status="refused", text=HANDOFF, refusal_reason=reason)
    return resp, {"retrieved": retrieved}


def ask(
    store: MatchdayStore,
    question: str,
    answerer=None,
    trace_dir: Path | None = None,
) -> tuple[MatchdayResponse, dict]:
    started = time.monotonic()
    answerer = answerer or ExtractiveAnswerer()
    hits = store.search(question, k=5)
    retrieved = [
        {"doc_id": h.chunk.doc_id, "kind": h.chunk.kind, "locator": h.chunk.locator,
         "score": h.score}
        for h in hits
    ]  # fmt: skip
    ql = question.lower()
    if any(marker in ql for marker in REAL_WORLD_MARKERS):
        resp, extra = _refuse("out_of_corpus", retrieved)
        return resp, _trace(question, resp, started, trace_dir, extra)
    if not hits or hits[0].score < MIN_CHUNK_SCORE:
        resp, extra = _refuse("not_in_documents", retrieved)
        return resp, _trace(question, resp, started, trace_dir, extra)

    q = tokens(question)
    # Candidate documents, ranked by their best retrieval hit. The answer
    # sentence for each candidate is its best sentence across all of the
    # document's chunks, except clip metadata sections, which describe the
    # recording rather than answer questions (the frame caption does that).
    doc_rank: dict[str, int] = {}
    for hit in hits:
        doc_rank[hit.chunk.doc_id] = max(doc_rank.get(hit.chunk.doc_id, 0), hit.score)
    chunks_by_doc: dict[str, list] = {}
    for chunk in store.chunks:
        if chunk.section == "Clip metadata":
            continue
        chunks_by_doc.setdefault(chunk.doc_id, []).append(chunk)
    hinted = {
        section
        for keyword, section in _SECTION_HINTS.items()
        if keyword in question.lower()
    }
    best_by_doc: dict[str, tuple[int, str, object]] = {}
    for doc_id in doc_rank:
        for chunk in chunks_by_doc.get(doc_id, []):
            for sentence in _sentences(chunk.text):
                score = len(q & tokens(sentence))
                if chunk.section in hinted:
                    score += 3
                current = best_by_doc.get(doc_id)
                if current is None or score > current[0]:
                    best_by_doc[doc_id] = (score, sentence, chunk)
    per_doc = sorted(
        best_by_doc.values(), key=lambda t: (-t[0], -doc_rank[t[2].doc_id], t[2].doc_id)
    )
    if not per_doc or per_doc[0][0] < MIN_SENTENCE_SCORE:
        resp, extra = _refuse("not_in_documents", retrieved)
        return resp, _trace(question, resp, started, trace_dir, extra)

    # A second sentence is added only as cross-modal evidence: it must come
    # from a transcript or clip document about the same match as the primary
    # sentence (for example a clip caption alongside a coach quote), never
    # from a second document of the same kind or a different match, which
    # risks mixing matches.
    chosen = [per_doc[0]]
    primary = per_doc[0][2]
    primary_match = _match_key(primary.doc_id)
    for score, sentence, chunk in per_doc[1:]:
        if chunk.kind not in ("transcript", "clip") or chunk.kind == primary.kind:
            continue
        if primary_match and _match_key(chunk.doc_id) != primary_match:
            continue
        if chunk.kind == "clip" and "clip" in question.lower():
            score += 1
        if score >= SECOND_SENTENCE_MIN:
            chosen.append((score, sentence, chunk))
            break

    sentences = [s for _, s, _ in chosen]
    text = answerer.compose(question, sentences)
    citations = [
        Citation(doc_id=c.doc_id, kind=c.kind, section=c.section, locator=c.locator)
        for _, _, c in chosen
    ]
    violations = []
    if isinstance(answerer, ExtractiveAnswerer):
        cited_numbers = set()
        for _, _, c in chosen:
            cited_numbers |= {n.value for n in numbers_in(c.text)}
        for n in numbers_in(text):
            if n.value not in cited_numbers:
                violations.append(f"number {n.raw} not in a cited chunk")
    resp = MatchdayResponse(
        status="answered", text=text, citations=citations, violations=violations
    )
    return resp, _trace(question, resp, started, trace_dir, {"retrieved": retrieved})


def _trace(question, resp, started, trace_dir, extra):
    trace = {
        "question": question,
        "status": resp.status,
        "refusal_reason": resp.refusal_reason,
        "latency_ms": round((time.monotonic() - started) * 1000, 1),
        **extra,
    }
    if trace_dir is not None:
        trace_dir.mkdir(parents=True, exist_ok=True)
        import hashlib
        import json

        stamp = f"{hashlib.sha256(question.encode()).hexdigest()[:12]}.json"

        (trace_dir / stamp).write_text(json.dumps(trace, indent=2) + "\n")
    return trace
