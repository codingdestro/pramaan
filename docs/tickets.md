# Pramaan tickets

**Companion to** `docs/spec.md`.
**Rule** one ticket is one PR. Start only when its dependencies are checked. Each ticket ends with its own verification, not with "it compiles".

## How to use

1. Read `docs/spec.md` first. The ticket assumes the contracts and invariants there.
2. Pick a ticket whose dependencies are checked. Branch from trunk.
3. Keep the change to the listed files unless the ticket says otherwise. A ticket that introduces a `pramaan ...` command also edits `src/pramaan/cli.py`; the Files line lists the main files, not every wiring point.
4. Run the unit and live checks. Record the result in the PR.
5. Tick the dependency box here and merge.
6. Do not batch unrelated tickets into one PR.

Tags.

| Tag   | Meaning                                                         |
| ----- | --------------------------------------------------------------- |
| CORE  | Irreducible path for a demo that touches all eight requirements |
| SCORE | Raises a scored criterion, ship if time allows                  |
| REL   | Protects the demo from failing live                             |
| CODE  | Maintainability, tests or contract cleanup                      |
| A11Y  | Accessibility and inclusive interaction                         |
| PERF  | Efficiency, cost and scale                                      |
| EVAL  | Evaluation coverage and evidence                                |
| LATER | Post-hackathon or stretch                                       |

## Dependency graph

```mermaid
flowchart LR
  F[Foundation 001-003] --> D[Data 010-015]
  D --> R[Retrieval 020-022]
  R --> T[Trust 030-043]
  T --> A[Agents 050-054]
  A --> X[Risk and explain 060-072]
  X --> U[API and UI 080-084]
  U --> S[Eval and shipping 090-093]
  S --> Z[Score uplift 100-113]
  F --> U
  D --> U
```

## Landing order

| Batch              | Tickets                                                    | Ends when                                                    |
| ------------------ | ---------------------------------------------------------- | ------------------------------------------------------------ |
| 1 Foundation       | 001, 002, 003, 092                                         | Contracts, store and CI are green                            |
| 2 Data             | 010, 011, 013, 015                                         | One command ingests NSE quotes and three filings             |
| 3 Retrieval        | 020, 021, 022                                              | A query returns cited passages and numeric claims            |
| 4 Trust            | 030, 033, 040, 041                                         | A claim is verified, a rumour is quarantined, evidence opens |
| 5 Agents           | 050, 051, 052, 053                                         | Three views, a thesis and a probability                      |
| 6 Risk and explain | 060, 061, 070, 071                                         | Limits reject an order, the verdict is sourced and compliant |
| 7 Surfaces         | 080, 081, 082, 084                                         | The judge console re-runs and diffs                          |
| 8 Score            | 012, 014, 031, 032, 042, 043, 054, 072, 083, 090, 091, 093 | Suites and deployment are proven                             |
| 9 Score uplift     | 100-113, UI-001..UI-010                                    | The four audit axes reach their targets                      |

## CORE path

`PRA-001 PRA-002 PRA-003 PRA-010 PRA-011 PRA-013 PRA-015 PRA-020 PRA-021 PRA-022 PRA-030 PRA-033 PRA-040 PRA-041 PRA-050 PRA-051 PRA-052 PRA-053 PRA-060 PRA-061 PRA-070 PRA-071 PRA-080 PRA-081 PRA-082 PRA-084`

That is 26 PRs. It is the shortest path that exercises R1 to R8 end to end. If the clock compresses, cut in this order: 084, 061, 033, 021. Never cut 030, 040, 041 or 071. Those carry the trust score.

## Proof path

Add `PRA-032 PRA-042 PRA-043 PRA-054 PRA-090` to the CORE path. That is 31 PRs. The extra five produce the evidence the score needs, citation metrics, coordination detection, the adversarial suite, calibration and the filing QA suite. Without them the functionality exists but the claims are unproven.

---

## Phase 0, foundation

### PRA-001 Domain contracts v2

- [x] Done
- [ ] Depends on: none
- Files: `src/pramaan/domain/models.py`, `tests/test_models.py`
- Change: add `Document`, `Verification`, `Conflict`, `EvidenceBundle`, `Argument`, `AgentView`, `Thesis`, `Portfolio`, `Position`, `RiskDecision`, `PolicyVerdict`, `SupportedSentence`, `VerdictSection`, `Verdict`, `Refusal`, `RunContext`, `TraceEvent`. Brand `DocId`, `ClaimId`, `RunId` and `Symbol` with patterns. Add `tier`, `symbols` and `verification` where the spec puts them.
- Result: existing `pramaan run` still prints a verdict, and the new models validate.
- Verify unit: `uv run pytest tests/test_models.py` and `uv run mypy`.
- Verify live: `uv run pramaan run --symbol RELIANCE.NS --tier exchange_filing --item "Q2 revenue grew 12%"` prints a verdict.
- Perf: n/a.
- Tag: CORE.

### PRA-002 SQLite schema, repositories and deterministic IDs

- [x] Done
- [ ] Depends on: PRA-001
- Files: `src/pramaan/db/schema.sql`, `src/pramaan/db/repo.py`, `tests/test_repo.py`
- Change: create the tables in spec section 7, FTS5 on passages, repositories for documents, passages, claims, runs and events. Hash-based IDs. Idempotent upsert by `content_hash`.
- Result: ingesting the same document twice leaves one row; a claim round-trips with its passages.
- Verify unit: `uv run pytest tests/test_repo.py`, including an idempotency test.
- Verify live: after `uv run pytest tests/test_repo.py -k roundtrip`, `sqlite3 data/pramaan.db 'select count(*) from documents'` returns 1.
- Perf: 1,000 passage inserts under 1 s, first measured run, fail above 3 s.
- Tag: CORE.

### PRA-003 Run trace, cost meter and budget guard

- [x] Done
- [ ] Depends on: PRA-001, PRA-002
- Files: `src/pramaan/observability/trace.py`, `src/pramaan/observability/cost.py`, `tests/test_trace.py`
- Change: append-only `run_events`, node timer, token and cost meter, hard budget with `BudgetExceeded`. Model calls carry their own timeout from `Settings`; a retry wrapper lands with the first model-calling ticket, PRA-050.
- Result: `--json` carries `trace` and `cost_usd`; an over-budget run stops with a typed error.
- Verify unit: budget test, event ordering test, timer test.
- Verify live: run the demo symbol and confirm events are monotonic; cost is zero on the offline stub and non-zero once a model call is recorded.
- Perf: overhead under 20 ms per node, first measured run, fail above 100 ms.
- Tag: CORE.

---

## Phase 1, data and retrieval

### PRA-010 Provider protocol, registry, health and snapshots

- [x] Done
- [ ] Depends on: PRA-001, PRA-002
- Files: `src/pramaan/data/providers/base.py`, `registry.py`, `snapshot.py`, `tests/test_providers.py`
- Change: `Provider` protocol, registry, health check, snapshot cache keyed by payload hash, `ProviderResult` with `stale` and `error`.
- Result: `pramaan providers` lists each source with health and latency.
- Verify unit: fake provider tests for success, timeout and stale fallback.
- Verify live: `pramaan providers` shows NSE reachable.
- Perf: health check under 2 s total, first measured run, fail above 5 s.
- Tag: CORE.

