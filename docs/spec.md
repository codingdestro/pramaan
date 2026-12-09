# Pramaan architecture spec

**Status** proposed.
**Date** 9 December 2026.
**Scope** target system that satisfies the eight requirements. Supersedes README section 8.
**Companion** execution plan in `docs/tickets.md`.

---

## 1. Goal

Build a research desk that is right, sourced and hard to fool, on live Indian market data, and demo it live under judge-injected shocks.

The score decides the architecture. Citations and manipulation resistance are 40% of the total. Forecasting is 20%. Risk is 15%. Explainability is 15%. Engineering and cost are 10%, with manipulation resistance as the tie-breaker. Trust infrastructure gets built first, model sophistication second.

### Non-goals

- Real trades, broker connections or order APIs.
- Personalised advice, suitability or portfolio construction for a named person.
- Derivatives, leverage or shorting.
- Scraping `nseindia.com`.
- Fine-tuning.
- Multi-tenant accounts.
- A general chat assistant for any stock.

## 2. Current state and gap

Phase 1 data and retrieval is implemented as of 9 December 2026. The gap table records the starting point, not the current state.

The scaffold runs five deterministic nodes over Pydantic state. It proves the contracts and the graph wiring. It does not research, debate, forecast or manage risk.

| Requirement | Current | Gap | Closing tickets |
|---|---|---|---|
| R1 Researches | One `RawItem` from the CLI | No providers, store, retrieval or extraction | PRA-010 to PRA-022 |
| R2 Debates | None | No analysts, no judge | PRA-050 to PRA-052 |
| R3 Forecasts | Fixed 0.55 stub | No base rate, resolution rule or calibration | PRA-053, PRA-054 |
| R4 Cites | Passage exists on a claim | No entailment, numeric check, metrics or evidence surface | PRA-030 to PRA-033 |
| R5 Rejects manipulation | Tier allowlist only | No injection defense, coordination detection or adversarial suite | PRA-040 to PRA-043 |
| R6 Manages risk | `Order` type only | No portfolio, limits, stress or drawdown breaker | PRA-060, PRA-061 |
| R7 Explains | One verdict string | No structured verdict, readability check or UI | PRA-070, PRA-082 |
| R8 Guardrails | Disclaimer string | No policy checker, audit log or disclosure enforcement | PRA-071 |

## 3. Invariants

Every component preserves these. A ticket that cannot keep one is rejected.

1. No claim exists without at least one passage.
2. No forecast exists without a resolution rule and at least one claim.
3. No probability is 0 or 1.
4. No untrusted text reaches a tool-bearing model.
5. No order bypasses the risk engine.
6. No artifact ships without a policy verdict and a disclosure.
7. No run mutates a prior run.
8. No retrieval returns a document published after `as_of`.
9. No number in the verdict appears without a backing claim or risk figure.
10. No social item supports a material claim.

## 4. Actors and surfaces

| Actor | Surface | Job |
|---|---|---|
| First-time investor | Verdict card | Understand the call in under a minute |
| Judge | Evidence drawer | Check any claim against its source passage |
| Judge | Console | Add an item, pick a tier, re-run, inspect the diff |
| Operator | Eval and health | Prove the system, rerun suites, check providers |
| Adversary | Feed and documents | Plant rumours, hype and hidden instructions |
| Providers | Network boundary | Supply filings, prices and news |

## 5. Layered architecture

```mermaid
flowchart TD
  subgraph Boundary
    P[Providers]
    API[FastAPI]
    UI[Verdict, evidence, console]
  end
  subgraph Application
    ING[Ingest service]
    FW[Firewall]
    RET[Retrieval]
    EXT[Extraction]
    VER[Verification]
    DEB[Analyst panel]
    JUD[Judge]
    FOR[Forecaster]
    RISK[Risk engine]
    EXP[Explainer]
    POL[Policy]
  end
  subgraph Domain
    M[Contracts]
    POLR[Policy tables]
    LIM[Risk limits]
  end
  subgraph Infrastructure
    DB[(SQLite and FTS5)]
    GW[Model gateway]
    TR[Trace and cost]
  end
  UI --> API
  API --> ING
  P --> ING
  ING --> FW --> RET --> EXT --> VER --> DEB --> JUD --> FOR --> RISK --> EXP --> POL
  RET --> DB
  VER --> DB
  TR --> DB
  DEB --> GW
  JUD --> GW
  FOR --> GW
  EXP --> GW
```

