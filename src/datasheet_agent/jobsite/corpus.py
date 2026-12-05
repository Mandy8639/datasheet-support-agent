"""The synthetic jobsite corpus: project documents for one fictional project.

Every document is a set of revisions; every revision is a set of sections, and each
section is a list of (page, line) text in exactly the shape the datasheet ingestion
pipeline produces from a PDF (see ingest/pdf.py), so the same page-bounded chunker
(ingest/chunker.py) chunks both corpora.

Revision lifecycle: a revision is `current` (the one field crews may rely on),
`superseded` (replaced; kept for audit, never retrieved for answers), or `pending`
(issued by document control but not yet released; a connector event releases it).
The corpus deliberately starts in a messy state:

- SPEC-033000 Rev 2 sits `pending` until the frozen connector event releases it;
  Rev 2 changes the curing period and deletes the cylinder-storage line entirely.
- SPEC-260519 Rev 1 is already superseded by Rev 2, and the two disagree on conduit
  fill — the classic stale-spec trap.
- The RFI log lists RFI-014 twice with conflicting statuses (duplicate entry).
- SUB-042000-01 reports its grout strength as TBD; RFI-021 has no answer yet.

All names, values and the project itself are invented for this demo. Nothing here is
a real ARCO document (see README, "What this does NOT claim").
"""

from dataclasses import dataclass, field

CURRENT = "current"
SUPERSEDED = "superseded"
PENDING = "pending"


@dataclass
class SectionText:
    heading: str
    page: int
    lines: list[str]


@dataclass
class Revision:
    rev: str
    status: str  # CURRENT | SUPERSEDED | PENDING
    issued: str  # ISO date the revision was issued
    sections: list[SectionText] = field(default_factory=list)


@dataclass
class Document:
    doc_id: str
    kind: str  # spec | submittal | rfi_log | daily_log | safety | drawing_note
    title: str
    revisions: list[Revision] = field(default_factory=list)

    def revision(self, rev: str) -> Revision:
        for r in self.revisions:
            if r.rev == rev:
                return r
        raise KeyError(f"{self.doc_id} has no revision {rev}")

    def current_revision(self) -> Revision | None:
        for r in self.revisions:
            if r.status == CURRENT:
                return r
        return None


PROJECT = "Meridian Cold Storage — Building B (fictional project)"
BUILDINGS = ("Building B",)