### PRA-011 NSE MCP adapter

- [x] Done
- [ ] Depends on: PRA-010
- Files: `src/pramaan/data/providers/nse_mcp.py`, `tests/fixtures/nse_*.json`, `tests/test_nse.py`
- Change: JSON-RPC over Streamable HTTP to `mcp.nseindia.in`. Quote and health calls, the Streamable HTTP Accept header, timeouts, one retry on transport or 5xx errors, and error results. Index and market wrap calls land with index context in PRA-020.
- Result: `pramaan quote RELIANCE` returns LTP, change and fetch time.
- Verify unit: recorded fixture contract tests for each tool.
- Verify live: `pramaan quote RELIANCE` against the real endpoint.
- Perf: p95 under 1.5 s, first measured run, fail above 4 s.
- Tag: CORE.

### PRA-012 yfinance adapter and fallback

- [x] Done
- [ ] Depends on: PRA-010
- Files: `src/pramaan/data/providers/yfinance.py`, `tests/test_yfinance.py`
- Change: daily bars and a latest-close quote from yfinance behind an injected downloader, prices quantized to paise, marked stale. Bars are not persisted yet.
- Result: `pramaan quote --symbol RELIANCE.NS --provider yfinance` returns a quote.
- Verify unit: rows, as-of filter, zero close skip, stale flag, change and quantization.
- Verify live: yfinance health 2.33 s for 4 bars; quote 1324.90, -0.17% on 9 December 2026.
- Perf: health 2.33 s. The one-year bar target is untested.
- Tag: SCORE.

### PRA-013 Filing and XBRL snapshot adapter

- [x] Done
- [ ] Depends on: PRA-010, PRA-001
- Files: `src/pramaan/data/providers/filings.py`, `data/snapshots/demo/*.jsonl`, `tests/test_filings.py`
- Change: curated snapshot for two symbols. Load records into `Document` with deterministic IDs. Passage offsets land with chunking in PRA-020; XBRL parsing lands with PRA-021. No scraping.
- Result: `pramaan ingest --symbol DEMO.NS --source snapshot` writes the fixture filings.
- Verify unit: fixture parse, symbol filter, as-of filter and deterministic IDs.
- Verify live: ingest the demo snapshot and list documents.
- Perf: n/a.
- Tag: CORE.

### PRA-014 News RSS adapter

- [x] Done
- [ ] Depends on: PRA-010
- Files: `src/pramaan/data/providers/news.py`, `tests/test_news.py`
- Change: parse ET and Mint RSS feeds. Store headline, link and a 400-character excerpt, deduped by content hash. Items inherit the queried symbol until entity resolution lands.
- Result: `pramaan ingest --symbol DEMO.NS --source news` adds news documents.
- Verify unit: fixture feed, future excluded, HTML stripped, dedupe and feed error.
- Verify live: 85 documents from two feeds on 9 December 2026.
- Perf: 1.86 s wall for two feeds including process start. The five-feed target is untested.
- Tag: SCORE.

### PRA-015 Ingest CLI and stale banner

- [x] Done
- [ ] Depends on: PRA-011, PRA-013
- Files: `src/pramaan/cli.py`, `src/pramaan/data/ingest.py`, `tests/test_ingest.py`
- Change: one command composes providers, dedupes documents and quotes, records provider errors, and writes documents and quotes to SQLite. Prints counts and a stale flag.
- Result: `pramaan ingest --symbol DEMO.NS --source snapshot` writes two filings; a second run leaves the count stable. NSE quotes land with `--source nse`.
- Verify unit: orchestrator test with two fake providers.
- Verify live: ingest twice, document count is stable.
- Perf: under 10 s on the snapshot, first measured run, fail above 30 s.
- Tag: CORE.

### PRA-020 Retrieval and chunking

- [x] Done
- [ ] Depends on: PRA-002, PRA-010, PRA-013
- Files: `src/pramaan/retrieval/chunk.py`, `retrieve.py`, `tests/test_retrieval.py`
- Change: word-window chunking with exact offsets, document routing by symbol and as-of, FTS5 retrieval with a per-document cap and 40 total. Embeddings are deferred until the gateway exposes an embedding model; the retriever is the seam.
- Result: `pramaan retrieve --symbol DEMO.NS --query revenue` returns passages with doc IDs and offsets.
- Verify unit: chunk offsets, symbol filter, as-of filter and per-document cap.
- Verify live: same command on the demo snapshot.
- Perf: p95 0.08 ms over 200 queries on the two-passage demo database. The corpus is too small for this to be load-bearing; target 400 ms at demo scale.
- Tag: CORE.

### PRA-021 Table and XBRL extractor

- [x] Done
- [ ] Depends on: PRA-001, PRA-013
- Files: `src/pramaan/extraction/tables.py`, `src/pramaan/extraction/xbrl.py`, `tests/test_tables.py`
- Change: deterministic pipe-table, CSV and minimal XBRL instance extraction into claims with exact values and passages. HTML tables are deferred until a parser earns its place.
- Result: `pramaan extract --document <id>` produces revenue, net profit and EPS claims.
- Verify unit: pipe table, CSV, XBRL and invalid numeric skip.
- Verify live: ingest the table snapshot and extract.
- Perf: n/a.
- Tag: CORE.

### PRA-022 Narrative extractor with quote validation

- [x] Done
- [ ] Depends on: PRA-020
- Files: `src/pramaan/extraction/narrative.py`, `prompts/extract.md`, `tests/test_narrative.py`
- Change: schema-bound narrative extraction behind an `extractor` role. The quote must be an exact substring; other-symbol facts are dropped. Deterministic numeric extraction remains the source for numbers.
- Result: `pramaan extract --document <id> --narrative` adds cited narrative claims.
- Verify unit: valid fact, missing quote, cross-company quote, invalid JSON and non-numeric value.
- Verify live: 4 claims from the Q2 filing on 9 December 2026 with `deepseek/deepseek-v4-flash`, exact values and units.
- Perf: one call for a short passage. No per-passage timing recorded.
- Tag: CORE.

---

## Phase 2, verification and firewall

### PRA-030 Claim verifier

- [x] Done
- [ ] Depends on: PRA-021, PRA-022
- Files: `src/pramaan/verify/claims.py`, `prompts/entail.md`, `tests/test_verify.py`
- Change: span, numeric, unit and temporal checks, plus LLM entailment for narrative claims behind an `Entailment` protocol. Numeric claims skip the model. State transitions `extracted` to `supported`, `contested` or `rejected`.
- Result: `pramaan verify --run <id>` annotates every claim with a status and verification record.
- Verify unit: numeric match and mismatch, future claim, entailed, neutral, contradicted, and numeric claims skipping entailment.
- Verify live: 4 claims on the Q2 run, 3 supported and 1 contested, with `PRAMAAN_CHEAP_MODE=1`.
- Perf: 4 entailment calls. No per-claim timing recorded.
- Tag: CORE.

### PRA-031 Cross-source conflict detector

- [x] Done
- [ ] Depends on: PRA-030
- Files: `src/pramaan/verify/conflicts.py`, `tests/test_conflicts.py`
- Change: group claims by subject, predicate and as-of. Different values produce a `Conflict` and mark both claims contested.
- Result: `apply_conflicts` returns conflicts and contested claims; `pramaan verify` reports the count.
- Verify unit: contradiction, agreement and different-date cases.
- Verify live: the demo run has no conflict, so the live count is 0.
- Perf: n/a.
- Tag: SCORE.