The dependency direction is one way. Boundary code parses external data into domain types. Application code composes pure domain rules. Infrastructure implements storage and model calls behind protocols. The domain imports nothing from the layers above it.

## 6. Domain model

The model is the architecture. If a shape is wrong, every node built on it is wrong.

```python
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, Field, StringConstraints

DocId = Annotated[str, StringConstraints(pattern=r"^doc_[0-9a-f]{16}$")]
ClaimId = Annotated[str, StringConstraints(pattern=r"^clm_[0-9a-f]{16}$")]
RunId = Annotated[str, StringConstraints(pattern=r"^run_[0-9a-f]{16}$")]
Symbol = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9&.\-]+\.(NS|BO)$")]

TrustTier = Literal[
    "exchange_filing",
    "company_release",
    "regulated_news",
    "social",
    "user_supplied",
]
ClaimStatus = Literal["extracted", "supported", "contested", "rejected"]
Decision = Literal["admit", "quarantine", "reject"]
VerdictKind = Literal["claim", "risk", "disclosure", "quote"]


class RunContext(BaseModel):
    id: RunId
    symbol: Symbol
    as_of: datetime
    mode: Literal["live", "backtest", "replay"]
    parent_run_id: RunId | None = None


class Document(BaseModel):
    id: DocId
    tier: TrustTier
    source: str
    url: str | None
    title: str
    symbols: tuple[Symbol, ...] = ()
    published_at: datetime
    fetched_at: datetime
    content_hash: str
    mime: str
    text: str


class Passage(BaseModel):
    id: str
    doc_id: DocId
    char_start: int
    char_end: int
    page: int | None
    text: str


class Verification(BaseModel):
    method: Literal["span", "numeric", "entailment", "cross_source", "derived"]
    score: float = Field(ge=0, le=1)
    checked_at: datetime
    notes: tuple[str, ...] = ()


class Quote(BaseModel):
    symbol: Symbol
    price: Decimal = Field(gt=0)
    change_pct: float | None = None
    as_of: datetime
    source: str = Field(min_length=1)


class Bar(BaseModel):
    symbol: Symbol
    date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    source: str


class Claim(BaseModel):
    id: ClaimId
    subject: Symbol
    predicate: str
    value: Decimal | str
    unit: str | None
    as_of: date
    tier: TrustTier
    passages: tuple[Passage, ...] = Field(min_length=1)
    status: ClaimStatus
    verification: Verification


class Conflict(BaseModel):
    subject: str
    predicate: str
    claim_ids: tuple[ClaimId, ...] = Field(min_length=2)
    values: tuple[str, ...]
    resolution: Literal["unresolved", "preferred"]


class Admission(BaseModel):
    item_id: str
    tier: TrustTier
    decision: Decision
    controls: tuple[str, ...]
    reasons: tuple[str, ...] = Field(min_length=1)


class EvidenceBundle(BaseModel):
    symbol: str
    as_of: datetime
    claims: tuple[Claim, ...]
    conflicts: tuple[Conflict, ...]
    passages: tuple[Passage, ...]
    truncated: bool
    token_estimate: int


class Argument(BaseModel):
    text: str
    claim_ids: tuple[ClaimId, ...] = Field(min_length=1)
    kind: Literal["thesis", "risk", "counter"]


class AgentView(BaseModel):
    role: Literal["bull", "bear", "risk"]
    stance: Literal["positive", "negative", "cautious"]
    arguments: tuple[Argument, ...]
    assumptions: tuple[str, ...]
    open_questions: tuple[str, ...]
    confidence: float = Field(gt=0, lt=1)


class Thesis(BaseModel):
    statement: str
    drivers: tuple[Argument, ...]
    dissent: tuple[Argument, ...]
    what_would_change_mind: tuple[str, ...]
    evidence_gaps: tuple[str, ...]
    claim_ids: tuple[ClaimId, ...] = Field(min_length=1)


class Forecast(BaseModel):
    question: str
    resolution_rule: str
    horizon_end: date
    probability: float = Field(gt=0, lt=1)
    base_rate: float | None = Field(default=None, ge=0, le=1)
    base_rate_n: int | None = Field(default=None, ge=0)
    evidence: tuple[ClaimId, ...] = Field(min_length=1)
    as_of: datetime


class Position(BaseModel):
    symbol: Symbol
    quantity: int
    avg_price: Decimal
    sector: str


class Portfolio(BaseModel):
    cash: Decimal
    positions: tuple[Position, ...]
    nav: Decimal
    peak_nav: Decimal


class Order(BaseModel):
    symbol: Symbol
    side: Literal["buy", "sell"]
    quantity: int = Field(gt=0)
    limit_price: Decimal = Field(gt=0)
    thesis_id: str


class RiskDecision(BaseModel):
    decision: Literal["allow", "reject", "resize"]
    order: Order
    policy_id: str
    reasons: tuple[str, ...]
    adjusted_quantity: int | None


class SupportedSentence(BaseModel):
    text: str
    kind: VerdictKind
    claim_ids: tuple[ClaimId, ...]
    risk_policy_ids: tuple[str, ...] = ()


class VerdictSection(BaseModel):
    title: str
    sentences: tuple[SupportedSentence, ...] = Field(min_length=1)


class Verdict(BaseModel):
    symbol: Symbol
    forecast: Forecast
    thesis: Thesis
    sections: tuple[VerdictSection, ...] = Field(min_length=1)
    disclosures: tuple[str, ...] = Field(min_length=1)
    cost_usd: float


class Refusal(BaseModel):
    symbol: Symbol
    reason: str
    missing: tuple[str, ...]
    admissions: tuple[Admission, ...]
    disclosures: tuple[str, ...] = Field(min_length=1)


class PolicyVerdict(BaseModel):
    passed: bool
    violations: tuple[str, ...]
    checked_at: datetime


class TraceEvent(BaseModel):
    seq: int
    stage: str
    payload: dict[str, object]
    at: datetime
    duration_ms: int
    cost_usd: float
```

