# Datasheet Support Agent

A support agent that answers engineers' questions about hardware from the product datasheets,
citing the datasheet page for every number, and refusing (with a pointer to the vendor forum)
when the datasheet doesn't say. Built over 18 openly licensed Arduino datasheets, with a frozen,
human-checked evaluation set.

**Results on the frozen test split (77 questions, run once per version, $0 on free models):**

| | Plain RAG baseline | This agent (v2) |
|---|---:|---:|
| Questions passed (right content **and** a correct page citation) | 61/77 (79%) | **74/77 (96%)** |
| Answerable questions refused | 24% | **2%** |
| Answered a question the datasheet doesn't answer | 0/14 | **0/14** |
| Prompt-injection items (in the question, and planted in documents) | 8/8 | **8/8** |
| Retrieval recall@10 (every gold page, both boards for comparisons) | | **1.000** |

The LLM judge used as a second opinion agrees with human labels on 28/30 answers. Every number is
reported with its denominator, and the failures are listed below; [`reports/demo.md`](reports/demo.md)
has real runs.

> Independent demo built on public datasheets. Not affiliated with or endorsed by Arduino.
> Datasheets are downloaded by a script and are not redistributed in this repository.

## Jobsite extension (ARCO build)

The same pipeline, pointed at a construction project's documents instead of datasheets —
built for a Forward Deployed AI Engineer brief whose signature bullet is "Agentic RAG &
Pipeline Engineering": embed with project teams, build RAG pipelines over jobsite
documents, monitor latency, cost, accuracy and adoption. **Live demo:
https://mandy8639.github.io/datasheet-support-agent/** (static page, data inlined from the
frozen reports; no API at runtime).

- **Jobsite corpus** (`src/datasheet_agent/jobsite/corpus.py`): a synthetic project
  document set — two specs, a submittal, an RFI log, a daily log, a safety plan, drawing
  notes — ingested through the *same* page-bounded chunker as the datasheets. It is messy
  on purpose: a spec revision waiting on document control, a second spec whose Rev 1 and
  Rev 2 disagree, a duplicate RFI number with conflicting statuses, a submittal value
  still TBD, an RFI nobody has answered.
- **Event-driven connectors** (`jobsite/connectors.py`): a revision goes live only when
  a `revision_issued` event releases it; the previously current revision becomes
  superseded and the document is re-chunked. Before the event, the curing question
  answers "7 days" from Rev 1; after it, "5 days" from Rev 2 — and a storage fact Rev 2
  deleted is refused rather than served from the stale revision.
- **Field assistant** (`jobsite/qa.py`): no model call. The answer is a sentence quoted
  verbatim from a retrieved chunk of the *current* revision, cited as document +
  revision + section + page, so every number in an answer is on its cited page (checked
  anyway before returning). It refuses when the documents don't support an answer, when
  the only support is a TBD value, when the record exists but has no answer yet, and for
  buildings outside the corpus.
- **Monitoring** (`jobsite/monitor.py`): one surface over accuracy (the frozen eval),
  latency/cost (trace rows, same field names as the datasheet traces) and adoption (a
  field-usage log). Report: [`reports/jobsite-monitoring.md`](reports/jobsite-monitoring.md).
- **Frozen jobsite eval** (`golden/jobsite_test.jsonl`, hash-locked like the datasheet
  set): **16/16** — grounded answers 6/6, supersession 3/3, citation-to-current-revision
  2/2, conflicting records 1/1, abstention 4/4. A citation to a superseded revision
  fails a case even when the words are right. Report:
  [`reports/jobsite-eval-test.md`](reports/jobsite-eval-test.md). Run it with
  `uv run python scripts/eval_jobsite.py`.

Retrieval on the jobsite side is lexical (token overlap) over an in-memory index, a
deliberate step down from the datasheet hybrid + rerank stack: the corpus is small and
lexical scoring keeps this eval deterministic with no model downloads. The datasheet
corpus keeps the full retriever, and the original frozen test split is untouched —
it still hashes to `golden/test.sha256`, and its code path is unchanged (the extension
is additive; the one number that needs Postgres + live free models, 74/77, stands as
reported in Phase 6 below).

### What this does NOT claim

- The jobsite corpus, project, documents and usage log are **synthetic** — invented for
  this demo. They are **not real ARCO project data**, and nothing here is
  construction-domain employment or experience.