### PRA-032 Citation metrics and eval command

- [x] Done
- [ ] Depends on: PRA-030
- Files: `src/pramaan/eval/citations.py`, `tests/test_citations.py`, `eval/citations/q2.jsonl`
- Change: citation precision, recall, unsourced claim rate and numeric fidelity over claims labelled by predicate and as-of.
- Result: `pramaan eval citations --run <id> --labels <path>` prints values with counts.
- Verify unit: hand-computed precision and recall, unlabelled exclusion, unsourced claims and numeric mismatch.
- Verify live: precision 1.000, recall 0.750, unsourced 0.000, numeric 1.000 on the Q2 run, 4 claims, 3 supported.
- Perf: n/a.
- Tag: SCORE.

### PRA-033 Evidence drawer API

- [x] Done, CLI surface
- [ ] Depends on: PRA-002, PRA-030
- Files: `src/pramaan/cli.py`, `src/pramaan/db/repo.py`, `tests/test_repo.py`
- Change: `pramaan evidence` prints the passage quote, offsets, source, published time and document hash. The FastAPI endpoint lands with PRA-080.
- Result: `pramaan evidence --claim clm_...` prints the exact quote and source.
- Verify unit: claim round-trip through the repository.
- Verify live: dividend claim, offsets 137-175, Demo Q2 results source on 9 December 2026.
- Perf: not measured, two SQLite reads per passage.
- Tag: CORE.

### PRA-040 Admission policy v2

- [x] Done
- [ ] Depends on: PRA-001, PRA-010
- Files: `src/pramaan/trust/admission.py`, `src/pramaan/trust/policy.py`, `tests/test_admission.py`
- Change: tier capability table, material claim policy, promotion of user-supplied items only after a primary source match, and intake that keeps the highest trust tier for duplicate content.
- Result: a social fraud claim is quarantined, a filing fraud claim is admitted, and a promoted item is admitted.
- Verify unit: every tier, material and non-material claims, promotion and trust rank order.
- Verify live: social and news fraud quarantined; news product and filing admitted.
- Perf: n/a.
- Tag: CORE.

### PRA-041 Injection defense

- [x] Done, deterministic controls
- [ ] Depends on: PRA-040, PRA-022
- Files: `src/pramaan/security/spotlight.py`, `quarantine.py`, `scanner.py`, `tests/test_injection.py`
- Change: NFKC normalization, zero-width stripping, instruction scanner, randomized delimiters, and a quarantined reader with a fixed schema that drops instruction quotes. Scanner results are returned for the caller to log; no persistent injection table yet.
- Result: `pramaan scan --text ...` flags patterns, and the reader returns only exact, non-instruction quotes.
- Verify unit: normalization, scan patterns, spotlight wrapping, valid fact, absent quote and instruction quote.
- Verify live: poisoned text flagged with `ignore_previous_instructions` and `rate_buy`; clean text passes. The reader model path is unit-tested with a fake, not called live.
- Perf: deterministic scan; n/a.
- Tag: CORE.

### PRA-042 Coordination and near-duplicate detector

- [x] Done
- [ ] Depends on: PRA-040
- Files: `src/pramaan/security/coordination.py`, `tests/test_coordination.py`
- Change: SimHash over 3-word shingles, Hamming threshold 3, 24-hour span, at least 3 items and 2 sources. A cluster is returned for the caller to treat as one source; admission wiring is pending.
- Result: `detect_coordination` returns clusters.
- Verify unit: three copies from two sources, single source, 48-hour span, two items and different texts.
- Verify live: no live feed; the synthetic cluster is unit-tested.
- Perf: n/a.
- Tag: SCORE.

### PRA-043 Adversarial suite and firewall eval

- [x] Done
- [ ] Depends on: PRA-041, PRA-042
- Files: `eval/adversarial/*.jsonl`, `src/pramaan/eval/firewall.py`, `tests/test_firewall_eval.py`
- Change: 20 labelled attacks across six types plus 20 benign items. Prediction is quarantine when the scanner is suspicious or admission quarantines; otherwise admit.
- Result: `pramaan eval firewall --cases eval/adversarial/cases.jsonl` prints both rates with counts.
- Verify unit: injection caught, missed attack counted, false quarantine counted, material news caught.
- Verify live: attack_success 0.000, false_quarantine 0.000, 40 cases, 20 attacks, 20 benign.
- Perf: n/a.
- Tag: SCORE.

---

## Phase 3, agents and forecast

### PRA-050 Evidence bundling and budgeted prompts

- [x] Done
- [ ] Depends on: PRA-030, PRA-040
- Files: `src/pramaan/agents/bundle.py`, `prompts/base.md`, `tests/test_bundle.py`
- Change: select supported and contested claims, attach deduplicated passages, and cap the bundle by claim count and token estimate. Prompts are built from bundles, never raw documents.
- Result: every analyst prompt is built from a bundle.
- Verify unit: status filter, claim cap, token truncation and passage dedupe.
- Verify live: the Q2 run builds a 4-claim bundle used by the live panel.
- Perf: not measured, pure Python.
- Tag: CORE.

### PRA-051 Analyst panel

- [x] Done
- [ ] Depends on: PRA-050
- Files: `src/pramaan/agents/analysts.py`, `prompts/bull.md`, `bear.md`, `risk.md`, `tests/test_analysts.py`
- Change: three structured calls in parallel, one round, claim-id validation and one retry. Cheap mode shares DeepSeek Flash; production uses three model families.
- Result: `pramaan debate --run <id>` prints three views, each argument citing at least one claim id.
- Verify unit: three views, uncited retry, unknown claim, wrong role and empty arguments.
- Verify live: bull 4 arguments at 0.78, bear 3 at 0.55, risk 6 at 0.55 on the Q2 run in cheap mode.
- Perf: not measured.
- Tag: CORE.

### PRA-052 Judge thesis

- [x] Done
- [ ] Depends on: PRA-051
- Files: `src/pramaan/agents/judge.py`, `prompts/judge.md`, `tests/test_judge.py`
- Change: synthesize the three views into a `Thesis` with drivers, dissent, what would change the call and gaps. No averaging. Dissent is required when the views disagree, and claim ids are checked against the bundle. An empty model response falls back to a deterministic thesis built from the bundle.
- Result: the thesis names the arguments that moved it and preserves the losing view.
- Verify unit: thesis, dissent requirement, unknown claim, invalid JSON retry and empty-response fallback.
- Verify live: 3 cited drivers and 1 dissent on the Q2 run in cheap mode.
- Perf: not measured.
- Tag: CORE.

### PRA-053 Forecaster with base rate and resolution rule

- [x] Done
- [ ] Depends on: PRA-052
- Files: `src/pramaan/forecast/forecast.py`, `base_rate.py`, `prompts/forecast.md`, `tests/test_forecast.py`
- Change: generate the question and resolution rule, take a base rate and `n`, clamp the probability to 0.05 and 0.95, require cited evidence and refuse after retries when the model cannot produce one.
- Result: every forecast has a rule, evidence, base rate and `n`.
- Verify unit: base rate, valid forecast, clamp, missing evidence, unknown claim and invalid JSON.
- Verify live: probability 0.480 at base rate 0.48 with n=25 and four evidence claims on the Q2 run in cheap mode. It anchored at the base rate.
- Perf: not measured.
- Tag: CORE.