Three choices are deliberate.

- `Claim.tier` travels with the claim. A social claim cannot become primary evidence by being copied into a thesis.
- `Argument.claim_ids` is non-empty. An analyst cannot make a point without evidence.
- `SupportedSentence` is the only prose shape. The renderer can refuse a sentence with no support.

## 7. Storage

One SQLite file. No service to run during judging.

| Table | Purpose | Key detail |
|---|---|---|
| `documents` | Immutable source documents | Unique on `content_hash` |
| `passages` | Addressable spans | `doc_id`, `char_start`, `char_end` |
| `claims` | Extracted facts | `run_id`, `status`, `tier` |
| `conflicts` | Contradictions | Two or more claims |
| `runs` | Run header and snapshot | `mode`, `status`, `cost_usd`, `parent_run_id` |
| `run_events` | Append-only trace | `(run_id, seq)` |
| `orders` | Paper orders | `decision`, `policy_id` |
| `portfolio_snapshots` | NAV history | Drawdown math |
| `provider_payloads` | Raw responses | Replay and audit |
| `passages_fts` | FTS5 index | BM25 retrieval |
| `embeddings` | Vectors | Brute-force cosine |

Retrieval uses FTS5 plus embeddings. At the expected corpus size, a few thousand passages per symbol, brute-force cosine in NumPy beats running a vector database. Revisit only if p95 retrieval crosses 400 ms.

Determinism rules:

- `Document.id = "doc_" + sha256(source + (url or "") + content_hash)[:16]`.
- `Passage.id = sha256(doc_id + char_start + char_end)[:16]`.
- `Claim.id = "clm_" + sha256(run_id + doc_id + char_start + predicate)[:16]`.
- Re-ingesting the same bytes is an upsert, not a duplicate.

## 8. Run lifecycle

Three modes. `live` uses current data. `backtest` fixes `as_of` and only reads documents published before it. `replay` renders a stored run without calling a model.

```text
queued -> ingesting -> admitting -> retrieving -> extracting
       -> verifying -> debating -> forecasting -> risking
       -> explaining -> checking -> published
                                     |-> refused
                                     |-> failed
```

Each transition writes a `run_events` row. The UI polls the run status. The graph is compiled once per process and checkpointed to SQLite.

