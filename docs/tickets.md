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

## Review-gated

These change an interaction and wait for operator review before merge.

- PRA-081 judge console.
- PRA-082 verdict, evidence and risk UI.
- PRA-083 cost and latency panel.
- PRA-084 snapshot and replay surface.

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
