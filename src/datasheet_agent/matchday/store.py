"""The matchday index: corpus sections as chunks, one lexical search over all
five document kinds.

Retrieval follows the jobsite extension's precedent (see jobsite/store.py):
lexical token-overlap scoring with a document-kind hint from the question,
over chunks produced per section. That is a deliberate step down from the
datasheet retriever (hybrid plus rerank over pgvector): the corpus is small,
and lexical scoring keeps the frozen matchday eval deterministic with no
model downloads. The datasheet corpus keeps the full retriever.
"""

import re
from dataclasses import dataclass

from datasheet_agent.jobsite.store import tokens
from datasheet_agent.matchday.corpus import Document, load_corpus

_KIND_HINTS = {
    "transcript": ("coach", "said", "press conference", "quote", "transcript"),
    "clip": ("clip", "video", "frame", "show", "shows", "footage", "caption"),
    "ops": ("policy", "protocol", "rule", "operations", "credential", "gate"),
    "faq": ("fan", "ticket", "transfer", "bag", "children", "watch from home"),
    "match_report": ("report", "match report"),
}


@dataclass
class Chunk:
    doc_id: str
    kind: str
    title: str
    section: str
    locator: str
    text: str

    @property
    def searchable(self) -> set[str]:
        return tokens(f"{self.title} {self.section} {self.text}")


@dataclass
class Hit:
    chunk: Chunk
    score: int


class MatchdayStore:
    def __init__(self, documents: list[Document] | None = None):
        self.documents = documents if documents is not None else load_corpus()
        self.chunks: list[Chunk] = []
        for doc in self.documents:
            for sec in doc.sections:
                for para in re.split(r"\n\s*\n", sec.text):
                    para = para.strip()
                    if para:
                        self.chunks.append(
                            Chunk(doc.doc_id, doc.kind, doc.title, sec.heading, sec.locator, para)
                        )
        self._by_id = {d.doc_id: d for d in self.documents}

    def document(self, doc_id: str) -> Document:
        return self._by_id[doc_id]

    def search(self, question: str, k: int = 5) -> list[Hit]:
        q = tokens(question)
        ql = question.lower()
        hits = []
        for chunk in self.chunks:
            score = len(q & chunk.searchable)
            if any(hint in ql for hint in _KIND_HINTS.get(chunk.kind, ())):
                score += 1
            if score:
                hits.append(Hit(chunk=chunk, score=score))
        hits.sort(key=lambda h: (-h.score, h.chunk.doc_id, h.chunk.section))
        return hits[:k]