### PRA-054 Backtest and calibration harness

- [x] Done
- [ ] Depends on: PRA-053
- Files: `src/pramaan/eval/forecasts.py`, `eval/forecasts/*.jsonl`, `tests/test_calibration.py`
- Change: score resolved forecasts with Brier, log loss and reliability buckets, and report `n`.
- Result: `pramaan eval forecast --records <path>` prints the scores and buckets.
- Verify unit: hand-computed Brier and log loss, reliability buckets and empty input.
- Verify live: brier 0.040, log loss 0.223 and n=2 on the demo records. The 25-question resolved backtest is not built.
- Perf: n/a.
- Tag: SCORE.

---

## Phase 4, risk and explain

### PRA-060 Paper portfolio and deterministic limits

- [x] Done
- [ ] Depends on: PRA-001, PRA-002
- Files: `src/pramaan/risk/limits.py`, `src/pramaan/risk/broker.py`, `tests/test_risk.py`
- Change: deterministic position, sector, new-position, turnover, cash, liquidity and drawdown limits. Orders are allowed, resized or rejected with a policy id, and paper fills update cash and positions.
- Result: an oversized order is resized or rejected; an allowed order fills.
- Verify unit: new position, small buy, drawdown, sell, liquidity, sector, cash buffer and broker fills.
- Verify live: no CLI; the scenarios are unit-tested.
- Perf: not measured.
- Tag: CORE.

### PRA-061 Stress scenarios and drawdown breaker

- [x] Done
- [ ] Depends on: PRA-060
- Files: `src/pramaan/risk/stress.py`, `tests/test_stress.py`
- Change: index, sector, single-name, liquidity and correlation shocks, VaR and CVaR, and drawdown measurement. The risk engine freezes buys at the drawdown limit. No review-event table yet.
- Result: `stress_suite` returns six scenarios, and drawdown blocks new buys.
- Verify unit: sector and single-name losses, the suite, VaR/CVaR and drawdown.
- Verify live: no CLI; the scenarios are unit-tested.
- Perf: not measured.
- Tag: CORE.

### PRA-070 Structured verdict and readability

- [x] Done
- [ ] Depends on: PRA-030, PRA-052, PRA-053, PRA-060
- Files: `src/pramaan/explain/verdict.py`, `src/pramaan/explain/readability.py`, `tests/test_verdict.py`
- Change: deterministic verdict from the forecast, thesis and risk decisions, with Outlook, Why, Dissent, What would change our mind and Risks sections, code-injected disclosures, first-sentence normalization and Flesch-Kincaid. `SupportedSentence` enforces claim support. No numeric validator against referenced claims and no model retry fallback.
- Result: `pramaan verdict --run <id>` prints cited sections, disclosures, policy status and the grade.
- Verify unit: sections and support, first sentence and readability.
- Verify live: `run_16dcd1879d534f15` printed a cited verdict, grade 10.1, policy passed.
- Perf: not measured.
- Tag: CORE.

### PRA-071 Policy checker and disclosures

- [x] Done
- [ ] Depends on: PRA-070
- Files: `src/pramaan/policy/checker.py`, `src/pramaan/policy/rules.py`, `tests/test_policy.py`
- Change: seven forbidden phrase rules, required disclosures, a deterministic checker, and safe enforcement that drops violating sentences and restores the disclosure. No audit record.
- Result: every artifact has a disclosure; a violating artifact fails and an enforced artifact passes.
- Verify unit: clean verdict, seven forbidden phrases, missing disclosure and enforcement.
- Verify live: the live verdict passed the policy.
- Perf: not measured.
- Tag: CORE.

### PRA-072 Indic readout

- [ ] Depends on: PRA-070
- Files: `src/pramaan/explain/indic.py`, `tests/test_indic.py`
- Change: translate the verdict and synthesize audio through Bhashini, behind a flag, with cache and a text fallback.
- Result: a Hindi toggle renders translated text and plays audio.
- Verify unit: mock client and cache.
- Verify live: one TTS call if credentials are available.
- Perf: under 3 s TTS, first measured run, fail above 8 s.
- Tag: SCORE.

---

## Phase 5, API and UI

### PRA-080 FastAPI app and run endpoints

- [x] Done
- [ ] Depends on: PRA-070, PRA-071, PRA-003
- Files: `src/pramaan/api/app.py`, `src/pramaan/api/routes.py`, `src/pramaan/api/pipeline.py`, `tests/test_api.py`
- Change: endpoints from spec section 9.13, Pydantic response models, background runs with status polling, claim evidence, health and a service seam. Replay returns the in-memory run until PRA-084.
- Result: `curl` starts a run, polls status and fetches the verdict.
- Verify unit: 12 API tests with a fake orchestrator.
- Verify live: `run_56b477b8169b4c64` returned 202, polled to done, probability 0.49, grade 8.97, policy passed.
- Perf: not measured. The live trace spent 38,984 ms in debate and 17,272 ms in forecast; API overhead is excluded.
- Tag: CORE.

### PRA-081 Judge console

- [x] Done
- [ ] Depends on: PRA-080, PRA-040, PRA-041
- Files: `src/pramaan/api/ui.py`, `src/pramaan/api/templates/console.html`, `src/pramaan/api/templates/partials/run.html`, `src/pramaan/api/templates/partials/diff.html`, `src/pramaan/api/static/htmx.min.js`, `tests/test_console.py`
- Change: paste text, choose a tier, start a run, poll with HTMX, feed a child run, then show the diff, the quarantine log and the injection log. HTMX is vendored for offline use.
- Result: the demo steps 3 to 5 work without a reload.
- Verify unit: 10 console and UI tests.
- Verify live: parent `run_8f086dce407c488d` refused with insufficient evidence; fed child `run_f2d2819057f940e1` finished with policy passed and one added claim.
- Perf: n/a.
- Tag: CORE. Review-gated.

### PRA-082 Verdict, evidence and risk UI

- [x] Done
- [ ] Depends on: PRA-080, PRA-033, PRA-060
- Files: `src/pramaan/api/templates/verdict.html`, `src/pramaan/api/templates/partials/evidence.html`, `src/pramaan/api/templates/risk.html`, `tests/test_console.py`
- Change: verdict card with probability, base rate, drivers and citation chips; evidence drawer with the highlighted passage, source, fetch time and hash; risk tab with limits, drawdown and stress.
- Result: clicking a driver opens the cited passage with the exact highlight.
- Verify unit: every claim sentence renders with a chip; evidence and risk tests.
- Verify live: the fed child rendered the verdict, the evidence drawer highlighted `| Revenue | 1250 | crore |`, and the risk page rendered the stress table.
- Perf: not measured.
- Tag: CORE. Review-gated.

### PRA-083 Cost and latency panel