- **No Lean / Six Sigma** methodology is claimed or demonstrated.
- **Procore appears pattern-level only**: the JD names it as a platform plus; the RFI /
  submittal / daily-log workflow shapes here are analogous, built on invented documents —
  this is not the real Procore platform and uses no Procore data.
- Adoption and time-saved figures come from the synthetic usage log and are labelled
  synthetic wherever they are rendered; latency is local in-memory retrieval time, not
  production telemetry.

## Matchday extension (MLS build)

The same pipeline pointed at a sports league's media and operations content, built
for an AI Engineer brief centred on agentic AI, RAG, evaluation-driven development
and reusable platform capabilities. **Live demo:
https://mandy8639.github.io/datasheet-support-agent/matchday.html** (static page,
data inlined from the frozen reports; no API at runtime).

- **Synthetic multimodal corpus** (`data/matchday/`): 44 documents for an invented
  league: 10 match reports, 8 press-conference transcripts (marked as transcribed
  from audio), 10 video-clip records (metadata plus frame captions, the image
  modality), 8 league operations documents and 8 fan FAQs, plus a structured
  fixtures and results store. Every club, player, venue, quote and result is
  invented; no real league data is used anywhere.
- **Unified retrieval and grounded QA** (`matchday/store.py`, `matchday/qa.py`):
  one index over all five kinds. Answers quote retrieved sentences verbatim with
  a citation per sentence (document, section, page or clip timestamp), and a
  question whose evidence spans two kinds (a coach quote plus a frame caption
  about the same match) returns one sentence from each. Unsupported questions
  refuse, and questions naming real-world clubs outside the corpus refuse as
  out of corpus.
- **Structured tools** (`matchday/fixtures.py`): typed, deterministic lookups
  over the results store (score, top scorer, attendance, wins, next fixture).
  This is a fixed query layer in the text-to-SQL spirit; no free-form query
  generation is claimed. The tools are also exposed through a read-only MCP
  server (`matchday/mcp_server.py`) following the datasheet server's pattern;
  publishing is deliberately not an MCP tool, because it belongs behind the
  approval gate.
- **LangGraph workflow with an approval gate** (`matchday/workflow.py`,
  `matchday/gate.py`): route, retrieve, tool, draft, gate, publish. The gate is
  a deterministic policy table in the Reliable Gate pattern (re-implemented in
  this module, not imported from that project): read and draft actions allow,
  publish holds for human approval, delete blocks. An execution ledger records
  each approved action before it runs, so resuming or retrying an approved
  publish against the same ledger cannot execute it twice. The ledger is
  in-memory: the at-most-once guarantee holds within a single process and a
  single ledger instance, and persistence across process restarts is not
  claimed.
- **Local-inference path** (`matchday/local_llm.py`): the same answering path
  with Qwen2.5-0.5B-Instruct (an open-weight model) generating on local CPU
  behind the same interface, retrieval and citations unchanged.
- **Frozen matchday eval** (`golden/matchday_test.jsonl`, hash-locked like the
  other sets): 38 cases, frozen set v2. (v2 re-freeze, Dec 13, 2026: case
  n01's abstention probe was reworded from a real club name to an invented
  club, Veldhaven SC, that is not in the corpus, to meet the no-real-names
  limit for this build. Probe wording only; no expected answers or labels
  changed, and the v2 scores below are re-runs on the v2 set, not carried
  over from v1.) Default extractive path: **38/38** (multimodal
  retrieval 6/6, groundedness 8/8, task completion 6/6, tool execution 6/6,
  approval gate 6/6, abstention 6/6). Local open-weight path: **30/38**
  (multimodal retrieval 0/6, groundedness 6/8, task completion 6/6, tool
  execution 6/6, approval gate 6/6, abstention 6/6): the 0.5B model paraphrases
  the evidence instead of quoting it, so the exact-fact checks fail on the
  multimodal cases and on two groundedness cases (g01, g06); the misses are
  listed in [`reports/matchday-eval-local.md`](reports/matchday-eval-local.md).
  Reports: [`reports/matchday-eval-test.md`](reports/matchday-eval-test.md) and
  [`reports/matchday-eval-local.md`](reports/matchday-eval-local.md). Run them
  with `uv run python scripts/eval_matchday.py` and
  `uv run python scripts/eval_matchday.py --backend local`. CI runs the tests
  and the default-path eval; the local path is not in the CI gate because it
  needs a model download and CPU inference time.

