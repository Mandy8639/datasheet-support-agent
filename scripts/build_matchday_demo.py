"""Build the Matchday section of the GitHub Pages demo in docs/.

Writes docs/matchday.html plus docs/matchday-snapshot.json from the frozen
eval reports and a live run of the workflow's approval scenario: no API, no
build step, nothing to call at runtime. Run the evals first:

    uv run python scripts/eval_matchday.py
    uv run python scripts/eval_matchday.py --backend local   (optional)
    uv run python scripts/build_matchday_demo.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from datasheet_agent.matchday.corpus import load_corpus  # noqa: E402
from datasheet_agent.matchday.fixtures import FixtureStore  # noqa: E402
from datasheet_agent.matchday.gate import ExecutionLedger  # noqa: E402
from datasheet_agent.matchday.qa import ask  # noqa: E402
from datasheet_agent.matchday.store import MatchdayStore  # noqa: E402
from datasheet_agent.matchday.workflow import resume_workflow, run_workflow  # noqa: E402

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Matchday Intelligence - Datasheet Support Agent extension</title>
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
<h1>Matchday Intelligence</h1>
<p>An extension of the <a href="https://github.com/Mandy8639/datasheet-support-agent">
datasheet-support-agent</a>: one retrieval index over a league's match reports,
press-conference transcripts, video-clip frame captions, operations documents
and fan FAQs, answering with citations or refusing; a LangGraph workflow whose
publish step waits behind a deterministic human-approval gate; and the same
answering path re-run through a small open-weight model on local CPU.
Back to the <a href="./index.html">jobsite demo</a>.</p>

<div class="warn"><strong>Synthetic demo.</strong> The league, every club,
player, venue, quote and result on this page are invented for the demo. No
real league data is used and no sports-domain employment is claimed. See the
README's Matchday section for what this does and does not claim.</div>

<h2>Corpus</h2>
<p id="corpus-summary"></p>
<table id="corpus-table"><thead><tr><th>Document</th><th>Kind</th><th>Title</th>
</tr></thead><tbody></tbody></table>

<h2>Sample questions, answered with citations</h2>
<div id="samples"></div>

<h2>The approval gate, end to end</h2>
<div class="card" id="workflow-trace"></div>

<h2>Frozen evaluation: default path</h2>
<p id="eval-default-summary"></p>
<table id="eval-default-table"><thead><tr><th>Case</th><th>Category</th>
<th>Question</th><th>Result</th></tr></thead><tbody></tbody></table>

<h2>Frozen evaluation: local open-weight path</h2>
<p id="eval-local-summary"></p>
<table id="eval-local-table"><thead><tr><th>Case</th><th>Category</th>
<th>Question</th><th>Result</th></tr></thead><tbody></tbody></table>

<script>
const SNAPSHOT = __SNAPSHOT__;
const counts = {};
for (const d of SNAPSHOT.corpus) counts[d.kind] = (counts[d.kind] || 0) + 1;
document.getElementById('corpus-summary').textContent =
  SNAPSHOT.corpus.length + ' documents: ' +
  Object.entries(counts).map(([k, v]) => v + ' ' + k).join(', ') + '.';
const ct = document.querySelector('#corpus-table tbody');
for (const d of SNAPSHOT.corpus) {
  const tr = document.createElement('tr');
  tr.innerHTML = '<td><code></code></td><td></td><td></td>';
  tr.children[0].firstChild.textContent = d.doc_id;
  tr.children[1].textContent = d.kind;
  tr.children[2].textContent = d.title;
  ct.appendChild(tr);
}
const samples = document.getElementById('samples');
for (const s of SNAPSHOT.samples) {
  const div = document.createElement('div');
  div.className = 'card';
  const cites = s.citations.map(c => c.doc_id + ' (' + c.locator + ')').join('; ');
  div.innerHTML = '<strong></strong><p></p><p class="cite"></p>';
  div.children[0].textContent = s.question;
  div.children[1].textContent = s.answer;
  div.children[2].textContent = s.citations.length ? 'Cited: ' + cites : 'Refused.';
  samples.appendChild(div);
}
const w = SNAPSHOT.workflow;
document.getElementById('workflow-trace').innerHTML =
  '<p><strong>Request:</strong> ' + w.question + '</p>' +
  '<p>Draft composed from retrieved evidence, then the gate classified the ' +
  'publish action as <strong>hold</strong>: status after the first run was ' +
  '<code>' + w.after_run + '</code> with ' + w.published_before_approval +
  ' publishes executed. After human approval the status was <code>' +
  w.after_approval + '</code> with ' + w.published_after_approval +
  ' publish executed. Resuming the same held run a second time returned ' +
  '<code>' + w.after_second_resume + '</code> and the publish count stayed ' +
  w.published_after_second_resume + ' (at-most-once within this single ' +
  'process; the execution ledger is in-memory, so the guarantee does not ' +
  'persist across restarts).</p>' +
  '<p><strong>Draft:</strong> ' + w.draft + '</p>';
function fillEval(prefix, report, note) {
  const el = document.getElementById(prefix + '-summary');
  if (!report) { el.textContent = note; return; }
  el.textContent = 'Passed ' + report.passed + ' of ' + report.total +
    ' cases (' + report.backend + '). Per category: ' +
    Object.entries(report.by_category)
      .map(([k, v]) => k + ' ' + v.passed + '/' + v.total).join(', ') + '.';
  const tb = document.querySelector('#' + prefix + '-table tbody');
  for (const r of report.results) {
    const tr = document.createElement('tr');
    tr.innerHTML = '<td><code></code></td><td></td><td></td><td></td>';
    tr.children[0].firstChild.textContent = r.id;
    tr.children[1].textContent = r.category;
    tr.children[2].textContent = r.question;
    tr.children[3].innerHTML = r.passed
      ? '<span class="pass">PASS</span>' : '<span class="fail">FAIL</span>';
    tb.appendChild(tr);
  }
}
fillEval('eval-default', SNAPSHOT.eval_default, 'Default eval report not found.');
fillEval('eval-local', SNAPSHOT.eval_local,
  'Local path NOT RUN in this snapshot build.');
</script>
</body>
</html>
"""

