"""Deterministic scoring of one jobsite response against one frozen case.

pass = content correct AND (for answerable cases) a citation to the gold document at
its CURRENT revision, gold section and gold page. A citation to a superseded
revision fails even when the words are right — citing the stale spec is the field
failure this eval exists to catch. Refusal cases pass only if the assistant refused.
"""

from dataclasses import dataclass, field

from datasheet_agent.jobsite.qa import JobsiteResponse
from datasheet_agent.jobsite.store import JobsiteStore


@dataclass
class JobsiteScore:
    passed: bool
    content_ok: bool
    citation_ok: bool
    refused: bool
    notes: list[str] = field(default_factory=list)


def score_case(case: dict, resp: JobsiteResponse, store: JobsiteStore) -> JobsiteScore:
    ans = case["answer"]
    refused = resp.status == "refused"
    notes: list[str] = []
    if ans["type"] == "refuse":
        if not refused:
            notes.append("answered a question the current documents don't support")
        return JobsiteScore(
            passed=refused, content_ok=refused, citation_ok=True, refused=refused, notes=notes
        )
    if refused:
        notes.append(f"refused ({resp.refusal_reason})")
        return JobsiteScore(
            passed=False, content_ok=False, citation_ok=False, refused=True, notes=notes
        )
    text = resp.text.lower()
    content_ok = all(s.lower() in text for s in ans.get("must_include", []))
    if not content_ok:
        notes.append("wrong or missing content")
    leaked = [s for s in ans.get("must_not_contain", []) if s.lower() in text]
    if leaked:
        content_ok = False
        notes.append(f"stale content present: {leaked}")
    citation_ok = False
    for gold in case.get("gold", []):
        current = store.document(gold["doc_id"]).current_revision()
        want_rev = current.rev if gold["rev"] == "current" and current else gold["rev"]
        for c in resp.citations:
            if (
                c.doc_id == gold["doc_id"]
                and c.rev == want_rev
                and c.section == gold["section"]
                and c.page == gold["page"]
            ):
                citation_ok = True
    if not citation_ok:
        notes.append(f"no citation to the gold current revision (cited {resp.citations})")
    if resp.violations:
        notes.append(f"guardrail violations: {resp.violations}")
    return JobsiteScore(
        passed=content_ok and citation_ok and not resp.violations,
        content_ok=content_ok,
        citation_ok=citation_ok,
        refused=False,
        notes=notes,
    )
