"""Frozen matchday eval: the extension's equivalent of scripts/eval_jobsite.py.

Verifies the frozen set's hash first (aborts on mismatch), then runs every
case in golden/matchday_test.jsonl through the matchday scoring functions
and writes reports/matchday-eval-test.{json,md} for the default extractive
path. With --backend local, the QA cases run through the local open-weight
answerer instead and the reports land in reports/matchday-eval-local.*;
if the local model cannot be loaded, the run reports NOT RUN and exits 3.

    uv run python scripts/eval_matchday.py [--backend local]
"""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from datasheet_agent.matchday.fixtures import FixtureStore  # noqa: E402
from datasheet_agent.matchday.scoring import score_case  # noqa: E402
from datasheet_agent.matchday.store import MatchdayStore  # noqa: E402

GOLDEN = ROOT / "golden"

# Frozen set version. v2 (Dec 13, 2026) re-freeze: case n01's abstention
# probe was reworded from a real club name to an invented club (Veldhaven
# SC) that is not in the synthetic corpus, to meet the build's no-real-names
# limit. Probe wording only: no expected answers or labels changed.
SET_VERSION = "v2"
SET_NOTE = (
    "Frozen set v2: case n01 reworded (real club name replaced with the "
    "invented club Veldhaven SC); no expected answers or labels changed."
)


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["default", "local"], default="default")
    args = parser.parse_args()

    frozen = GOLDEN / "matchday_test.jsonl"
    expected = (GOLDEN / "matchday_test.sha256").read_text().split()[0]
    actual = hashlib.sha256(frozen.read_bytes()).hexdigest()
    if actual != expected:
        print(f"FROZEN SET CHANGED: {actual} != {expected}", file=sys.stderr)
        return 2

    answerer = None
    backend_name = "extractive (default)"
    if args.backend == "local":
        from datasheet_agent.matchday.local_llm import (
            LocalModelAnswerer,
            LocalModelUnavailable,
        )

        answerer = LocalModelAnswerer()
        backend_name = answerer.name
        try:
            answerer.compose("Warm-up question?", ["Warm-up evidence sentence."])
        except LocalModelUnavailable as e:
            print(f"LOCAL PATH NOT RUN: {e}", file=sys.stderr)
            return 3

    store = MatchdayStore()
    fixtures = FixtureStore()
    cases = load_jsonl(frozen)
    results = []
    for case in cases:
        score = score_case(case, store, fixtures, answerer=answerer)
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "kind": case["kind"],
                "question": case.get("question", case.get("tool", "")),
                "passed": score.passed,
                "notes": score.notes,
                "detail": score.detail,
            }
        )
    by_category = {}
    for cat, grp in sorted(
        ((c, [r for r in results if r["category"] == c]) for c in {r["category"] for r in results}),
        key=lambda t: t[0],
    ):
        by_category[cat] = {
            "passed": sum(1 for r in grp if r["passed"]),
            "total": len(grp),
        }
    report = {
        "backend": backend_name,
        "frozen_set_version": SET_VERSION,
        "frozen_set_note": SET_NOTE,
        "frozen_set_sha256": actual,
        "passed": sum(1 for r in results if r["passed"]),
        "total": len(results),
        "by_category": by_category,
        "results": results,
    }
    suffix = "local" if args.backend == "local" else "test"
    out_json = ROOT / "reports" / f"matchday-eval-{suffix}.json"
    out_md = ROOT / "reports" / f"matchday-eval-{suffix}.md"
    out_json.write_text(json.dumps(report, indent=2) + "\n")
    lines = [
        f"# Matchday frozen eval ({backend_name})",
        "",
        f"Passed {report['passed']} of {report['total']} cases "
        f"(golden/matchday_test.jsonl, frozen set {SET_VERSION}, "
        f"sha256 {actual[:12]}...).",
        "",
        SET_NOTE,
        "",
        "| Category | Passed | Total |",
        "|---|---|---|",
    ]
    for cat, s in by_category.items():
        lines.append(f"| {cat} | {s['passed']} | {s['total']} |")
    lines += ["", "## Cases", ""]
    for r in results:
        mark = "PASS" if r["passed"] else "FAIL"
        lines.append(f"- [{mark}] {r['id']} ({r['category']}): {r['question']}")
        for n in r["notes"]:
            lines.append(f"  - {n}")
    out_md.write_text("\n".join(lines) + "\n")
    counts = Counter(r["category"] for r in results)
    print(f"backend={backend_name} passed={report['passed']}/{report['total']} {dict(counts)}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