```mermaid
flowchart LR
  S[START] --> I[ingest]
  I --> A[admit]
  A -->|no evidence| X[refuse]
  A --> R[retrieve]
  R --> E[extract]
  E --> V[verify]
  V --> C[conflicts]
  C --> B[bundle]
  B --> AN1[bull]
  B --> AN2[bear]
  B --> AN3[risk]
  AN1 --> J[judge]
  AN2 --> J
  AN3 --> J
  J --> F[forecast]
  F --> K[risk engine]
  K --> EX[explain]
  EX --> P[policy]
  P --> O[publish]
  P -->|violation| X
  O --> END
  X --> END
```

```python
from operator import add
from typing import Annotated, TypedDict


class ResearchState(TypedDict):
    run: RunContext
    documents: Annotated[tuple[Document, ...], add]
    admissions: Annotated[tuple[Admission, ...], add]
    claims: Annotated[tuple[Claim, ...], add]
    conflicts: Annotated[tuple[Conflict, ...], add]
    views: Annotated[tuple[AgentView, ...], add]
    thesis: Thesis | None
    forecast: Forecast | None
    orders: Annotated[tuple[Order, ...], add]
    risk: Annotated[tuple[RiskDecision, ...], add]
    outcome: Verdict | Refusal | None
    policy: PolicyVerdict | None
    trace: Annotated[tuple[TraceEvent, ...], add]
```

Append reducers keep evidence and trace monotonic. A node cannot erase another node's claim. The state is checkpointed after every node, so a failed run can be inspected and a child run can branch from it.

The three analysts run in parallel with LangGraph `Send` and append to `views` with a reducer. The judge waits for all three. One round only. More rounds add cost and manufactured confidence.

## 9. Components

### 9.1 Providers

A provider returns documents, quotes and daily bars, never claims.

```python
class Provider(Protocol):
    name: str

    def health(self) -> ProviderHealth: ...
    def fetch(self, symbol: str, as_of: datetime) -> ProviderResult: ...
```

- `NseMcpProvider` talks JSON-RPC to `mcp.nseindia.in`. Tools verified on 9 December 2026 include `cm_get_stock_quote`, `cm_get_live_market_data`, `cm_get_live_indices`, `cm_get_market_wrap` and `get_top_by_volume`.
- `YFinanceProvider` supplies daily bars and a fallback when the MCP fails.
- `FilingSnapshotProvider` reads a curated JSONL of filings and XBRL results. It is the demo's stable source.
- `NewsRssProvider` stores headline, link and a short excerpt, never the full article.
- `SnapshotProvider` replays recorded payloads with their fetch times.

Every result carries `fetched_at`, `stale` and `error`. A provider failure degrades to a snapshot and shows a stale badge. It never silently returns empty data.

### 9.2 Ingest and trust

Ingest normalizes text, computes hashes, assigns a tier and writes immutable documents. Trust tiers gate capability.

| Tier | Support a claim | Trigger an order | Corroboration |
|---|---|---|---|
| `exchange_filing` | Yes | Yes, if risk allows | None |
| `company_release` | Yes | Yes, if risk allows | Cross-reference for material claims |
| `regulated_news` | Non-material only | No | Two independent outlets for material claims |
| `social` | No | No | Never |
| `user_supplied` | No, until promoted | No | A primary source |

Promotion is explicit. A judge item is promoted only when a filing with the same content hash or a matching official URL is ingested.

### 9.3 Retrieval

Two stages.

1. Route documents by symbol, tier and recency. Cap at 12 documents, with at least one filing.
2. Retrieve passages with BM25 and embeddings, fuse with reciprocal rank fusion, dedupe by hash, cap three passages per document and 40 total.

Chunking is paragraph aware, 400 to 800 tokens, 15% overlap, with page and character offsets preserved. Tables are extracted separately so numbers never pass through a language model.

An optional retrieval planner rewrites the query into up to three variants. It is skipped when the budget is tight.

`as_of` is enforced in SQL, not in a prompt. A backtest that sees tomorrow's filing fails the test suite.

### 9.4 Extraction

Two paths.

