"""Frozen jobsite eval: the extension's equivalent of scripts/eval_e2e.py.

Verifies the frozen set's hash first (aborts on mismatch, like the datasheet gate),
probes the curing question BEFORE the connector event (the answer must be the Rev 1
value), applies the frozen event sequence from golden/jobsite/events.json, then runs
every case in golden/jobsite_test.jsonl against the post-event store and scores it
deterministically. Writes reports/jobsite-eval-test.{json,md} and the monitoring
report (reports/jobsite-monitoring.{json,md}). No model calls; runs offline.

    uv run python scripts/eval_jobsite.py
"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from datasheet_agent.jobsite.connectors import apply_events  # noqa: E402
from datasheet_agent.jobsite.corpus import corpus  # noqa: E402
from datasheet_agent.jobsite.monitor import build_monitoring, render_markdown  # noqa: E402
from datasheet_agent.jobsite.qa import ask  # noqa: E402
from datasheet_agent.jobsite.scoring import score_case  # noqa: E402
from datasheet_agent.jobsite.store import JobsiteStore  # noqa: E402

GOLDEN = ROOT / "golden"
PROBE_QUESTION = "What is the minimum moist curing period in the current concrete spec?"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main() -> int:
    frozen = GOLDEN / "jobsite_test.jsonl"
    expected = (GOLDEN / "jobsite_test.sha256").read_text().split()[0]
    actual = hashlib.sha256(frozen.read_bytes()).hexdigest()
    if actual != expected:
        print(f"FROZEN SET CHANGED: {actual} != {expected}", file=sys.stderr)
        return 2

    store = JobsiteStore(documents=corpus())
    probe_resp, _ = ask(store, PROBE_QUESTION)
    probe = {
        "question": PROBE_QUESTION,
        "before_event": probe_resp.text,
        "before_citations": [c.model_dump() for c in probe_resp.citations],
    }

    events = json.loads((GOLDEN / "jobsite" / "events.json").read_text())["events"]
    outcomes = apply_events(store, events)
    event_rows = [{"event": o.event, "applied": o.applied, "detail": o.detail} for o in outcomes]

    cases = load_jsonl(frozen)
    results, traces = [], []
    for case in cases:
        resp, trace = ask(store, case["question"])
        traces.append(trace)
        score = score_case(case, resp, store)
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "question": case["question"],
                "passed": score.passed,
                "content_ok": score.content_ok,
                "citation_ok": score.citation_ok,
                "refused": score.refused,
                "answer": resp.text,
                "citations": [c.model_dump() for c in resp.citations],
                "notes": score.notes,
            }
        )

    by_category: dict[str, dict] = {}
    for r in results:
        cat = by_category.setdefault(r["category"], {"passed": 0, "total": 0})
        cat["total"] += 1
        cat["passed"] += int(r["passed"])
    report = {
        "passed": sum(r["passed"] for r in results),
        "total": len(results),
        "by_category": by_category,
        "probe": probe,
        "events": event_rows,
        "results": results,
    }
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "jobsite-eval-test.json").write_text(json.dumps(report, indent=2) + "\n")

    lines = [
        "# Jobsite evaluation (frozen set, post-event state)",
        "",
        "Every case run once against the store after the frozen connector event "
        "(SPEC-033000 Rev 2 released). Scored deterministically "
        "(`src/datasheet_agent/jobsite/scoring.py`): content correct AND a citation "
        "to the gold document at its current revision.",
        "",
        f"**Passed: {report['passed']}/{report['total']}**",
        "",
        "| Category | Passed |",
        "|---|---:|",
    ]
    lines += [f"| {k} | {v['passed']}/{v['total']} |" for k, v in sorted(by_category.items())]
    lines += [
        "",
        f"Pre-event probe — “{probe['question']}” answered from Rev 1 before the "
        f"event: “{probe['before_event']}” After the event the same question is case "
        "js01 and must cite Rev 2.",
        "",
        "## Failures",
        "",
    ]
    failures = [r for r in results if not r["passed"]]
    lines += [f"- `{r['id']}` ({r['category']}): {'; '.join(r['notes'])}" for r in failures]
    if not failures:
        lines.append("- none")
    (reports / "jobsite-eval-test.md").write_text("\n".join(lines) + "\n")

    usage = load_jsonl(GOLDEN / "jobsite_usage.jsonl")
    monitoring = build_monitoring(report, traces, usage, event_rows)
    (reports / "jobsite-monitoring.json").write_text(json.dumps(monitoring, indent=2) + "\n")
    (reports / "jobsite-monitoring.md").write_text(render_markdown(monitoring))

    print(f"jobsite eval: {report['passed']}/{report['total']}")
    for r in failures:
        print(f"  FAIL {r['id']}: {'; '.join(r['notes'])}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