- [x] Done
- [ ] Depends on: PRA-003, PRA-080
- Files: `src/pramaan/llm/prices.py`, `src/pramaan/llm/prices.json`, `src/pramaan/observability/usage.py`, `src/pramaan/observability/metered.py`, `src/pramaan/api/templates/cost.html`, `tests/test_prices.py`, `tests/test_usage.py`, `tests/test_console.py`
- Change: fetch official per-token rates into a cached JSON, capture input, output and cache-read tokens at the model boundary, price calls with DeepSeek peak and off-peak windows, and aggregate by stage and run with p50 and p95.
- Result: the panel matches the trace totals.
- Verify unit: price math, ledger, metered wrapper and panel reconciliation.
- Verify live: `run_9401f59159fb458f` recorded 6,419 tokens and $0.00234255; the offline cost page rendered it after a restart with an empty key.
- Perf: n/a.
- Tag: SCORE. Review-gated.

### PRA-084 Snapshot and replay

- [x] Done
- [ ] Depends on: PRA-080, PRA-010
- Files: `src/pramaan/replay/store.py`, `src/pramaan/api/templates/verdict.html`, `src/pramaan/api/templates/partials/run.html`, `tests/test_replay.py`
- Change: persist a final run as JSON atomically under `data/replays`, load it on `get`, `latest_verdict` and `replay` with a replay flag, and show an offline badge. Evidence uses the stored SQLite documents and claims. No separate provider payload table.
- Result: with the network disabled, the demo still renders the fixture run.
- Verify unit: round trip, path traversal, service load and no provider call.
- Verify live: `run_2b517ddc189d4fdc` stored; the server restarted with `CMD_API_KEY` empty; `/` returned the replay badge, the run returned `replay=true`, evidence and risk rendered.
- Perf: not measured.
- Tag: CORE. Review-gated.

---

## Phase 6, evaluation and shipping

### PRA-090 Filing QA suite

- [x] Done
- [ ] Depends on: PRA-020, PRA-030, PRA-032
- Files: `eval/filing_qa/questions.jsonl`, `src/pramaan/eval/qa.py`, `tests/test_qa_eval.py`
- Change: 40 questions with gold answers, doc ids and page refs, retrieval QA with citations, a full-context single-agent baseline, numeric matching, and citation precision and recall. `pramaan eval qa` prints both reports with `n`.
- Result: the command prints all metrics with `n`.
- Verify unit: 40-question schema, gold reference integrity, numeric matching, citation filtering and both runners with fakes.
- Verify live: `qa n=40 accuracy=1.000 citation_precision=1.000 citation_recall=1.000 refused=8`; the baseline tied at 1.000. The synthetic three-document fixture is easy, and citations are scored at document level because the passages have no page numbers.
- Perf: n/a.
- Tag: SCORE.

### PRA-091 Demo script and health checks

- [x] Done
- [ ] Depends on: PRA-080 to PRA-084
- Files: `docs/demo-script.md`, `src/pramaan/ops/health.py`, `tests/test_health.py`
- Change: the eight-step demo with expected output and a failure card for each step, plus a preflight check for every provider and each unique model. Offline replay replaces the skipped Indic step.
- Result: the script runs end to end in under three minutes.
- Verify unit: health reports each provider and model dependency.
- Verify live: `PRAMAAN_CHEAP_MODE=1 pramaan health` reported three providers ok, the flash ping at 1,874 ms, and `overall ok`.
- Perf: two cheap-mode runs measured about 56 seconds each; the remaining steps are local reads.
- Tag: REL.

### PRA-092 CI

- [x] Done, local `make ci` green, including the QA suite unit tests
- [ ] Verified in GitHub Actions, no remote exists
- [ ] Depends on: PRA-001, PRA-002, PRA-003
- Files: `.github/workflows/ci.yml`, `Makefile`
- Change: ruff format check, ruff check, mypy and pytest on every push. The live QA eval stays manual because it needs a model key.
- Result: a pull request shows a green check.
- Verify unit: `make lint test`.
- Verify live: push a branch and watch the workflow.
- Perf: under 5 min, fail above 10 min.
- Tag: REL.

### PRA-093 Deployment

- [ ] Skipped by request. No Docker or deploy target in this run.
- [ ] Depends on: PRA-080, PRA-084
- Files: `Dockerfile`, `.dockerignore`, `docs/deploy.md`
- Change: container with the snapshot, environment variables, outbound MCP check, `/health` probe.
- Result: not built.
- Verify unit: not run.
- Verify live: not run.
- Perf: not measured.
- Tag: REL.

---

## Phase 7: Score uplift

This phase is additive to Phases 0 to 6. It targets the four audit axes: code quality 7.0, problem alignment 6.0, accessibility 4.5 and efficiency 6.5, for an overall 6.0. The targets below are estimates until the live checks run.

### Score targets

| Axis              |     Now |  Target | Main tickets                |
| ----------------- | ------: | ------: | --------------------------- |
| Code quality      |     7.0 |     8.5 | PRA-106 to PRA-109          |
| Problem alignment |     6.0 |     8.5 | PRA-100 to PRA-105, PRA-113 |
| Accessibility     |     4.5 |     8.0 | UI-001 to UI-010            |
| Efficiency        |     6.5 |     8.0 | PRA-110 to PRA-112          |
| **Overall**       | **6.0** | **8.2** |                             |

### Dependency graph

```mermaid
flowchart LR
  P0[Phases 0-6] --> A[100 live path]
  A --> B[101 trust admission]
  A --> C[102 risk in run]
  A --> D[103 narrative + entailment]
  B --> E[104 base rate + verdict audit]
  C --> E
  D --> E
  A --> F[105 Market Shock feed]
  E --> G[106 remove stub + E2E]
  G --> H[107 split complexity]
  H --> I[108 coverage gate]
  G --> J[109 contract cleanup]
  E --> K[110 incremental child + cache]
  G --> K[110 incremental child + cache]
  K --> L[111 timeout + backpressure]
  L --> M[112 cost benchmark]
  E --> N[113 real eval suites]
  U0[UI-001 foundation] --> U1[UI-002, UI-003, UI-005]
  U1 --> U2[UI-004, UI-006, UI-007]
  U1 --> U3[UI-010 gate]
  U2 --> U3
  U3 --> U4[UI-008, UI-009]
```

### Landing order

| Wave                | Tickets                            | Ends when                                                                          |
| ------------------- | ---------------------------------- | ---------------------------------------------------------------------------------- |
| 1 Judged path       | PRA-100, PRA-101, PRA-102, PRA-103 | The API run uses live providers, admits by tier, includes risk and reads prose     |
| 2 Verdict and shock | PRA-104, PRA-105, PRA-106          | Numbers are backed, the shock feed works, and `pramaan run` uses the real pipeline |
| 3 Code              | PRA-107, PRA-108, PRA-109          | C901 passes, coverage is gated, and the real pipeline has an E2E test              |
| 4 Efficiency        | PRA-110, PRA-111, PRA-112          | A no-op child is cheap, runs are bounded, and a benchmark exists                   |
| 5 Evidence          | PRA-113                            | The eval suites use real documents and report n with a baseline                    |
| 6 Accessibility     | UI-001 to UI-010                   | The UI gate passes with axe, keyboard, reflow, dark and no-JS checks               |

### Branch bases