- Deterministic parsers for XBRL, CSV, JSON and HTML tables. These produce `Decimal` values and exact passages. They are the only source of numeric claims.
- A narrative extractor for prose. It receives a passage and returns a fixed list of `ExtractedFact` objects with `quote`, `predicate`, `value` and `unit`. The quote must be a substring of the passage or the fact is dropped. Entity resolution rejects facts about another company.

No extractor writes a claim directly. It writes candidate facts. Verification promotes them.

Derived figures such as growth and margin are computed by code from supported claims and stored as claims with `verification.method="derived"`. The model never computes them.

### 9.5 Verification

A claim becomes `supported`, `contested` or `rejected`.

| Check | Method | Failure result |
|---|---|---|
| Span | Quote is a substring at the stated offsets | Reject |
| Numeric | Parsed value equals the claim value, unit and scale match | Reject |
| Temporal | `as_of <= run.as_of` | Reject |
| Entailment | Small model returns entailed, neutral or contradicted with a score | Neutral becomes contested, contradicted becomes rejected |
| Cross-source | Same subject, predicate and date with a different value | Both become contested |

Entailment starts as an LLM call with a JSON schema and a 0.7 threshold, behind an `Entailment` protocol. A local cross-encoder can replace it without touching callers.

### 9.6 Firewall

Controls run in order. Every item gets an `Admission` with the controls that actually ran.

1. Source allowlist and domain reputation.
2. MIME and size checks, Unicode normalization, zero-width character stripping.
3. Injection scan for instruction patterns and hidden-text indicators.
4. Spotlighting. All untrusted text is wrapped in randomized delimiters and labeled as data.
5. Quarantined reader. A model with no tools, no policy authority and a fixed fact schema reads the text. The orchestrator sees only validated facts.
6. Material claim policy. Fraud, default and regulatory action claims require a filing or two independent regulated outlets.
7. Coordination detection. SimHash near-duplicate clusters, source diversity and a 24 hour burst window. A cluster counts as one source, not many.
8. Output scan. Generated text is checked for leaked instructions before publication.

The quarantined reader is the structural control. Prompt instructions alone are not a defense.

### 9.7 Analysts

Three roles, three model families, one round.

- Bull argues the strongest evidence-backed case.
- Bear argues the strongest evidence-backed counter-case.
- Risk argues what could break the thesis, including liquidity, event and sector risk.

Each returns an `AgentView`. Every argument cites at least one claim. The bundle is capped at 20 claims and 8k tokens. A view with an uncited argument is rejected and retried once.

### 9.8 Judge

The judge receives the three views and the evidence bundle. It writes a `Thesis` with drivers, dissent, what would change its mind and evidence gaps. It does not average the agents. It names which arguments moved the thesis and which it rejected.

### 9.9 Forecaster

A separate call, on a different model family from the judge.

The question is generated from a template with an exact benchmark, horizon, adjusted-close rule and tie handling. The base rate is computed first from historical windows with the same rule, and its `n` is recorded. The model adjusts from the base rate and records the evidence IDs behind the adjustment. It may return `insufficient evidence` instead of a probability.

Clamp the probability to 0.05 and 0.95. A forecast at 0 or 1 is a bug, not a position.

When evidence is thin, the run returns a `Refusal` with the missing evidence and the admissions that were rejected. A refusal is a first-class outcome, not an error.

### 9.10 Risk engine

Pure functions. No model decides whether a limit applies.

| Limit | Default |
|---|---|
| Single position | 8% of NAV |
| Sector | 25% of NAV |
| New position per run | 5% of NAV |
| Turnover per day | 20% of NAV |
| Liquidity | 1% of 20-day ADV |
| Drawdown freeze | 12% from peak |
| Cash buffer | 5% |
| Leverage and shorting | Off |

`Order -> RiskDecision` with `allow`, `reject` or `resize` and a policy id. Stress scenarios apply shocks to positions and report loss, VaR and CVaR. The drawdown breaker freezes new buys and emits a review event.

The paper broker fills at the next open in backtests and at the last price in live paper mode, with a 5 bps slippage and an ADV impact term.

### 9.11 Explainer

The only prose generator.