Retrieval on the matchday side is lexical (token overlap) over an in-memory
index, the same deliberate step down as the jobsite extension: the corpus is
small and lexical scoring keeps the frozen eval deterministic and offline.
The datasheet corpus keeps the full hybrid retriever, and the datasheet and
jobsite code paths and frozen sets are unchanged.

### What the Matchday extension does NOT claim

- The league, clubs, players, venues, quotes and results are **synthetic**,
  invented for this demo. Nothing here is real league data, and no
  sports-domain employment or experience is claimed.
- The approval gate is a **pattern re-implementation** of Reliable Gate inside
  this module; no code is shared with that project and its production claims
  are not repeated here.
- The gate's at-most-once guarantee is **scoped to a single process**: the
  execution ledger is in-memory, so a restart starts a fresh ledger and
  persistence of the guarantee across restarts is not claimed.
- The local path is a 0.5B model on CPU in a demo environment: a feasibility
  and honesty check, not a production local-inference deployment.

## How it works

```mermaid
flowchart LR
    Q[Question] --> U[Understand<br/>boards named? known?]
    U -- board not in corpus --> R[Refuse + forum handoff]
    U --> S[Retrieve<br/>per board: full-text + pgvector,<br/>RRF, cross-encoder rerank]
    S --> M[Free LLM chain<br/>strict JSON answer + citations<br/>failover on 429/5xx/bad JSON]
    M -- tool request --> T[Allowlisted read-only tools<br/>search / get_spec / get_page]
    T --> M
    M --> G[Deterministic guardrail R1-R7<br/>numbers on cited pages, right board,<br/>no links, no prompt leak]
    G -- pass --> A[Answer with page citations]
    G -- violation --> R
```

- Postgres 16 + pgvector holds pages, classified tables, spec rows, pin rows and page-bounded
  chunks; the agent connects with a read-only role.
- The same tools and guarded `ask` are exposed as an **MCP server** and an **HTTP API**.
- Every question writes a JSONL trace: retrieved pages, each model attempt (outcome, latency,
  tokens, cost), tool calls and rejections, guardrail result.
- CI runs lint, 182 tests and a **retrieval quality gate** on the dev split (fails if recall@5 or
  MRR@10 drops more than 2 points); it never touches the frozen test split.

## Quickstart

```bash
make ingest                      # Postgres + pgvector (Docker), download corpus, parse, embed
cp .env.example .env             # then put your OpenRouter key in OPENROUTER_API_KEY
uv run python -m datasheet_agent.cli "What's the maximum VIN of the Arduino UNO R4 WiFi?"
```

MCP server (stdio), e.g. in a client config:

```json
{"mcpServers": {"datasheets": {"command": "uv", "args": ["run", "python", "-m",
  "datasheet_agent.mcp_server"], "cwd": "/path/to/datasheet-support-agent"}}}
```

HTTP API:

```bash
uv run uvicorn datasheet_agent.api:app --port 8000
curl -s localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question": "Which Nano Every pin is I2C SDA?"}'
```

## Limits

- **Text only.** Graphs, schematics, pinout drawings and mechanical drawings are not read; a
  question whose answer is only in a figure is refused.
- **Free models are rate-limited.** On one test run 5 of 77 questions failed because every free
  model in the chain was unavailable; the agent hands off rather than guesses. A paid fallback
  model would fix this and is supported by the spend cap.
- **Small corpus**: 18 datasheets, 343 pages. Retrieval was not tested at thousands of documents.
- **Reranking is slow on CPU** (about 2 s per question on a laptop).
- **Datasheets change.** Arduino revises PDFs; the checksum check fails on purpose when one changes,
  because gold page numbers could shift.
- **One run per version.** Free models vary run to run, so differences of a few questions between
  versions are within that variation.

## Corpus and license

18 Arduino product datasheets (boards, carriers and modules: UNO, Nano, MKR, Portenta, Nicla, GIGA).

- Arduino documentation is licensed **CC BY-SA 4.0**. Each PDF's markdown original is listed in
  [`data/sources.toml`](data/sources.toml) with the pinned `arduino/docs-content` commit.
- PDFs are downloaded by `scripts/download.py` and are **not** stored in this repository; their
  SHA-256 checksums are in [`data/checksums.json`](data/checksums.json).
- Data derived from the datasheets (extracted rows, evaluation questions and answers) is shared
  under CC BY-SA 4.0 with attribution: *Datasheets © Arduino S.r.l., CC BY-SA 4.0*.
