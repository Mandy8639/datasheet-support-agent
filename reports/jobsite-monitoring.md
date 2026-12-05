# Jobsite pipeline monitoring

One surface over the four signals the pipeline is supposed to be watched on:
accuracy, latency, cost, adoption — plus the connector events that keep the
index current. Sources are named under the table; the adoption log is synthetic.

| Signal | Value |
|---|---:|
| Frozen eval (accuracy) | 16/16 (100%) |
| Questions in trace sample | 16 (11 answered, 5 refused) |
| Latency p50 / p95 | 0 ms / 1 ms |
| Cost of trace sample | $0.0000 |
| Connector events applied / rejected | 1 / 0 |
| Active field users (synthetic log) | 3 |
| Answers rated helpful (synthetic log) | 86% of 7 events |
| Time saved, estimated (synthetic log) | 1.9 h |

Accuracy by category:

| Category | Passed |
|---|---:|
| abstention | 4/4 |
| citation_current_revision | 2/2 |
| conflicting_records | 1/1 |
| grounded_answer | 6/6 |
| supersession | 3/3 |

Connector events: SPEC-033000: Rev 1 superseded, Rev 2 now current.

Sources: accuracy — frozen jobsite eval (golden/jobsite_test.jsonl), run locally; latency/cost — trace rows written by the eval run (no model calls, $0);
adoption — SYNTHETIC usage log (golden/jobsite_usage.jsonl) — invented field feedback for the fictional project, not production telemetry.