def corpus() -> list[Document]:
    """A fresh copy of the corpus in its initial state (events not yet applied)."""
    return [
        Document(
            doc_id="SPEC-033000",
            kind="spec",
            title="Section 03 30 00 — Cast-in-Place Concrete",
            revisions=[
                Revision(
                    rev="Rev 1",
                    status=CURRENT,
                    issued="2026-10-02",
                    sections=[
                        SectionText(
                            heading="2.1 Materials",
                            page=1,
                            lines=[
                                "Concrete for footings shall reach a minimum compressive "
                                "strength of 3,000 psi at 28 days.",
                                "Concrete for the Building B slab on grade shall reach a "
                                "minimum compressive strength of 4,000 psi at 28 days.",
                            ],
                        ),
                        SectionText(
                            heading="3.2 Curing",
                            page=2,
                            lines=[
                                "Moist curing shall continue for a minimum of 7 days after "
                                "placement.",
                                "Curing compound, where used, shall be applied the same day "
                                "the forms are stripped.",
                            ],
                        ),
                        SectionText(
                            heading="3.4 Field Quality Control",
                            page=2,
                            lines=[
                                "Field-cured test cylinders shall be stored in the curing "
                                "box located beside the batch plant office.",
                                "One set of four test cylinders shall be cast for each 100 "
                                "cubic yards placed.",
                            ],
                        ),
                    ],
                ),
                Revision(
                    rev="Rev 2",
                    status=PENDING,
                    issued="2026-11-24",
                    sections=[
                        SectionText(
                            heading="2.1 Materials",
                            page=1,
                            lines=[
                                "Concrete for footings shall reach a minimum compressive "
                                "strength of 3,000 psi at 28 days.",
                                "Concrete for the Building B slab on grade shall reach a "
                                "minimum compressive strength of 4,500 psi at 28 days.",
                            ],
                        ),
                        SectionText(
                            heading="3.2 Curing",
                            page=2,
                            lines=[
                                "Moist curing shall continue for a minimum of 5 days after "
                                "placement when an approved curing compound is applied.",
                                "Curing compound, where used, shall be applied the same day "
                                "the forms are stripped.",
                            ],
                        ),
                        SectionText(
                            heading="3.4 Field Quality Control",
                            page=2,
                            lines=[
                                "One set of four test cylinders shall be cast for each 100 "
                                "cubic yards placed.",
                            ],
                        ),
                    ],
                ),
            ],
        ),
        Document(
            doc_id="SPEC-260519",
            kind="spec",
            title="Section 26 05 19 — Low-Voltage Electrical Conductors and Cables",
            revisions=[
                Revision(
                    rev="Rev 1",
                    status=SUPERSEDED,
                    issued="2026-09-11",
                    sections=[
                        SectionText(
                            heading="3.1 Installation",
                            page=1,
                            lines=[
                                "Conduit fill shall not exceed 31 percent for three or "
                                "more conductors.",
                                "Copper conductors shall be rated 600 V minimum.",
                            ],
                        ),
                    ],
                ),
                Revision(
                    rev="Rev 2",
                    status=CURRENT,
                    issued="2026-10-19",
                    sections=[
                        SectionText(
                            heading="3.1 Installation",
                            page=1,
                            lines=[
                                "Conduit fill shall not exceed 40 percent for three or "
                                "more conductors.",
                                "Copper conductors shall be rated 600 V minimum.",
                            ],
                        ),
                    ],
                ),
            ],
        ),
        Document(
            doc_id="SUB-042000-01",
            kind="submittal",
            title="Submittal 042000-01 — Unit Masonry Assemblies, Product Data",
            revisions=[
                Revision(
                    rev="Rev 0",
                    status=CURRENT,
                    issued="2026-11-03",
                    sections=[
                        SectionText(
                            heading="Product Data",
                            page=1,
                            lines=[
                                "The submitted mortar is Type S masonry cement mortar.",
                                "Compressive strength of submitted grout: TBD by supplier "
                                "test report.",
                                "Status: approved as noted by the engineer of record on "
                                "November 3, 2026.",
                            ],
                        ),
                    ],
                ),
            ],
        ),
        Document(
            doc_id="RFI-LOG",
            kind="rfi_log",
            title="RFI Log — Meridian Cold Storage, Building B",
            revisions=[
                Revision(
                    rev="Log export 2026-12-01",
                    status=CURRENT,
                    issued="2026-12-01",
                    sections=[
                        SectionText(
                            heading="RFI-014 — Embed plate elevation at grid C4",
                            page=1,
                            lines=[
                                "RFI-014 status: Open. Submitted November 18, 2026; "
                                "awaiting response from the engineer of record.",
                            ],
                        ),
                        SectionText(
                            heading="RFI-014 — Embed plate elevation at grid C4 (duplicate)",
                            page=2,
                            lines=[
                                "RFI-014 status: Answered. The embed plate elevation at "
                                "grid C4 is confirmed at 12 ft 6 in above finished floor.",
                                "Answered by the engineer of record on November 25, 2026.",
                            ],
                        ),
                        SectionText(
                            heading="RFI-021 — Anchor bolt projection at Building B entrance",
                            page=2,
                            lines=[
                                "RFI-021 status: Open. Submitted November 27, 2026; no "
                                "answer has been recorded for RFI-021.",
                            ],
                        ),
                    ],
                ),
            ],
        ),
        Document(
            doc_id="LOG-2026-11-30",
            kind="daily_log",
            title="Daily Log — November 30, 2026",
            revisions=[
                Revision(
                    rev="Final",
                    status=CURRENT,
                    issued="2026-11-30",
                    sections=[
                        SectionText(
                            heading="Work performed",
                            page=1,
                            lines=[
                                "A crew of 14 placed 210 cubic yards of concrete at the "
                                "Building B slab.",
                                "The crane pick for steel erection is scheduled for 06:30 "
                                "on December 2, 2026.",
                            ],
                        ),
                    ],
                ),
            ],
        ),
        Document(
            doc_id="SAF-001",
            kind="safety",
            title="Site Safety Plan — Meridian Cold Storage",
            revisions=[
                Revision(
                    rev="Rev 3",
                    status=CURRENT,
                    issued="2026-10-27",
                    sections=[
                        SectionText(
                            heading="Fall protection",
                            page=1,
                            lines=[
                                "Fall protection is required for work at heights of 6 ft "
                                "or more above a lower level.",
                            ],
                        ),
                        SectionText(
                            heading="Site traffic",
                            page=1,
                            lines=[
                                "The site speed limit is 5 mph for all vehicles.",
                            ],
                        ),
                    ],
                ),
            ],
        ),
        Document(
            doc_id="DWG-A301",
            kind="drawing_note",
            title="Drawing Notes — Sheet A-301, Building B Floor Plan",
            revisions=[
                Revision(
                    rev="Rev 2",
                    status=CURRENT,
                    issued="2026-11-12",
                    sections=[
                        SectionText(
                            heading="General notes",
                            page=1,
                            lines=[
                                "Embed plates at grid C4 are detailed on sheet S-501.",
                                "Fire extinguisher cabinets are recessed in the Corridor B walls.",
                            ],
                        ),
                    ],
                ),
            ],
        ),
    ]