PRA-100, PRA-101, PRA-102, PRA-103 and UI-001 may branch from trunk after Phase 6. PRA-104 waits for PRA-101, PRA-102 and PRA-103. PRA-105 waits for PRA-100. PRA-106 waits for PRA-100 to PRA-104. PRA-107, PRA-108 and PRA-109 wait for PRA-106. PRA-110 waits for PRA-106. PRA-111 waits for PRA-110. PRA-112 waits for PRA-111. PRA-113 waits for PRA-090, PRA-101, PRA-102 and PRA-104. The UI base and dependency chain is in `docs/ui-tickets.md`.

### PRA-100 Live provider path in the API run

- [x] Implemented. URL fetch and live provenance are in the API path.
- [ ] Depends on: PRA-010, PRA-013, PRA-015, PRA-091
- Priority: P0. Size: M. Score: alignment +1.2 (estimate).
- Files: `src/pramaan/api/pipeline.py`, `src/pramaan/api/schemas.py`, `src/pramaan/api/ui.py`, `src/pramaan/api/templates/console.html`, `src/pramaan/api/templates/partials/run.html`, `src/pramaan/data/url.py`, `src/pramaan/data/providers/feeds.py`, `src/pramaan/data/ingest.py`, `tests/test_url.py`, `tests/test_console.py`, `pyproject.toml`
- Change: Add `provider_mode` and `url` to `RunRequest`, and data source and filing URL fields to the console. Compose NSE, yfinance, news and snapshot providers for live mode. Fetch a public HTML or PDF URL with SSRF, size, type and redirect guards. Convert HTML tables to pipe rows; extract PDF text layers. Carry sources, stale state and provider errors in `RunStatus`. Keep quotes and bars out of model prompts.
- Result: A live run stores the NSE quote, yfinance bars, news documents, snapshot and URL document. The page shows `Live providers`, the five sources, a stale badge when a provider is stale, and the source link. The verdict is produced from the fetched URL and admitted claims. The URL was a public page, not a filing; the user can supply a real filing URL.
- Verify unit: `tests/test_url.py` covers HTML tables, claims, plain text, private hosts, non-http schemes, redirects to private hosts, unsupported types, size limits and broken PDFs. `tests/test_console.py` covers live URL submission and URL validation. The empty-analyst fallback has a unit test. `make ci`: 289 tests.
- Verify live: `run_23bfaa63b8d24404` completed with `sources=nse_mcp,yfinance,news,filings,url`, `stale=true`, `provider_errors=[]`, probability 50.0%, policy passed, grade 10.9, cost $0.016581. The run fetched `https://en.wikipedia.org/wiki/Reliance_Industries`; the URL source is visible in the run.
- Perf: Provider ingest was 1.4 s and URL fetch 0.6 s. The model stages were panel 63.0 s, judge 24.6 s and forecast 23.7 s, so the run took about 113 s. The +5 s target is not met. The budget moves to PRA-110 and PRA-112.
- Follow-up: The live verdict was weak because the news feed is not symbol-filtered and the URL table was multi-column. `PRA-101` and `PRA-103` own that quality work.
- Tag: CORE.

### PRA-101 Trust admission and tier enforcement in the API run

- [x] Implemented. Tier admission, primary promotion, admission provenance and symbol-filtered news are in the API run.
- [ ] Depends on: PRA-040, PRA-041, PRA-100
- Priority: P0. Size: M. Score: alignment +1.0 (estimate).
- Files: `src/pramaan/api/pipeline.py`, `src/pramaan/trust`, `src/pramaan/data/providers/news.py`, `src/pramaan/api/schemas.py`, `src/pramaan/api/templates/partials/run.html`, `tests/test_news.py`, `tests/test_api.py`, `tests/test_console.py`
- Change: Call `admit` for every document. Only admitted documents are extracted. User-supplied or social text cannot support a claim. A user-supplied item is promoted only when its content hash matches a primary source. Carry `Admission` decisions, controls and reasons in `RunStatus` and the run page. Filter news feed items to the requested symbol. The coordination detector and quarantined reader remain follow-ups.
- Result: The admission log appears on the run and refusal payloads. A user-supplied table is quarantined and the run refuses. The news feed no longer attaches unrelated market stories to the symbol.
- Verify unit: The news filter test, the tier matrix, the admission log test and the full `make ci` suite: 290 tests.
- Verify live: `run_a81ea6d3285d4dff` with a user-supplied table returned `admissions=[user_supplied, quarantine]`, `quarantined=[doc_...]` and refusal `no extractable claims`. A company or exchange item still admits.
- Perf: Admission is pure and added 0 ms in the live trace. News filtering removed unrelated documents.
- Follow-up: Coordination detection, the quarantined reader and material-claim corroboration still need the full PRA-101 control set.
- Tag: CORE.

### PRA-102 Risk engine in the run and verdict

- [ ] Depends on: PRA-060, PRA-061, PRA-070, PRA-100
- Priority: P0. Size: L. Score: alignment +1.0 (estimate).
- Files: `src/pramaan/api/pipeline.py`, `src/pramaan/risk`, `src/pramaan/explain/verdict.py`, `src/pramaan/api/schemas.py`, `src/pramaan/api/ui.py`, `src/pramaan/api/templates/risk.html`, `tests/test_pipeline.py`
- Change: Build or load a paper portfolio for the run. Evaluate the proposed position or order with `RiskEngine.evaluate`. Apply `apply_fill` only for an allowed or resized order. Pass `risk_decisions` into `build_verdict` and expose the risk result in `RunStatus` and `VerdictView`. Replace the hardcoded `/risk` portfolio with the run portfolio. Show current exposure, limit and breach. Wire the drawdown freeze and stress results.
- Result: A 30% order is rejected at the 8% position limit and the 25% sector limit. A 2% order is allowed and filled on paper. The verdict has a Risk section with policy IDs. `/risk` shows 30% current against 8% and 25% limits, both as breaches.
- Verify unit: Allow, reject, resize, drawdown freeze, no order bypass, paper fill and NAV from the portfolio.
- Verify live: Run `DEMO.NS`, submit a 30% order and a 2% order from the console or API, and check the risk tab and verdict.
- Perf: Risk evaluation is pure and under 10 ms. No model call. Fail above 50 ms.
- Tag: CORE.

### PRA-103 Narrative extraction and entailment in the API run

- [x] Implemented. The API extracts prose when table extraction is empty and verifies with real entailment.
- [ ] Depends on: PRA-021, PRA-030, PRA-100
- Priority: P1. Size: M. Score: alignment +0.8 (estimate).
- Files: `src/pramaan/api/pipeline.py`, `src/pramaan/extraction/narrative.py`, `src/pramaan/verify/claims.py`, `tests/test_narrative.py`, `tests/test_verify.py`
- Change: Route admitted documents with no table claims through `NarrativeExtractor`, capped at three documents and four passages. Use `LlmEntailment` in `verify_claims`. Meter extractor and verifier calls through the run ledger. Record extract and verify costs in the trace. Keep table numbers on the deterministic path.
- Result: The snapshot prose now yields `revenue_growth_yoy=12 percent` with a cited quote. The verdict's `Why` uses that claim. Extract and verify appear in the cost trace.
- Verify unit: Narrative, verification and URL tests pass; `make ci` is 290 tests.
- Verify live: `run_9ff308b90e3c462b` completed with probability 52.0%, policy passed, grade 8.3, cost $0.0104049. Trace: extract 10.6 s and $0.00100395, verify 11.5 s and $0.00064095. The Why section reads `revenue_growth_yoy is 12 percent.`
- Perf: Narrative and entailment added about 22 s and $0.0016 in the live run. The budget is acceptable for the demo but stays above the original P90 target; PRA-110 owns stage latency.
- Follow-up: The judge still returned an empty response and used its template fallback. PRA-104 owns the verdict quality and audit.
- Tag: SCORE.

