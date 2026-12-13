"""The synthetic matchday corpus, loaded from data/matchday/documents.json.

Five document kinds form the multimodal layer: match reports (text),
press-conference transcripts (marked as transcribed from audio), video-clip
records (metadata plus frame captions, the image modality), league operations
documents, and fan FAQs. Every club, player, venue, quote and result is
invented for this demo. The structured results and fixtures live alongside in
data/matchday/fixtures.json and are served by fixtures.py.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "matchday"

KINDS = ("match_report", "transcript", "clip", "ops", "faq")


@dataclass
class Section:
    heading: str
    locator: str  # page equivalent: "p. 1" for text, a timestamp for media records
    text: str


@dataclass
class Document:
    doc_id: str
    kind: str
    title: str
    sections: list[Section] = field(default_factory=list)


def load_corpus(path: Path | None = None) -> list[Document]:
    raw = json.loads((path or (DATA_DIR / "documents.json")).read_text())
    docs = []
    for d in raw["documents"]:
        docs.append(
            Document(
                doc_id=d["doc_id"],
                kind=d["kind"],
                title=d["title"],
                sections=[Section(**s) for s in d["sections"]],
            )
        )
    return docs