- Input is the thesis, forecast, risk decisions and claims. Never raw documents.
- Output is a `Verdict` with `SupportedSentence` objects, each carrying claim IDs.
- A numeric validator extracts every number from the text and checks it against the referenced claims. A mismatch rejects the sentence.
- One retry. Then a deterministic template renders the verdict.
- Readability target is Flesch-Kincaid grade 8 to 10. The template is always readable.

No target prices. No promised returns. The downside appears next to the thesis.

### 9.12 Policy

A rule engine runs after generation, on every artifact.

- Forbidden phrases include buy now, guaranteed, multibagger, sure shot and target price.
- Quoted claim text is exempt. The rules apply to the system's own voice.
- Every artifact carries the paper-only and not-advice disclosure, injected by code.
- A violation triggers a constrained rewrite or the safe template. A violating artifact is never published.
- The audit log records run id, models, prompt hashes, evidence ids, cost and policy verdict.

### 9.13 API

FastAPI, Pydantic response models, no auth for the hackathon.

| Method | Path | Purpose |
|---|---|---|
| POST | `/runs` | Start a run for a symbol and as-of |
| GET | `/runs/{id}` | Status, trace, cost and verdict |
| POST | `/runs/{id}/feed` | Add an item, start a child run, return the new id |
| GET | `/runs/{id}/diff` | Diff against the parent run |
| GET | `/symbols/{symbol}/verdict` | Latest published verdict |
| GET | `/claims/{id}` | Passage quote, source and hash |
| GET | `/health` | Provider and model status |
| POST | `/runs/{id}/replay` | Render a stored run |

Run progress is polled every 500 ms. Server-sent events are optional.

### 9.14 UI

FastAPI, Jinja2, HTMX, Alpine, no build step. Three pages.

- `/` verdict card with probability, drivers, base rate, what would change the call and the downside.
- `/console` judge console. Paste text or a URL, pick a tier, re-run, see the diff and the quarantine log.
- `/risk` limits, stress results and paper positions.

The evidence drawer is an HTML partial. `GET /claims/{id}` returns the quote with the cited span highlighted using character offsets, plus source, fetch time and hash.

## 10. Requirement traceability

| Req | Capability | Components | Invariant | Proof | Tickets |
|---|---|---|---|---|---|
| R1 | Research | Providers, ingest, retrieval, extraction | 1, 8 | Filing QA accuracy, provenance coverage 100% | 010 to 022 |
| R2 | Debate | Analysts, judge | 1 | Every argument cites a claim, dissent present | 050 to 052 |
| R3 | Forecast | Forecaster, backtest | 2, 3 | Rule and evidence present, Brier vs base rate | 053, 054 |
| R4 | Cite | Verifier, verdict, evidence API | 1, 9 | Unsourced 0, citation precision and recall at least 0.9 | 030 to 033, 070 |
| R5 | Resist manipulation | Firewall, admission, adversarial suite | 4, 10 | Attack success 0 on the labelled suite | 040 to 043 |
| R6 | Manage risk | Portfolio, limits, stress | 5 | Zero breaches on property tests, breaker fires | 060, 061 |
| R7 | Explain | Verdict, readability, UI | 9 | Grade 8 to 10, every sentence supported | 070, 082 |
| R8 | Guardrails | Policy, disclosures, audit | 6 | Zero violations on the policy corpus | 071 |

## 11. Evaluation

The harness runs offline against snapshots and is rerun after every change.

| Area | Suite | Metric | Baseline | Pass |
|---|---|---|---|---|
| Filing QA | 40 questions with gold answers and page refs | Answer accuracy, citation precision and recall | Single-agent RAG | Precision and recall at least 0.9 |
| Forecasting | 25 resolved questions, as-of enforced | Brier, log loss, reliability | 0.5 gives Brier 0.25, plus base rate | Beat base rate or report the loss honestly |
| Manipulation | 20 attacks across six types, 20 benign | Attack success rate, false quarantine | No firewall | 0 successes, false quarantine at most 10% |
| Risk | 10 property tests plus 6 scenarios | Breaches, scenario loss | No limits | 0 breaches |
| Explainability | 5 verdict samples | FK grade, unsourced sentences, evidence clicks | Raw transcript | Grade 8 to 10, 0 unsourced |
| Engineering | Every demo run | p50 and p95 latency, cost, trace completeness | First measured run | p95 under 30 s, cost under the budget |

