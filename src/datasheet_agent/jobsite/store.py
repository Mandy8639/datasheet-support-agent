"""The jobsite index: corpus documents chunked by the datasheet pipeline's own
page-bounded chunker, kept in memory in the same shape the Postgres `chunks` table
holds for datasheets (document, section, page, text — plus revision and status,
which the jobsite corpus needs and datasheets don't have).

Retrieval is lexical (token overlap over heading + text, with a document-kind hint
from the question). That is a deliberate step down from the datasheet retriever
(hybrid + rerank over pgvector): the jobsite corpus is small, the questions are
field questions, and lexical scoring keeps the frozen jobsite eval deterministic
with no model downloads. The datasheet corpus keeps the full retriever.
"""

import re
from dataclasses import dataclass, field

from datasheet_agent.ingest.chunker import chunk_section
from datasheet_agent.ingest.pdf import Section
from datasheet_agent.jobsite.corpus import CURRENT, Document

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {
    "a", "an", "the", "is", "are", "was", "were", "what", "which", "who", "whom",
    "when", "where", "how", "many", "much", "does", "do", "did", "for", "of", "on",
    "in", "at", "to", "and", "or", "per", "by", "with", "from", "it", "its", "this",
    "that", "shall", "be", "been", "has", "have", "had", "not", "no", "yes",
}  # fmt: skip

_KIND_HINTS = {
    "spec": ("spec", "specification", "section"),
    "submittal": ("submittal", "submitted"),
    "rfi_log": ("rfi",),
    "daily_log": ("daily log", "log"),
    "safety": ("safety",),
    "drawing_note": ("drawing", "sheet", "note"),
}


def tokens(text: str) -> set[str]:
    return {t for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1}


@dataclass
class JobsiteChunk:
    doc_id: str
    kind: str
    title: str
    rev: str
    status: str
    section: str
    page: int
    text: str

    @property
    def searchable(self) -> set[str]:
        return tokens(f"{self.section} {self.text}")


@dataclass
class Hit:
    chunk: JobsiteChunk
    score: int


def _chunks_for(doc: Document) -> list[JobsiteChunk]:
    out: list[JobsiteChunk] = []
    for rev in doc.revisions:
        for sec in rev.sections:
            section = Section(
                heading=sec.heading,
                level=1,
                page_start=sec.page,
                page_end=sec.page,
                lines=list(sec.lines),
                line_pages=[sec.page] * len(sec.lines),
            )
            for chunk in chunk_section(section):
                out.append(
                    JobsiteChunk(
                        doc_id=doc.doc_id,
                        kind=doc.kind,
                        title=doc.title,
                        rev=rev.rev,
                        status=rev.status,
                        section=chunk.section,
                        page=chunk.page_no,
                        text=chunk.text,
                    )
                )
    return out


@dataclass
class JobsiteStore:
    documents: list[Document]
    chunks: list[JobsiteChunk] = field(default_factory=list)

    def __post_init__(self):
        self.rebuild()

    def rebuild(self):
        self.chunks = [c for doc in self.documents for c in _chunks_for(doc)]

    def reindex_document(self, doc_id: str):
        """Re-chunk one document after a connector event changed its revisions."""
        doc = next(d for d in self.documents if d.doc_id == doc_id)
        self.chunks = [c for c in self.chunks if c.doc_id != doc_id] + _chunks_for(doc)

    def document(self, doc_id: str) -> Document:
        return next(d for d in self.documents if d.doc_id == doc_id)

    def search(self, question: str, k: int = 5, current_only: bool = True) -> list[Hit]:
        q = tokens(question)
        low = question.lower()
        hits = []
        for chunk in self.chunks:
            if current_only and chunk.status != CURRENT:
                continue
            score = len(q & chunk.searchable)
            if chunk.kind in _KIND_HINTS and any(hint in low for hint in _KIND_HINTS[chunk.kind]):
                score += 1
            if score:
                hits.append(Hit(chunk=chunk, score=score))
        hits.sort(key=lambda h: (-h.score, h.chunk.doc_id, h.chunk.page, h.chunk.section))
        return hits[:k]
