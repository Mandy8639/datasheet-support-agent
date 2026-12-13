"""Build the GitHub Pages demo in docs/ from the frozen-eval and monitoring reports.

The demo is a single static page with the report data inlined (and mirrored to
docs/snapshot.json): no API, no build step, nothing to call at runtime — the same
frozen-data pattern as the other portfolio demos. Run scripts/eval_jobsite.py
first, then:

    uv run python scripts/build_jobsite_demo.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Jobsite Document Assistant — Datasheet Support Agent extension</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 60rem;
         padding: 0 1rem; line-height: 1.5; color: #1a1a1a; }
  h1 { font-size: 1.6rem; } h2 { margin-top: 2rem; font-size: 1.2rem; }
  table { border-collapse: collapse; width: 100%; margin: 1rem 0; font-size: .92rem; }
  th, td { border: 1px solid #ccc; padding: .4rem .6rem; text-align: left;
           vertical-align: top; }
  th { background: #f2f2f2; }
  .pass { color: #137333; font-weight: 600; } .fail { color: #b3261e; font-weight: 600; }
  .card { border: 1px solid #ccc; border-radius: .5rem; padding: 1rem; margin: 1rem 0; }
  .warn { background: #fff8e1; border: 1px solid #f0d48a; border-radius: .5rem;
          padding: .8rem 1rem; }
  code { background: #f2f2f2; padding: 0 .3rem; border-radius: .25rem; }
  .cite { color: #555; font-size: .85rem; }
</style>
</head>
<body>
<h1>Jobsite Document Assistant</h1>
<p>An extension of the <a href="https://github.com/Mandy8639/datasheet-support-agent">
datasheet-support-agent</a>: the same pipeline (page-bounded chunking, verbatim
grounded answers, current-source citations, refusal when the documents don't say)
pointed at a construction project's documents — specs, submittals, the RFI log,
daily logs, the safety plan — with an event-driven connector that releases new
revisions so a superseded spec stops being the retrieved source.</p>
<p>Also in this repo: the <a href="./matchday.html">Matchday Intelligence</a>
extension (synthetic league corpus, approval-gated publishing workflow).</p>

<div class="warn"><strong>Synthetic demo.</strong> The project (“Meridian Cold
Storage — Building B”), every document, value and usage log on this page are
invented for the demo. No real ARCO project data; no construction-domain
employment is claimed. See the README's “What this does NOT claim”.</div>

<h2>The stale-spec problem, fixed by an event</h2>
<div class="card" id="probe"></div>

<h2>Frozen evaluation</h2>
<p id="eval-summary"></p>
<table id="eval-table"><thead><tr><th>Case</th><th>Category</th><th>Question</th>
<th>Answer</th><th>Citation</th><th>Result</th></tr></thead><tbody></tbody></table>

<h2>Pipeline monitoring</h2>
<div class="card" id="monitoring"></div>

<script>
const SNAPSHOT = __SNAPSHOT__;
const probe = SNAPSHOT.eval.probe;
document.getElementById('probe').innerHTML =
  '<p><strong>Question:</strong> ' + probe.question + '</p>' +
  '<p>Before the document-control event: “' + probe.before_event + '” ' +
  '<span class="cite">(cited ' + probe.before_citations.map(c =>
    c.doc_id + ' ' + c.rev).join(', ') + ')</span></p>' +
  '<p>After the <code>revision_issued</code> event released Rev 2, the same ' +
  'question is answered from Rev 2 (case <code>js01</code> below) — and a fact ' +
  'Rev 2 deleted is refused, not served from the stale revision.</p>';
const ev = SNAPSHOT.eval;
document.getElementById('eval-summary').textContent =
  'Passed ' + ev.passed + '/' + ev.total + ' on the frozen set ' +
  '(golden/jobsite_test.jsonl, hash-locked), run once against the post-event store.';
const tbody = document.querySelector('#eval-table tbody');
for (const r of ev.results) {
  const tr = document.createElement('tr');
  const cites = r.citations.map(c =>
    c.doc_id + ' ' + c.rev + ', ' + c.section + ', p. ' + c.page).join('; ');
  tr.innerHTML = '<td><code>' + r.id + '</code></td><td>' + r.category + '</td><td>' +
    r.question + '</td><td>' + r.answer + '</td><td class="cite">' + cites +
    '</td><td class="' + (r.passed ? 'pass' : 'fail') + '">' +
    (r.passed ? 'pass' : 'fail') + '</td>';
  tbody.appendChild(tr);
}
const m = SNAPSHOT.monitoring, a = m.accuracy, lc = m.latency_cost, ad = m.adoption;
document.getElementById('monitoring').innerHTML =
  '<p><strong>Accuracy:</strong> ' + a.frozen_eval_passed + '/' + a.frozen_eval_total +
  ' on the frozen eval.</p>' +
  '<p><strong>Latency / cost (eval run):</strong> p50 ' + lc.latency_p50_ms +
  ' ms, p95 ' + lc.latency_p95_ms + ' ms, $' + lc.cost_usd.toFixed(4) +
  ' — no model calls; answers are verbatim document sentences.</p>' +
  '<p><strong>Adoption (synthetic usage log, labelled as such in the repo):</strong> ' +
  ad.active_users + ' active field users, ' + (ad.helpful_share * 100).toFixed(0) +
  '% of feedback rated helpful, ~' + ad.hours_saved_est + ' h saved.</p>' +
  '<p><strong>Connector events:</strong> ' + m.connector_events.details.join('; ') +
  '</p>';
</script>
</body>
</html>
"""


def main() -> int:
    reports = ROOT / "reports"
    eval_report = json.loads((reports / "jobsite-eval-test.json").read_text())
    monitoring = json.loads((reports / "jobsite-monitoring.json").read_text())
    snapshot = {"eval": eval_report, "monitoring": monitoring}
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "snapshot.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    html = TEMPLATE.replace("__SNAPSHOT__", json.dumps(snapshot))
    (docs / "index.html").write_text(html)
    print(f"demo written: {docs / 'index.html'} ({len(html)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
