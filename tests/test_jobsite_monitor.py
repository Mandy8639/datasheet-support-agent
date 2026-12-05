"""Monitoring: latency/cost from trace rows, accuracy from the eval report,
adoption from the (synthetic, labelled) usage log."""

from datasheet_agent.jobsite.monitor import build_monitoring, summarize_traces, summarize_usage

TRACES = [
    {"status": "answered", "latency_ms": 10, "cost_usd": 0.0},
    {"status": "answered", "latency_ms": 20, "cost_usd": 0.0},
    {"status": "refused", "latency_ms": 30, "cost_usd": 0.0},
    {"status": "answered", "latency_ms": 40, "cost_usd": 0.0},
]
USAGE = [
    {"user": "pm-1", "role": "project manager", "event": "question"},
    {
        "user": "pm-1",
        "role": "project manager",
        "event": "feedback",
        "helpful": True,
        "minutes_saved": 30,
    },  # fmt: skip
    {"user": "supt-1", "role": "superintendent", "event": "question"},
    {
        "user": "supt-1",
        "role": "superintendent",
        "event": "feedback",
        "helpful": False,
        "minutes_saved": 0,
    },  # fmt: skip
]
EVAL = {"passed": 15, "total": 16, "by_category": {"grounded_answer": {"passed": 6, "total": 6}}}


def test_trace_summary_counts_and_percentiles():
    s = summarize_traces(TRACES)
    assert s["questions"] == 4 and s["answered"] == 3 and s["refused"] == 1
    assert s["latency_p50_ms"] == 20
    assert s["latency_p95_ms"] == 40
    assert s["cost_usd"] == 0.0


def test_usage_summary_adoption_math():
    s = summarize_usage(USAGE)
    assert s["active_users"] == 2
    assert s["questions_logged"] == 2
    assert s["helpful_share"] == 0.5
    assert s["minutes_saved_est"] == 30  # unhelpful feedback saves nothing
    assert s["hours_saved_est"] == 0.5
    assert s["by_role"] == ["project manager", "superintendent"]


def test_empty_inputs_are_zero_not_errors():
    assert summarize_traces([])["latency_p95_ms"] == 0.0
    assert summarize_usage([])["helpful_share"] == 0.0


def test_build_monitoring_combines_all_four_signals():
    m = build_monitoring(EVAL, TRACES, USAGE, [{"applied": True, "detail": "x"}])
    assert m["accuracy"]["pass_rate"] == 0.938
    assert m["latency_cost"]["questions"] == 4
    assert m["adoption"]["active_users"] == 2
    assert m["connector_events"]["applied"] == 1
    # The synthetic source of the adoption numbers is labelled, never hidden.
    assert "SYNTHETIC" in m["sources"]["adoption"]