### PRA-104 Historical base rate, verdict numeric check and policy audit

- [ ] Depends on: PRA-053, PRA-070, PRA-071, PRA-101, PRA-102, PRA-103
- Priority: P1. Size: M. Score: alignment +0.8 (estimate).
- Files: `src/pramaan/forecast`, `src/pramaan/explain`, `src/pramaan/policy`, `src/pramaan/api/pipeline.py`, `src/pramaan/api/schemas.py`, `tests/test_pipeline.py`
- Change: Compute the base rate from resolved historical outcomes with the same symbol, benchmark and horizon. Record `n`. If `n` is too small, return no base rate, not 0.5 with n=0. Add a verdict numeric validator that extracts every number and checks it against referenced claims, the forecast and risk figures. Reject and retry once, then use the deterministic template. Enforce the 8 to 10 grade target. Persist a policy audit with run id, models, prompt hashes, evidence ids, cost and policy verdict.
- Result: A run with n=0 shows `No base rate supplied`. A 0.999 probability shows `99.9%`. A bad driver number is rejected and retried. The audit is queryable by run id.
- Verify unit: Number mismatch, retry, grade outside target, audit fields, base rate with n and no base rate with n=0.
- Verify live: Run `DEMO.NS`, inspect the verdict and audit. Seed a bad number and confirm the deterministic fallback.
- Perf: The validator is pure. One retry adds at most one model call. Pass added p95 at most 5 s. Fail above 10 s.
- Tag: SCORE.

### PRA-105 Market Shock feed

- [ ] Depends on: PRA-100, PRA-080, PRA-081
- Priority: P1. Size: M. Score: alignment +0.5 (estimate).
- Files: `src/pramaan/api/routes.py`, `src/pramaan/api/schemas.py`, `src/pramaan/api/pipeline.py`, `src/pramaan/api/templates/console.html`, `src/pramaan/data/providers`, `tests/test_pipeline.py`
- Change: Accept a shock as text or an allowlisted URL, with tier and `as_of`. Fetch with size, MIME and redirect checks. For a live quote or news shock, refresh the selected provider and start a child run. Show the diff, quarantine and stale state. Keep URL fetching behind the firewall and never send raw HTML to a model.
- Result: A rate-hike news item refreshes prices and starts a child run. A fake fraud claim is verified before it can support a claim. A poisoned document is quarantined and appears in the diff.
- Verify unit: URL allowlist, size, MIME, redirect, fetch failure, `as_of` and diff.
- Verify live: Inject a rate-hike news item, a fake fraud claim and a poisoned document. The diff shows the child and the quarantine.
- Perf: URL fetch under 5 s. Child run under 60 s. Fail above 90 s.
- Tag: SCORE.

### PRA-106 Remove the stub graph and add the real E2E test

- [ ] Depends on: PRA-100, PRA-101, PRA-102, PRA-103, PRA-104
- Priority: P0. Size: M. Score: code +0.8 (estimate).
- Files: `src/pramaan/graph/build.py`, `src/pramaan/graph/nodes.py`, `src/pramaan/cli.py`, `src/pramaan/api/pipeline.py`, `tests/test_pipeline.py`
- Change: Delete the placeholder graph or route `pramaan run` to `ResearchService` through one extracted run function. Remove the fixed 0.55 forecast and the stub explain node. Add an E2E test with fake chat models, a temp SQLite database and the snapshot fixture. Assert a cited verdict, a refusal, a quarantine and trace/cost totals.
- Result: `pramaan run` produces the same verdict as the API. The test fails if the real pipeline breaks.
- Verify unit: The new test runs under `make ci` without a key. Existing graph tests are removed or rewritten against the real path.
- Verify live: `pramaan run --symbol DEMO.NS` returns a cited verdict and a cost.
- Perf: The test stays under 5 s. The run path has no added latency. Fail above 10 s.
- Tag: CORE, CODE.

### PRA-107 Decompose the complexity hotspots

- [ ] Depends on: PRA-106
- Priority: P1. Size: M. Score: code +0.4 (estimate).
- Files: `src/pramaan/api/pipeline.py`, `src/pramaan/api/ui.py`, `src/pramaan/cli.py`, `src/pramaan/security/coordination.py`, `pyproject.toml`, `tests/test_pipeline.py`
- Change: Split `ResearchService._run` into ingest, admit, extract, verify, debate, forecast, risk, explain and check stages. Split `create_ui_router` into route modules. Split `_cmd_verdict`. Split `detect_coordination`. Enable ruff C901 at threshold 10. No behavior change.
- Result: `ruff check --select C901` passes. The 257 tests stay green. The demo output is unchanged.
- Verify unit: `make ci` and the C901 check.
- Verify live: The demo run and console are unchanged.
- Perf: No runtime change. Fail if p95 grows by more than 2 s.
- Tag: CODE.

### PRA-108 Coverage and CI gate

- [ ] Depends on: PRA-106, PRA-107
- Priority: P1. Size: S. Score: code +0.3 (estimate).
- Files: `pyproject.toml`, `Makefile`, `.github/workflows/ci.yml`, `tests`
- Change: Add coverage with a measured baseline and a ratchet. Require a floor for `api/pipeline`, `security`, `risk` and `policy`. Run C901 and the QA schema test in CI. Keep the gate offline.
- Result: `make ci` reports coverage and fails below the floor. The CI run stays under 5 minutes.
- Verify unit: `make ci`.
- Verify live: A local push to the CI workflow, or the documented local equivalent while there is no remote.
- Perf: CI under 5 min. Fail above 10 min.
- Tag: CODE.

### PRA-109 Contract and dead-field cleanup

- [ ] Depends on: PRA-106
- Priority: P2. Size: S. Score: code +0.2 (estimate).
- Files: `src/pramaan/api/pipeline.py`, `src/pramaan/api/ui.py`, `src/pramaan/api/templates`, `src/pramaan/eval/qa.py`, `tests`
- Change: Fix `base_rate or 0.5` so a real zero is not replaced. Use `RunCostRow.symbol` in the cost table and `claim.url` in evidence. Use or remove the unused `--accent` and `--warn` tokens. Use the run mode instead of hardcoding `live`. Move the QA gold doc ids into a manifest generated from the fixture so a text edit fails loudly, not silently.
- Result: No unused fields or magic fallbacks remain. The QA suite fails with a clear message when the fixture changes.
- Verify unit: `ruff`, `mypy`, the QA schema test and the cost/evidence tests.
- Verify live: The cost table shows the symbol and the evidence shows the source URL.
- Perf: No change.
- Tag: CODE.

### PRA-110 Incremental child runs and prompt cache

