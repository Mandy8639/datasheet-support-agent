"""Integrity of the frozen jobsite set, mirroring tests/test_golden.py: hash lock,
category coverage, and gold citations that point at real corpus locations.

One rule differs from the datasheet set by design: jobsite *questions* must not
appear in code, but the *evidence* is the corpus itself (src/.../jobsite/corpus.py)
— an extractive assistant can only answer from documents it holds. The hash lock
is what freezes this set.
"""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "golden"


def load_cases() -> list[dict]:
    return [json.loads(line) for line in (GOLDEN / "jobsite_test.jsonl").read_text().splitlines()]


def test_frozen_jobsite_set_unchanged():
    expected = (GOLDEN / "jobsite_test.sha256").read_text().split()[0]
    actual = hashlib.sha256((GOLDEN / "jobsite_test.jsonl").read_bytes()).hexdigest()
    assert actual == expected, "golden/jobsite_test.jsonl changed after it was frozen"


def test_case_ids_unique_and_categories_cover_the_claims():
    cases = load_cases()
    assert len({c["id"] for c in cases}) == len(cases)
    categories = {c["category"] for c in cases}
    # Every capability the extension claims has at least one frozen case.
    assert categories == {
        "grounded_answer",
        "supersession",
        "citation_current_revision",
        "conflicting_records",
        "abstention",
    }


def test_refusal_cases_have_no_gold_and_answer_cases_do():
    for case in load_cases():
        if case["answer"]["type"] == "refuse":
            assert case["gold"] == []
        else:
            assert case["gold"], case["id"]


def test_gold_citations_point_at_real_corpus_locations():
    from datasheet_agent.jobsite.corpus import corpus

    docs = {d.doc_id: d for d in corpus()}
    for case in load_cases():
        for gold in case["gold"]:
            doc = docs[gold["doc_id"]]
            found = any(
                s.heading == gold["section"] and s.page == gold["page"]
                for r in doc.revisions
                for s in r.sections
            )
            assert found, f"{case['id']}: no section {gold['section']!r} in {gold['doc_id']}"


def test_no_jobsite_question_leaks_into_prompts():
    text = "\n".join(
        p.read_text(errors="ignore") for p in (ROOT / "prompts").rglob("*") if p.is_file()
    )
    norm = " ".join(text.lower().split())
    leaked = [c["id"] for c in load_cases() if " ".join(c["question"].lower().split()) in norm]
    assert not leaked, f"jobsite questions found in prompts: {leaked}"


def test_events_file_is_valid_and_references_real_revisions():
    from datasheet_agent.jobsite.corpus import corpus

    events = json.loads((GOLDEN / "jobsite" / "events.json").read_text())["events"]
    assert events, "the eval needs its frozen event sequence"
    docs = {d.doc_id: d for d in corpus()}
    for event in events:
        assert event["type"] in {"revision_issued", "revision_withdrawn"}
        assert re.fullmatch(r"[A-Z0-9-]+", event["doc_id"])
        docs[event["doc_id"]].revision(event["rev"])  # raises if the revision is invented