SAMPLE_QUESTIONS = [
    "What did the Harbor City coach say about Dario Venn, and what does the "
    "clip show on his winning goal?",
    "What was the attendance for the Kingsbridge Athletic match against Westmere City?",
    "Under the league's severe weather delay policy, when is play suspended "
    "and when does it resume?",
    "What is the salary cap for next season?",
]


def main() -> int:
    store = MatchdayStore()
    fixtures = FixtureStore()
    docs = load_corpus()
    samples = []
    for q in SAMPLE_QUESTIONS:
        resp, _ = ask(store, q)
        samples.append(
            {
                "question": q,
                "answer": resp.text,
                "status": resp.status,
                "citations": [c.model_dump() for c in resp.citations],
            }
        )
    ledger = ExecutionLedger()
    question = "Draft a fan summary of Harbor City FC's win over Northgate United and publish it"
    held = run_workflow(store, fixtures, ledger, question, action_id="demo-publish")
    before = ledger.count("publish")
    published = resume_workflow(store, fixtures, ledger, held, approve=True)
    after = ledger.count("publish")
    second = resume_workflow(store, fixtures, ledger, held, approve=True)
    workflow = {
        "question": question,
        "draft": held.get("draft", ""),
        "after_run": held.get("status"),
        "published_before_approval": before,
        "after_approval": published.get("status"),
        "published_after_approval": after,
        "after_second_resume": second.get("status"),
        "published_after_second_resume": ledger.count("publish"),
    }

    def load_report(name):
        path = ROOT / "reports" / name
        return json.loads(path.read_text()) if path.exists() else None

    snapshot = {
        "corpus": [{"doc_id": d.doc_id, "kind": d.kind, "title": d.title} for d in docs],
        "samples": samples,
        "workflow": workflow,
        "eval_default": load_report("matchday-eval-test.json"),
        "eval_local": load_report("matchday-eval-local.json"),
    }
    docs_dir = ROOT / "docs"
    (docs_dir / "matchday-snapshot.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    html = TEMPLATE.replace("__SNAPSHOT__", json.dumps(snapshot))
    (docs_dir / "matchday.html").write_text(html)
    print(f"demo written: {docs_dir / 'matchday.html'} ({len(html)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
