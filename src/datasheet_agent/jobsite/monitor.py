"""Pipeline monitoring: latency, cost, accuracy and adoption for the jobsite
assistant, computed from the same artifacts the rest of the repo already produces —
eval reports (accuracy), per-question trace rows (latency, cost) and a field-usage
log (adoption). The JD bullet this answers asks for all four monitored together;
here they are one function over three inputs, rendered to JSON + markdown.

Honesty note: the usage log shipped in golden/jobsite_usage.jsonl is synthetic
(invented field feedback for the fictional project, labelled as such wherever it
is rendered). Latency and cost come from real local runs of the eval; accuracy is
the frozen eval's pass rate. Nothing here is production telemetry.
"""

import math


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, math.ceil(pct / 100 * len(ordered)) - 1)
    return float(ordered[max(0, idx)])


def summarize_traces(rows: list[dict]) -> dict:
    lat = [r["latency_ms"] for r in rows if "latency_ms" in r]
    return {
        "questions": len(rows),
        "answered": sum(1 for r in rows if r.get("status") == "answered"),
        "refused": sum(1 for r in rows if r.get("status") == "refused"),
        "latency_p50_ms": _percentile(lat, 50),
        "latency_p95_ms": _percentile(lat, 95),
        "cost_usd": round(sum(r.get("cost_usd", 0.0) for r in rows), 6),
    }


def summarize_usage(rows: list[dict]) -> dict:
    questions = [r for r in rows if r.get("event") == "question"]
    feedback = [r for r in rows if r.get("event") == "feedback"]
    helpful = [r for r in feedback if r.get("helpful")]
    minutes = sum(r.get("minutes_saved", 0) for r in feedback if r.get("helpful"))
    return {
        "active_users": len({r["user"] for r in rows}),
        "questions_logged": len(questions),
        "feedback_events": len(feedback),
        "helpful_share": round(len(helpful) / len(feedback), 3) if feedback else 0.0,
        "minutes_saved_est": minutes,
        "hours_saved_est": round(minutes / 60, 1),
        "by_role": sorted({r["role"] for r in rows}),
    }


def build_monitoring(
    eval_report: dict, trace_rows: list[dict], usage_rows: list[dict], events: list[dict]
) -> dict:
    return {
        "accuracy": {
            "frozen_eval_passed": eval_report["passed"],
            "frozen_eval_total": eval_report["total"],
            "pass_rate": round(eval_report["passed"] / eval_report["total"], 3),
            "by_category": eval_report["by_category"],
        },
        "latency_cost": summarize_traces(trace_rows),
        "adoption": summarize_usage(usage_rows),
        "connector_events": {
            "applied": sum(1 for e in events if e.get("applied")),
            "rejected": sum(1 for e in events if not e.get("applied")),
            "details": [e.get("detail", "") for e in events],
        },
        "sources": {
            "accuracy": "frozen jobsite eval (golden/jobsite_test.jsonl), run locally",
            "latency_cost": "trace rows written by the eval run (no model calls, $0)",
            "adoption": "SYNTHETIC usage log (golden/jobsite_usage.jsonl) — invented "
            "field feedback for the fictional project, not production telemetry",
        },
    }


def render_markdown(m: dict) -> str:
    a, lc, ad, ce = m["accuracy"], m["latency_cost"], m["adoption"], m["connector_events"]
    cats = "\n".join(
        f"| {name} | {c['passed']}/{c['total']} |" for name, c in sorted(a["by_category"].items())
    )
    acc = f"{a['frozen_eval_passed']}/{a['frozen_eval_total']} ({a['pass_rate']:.0%})"
    qs = f"{lc['questions']} ({lc['answered']} answered, {lc['refused']} refused)"
    lat = f"{lc['latency_p50_ms']:.0f} ms / {lc['latency_p95_ms']:.0f} ms"
    helpful = f"{ad['helpful_share']:.0%} of {ad['feedback_events']} events"
    return f"""# Jobsite pipeline monitoring

One surface over the four signals the pipeline is supposed to be watched on:
accuracy, latency, cost, adoption — plus the connector events that keep the
index current. Sources are named under the table; the adoption log is synthetic.

| Signal | Value |
|---|---:|
| Frozen eval (accuracy) | {acc} |
| Questions in trace sample | {qs} |
| Latency p50 / p95 | {lat} |
| Cost of trace sample | ${lc["cost_usd"]:.4f} |
| Connector events applied / rejected | {ce["applied"]} / {ce["rejected"]} |
| Active field users (synthetic log) | {ad["active_users"]} |
| Answers rated helpful (synthetic log) | {helpful} |
| Time saved, estimated (synthetic log) | {ad["hours_saved_est"]} h |

Accuracy by category:

| Category | Passed |
|---|---:|
{cats}

Connector events: {"; ".join(ce["details"]) or "none"}.

Sources: accuracy — {m["sources"]["accuracy"]}; latency/cost — {m["sources"]["latency_cost"]};
adoption — {m["sources"]["adoption"]}.
"""