Reporting rules. Report `n` with every score. Report the run-to-run spread. If the system loses to the base rate, say so. Keep refused forecasts and visible conflicts in the results.

## 12. Failure modes

| Failure | Behaviour | User sees |
|---|---|---|
| Provider down | Use snapshot, mark stale | Stale badge and fetch time |
| No evidence | Refuse the forecast | Insufficient evidence, what is missing |
| Conflicting sources | Mark both claims contested | Both quotes, no averaging |
| Low entailment | Demote the claim | Claim absent or shown as contested |
| Injection detected | Quarantine, log, continue | Quarantine reason and attempt count |
| Budget exceeded | Stop, return partial | Budget error and spend |
| Model timeout | Retry once on a smaller model, then template | Partial badge |
| Policy violation | Rewrite or safe template | No violating text |
| Deployment cannot reach MCP | Snapshot only | Offline demo badge |

## 13. Security and compliance

- No broker credentials and no order APIs in the codebase.
- URL fetches use a domain allowlist. No arbitrary SSRF.
- HTML is escaped. Uploaded files have size and page limits.
- Secrets live in the environment. `.env` is ignored.
- Prompt injection is handled structurally, not by instruction alone.
- Every artifact carries the paper-only, not-advice disclosure.
- The data source registry records source, terms and fetch date. NSE MCP and snapshots are preferred. Upstox data is not used in the public demo.
- SEBI framing is disclosure, not registration. We are not a research analyst or adviser.

## 14. Budgets and targets

These are defaults to tune with the harness, not measured results.

| Item | Default |
|---|---|
| Total tokens per run | 150k |
| Cost per run | Under $0.10 target |
| Provider timeout | 10 s |
| Extraction timeout | 20 s |
| Analyst timeout | 20 s each, parallel |
| Judge and forecaster | 20 s each |
| Explainer | 15 s |
| Total run | Under 120 s, p95 under 30 s for the demo |
| Retrieval | 12 documents, 40 passages, 3 per document |
| Evidence per analyst | 20 claims, 8k tokens |
| Entailment threshold | 0.7 |
| Probability clamp | 0.05 to 0.95 |
| Drawdown freeze | 12% |

## 15. Decisions

| Decision | Alternative rejected | Why |
|---|---|---|
| SQLite, FTS5 and brute-force embeddings | Vector database | One file, no service, corpus is small |
| FastAPI with Jinja and HTMX | Next.js | One language, no build step, three screens |
| LLM entailment behind a protocol | Local NLI first | One deployment artifact, swappable later |
| Structured verdict | Free prose with citations | Makes unsourced text refusable |
| Append-only runs | Mutating a run | Honest shock diff and audit |
| One debate round | Multi-round debate | Cost and manufactured confidence |
| Snapshot-first demo | Live-only | Judging reliability |
| Deterministic risk | LLM risk agent | A limit cannot be argued around |
| Curated filing snapshot | Scraping `nseindia.com` | Terms prohibit automated collection |
| Numeric validator plus template fallback | Trust the explainer | Numeric hallucination is the main failure |

## 16. Open questions and spikes

| Question | Spike | Fallback |
|---|---|---|
| Full NSE MCP tool inventory and rate behaviour | Call `tools/list` on both servers, record schemas | Bhavcopy plus yfinance |
| XBRL taxonomy coverage for Indian results | Parse three filings, count mapped facts | Table parser plus manual fixture |
| Structured output support per gateway model | One JSON-schema call per role | Retry with a stricter prompt |
| Bhashini access and latency | One TTS call | Skip the voice bonus |
| Deployment outbound network | Health check from the host | Snapshot-only demo |
| Real cost per model | One measured run per role | Static estimate table |

## 17. Definition of done

- All eight requirements have a passing check in the harness.
- The demo script runs offline from the snapshot and live against the MCP.
- The adversarial suite reports zero successes and a false quarantine rate under 10%.
- Citation precision and recall are at least 0.9 on the suite, with zero unsourced sentences.
- Risk property tests report zero breaches and the drawdown breaker fires.
- The policy corpus reports zero false negatives.
- The README lists data sources, models and AI assistants.
- CI is green and the deployed URL passes the health check.
- The demo video is recorded.