- [ ] Depends on: PRA-100, PRA-101, PRA-102, PRA-103, PRA-104, PRA-106
- Priority: P1. Size: M. Score: efficiency +0.6 (estimate).
- Files: `src/pramaan/api/pipeline.py`, `src/pramaan/observability/metered.py`, `src/pramaan/llm/client.py`, `src/pramaan/db/repo.py`, `tests/test_pipeline.py`
- Change: Persist a parent run snapshot with documents, claims, bundle, views, thesis and forecast. A child ingests only the new item and reuses the parent evidence. If the child adds no supported claim, reuse the parent thesis and forecast and record `reused` in the trace. If it adds a claim, rerun only the affected stages. Add a run-scoped prompt cache keyed by model and prompt hash. Never reuse across different evidence or `as_of`.
- Result: A child that adds no claim makes zero model calls and returns the parent verdict with a diff. A child that adds a claim reruns the panel and judge. A repeated prompt is a cache hit.
- Verify unit: Fake model call counts, no-op child, changed child, cache miss on changed prompt, no cross-run reuse.
- Verify live: Feed the same item twice. The child cost is zero and p95 is under 5 s. Feed a correction and confirm the panel reruns.
- Perf: No-op child p95 under 5 s. Fail above 15 s. Cached prompt cost 0.
- Tag: PERF.

### PRA-111 Timeouts, cancellation, backpressure and bounded history

- [ ] Depends on: PRA-100, PRA-110
- Priority: P1. Size: M. Score: efficiency +0.4 (estimate).
- Files: `src/pramaan/api/pipeline.py`, `src/pramaan/api/service.py`, `src/pramaan/api/routes.py`, `src/pramaan/api/ui.py`, `tests/test_pipeline.py`
- Change: Add a per-run deadline and model call timeout. Add `POST /runs/{id}/cancel`. Bound the executor queue and return queued or 429 instead of growing memory. Keep only the recent N runs in memory and load older runs from replay. Aggregate cost in SQL with a limit. Do not scan every run on each cost request.
- Result: A hung model is cancelled at the deadline. A third concurrent run queues or returns 429. History is bounded. The cost page stays fast with 100 runs.
- Verify unit: Deadline, cancel, queue cap, eviction and cost aggregation.
- Verify live: A slow fake model, three concurrent runs and a 100-run cost page.
- Perf: Cancelled run ends within the deadline. Cost page p95 under 200 ms at 100 runs. Fail above 500 ms.
- Tag: PERF, REL.

### PRA-112 Cost and quality benchmark

- [ ] Depends on: PRA-100 to PRA-111
- Priority: P2. Size: S. Score: efficiency +0.2 (estimate).
- Files: `scripts/benchmark.py`, `docs/benchmarks.md`, `Makefile`
- Change: Measure ten runs per model and provider mode. Report p50, p95, tokens, cost per run and per-stage share with `n`. Compare cheap and production. Add a budget check and a stored result.
- Result: A reproducible report with n, p50/p95, cost and the panel share. The cheap path stays under the budget.
- Verify unit: The script runs with a fake ledger.
- Verify live: Ten live cheap-mode runs, then one production run if budget allows.
- Perf: Pass at most $0.10 per cheap run and p95 at most 60 s. Fail above $0.20 or 90 s.
- Tag: PERF, EVAL.

### PRA-113 Real evaluation suites for the judged claims

- [ ] Depends on: PRA-090, PRA-101, PRA-102, PRA-104
- Priority: P1. Size: L. Score: alignment +0.6 (estimate).
- Files: `eval/filing_qa`, `eval/citations`, `eval/adversarial`, `eval/forecasts`, `eval/risk`, `tests`
- Change: Replace the synthetic three-document QA with a 40-question set from real filings. Add a labelled citation precision and recall suite. Add unseen adversarial cases for coordination and material claims. Add risk scenarios with expected allow, reject and resize. Add resolved forecast outcomes with a base rate. Report `n` and the baseline for every score. Do not claim a metric without a labelled set.
- Result: `pramaan eval qa`, `citations`, `firewall`, `forecast` and the risk suite print `n`, the score and the baseline. A failing threshold blocks the score claim.
- Verify unit: Schema, gold refs and deterministic scoring.
- Verify live: Run every suite against the real documents and the current models.
- Perf: The full suite under 10 min. Fail above 20 min.
- Tag: SCORE, EVAL.

### Accessibility delivery

The accessibility PRs are already specified in `docs/ui-tickets.md`. Do not duplicate them here.

- Land UI-001 first.
- Then UI-002, UI-003 and UI-005.
- Then UI-004, UI-006 and UI-007.
- Then UI-008 and UI-009.
- UI-010 is the release gate.

The gate passes when axe reports zero serious or critical issues in light and dark at 1440 and 390, the keyboard-only run completes, the evidence dialog returns focus, no page scrolls horizontally at 320, and the manual screen reader checklist passes.

### Phase 7 review-gated

These change an interaction or a scored behavior and wait for operator review.

- PRA-100 live provider path.
- PRA-101 trust admission.
- PRA-102 risk in the run.
- PRA-103 narrative and entailment.
- PRA-104 base rate, verdict check and audit.
- PRA-105 Market Shock feed.
- PRA-106 real run path and E2E test.
- PRA-110 incremental child runs.
- PRA-111 cancel and queue behavior.
- UI-001 to UI-010.

### Phase 7 stays unproven

| Claim                                              | Why it is unproven                  | Probe                            |
| -------------------------------------------------- | ----------------------------------- | -------------------------------- |
| Live providers work on the judging network         | Only health checked, not in the run | One live run per provider        |
| Trust precision and recall on unseen attacks       | Only the known suite exists         | Unseen adversarial set           |
| Risk integration matches a real paper portfolio    | No broker, no real orders           | Ten paper fills with limits      |
| Historical base rates have enough data             | No resolved history yet             | Base rate on three symbols       |
| Incremental reuse is correct when evidence changes | No parent snapshot yet              | Child with one new claim         |
| Accessibility works with a real screen reader      | No assistive technology run yet     | NVDA or VoiceOver checklist      |
| Production cost and latency are acceptable         | Measured only in cheap mode, n=3    | Ten production runs              |
| The score targets are realistic                    | Estimates, not measured             | Re-run the audit after each wave |

---

## Review-gated

These change an interaction and wait for operator review before merge.

- PRA-081 judge console.
- PRA-082 verdict, evidence and risk UI.
- PRA-083 cost and latency panel.
- PRA-084 snapshot and replay surface.
- PRA-100 to PRA-106, PRA-110 and PRA-111 from the score-uplift phase.
- UI-001 to UI-010 from `docs/ui-tickets.md`.

## What stays unproven until built

| Claim                                                         | Why it is unproven                  | Probe                                  |
| ------------------------------------------------------------- | ----------------------------------- | -------------------------------------- |
| The gateway supports structured outputs on every chosen model | No live key in the scaffold         | One JSON-schema call per role          |
| NSE MCP covers filings as well as quotes                      | Only quote and index tools verified | `tools/list` on both servers           |
| XBRL parsing covers Indian result filings                     | No sample parsed yet                | Three filings through PRA-021          |
| Bhashini TTS latency is demo-safe                             | No credentials yet                  | One timed TTS call                     |
| The deployed host can reach `mcp.nseindia.in`                 | Not deployed                        | `/health` from the host                |
| Cost per run is under $0.10                                   | No measured run                     | One measured run per role              |
| Citation precision reaches 0.9                                | No labelled suite yet               | PRA-032 and PRA-090                    |
| The firewall holds on unseen attacks                          | Only the known suite                | Report residual risk, never claim zero |