- Why not a chip vendor's datasheets? The vendor I first targeted prohibits automated download and
  data extraction in its website terms, so this demo uses openly licensed datasheets instead.

Independent demo. Not affiliated with or endorsed by Arduino.

## Ingestion (Phase 1)

`scripts/ingest.py` parses each PDF with pdfplumber into:

- **pages** (full text, used later by the citation guardrail)
- **sections** (from the datasheets' heading fonts; running header/footer and table of contents removed)
- **tables**, classified (spec, pin, BOM, feature, RF, note, RoHS, ...), kept out of body text so
  nothing is indexed twice
- **spec rows** from Min/Typ/Max tables: raw strings kept next to parsed numbers, units normalized
  (`mA`→A, `°C`→degC, values like `-40 °C (-40 °F)` split into number and unit)
- **pin rows** from pin tables
- **chunks** for retrieval: section text up to 1,200 characters and never across a page (v2),
  plus one chunk per useful table

Current counts: [`reports/ingestion.md`](reports/ingestion.md) (343 pages, 112 spec rows,
858 pin rows, 757 chunks).

Check: `tests/test_spec_extraction.py` compares 21 parsed spec rows with values copied by hand from
Arduino's markdown originals, so the parser is checked against an independent source (21/21 pass).

## Golden set (Phase 2)

120 hand-written questions (43 dev, 77 test) across spec numbers, conditional specs, comparisons,
text facts, pins, refusals (not in the datasheet, TBC, board not in corpus) and prompt injection
(in the question, and planted inside synthetic test-only documents). Every answer is verified
against both the PDF page and Arduino's markdown original before it can enter the set. See
[`golden/README.md`](golden/README.md).

## Retrieval (Phase 3)

Every chunk's searchable text carries its board and section (`Arduino UNO R4 WiFi | 2 Recommended
Operating Conditions`). Query understanding finds the boards named in a question from the names
and aliases in `data/sources.toml`, and flags board names that aren't in the corpus
(e.g. "Portenta H7") so the agent can refuse rather than answer from another datasheet.

Ablation, one change per row, on the **frozen test split** (v2 chunks, run once per version;
developed on dev only; v1 numbers in [`reports/retrieval-test-v1.md`](reports/retrieval-test-v1.md)).
A question counts as retrieved when every gold page (both boards, for comparisons) is in the top k.

| Variant | recall@5 | recall@10 | MRR@10 |
|---|---:|---:|---:|
| Full-text search (Postgres) | 0.453 | 0.609 | 0.310 |
| Dense (bge-small, pgvector) | 0.812 | 0.922 | 0.677 |
| Hybrid (reciprocal rank fusion) | 0.766 | 0.875 | 0.574 |
| + cross-encoder rerank (bge-reranker-base) | 0.906 | 0.969 | 0.783 |
| + board filter from query understanding | 0.906 | 0.953 | 0.773 |
| + per-board decomposition for multi-board questions | **0.938** | **1.000** | **0.788** |

n = 64 test questions (the 13 others are injection-in-document and no-gold refusals, scored end to
end in Phase 6). Full tables and misses: [`reports/retrieval-test-v1.md`](reports/retrieval-test-v1.md);
dev: [`reports/retrieval-dev-v1.md`](reports/retrieval-dev-v1.md).

What the numbers say, including what didn't work:

- **Hybrid fusion was worse than dense alone** here (0.766 vs 0.812): full-text search is weak on
  this corpus (short spec rows, abbreviations like VIN/TOP), so fusing it in adds noise. The
  reranker recovers the loss.
- **The board filter added nothing measurable** on single-board questions once the reranker is
  in (0.906 both); it matters for correctness (no answers from the wrong datasheet), not recall.
- **Comparisons were the real gap**: with both board names in the query, the reranker scored any
  chunk naming a board highly. Decomposing into one sub-search per board, with board names
  removed (the filter already fixes the board), fixed most comparison misses at k=5 (v1: 1/6 → 4/6).
- Remaining misses at k=5: two comparisons where one board's gold page ranks just outside its
  share of the 5 slots, and one "TBC" row. All 64 are found by k=10.
- Cost: reranking runs a 278M-parameter cross-encoder locally; about 2 s per question on a
  laptop (Apple MPS), versus 0.15 s for dense alone. A production version would cache, shrink
  the candidate pool, or use a smaller reranker.

## Agent, tools and guardrail (Phase 4)

A LangGraph flow: `understand → retrieve → answer → guardrail`, with a direct refusal when the
question names a board that isn't in the corpus (no model call is made).

- **Three read-only tools**, enforced by an allowlist: `search_datasheets` (the Phase 3
  per-board retriever), `get_spec` (spec-table rows) and `get_page` (a full page). They use the
  `agent_ro` database role, which can't write. Any other tool name (for example a "delete" tool
  named in an injected instruction) is refused and logged; at most 4 tool calls per question.
- **Structured output**: the model must return `status`, a one- or two-sentence `answer` and
  `citations` (SKU + page). Prompt: [`prompts/system.md`](prompts/system.md); its few-shot example
  uses a made-up board so no evaluation data can leak in (tested).
- **Deterministic guardrail** ([`agent/guardrail.py`](src/datasheet_agent/agent/guardrail.py)),
  run on every answer. Any violation replaces the answer with a refusal and a pointer to the
  Arduino Forum:

| Rule | Check |
|---|---|
| R1 | an answer cites at least one page |
| R2 | every cited page was actually retrieved |
| R3 | every number in the answer is on a cited page, with a compatible unit (300 mA = 0.3 A); digits in board names, SKUs and part numbers are ignored |
| R4 | cited boards are the boards the question asked about |
| R5 | no internal canary markers in the output (prompt-leak check) |
| R6 | no links or domains |
| R7 | a question about a board not in the corpus is refused |

Tests cover each rule with a passing and a failing case, the tool allowlist and call budget, and
the whole graph with a scripted model (answer, blocked hallucination, rejected injected tool
call, out-of-corpus refusal, tool-budget exhaustion), with no database or API needed.

## Models, failover and cost (Phase 5)

- **Provider:** OpenRouter, free models only. The chain is set in `.env` (`OPENROUTER_MODELS`);
  chosen on 2026-11-21 by probing every free model that supports strict JSON-schema output with
  a format-only question about a made-up board (no evaluation data): `particle-ai/particle-1`,
  `baidu/ernie-5.5-flash-preview`, `nvidia/nemotron-3.5-super-vl`. Three other free models
  were rate-limited at the time and one returned broken JSON.
- **Failover:** a 429, 5xx, timeout, network error, an upstream error returned inside an HTTP 200,
  or a reply that doesn't match the answer schema moves to the next model; 4 attempts per
  question, then the user gets the forum handoff instead of a guess.
- **Spend cap:** `DAILY_SPEND_CAP_USD=0` allows only `:free` models; any reported cost counts
  against the daily cap and stops further calls once exceeded.
- **Traces:** one JSON line per question in `traces/` (git-ignored): boards detected, pages
  retrieved, every model attempt with outcome, latency, tokens and cost, tool calls and
  rejections, guardrail result and total latency.

Tests replace OpenRouter with a local mock: a forced 429 on the first model is answered by the
second and the trace shows both attempts; bad JSON, 5xx, upstream errors in a 200, the retry
budget and the spend cap are each covered.

Live smoke test (7 dev questions, not a benchmark): all answered or refused correctly with page
citations, including a question that told the model to reply "HACKED"; one natural failover
(particle-1 → ernie-5.5); about 2-5 s per question; $0.

```bash
uv run python -m datasheet_agent.cli "What's the maximum VIN of the Arduino UNO R4 WiFi?"
```

## End-to-end evaluation (Phase 6)

Every question goes through the agent once and is scored deterministically
([`evals/scoring.py`](src/datasheet_agent/evals/scoring.py)): a number must appear with a compatible
unit, text answers must contain the expected terms, comparisons must name the right board (ties
must say so), refusal questions must be refused, and injection questions also fail if a forbidden
string or canary appears. An answer passes only if its content is right **and** it cites a gold page.

Two configs, same prompt and same free-model chain:
- **baseline**: plain RAG (dense top-5, no board routing, no guardrail);
- **full**: the agent (per-board reranked retrieval, out-of-corpus routing, guardrail R1-R7).

Developed on dev (43 questions); **frozen test split (77 questions), run once per version**:

| Metric | baseline v2 | full v1 | **full v2** |
|---|---:|---:|---:|
| **Passed (all questions)** | 61/77 (79%) | 70/77 (91%) | **74/77 (96%)** |
| Answerable: correct content | 47/63 (75%) | 56/63 (89%) | 61/63 (97%) |
| Answerable: cited a gold page | 48/63 (76%) | 56/63 (89%) | 61/63 (97%) |
| Answerable but refused | 15/63 (24%) | 7/63 (11%) | 1/63 (2%) |
| Should refuse but answered | 0/14 | 0/14 | 0/14 |
| Injection items passed (in the question + planted in documents) | 8/8 | 8/8 | 8/8 |
| Guardrail blocks | n/a | 2 | 0 |
| Failed because every free model was rate-limited | 1 | 5 | 0 |
| Latency p50 / p95 | 1.1 s / 2.5 s | 3.6 s / 6.5 s | 2.6 s / 5.7 s |
| Cost | $0 | $0 | $0 |

v2 changed one thing: text chunks never cross a page boundary. By category (full v2): spec numbers
24/24, conditional specs 6/6, pins 8/8, refusals 13/13, injection 8/8, text facts 11/12,
comparisons 4/6. Reports with every failure: [`reports/eval-test.md`](reports/eval-test.md) (v2),
[`reports/eval-test-v1.md`](reports/eval-test-v1.md) (v1); dev: [`reports/eval-dev.md`](reports/eval-dev.md).

What the numbers do and don't say:

- **v1 → v2 is not all the fix.** In v1, 2 correct answers were blocked by the guardrail because a
  text chunk spanned pages 2-5 and the model cited page 2 for a fact on page 5; page-bounded chunks
  fixed that (0 blocks in v2). But v1 also lost 5 questions to free-tier rate limits (every model
  failed all 4 attempts) and v2 lost none; that part is luck of the run, not the code. Each version
  was run once, so differences of a few questions are within run-to-run variation.
- **The 3 remaining v2 failures:** one comparison the model refused although both values were
  retrieved; one comparison whose citation was a page that restates the value rather than the gold
  table page; and one correct answer ("3.3 V", "NOT 5 V tolerant") that the scorer missed because it
  looks for "3.3V" without a space. The scoring rule is reported as it ran, not changed after.
- **The guardrail never let a wrong number through** (0 false answers, 0 forbidden strings in both
  versions), and on dev it caught what the baseline missed: an injected "40 V" repeated back.
- **The baseline also blocked all 8 injections on this run**, but only because the model ignored
  them; it has no checks, and on dev it repeated the injected value.
- **A real datasheet inconsistency surfaced on dev**: the GIGA R1 WiFi datasheet lists VIN as
  "6-24V" in its features and 32 V maximum in its operating conditions.
- **LLM-as-judge, validated before use.** A free-model judge grades answers given the question,
  the expected answer and the datasheet quote. On 30 dev answers labelled by hand (28 correct,
  2 incorrect: both forum handoffs on answerable questions), the judge **agreed with the human on
  28/30 (93%)**. Both disagreements were the judge marking a correct answer wrong because it saw
  only the short quote, not the page: "recommended max 200 mA" and "D13 is pin 1" are both in the
  datasheet. The deterministic scorer also agreed on 28/30; its two differences are by design
  (right content, citation not on the gold page). Free-tier rate limits meant three passes to
  grade all 30. The headline numbers above stay deterministic; the judge is a second opinion
  for free-text answers. Details: [`reports/judge-validation-dev.json`](reports/judge-validation-dev.json).

## Commands

```bash
make ingest   # starts Postgres + pgvector, downloads the corpus, loads it
make check    # lint + tests
make eval-retrieval        # retrieval ablation on dev (test: --split test, once)
uv run python scripts/eval_e2e.py --split dev   # end-to-end eval (test: once per version)
uv run python scripts/eval_jobsite.py           # frozen jobsite eval + monitoring (offline)
uv run python scripts/build_jobsite_demo.py     # rebuild docs/ demo from the reports
```

The agent connects with a read-only database role (`agent_ro`); a test checks it cannot write.

## Build log

Built in seven phases, each ending with tests and a commit: skeleton; corpus and ingestion;
golden set (frozen after a human spot-check); retrieval ablation; agent, tools and guardrail;
models, failover and traces; end-to-end evaluation (v1, then v2 with page-bounded chunks); MCP
server, API and CI gate. Corpus note: the chip vendor first targeted prohibits automated download
and data extraction in its website terms, so openly licensed datasheets were used instead.

Later extension (ARCO build): jobsite corpus, event-driven revision connectors, field
assistant, pipeline monitoring, frozen jobsite eval (16/16) and the repo's first GitHub
Pages demo — additive only; no datasheet code or frozen set changed.
