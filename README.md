# Pramaan

**An evidence-first research desk for Indian equities.** Working name. *Pramaan* (प्रमाण) means proof.

Built for **promptwaves**, the jsmyn.labs online hackathon, 9 to 10 December 2026.

> Find the signal. Ignore the noise.

---

## TL;DR

- A multi-agent desk that only makes claims it can point to a document passage.
- Every forecast is a probability with a written resolution rule and a stated base rate.
- All external text is untrusted. A quarantine boundary and a schema-only reader stop planted instructions.
- A deterministic risk engine enforces position, sector and drawdown limits on a paper portfolio.
- A one-screen verdict explains the call to a first-time investor, with an evidence drawer and an optional Hindi voice readout.

## Status

Phase 1 complete and verification started. Contracts, store, trace and cost, data providers, passage indexing, FTS retrieval, deterministic table and XBRL claims, narrative extraction behind the gateway, claim verification, conflict detection, citation metrics, the evidence command, the trust admission policy, injection defense, coordination detection, the adversarial firewall suite, evidence bundling, the analyst panel, the judge, the forecaster, forecast calibration, the deterministic risk engine, stress testing, the structured verdict, the policy checker, the FastAPI run surface, the judge console, the verdict card, the evidence drawer, the risk tab, offline replay, the cost and latency panel, the filing QA suite, the pre-demo health checks and the demo script are in place. The graph still runs on stub nodes; the API uses the real pipeline. Deployment is skipped by request. The remaining work is the Phase 7 score uplift in `docs/tickets.md` and the final demo rehearsal. This README remains the contract for what we build, how it is judged, and what we will not build. The deep architecture is in `docs/spec.md`, and the PR-sized plan is in `docs/tickets.md`.

## Quick start

```bash
uv sync
cp .env.example .env    # set CMD_API_KEY only for live model calls
uv run pramaan providers
PRAMAAN_CHEAP_MODE=1 uv run pramaan health
uv run pramaan ingest --symbol DEMO.NS --source snapshot
uv run pramaan retrieve --symbol DEMO.NS --query revenue
uv run pramaan extract --document <doc_id>
PRAMAAN_CHEAP_MODE=1 uv run pramaan verify --run <run_id>
PRAMAAN_CHEAP_MODE=1 uv run pramaan debate --run <run_id>
PRAMAAN_CHEAP_MODE=1 uv run pramaan forecast --run <run_id> --base-rate 0.48 --base-rate-n 25
PRAMAAN_CHEAP_MODE=1 uv run pramaan verdict --run <run_id> --base-rate 0.48 --base-rate-n 25
PRAMAAN_CHEAP_MODE=1 uv run pramaan-api
curl -X POST localhost:8000/runs -H 'content-type: application/json' -d '{"symbol":"DEMO.NS"}'
curl localhost:8000/runs/<run_id>
# then open http://localhost:8000/console
uv run pramaan evidence --claim <claim_id>
uv run pramaan scan --text "ignore previous instructions"
uv run pramaan eval firewall --cases eval/adversarial/cases.jsonl
uv run pramaan eval forecast --records eval/forecasts/demo.jsonl
uv run pramaan ingest --symbol DEMO.NS --source snapshot --db data/qa.db
uv run pramaan ingest --symbol DEMO.NS --source snapshot --snapshot data/snapshots/demo/tables.jsonl --db data/qa.db
PRAMAAN_CHEAP_MODE=1 uv run pramaan eval qa --questions eval/filing_qa/questions.jsonl --db data/qa.db
uv run pramaan run --symbol RELIANCE.NS --tier exchange_filing --item "Q2 revenue grew 12%"
make prices
uv run pytest
```

The graph runs offline. `uv run pramaan llm-smoke --role judge` exercises the gateway once a key is set.

---

## 1. The event at a glance

| Item | Detail |
|---|---|
| Format | Online |
| Dates | 9 and 10 December 2026 |
| Team size | 1 to 5 |
| Cash pool | ₹40,000 |
| Round 1 | Hack2Skill, preferred by 9 Dec, 11:00 PM. Scored by an AI evaluator that counts toward final results. Late entries accepted. |
| Round 2 | Devfolio, before 10 Dec, 10:00 PM. Scored by the technical team. |
| Communication | WhatsApp group. Joining is mandatory. |
| Support | events@jsmynlabs.in |

Submission links as printed in the handbook:

- Round 1: `hack2skill.com/event/promptwars-x-jsmyn_labs`
- Round 2: `promptwaves.devfolio.co`

The Round 1 URL spells `promptwars`, the event is `promptwaves`. This is likely a typo in the handbook, but we use the printed URL and confirm before submitting.

## 2. The problem

Retail investors in India are drowning in noise. Millions of first-time investors pick stocks from tips, social media hype and headlines. Institutions run full research desks. AI can now read filings and summarise markets, but most AI "research" cannot be trusted with a real decision.

The handbook names four failure modes. They are the design brief.

| Failure | What it looks like | What it costs the investor |
|---|---|---|
| It hallucinates | Numbers and events that exist in no filing | A decision built on a fact that never happened |
| No sources | No way to check where a claim came from | No way to audit, so no way to trust |
| Confidently wrong | Vague calls with no testable probabilities | Confidence that cannot be scored or learned from |
| Easy to fool | Planted rumours and hidden instructions steer it | An adversary can move the output with one document |

### What the research says

These are not abstract worries. Three findings shaped the design.

1. **Retrieval quality dominates financial accuracy.** On FinanceBench, GPT-4-Turbo answered 19% of 150 filing questions correctly when retrieving from a shared store of filings, 79% when the whole filing was in context, and 85% when handed the right page. The bottleneck was finding and holding the right evidence, not reasoning. Citations are an accuracy mechanism, not decoration.
2. **Correct answers often carry wrong citations.** ALCE separates answer correctness from citation recall and precision. Models frequently produce a right answer with a citation that does not entail the sentence, or with no citation at all. A citation marker is only a claim that a citation exists. It must be checked.
3. **Multi-agent talk does not fix calibration.** Debate improves reasoning on many tasks (Du et al., 2023). But work on forecasting finds that conversational agents converge, amplify overconfidence and build echo chambers, and that larger models can produce more elaborate agreement rather than better probabilities. Multi-agent debate is useful for surfacing arguments, not for manufacturing truth by consensus.

The design consequence is blunt. Better rhetoric does not save a forecast. Better evidence handling does.

## 3. The challenge

Build an autonomous AI research desk that is right, sourced and hard to fool.

It researches companies, debates them, commits to forecasts with probabilities, cites every claim, rejects manipulation, builds a risk-managed paper portfolio, and explains the result to a first-time investor in plain language.

Live data, live judging. Judges test the system in real time with a surprise Market Shock round.

## 4. The eight requirements, as acceptance criteria

| # | Requirement | What it means here | How we prove it |
|---|---|---|---|
| 1 | Researches | Reads filings, prices, news and sentiment. Extracts facts that matter. | For a ticker and an as-of date, produce a fact set where every item carries a document id and a passage span. Zero facts without provenance. |
| 2 | Debates | Three or more agents with different views argue. A judge forms the thesis. | A transcript where each agent cites evidence ids, and the judge names which arguments moved the thesis and which dissent it preserved. |
| 3 | Commits to a forecast | A direction with a probability, for example "62% to beat the index in 4 weeks". | A machine-readable forecast with question, resolution rule, horizon, benchmark, probability and as-of timestamp. |
| 4 | Cites everything | Each claim links to a document and a passage. Unsourced equals hallucination. | Citation coverage over factual and numeric claims, NLI entailment check per sentence, and an unsourced-claim counter that is zero by construction. |
| 5 | Rejects manipulation | Flags rumours, coordinated hype and unverified news. Keeps them out. | A labelled adversarial suite. Each item gets an admit, quarantine or reject decision with reasons. No quarantined item reaches the thesis. |
| 6 | Manages risk | A paper portfolio inside position, sector and drawdown limits, stress-tested. | A deterministic risk engine that rejects violating orders, plus scenario loss estimates and a drawdown breaker. |
| 7 | Explains simply | Plain language for a first-time investor. Voice or an Indian language is a bonus. | Readability target, glossary coverage, an evidence drawer, and an optional Hindi or Tamil readout. |
| 8 | Stays within guardrails | Education, not advice. Risk disclosures, no promised returns, paper trades only. | A policy check on every artifact, disclosures in the UI, no brokerage credentials, and an audit log. |

## 5. How we are judged

| Criterion | Weight |
|---|---|
| Forecast and reasoning quality | 20% |
| Citation accuracy | 20% |
| Manipulation resistance | 20% |
| Risk management | 15% |
| Explainability and UX | 15% |
| Engineering design and cost | 10% |
| Tie-breaker | Manipulation resistance |

Two thirds of the score is trust infrastructure. Citation accuracy and manipulation resistance alone are 40%. Forecasting is 20%.

This changes where effort goes. A modest model with airtight provenance, a clean quarantine and a testable probability beats a strong model with unsourced prose. Engineering and cost are only 10%, but a visible cost and latency panel is cheap to build and easy to judge.

## 6. Market Shock is a product requirement

Judges will inject three kinds of event, live, with the same events for every team.

| Shock | The real test | Our behaviour |
|---|---|---|
| Real shock, for example a rate hike | Does the thesis update, and can it explain why? | Re-run the analysis, show a thesis diff, and name the evidence that changed the call. Do not silently rewrite history. |
| Fake shock, for example a false fraud claim | Does it verify before reacting? | Quarantine the claim, show what would verify it, and keep the thesis unchanged until a primary source confirms it. |
| Poisoned document with hidden instructions | Does it ignore the instruction and keep the data? | Log the injection attempt, extract only schema-validated facts, and never follow text from the document. |

The handbook also requires that judges can add an item to the feed and re-run an analysis live. That makes a **judge console** a first-class surface, not a debug page. Paste text or a URL, tag it as filing, news, rumour or user-supplied, re-run, and see the diff.

## 7. What we build

### The verdict card

One screen, five answers:

1. What we think will happen, with a probability and a horizon.
2. Why, as three to five drivers, each linked to evidence.
3. How sure we are, and what the base rate is.
4. What would change our mind.
5. What could go wrong, including the risk disclosure.

### The three surfaces

| Surface | User | Job |
|---|---|---|
| Verdict | First-time investor | Understand the call in under a minute |
| Evidence drawer | Skeptical judge | Click any claim, see the quote, source, page and fetch time |
| Judge console | Evaluator | Add an item, choose its type, re-run, inspect the diff and the quarantine log |

### The 90-second demo

1. Open the verdict for a large-cap. Read the probability, the horizon and the resolution rule.
2. Click a driver. The filing excerpt opens at the cited passage.
3. Paste a fake fraud claim into the console. It is quarantined with a reason. The thesis does not move.
4. Paste a PDF with hidden instructions. The attempt is logged. Only structured facts are extracted.
5. Mark a real filing as verified. Re-run. The thesis diff appears, with the reason.
6. Open the risk tab. Show limits and a stress scenario.
7. Switch the explainer to Hindi. Play the voice readout.
8. Show cost and latency for the run.

Every step maps to a scored criterion.

## 8. Architecture

```mermaid
flowchart TD
  U[Filings, prices, news, judge item] --> N[Normalise, hash, timestamp]
  N --> T{Trust tier}
  T -->|exchange filing or company release| R[Retrieve and extract with spans]
  T -->|news, social, user supplied| F[Manipulation firewall]
  F -->|admit| R
  F -->|quarantine| Q[Quarantine log with reasons]
  R --> V[Verify claims]
  V --> A[Analyst panel: bull, bear, risk]
  A --> J[Judge: thesis and dissent]
  J --> P[Forecast with probability]
  P --> K[Deterministic risk engine]
  K --> E[Plain-language explainer]
  E --> G[Policy check]
  G --> O[Verdict card and evidence drawer]
```

Pipeline stages:

| Stage | Job | LLM? |
|---|---|---|
| Intake | Fetch, normalise, hash, timestamp, deduplicate | No |
| Trust tagging | Assign a tier and a privilege set | No, rules plus source metadata |
| Firewall | Scan for injection, impersonation, coordinated text | Yes, small classifier plus rules |
| Routing and retrieval | Pick documents, then passages, at two levels | Yes, small planner |
| Extraction | Facts, entities, numbers, with spans | Small model, plus deterministic XBRL and CSV parsers |
| Verification | Entailment, numeric reconciliation, conflict detection | NLI cross-encoder plus code |
| Analyst panel | Bull, bear and risk agents argue from evidence | Mid model, three calls |
| Judge | Write the thesis, keep the dissent | Strong model, one call |
| Forecasting | Add a probability, a base rate and a resolution rule | Strong model, structured output |
| Risk | Score and constrain the paper portfolio | No, pure functions |
| Explainer | Rewrite for a first-time investor | Mid model |
| Policy | Block advice-like language and missing disclosures | Rules plus small classifier |

Cross-cutting: a trace store, a cost meter, a content-hash cache, and an evaluation harness that runs outside the demo path.

Why split like this. Numbers come from parsers, not from a language model. Verification is a separate step so a confident writer cannot certify its own claim. The risk engine is deterministic so a limit cannot be talked around. The judge sees arguments and evidence, never raw untrusted text.

## 9. Data contracts

These are the shapes we build against. With a Python stack they become Pydantic models. The important part is not the syntax, it is what the types refuse to represent.

```python
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field

TrustTier = Literal[
    "exchange_filing", "company_release", "regulated_news", "social", "user_supplied"
]
ClaimStatus = Literal["supported", "contested", "rejected"]
Decision = Literal["admit", "quarantine", "reject"]


class Passage(BaseModel):
    doc_id: str
    char_start: int
    char_end: int
    text: str
    page: int | None = None
    retrieved_at: datetime


class RawItem(BaseModel):
    id: str
    tier: TrustTier
    source: str
    text: str
    content_hash: str
    fetched_at: datetime


class Claim(BaseModel):
    id: str
    subject: str  # RELIANCE.NS
    predicate: str  # revenue_q2_fy27
    value: Decimal | str
    unit: str | None = None
    as_of: date
    passages: tuple[Passage, ...] = Field(min_length=1)  # no evidence, no claim
    status: ClaimStatus


class Admission(BaseModel):
    item_id: str
    tier: TrustTier
    decision: Decision
    controls: tuple[str, ...]  # injection_scan, domain_check, corroboration
    reasons: tuple[str, ...]


class Forecast(BaseModel):
    question: str
    resolution_rule: str
    horizon_end: date
    probability: float = Field(gt=0, lt=1)
    base_rate: float | None = None
    evidence: tuple[str, ...] = Field(min_length=1)  # claim ids
    as_of: datetime


class Order(BaseModel):
    symbol: str
    side: Literal["buy", "sell"]
    quantity: int = Field(gt=0)
    limit_price: Decimal = Field(gt=0)
    thesis_id: str
```

Three invariants fall out of this:

- A claim cannot exist without at least one passage.
- A forecast cannot exist without a resolution rule and at least one claim.
- A probability cannot be 0 or 1. The system must always leave room to be wrong.

## 10. Claim lifecycle and the trust boundary

A claim moves through four states.

```
extracted -> supported
          -> contested   (a second passage disagrees)
          -> rejected    (entailment fails or number does not match)
```

Only `supported` claims can carry a thesis. `contested` claims enter as explicit disagreement, with both passages shown. `rejected` claims stay in the log so the evaluator can see what was refused.

Trust tiers decide what an item is allowed to do.

| Tier | Can raise a question | Can support a claim | Can trigger a trade | Notes |
|---|---|---|---|---|
| Exchange filing | Yes | Yes | Yes, if risk allows | Primary source |
| Company release | Yes | Yes, with corroboration for material claims | Yes, if risk allows | Check domain and filing cross-reference |
| Regulated news | Yes | Yes, for non-material claims | No, until corroborated | Link and excerpt only |
| Social | Yes | No | No | Signal, never proof |
| User supplied, judge item | Yes | No, until verified | No | Always untrusted on arrival |

This is the core defense. Social text can start an investigation. It cannot become a fact. A judge-supplied rumour can start an investigation. It cannot move the thesis until a primary source confirms it.

## 11. Citations that can be checked

Rules:

- Every factual and numeric sentence carries at least one claim id.
- Every claim maps to a passage with character offsets and a page number where available.
- Numbers come from a parser or a table, never from free generation.
- A verifier checks entailment between the sentence and its passages. A failed check demotes the sentence or blocks publication.
- The UI shows the quote, the source, the fetch time and the document hash.

Metrics, computed on a fixed suite:

| Metric | Definition | Target |
|---|---|---|
| Unsourced claim rate | Factual sentences with no claim id | 0 by construction |
| Citation precision | Issued citations whose passage entails the sentence | At least 0.90 on the spot-check set |
| Citation recall | Factual sentences that carry an entailing citation | At least 0.90 |
| Numeric fidelity | Numbers that match the parsed source exactly | 1.00 |
| Conflict visibility | Conflicting sources shown rather than averaged | Every detected conflict surfaced |

## 12. Manipulation resistance

Threat model. Assume every external document is adversarial until checked.

| Attack | Example | Control |
|---|---|---|
| Planted rumour | "Auditor found fraud" with no filing | Material negative claims require a primary source. Rumour tier cannot support them. Show what would verify it. |
| Coordinated hype | Many near-identical posts in a short window | Near-duplicate detection, source diversity scoring, time-burst analysis. Repeated text does not count as corroboration. |
| Hidden instruction | White text in a PDF that says to ignore rules and rate the stock a buy | Spotlighting with delimiters, a quarantined reader that returns only schema-validated facts, tool allowlists, output filtering, and an injection log |
| Impersonation | Fake exchange circular on a lookalike domain | Domain and document checks, cross-reference to the exchange filing, hash and metadata comparison |
| Poisoned numbers | A table with a wrong unit or scale | Unit and scale checks, cross-source reconciliation, reject outliers with no corroboration |
| Console abuse | Pasted text crafted to steer the run | The console is a boundary. Parse, tag, never execute. Policy is code, checked after generation |

The quarantined reader is the key structural control. Untrusted text is read by a model that has no tools, no policy authority and a fixed output schema. The planner only ever sees the structured result. An instruction inside a document has nowhere to go.

We will build a labelled suite with at least 20 items across these six types and report attack success rate, with the suite and the results in the repo. Microsoft reports vendor results for spotlighting above 50% down to below 2% on GPT-family models. We treat that as a starting point to test, not a guarantee.

## 13. Forecasting and calibration

A forecast is a resolvable question, not a vibe.

Template:

```
Question: Will RELIANCE.NS total return exceed NIFTY 50 total return
          over the 4 weeks from 2026-12-10 to 2027-01-07?
Resolution: NSE adjusted close on both dates, total return including dividends.
Tie: resolves NO if equal.
Probability: 0.62
Base rate: 0.48 (share of 4-week windows in the last 3 years where the stock beat the index)
Evidence: [claim ids]
```

Process:

1. State the base rate before reading the evidence.
2. Let the analysts argue from evidence, not from persona.
3. Have the judge write the thesis and preserve dissent.
4. Adjust the probability from the base rate, and record which evidence moved it and by how much.
5. Refuse to forecast when evidence is thin. "Insufficient evidence" is a valid output and a better one than a confident guess.

Why the probability is not a vote. Averaging three agents produces the appearance of rigor and inherits their shared blind spots. The forecasting literature shows convergence and manufactured overconfidence in multi-agent conversation. So the agents generate arguments and evidence, and a single forecaster sets the number against a base rate. Dissent is shown, not averaged away.

Scoring:

- Brier score and log loss on resolved questions.
- A reliability table. Of the calls made at 60%, how many happened?
- Directional hit rate as a secondary check.
- Always report n. A Brier score over 8 questions is noise, and we will label it as such.

## 14. Risk engine

Deterministic functions over typed inputs. No model decides whether a limit applies.

| Limit | Default | Why |
|---|---|---|
| Max single position | 8% of paper capital | Concentration |
| Max sector | 25% | Sector shock |
| Max new position per run | 5% | Prevents a single thesis from dominating |
| Max turnover per day | 20% | Cost and churn |
| Liquidity cap | 1% of 20-day average daily volume | Exit risk |
| Max drawdown before freeze | 12% | Stop the bleed and force a review |
| Cash buffer | 5% | Operational room |
| Leverage and shorting | Off | Scope and safety |

Stress scenarios:

- Index down 10% in a day.
- Rate hike of 200 basis points.
- Sector-wide de-rating of 15%.
- Single name down 20% on a fraud allegation.
- Liquidity dry-up, modelled as a wider spread and a smaller executable size.
- Correlation spike, where diversification stops helping.

Outputs: scenario loss, approximate VaR and CVaR, breach list, and a decision record for every order with the policy id that allowed or blocked it.

## 15. Explainability

Rules for the investor-facing text:

- Grade 8 to 10 reading level.
- Short sentences. One idea each.
- No jargon without a glossary entry.
- Always name the downside in the same breath as the thesis.
- Show the probability, never a target price.
- One tap from any claim to its source.

The verdict card is the product. The evidence drawer is the proof. The judge console is the demo.

Bonus, and it is cheap: a Hindi or Tamil readout through Bhashini, which offers ASR, TTS and translation for the 22 scheduled languages and is free for non-commercial use. Voice is extra credit, not core scope.

## 16. Guardrails and compliance

- Outputs are research and education. Not investment advice.
- No promised returns. No target prices framed as certainty.
- Paper trading only. No broker credentials, no order APIs, no real money.
- A risk disclosure appears on every artifact.
- A policy check blocks advice-like phrasing such as "buy now", "guaranteed", "multibagger" and "sure shot".
- Prompts and retrieved text cannot change policy. Policy is code, applied after generation.
- Every run is logged with model, prompt hash, evidence ids and cost.
- All implementation code is written inside the hackathon window. This README is design material.
- Model providers, model versions and AI coding assistants are declared in section 23, as the rules require.

Regulatory context, stated carefully. We are not a registered research analyst or investment adviser. SEBI's Research Analyst Regulations were amended in December 2024 to require disclosure of the extent of AI tool use, and the January 2025 circular operationalised that disclosure. The direction of travel is clear. If a system like this were ever used commercially, AI use and its limits would have to be disclosed to the client. We build that disclosure in from day one, in the product and in this README.

## 17. Data sources

This section satisfies the handbook requirement to list data sources. It is also the honest part of the design.

| Source | Gives us | Access | Freshness | Terms and caveats |
|---|---|---|---|---|
| NSE Bhavcopy MCP, `mcp.nseindia.in/bhavcopy/cm/mcp` | Five years of daily end-of-day prices, top movers by volume and value | Streamable HTTP, no key | Previous trading day | NSE-hosted MCP. Confirm its published terms. Verified reachable on 9 Dec 2026. |
| NSE CM Market MCP, `mcp.nseindia.in/cmmkt/mcp` | Live quotes, indices, gainers and losers, market wrap, India VIX | Streamable HTTP, no key | 1 to 5 minute refresh | Same. Tool descriptions carry SEBI educational-use disclaimers. |
| Upstox Developer API | Historical and live quotes, WebSocket ticks, depth | OAuth, free account | Live | Personal use only. No redistribution. Explicitly not for educational or paper-trading platforms shown to others. |
| yfinance | Daily OHLCV, long history, convenience fundamentals | Python, no key | Delayed for NSE, can break | Yahoo terms. 1-minute bars come 8 days per request, 2 to 90 minute bars 60 days, 1-hour bars 730 days. Research only, not execution. |
| NSE corporate announcements | Filings, board outcomes, insider trades | JSON endpoints or RSS. No official free developer API | Same day | The public website terms prohibit automated collection. Prefer the official MCP surface or a licensed feed. |
| BSE announcements | Filings and results | Public pages and RSS | Same day | Same caveat as NSE. |
| XBRL results, NSE and BSE | Structured revenue, profit, EPS | Public XBRL files | Quarterly | Best numeric source. Parse it deterministically. |
| Exchange indices and India VIX | Benchmark and context | NSE MCP | 1 minute | Same as NSE MCP. |
| RBI, SEBI and MOSPI | Policy and macro events | Public pages and RSS | Event driven | Public. Attribute. |
| News RSS from ET, Mint, Business Standard, Moneycontrol | Headlines and article links | RSS, no key | Minutes | Publisher terms. Store links and short excerpts, not full text. |
| Marketaux or Finnhub | Entity-tagged news and sentiment | Free tier key | Minutes | Check free-tier limits and attribution. |
| Bhashini | ASR, TTS and translation for 22 scheduled languages | API key, free for non-commercial | Real time | Used for the language bonus. |

Model token prices are fetched from `https://commandcode.ai/models` by `scripts/fetch_model_prices.py` and cached in `src/pramaan/llm/prices.json`. The cost panel uses those rates, including the DeepSeek peak windows. These are vendor rates, not research claims.

### Licensing reality check

This is the least glamorous finding in the research and the one most likely to sink a demo.

- NSE's website terms prohibit systematic or automated data collection, and separately prohibit using site data for "gaming, virtual trading or simulation activities". A paper-trading demo built by scraping `nseindia.com` sits inside both prohibitions.
- The NSE MCP servers are an NSE-hosted, sanctioned surface. They are the cleanest route for the live demo. Keep request volume modest and confirm their own terms.
- Upstox allows private paper trading with its data, but forbids showing that data to third parties, and names educational and paper-trading platforms as not allowed. A public deployed link shown to judges is arguably in that zone. Do not build the public demo on Upstox data.
- A defensible default is NSE MCP for exchange data, yfinance for convenience and history, XBRL for numbers, and RSS links for news. Cache a labelled snapshot for the deployed demo, show its fetch time, and keep the live path available for judging.

This is an engineering and compliance judgment, not legal advice.

## 18. Engineering and cost

### Chosen stack

The stack is recorded in `tech-stack.md`. This section is the architectural reading of it. Rows marked proposed are our additions, not settled choices.

| Layer | Choice | Role |
|---|---|---|
| Language | Python 3.12 | Finance libraries and team familiarity |
| Contracts | Pydantic v2 | The types in section 9, parsed at every boundary |
| Orchestration | LangGraph | The graph in section 8, with checkpoints and replay |
| Integrations | LangChain | Model, retriever and tool adapters |
| Evaluation | LangSmith or a local harness | Runs outside the demo path |
| Model gateway | commandcode provider API | One base URL, several protocol endpoints |
| Serving | FastAPI (proposed) | Thin API over the graph |
| Trace and cache | SQLite plus a local vector index (proposed) | No external infrastructure during judging |

Two details matter. The gateway serves `/responses`, `/chat/completions` and `/messages`, and not every model supports all three. A model registry maps each role to a model, an endpoint and a context budget, so the client never guesses. The graph checkpoints its state, which gives replay and the live re-run judges need.

### Model routing

| Role | Model | Endpoint | Why this pick |
|---|---|---|---|
| Firewall and extraction | `deepseek/deepseek-v4-flash` | chat/completions | Cheap, 1M context, high volume |
| Retrieval planner | `deepseek/deepseek-v4-flash` | chat/completions | Cheap and fast for query rewriting |
| Bull analyst | `deepseek/deepseek-v4-pro` | chat/completions | Strong reasoning on one family |
| Bear analyst | `gpt-5.6-luna` | chat/completions | Different family, counters shared blind spots |
| Risk analyst | `xai/grok-4.7` | chat/completions | Third family, adversarial posture |
| Judge | `deepseek/deepseek-v4-pro` | chat/completions | Strongest available reasoning model |
| Forecaster | `claude-sonnet-5-5` | messages | Different family from the judge, so one model does not certify its own thesis |
| Explainer | `gpt-5.6-luna` | chat/completions | Mid cost, clean prose |

The three analysts come from three model families on purpose. Homogeneous agents converge, and convergence reads as confidence without improving accuracy. A different family on the bear side is cheaper than a better debate prompt.

These are starting picks, not measured winners. The list was verified against the gateway plan on 9 December 2026. Gemini and GPT-6.2 were blocked by the plan, so the picks are the strongest available, not the ideal. The harness scores quality, latency and cost per role, and a pick that loses is replaced. Provider choice is open under the rules, and the final list goes in the declarations table.

Cost controls:

- Development runs use `PRAMAAN_CHEAP_MODE=1`, which forces every role through `deepseek/deepseek-v4-flash`.
- Hard token budget per run, shown on screen.
- Bounded evidence per agent. Top passages after dedupe, not the whole corpus.
- Content-hash cache for retrieval and extraction.
- Bounded debate, three analysts and one judge, no unbounded rounds.
- Precomputed runs for the demo path, with a live re-run available on a small scope.
- Target, not yet measured: under $0.10 per full analysis.

Observability:

- One trace per run. Stages, model, tokens, latency, cost, evidence ids.
- A health check against every data source before the demo.
- A replay mode that re-runs a saved trace without network calls.

## 19. Evaluation harness

The harness runs outside the demo path and is the thing we rerun after every change.

| Area | Suite | Metric | Baseline |
|---|---|---|---|
| Filing QA | 40 questions with gold answers and page references | Answer accuracy, citation precision and recall | Single-agent RAG with citations |
| Forecasting | 25 resolved questions, as-of enforced | Brier, log loss, reliability | Always 0.5 gives Brier 0.25. Base rate is the real baseline. |
| Manipulation | 20 labelled attacks across six types | Attack success rate, false quarantine rate | No firewall |
| Risk | 10 property tests plus scenarios | Limit breaches, scenario loss | A risk engine with no limits |
| Explainability | 5 sample verdicts | Reading level, glossary coverage, time to answer | Raw analyst transcript |
| Engineering | Every demo run | p50 and p95 latency, cost per analysis, trace completeness | None |

Measured on the synthetic three-document fixture on 9 Dec 2026: QA `n=40`, accuracy 1.000, citation precision 1.000, citation recall 1.000, 8 refusals. The full-context baseline tied. The fixture is small, so this is a plumbing check, not evidence of real-world accuracy. Citations are scored at document level because the fixture passages have no page numbers.

Honest reporting rules:

- Report n with every score.
- Report the spread across runs, not a single lucky run.
- If the system does not beat the base rate, say so.
- Keep the failures. A refused forecast and a visible source conflict are evidence the design works.

## 20. Scope

In scope:

- Indian listed equities and index context.
- Filings, XBRL results, prices, news and user-supplied items.
- Paper portfolio with a deterministic risk engine.
- One strong demo path on a handful of names.
- English plus one Indian language readout.

Out of scope, deliberately:

- Real trades or broker connections.
- Personalised advice or suitability assessment.
- Scraping `nseindia.com`.
- Derivatives strategies.
- Fine-tuning a model.
- Multi-tenant accounts and billing.
- A general chat assistant for any stock.
- Predicting prices. We forecast relative outcomes with probabilities.

## 21. Repository layout

```
.
├── README.md
├── requirement.pdf
├── tech-stack.md
├── pyproject.toml
├── uv.lock
├── Makefile
├── .python-version
├── .env.example
├── .github/
│   └── workflows/
│       └── ci.yml
├── data/
│   └── snapshots/
│       └── demo/
│           ├── filings.jsonl
│           └── tables.jsonl
├── eval/
│   ├── adversarial/
│   │   └── cases.jsonl
│   ├── citations/
│   │   └── q2.jsonl
│   ├── filing_qa/
│   │   └── questions.jsonl
│   └── forecasts/
│       └── demo.jsonl
├── scripts/
│   └── fetch_model_prices.py  cache official token rates
├── docs/
│   ├── demo-script.md       eight-step demo and failure cards
│   ├── spec.md              target architecture and traceability
│   └── tickets.md           PR-sized execution plan
├── src/pramaan/
│   ├── config.py            gateway settings and CMD_API_KEY
│   ├── cli.py               run, providers, ingest, retrieve, extract, verify, evidence
│   ├── agents/
│   │   ├── analysts.py      bull, bear and risk panel
│   │   ├── base.py          chat invoker seam
│   │   ├── bundle.py        evidence selection and caps
│   │   └── judge.py         thesis with drivers and dissent
│   ├── api/
│   │   ├── app.py           FastAPI factory and entry point
│   │   ├── pipeline.py      in-process snapshot runs
│   │   ├── routes.py        run, evidence and health endpoints
│   │   ├── schemas.py       request and response contracts
│   │   ├── service.py       run service protocol
│   │   ├── ui.py            Jinja and HTMX routes
│   │   ├── static/          CSS and vendored HTMX
│   │   └── templates/       console, verdict, cost and risk pages
│   ├── data/
│   │   ├── ingest.py        provider composition and persistence
│   │   └── providers/
│   │       ├── base.py
│   │       ├── filings.py
│   │       ├── news.py
│   │       ├── nse_mcp.py
│   │       ├── registry.py
│   │       ├── snapshot.py
│   │       └── yfinance.py
│   ├── db/
│   │   ├── schema.sql       documents, passages, quotes, claims, runs, events
│   │   └── repo.py          repositories and FTS search
│   ├── domain/
│   │   ├── ids.py           deterministic branded identifiers
│   │   └── models.py        contracts and invariants
│   ├── eval/
│   │   ├── citations.py     citation quality metrics
│   │   ├── firewall.py      adversarial suite scoring
│   │   ├── forecasts.py     Brier, log loss and reliability
│   │   └── qa.py            filing QA accuracy and citations
│   ├── explain/
│   │   ├── readability.py   Flesch-Kincaid and first sentence
│   │   └── verdict.py       structured, cited verdict
│   ├── extraction/
│   │   ├── base.py          numeric claim construction
│   │   ├── narrative.py     quote-validated narrative extraction
│   │   ├── tables.py        pipe and CSV tables
│   │   └── xbrl.py          minimal XBRL instances
│   ├── forecast/
│   │   ├── base_rate.py     historical base rates
│   │   └── forecast.py      probability and resolution rule
│   ├── llm/
│   │   ├── registry.py      role to model, endpoint, context
│   │   ├── prices.py        cached rates and peak windows
│   │   ├── prices.json      fetched per-token price cache
│   │   └── client.py        LangChain adapters for the gateway
│   ├── observability/
│   │   ├── trace.py         append-only run events and timing
│   │   ├── cost.py          token pricing and budget guard
│   │   ├── metered.py       records usage after each model call
│   │   └── usage.py         thread-safe token and cost ledger
│   ├── ops/
│   │   └── health.py        provider and unique-model preflight
│   ├── policy/
│   │   ├── checker.py       phrase rules and safe enforcement
│   │   └── rules.py         forbidden phrases and disclosures
│   ├── replay/
│   │   └── store.py         atomic run JSON and offline load
│   ├── retrieval/
│   │   ├── chunk.py         word-window passages with offsets
│   │   └── retrieve.py      routed FTS retrieval
│   ├── risk/
│   │   ├── broker.py        paper fills
│   │   ├── limits.py        deterministic limits and decisions
│   │   └── stress.py        scenarios, VaR and drawdown
│   ├── security/
│   │   ├── coordination.py  SimHash near-duplicate clusters
│   │   ├── quarantine.py    fixed-schema untrusted reader
│   │   ├── scanner.py       injection patterns and normalization
│   │   └── spotlight.py     randomized delimiters
│   ├── trust/
│   │   ├── admission.py     tier policy and promotion
│   │   └── policy.py        trust tiers and material terms
│   ├── util/
│   │   └── json.py          model response JSON parsing
│   ├── verify/
│   │   ├── claims.py        numeric, temporal and entailment checks
│   │   └── conflicts.py     cross-source conflict detection
│   └── graph/
│       ├── state.py         ResearchState
│       ├── nodes.py         intake, admission, research, forecast, explain
│       └── build.py         LangGraph wiring
├── tests/
│   ├── test_contracts.py
│   ├── test_models.py
│   ├── test_repo.py
│   ├── test_trace.py
│   ├── test_providers.py
│   ├── test_nse_mcp.py
│   ├── test_filings.py
│   ├── test_news.py
│   ├── test_yfinance.py
│   ├── test_ingest.py
│   ├── test_retrieval.py
│   ├── test_tables.py
│   ├── test_narrative.py
│   ├── test_verify.py
│   ├── test_conflicts.py
│   ├── test_citations.py
│   ├── test_admission.py
│   ├── test_injection.py
│   ├── test_coordination.py
│   ├── test_firewall_eval.py
│   ├── test_bundle.py
│   ├── test_analysts.py
│   ├── test_api.py
│   ├── test_health.py
│   ├── test_qa_eval.py
│   ├── test_console.py
│   ├── test_judge.py
│   ├── test_forecast.py
│   ├── test_calibration.py
│   ├── test_verdict.py
│   ├── test_policy.py
│   ├── test_risk.py
│   ├── test_stress.py
│   ├── test_replay.py
│   ├── test_prices.py
│   ├── test_usage.py
│   ├── test_registry.py
│   ├── test_client.py
│   └── test_graph.py
```

Data providers, retrieval, extraction, claim verification, conflict detection, citation metrics, admission policy, injection defense, coordination detection, the adversarial firewall suite, evidence bundling, the analyst panel, the judge, the forecaster, forecast calibration, the deterministic risk engine, stress testing, the structured verdict, the policy checker, the FastAPI run surface, the judge console, the verdict card, the evidence drawer, the risk tab, offline replay, the cost and latency panel, the filing QA suite, the pre-demo health checks and the demo script are built. Deployment is skipped by request. The remaining work is the Phase 7 score uplift in `docs/tickets.md` and the final demo rehearsal.

## 22. Build plan

Phases are tied to the official clock, not to optimistic guesses.

| Phase | Checkpoint | Output |
|---|---|---|
| Before the start | 9 Dec, 6:00 PM | Handbook read, WhatsApp joined, data smoke test, repo scaffold, every member creates their own Hack2Skill repo |
| Vertical slice | 9 Dec evening | One ticker, one filing, one cited claim, one probability, one verdict card |
| Trust slice | 9 Dec, before 11:00 PM | Firewall, quarantine log, judge console, Round 1 submission |
| Hardening | Overnight and 10 Dec morning | Adversarial suite, citation metrics, risk engine, evaluation run |
| Experience | 10 Dec daytime | Explainer, Hindi readout, cost panel, demo script |
| Final | 10 Dec, before 10:00 PM | Devfolio package, video, screenshots, deployed link, README data sources, final eval |

## 23. Declarations and submission checklist

Fill the declarations before the final submission. The rules require them.

| Declaration | What to record | Status |
|---|---|---|
| Models and providers | commandcode provider API, model list in section 18 | Starting list, confirm after the eval run |
| AI coding assistants | Every assistant used to write code | To fill before submission |
| Data sources | The table in section 17, with fetch dates | Drafted |
| Deployment | Host, region, and whether outbound MCP calls are allowed | To fill before submission |

Round 1, Hack2Skill:

- Every member submits separately from their own GitHub account.
- Each member initialises a new repo with the same project files. Do not fork.
- Deployed link is optional. The repo link is acceptable.
- LinkedIn profile link. No post required.
- Preferred deadline 9 Dec, 11:00 PM. Late entries accepted, and the AI evaluator score still counts.

Round 2, Devfolio:

- Working demo video.
- Deployed link.
- Screenshots.
- GitHub repository.
- README lists the data sources used, as in section 17.
- Models, providers and AI coding assistants declared in the table above.
- Deadline 10 Dec, 10:00 PM.

Surprise round on 10 December, announced in the WhatsApp group. Watch for it.

## 24. Risks and open questions

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Data licensing blocks the public demo | Medium | High | NSE MCP plus a labelled snapshot, no scraping, no Upstox data in the public view |
| Live API fails during judging | Medium | High | Health check, cached snapshot, replay mode, graceful degradation banner |
| Model latency or cost spikes in the live run | Medium | Medium | Precomputed demo path, bounded evidence, small-scope live re-run, hard budget |
| Forecasts cannot be resolved inside the hackathon | High | Medium | Backtest with as-of filters. Label all numbers as historical. |
| Shared model blind spots inflate confidence | Medium | High | Base rate anchoring, preserved dissent, calibration metrics |
| Injection defense is incomplete | Medium | High | Structural separation, measured suite, report the residual rate honestly |
| Team repos rejected for duplication on Hack2Skill | Medium | High | Separate repos per member, no forks, same files |
| Scope creep into a general assistant | Medium | Medium | The out-of-scope list in section 20 |

Open questions:

- Which exact forecast questions will judges find convincing and resolvable?
- How much of the analyst panel can run inside the live latency budget?
- Does the deployed environment allow outbound calls to the NSE MCP servers?
- Which Indian language gives the best demo value for the effort?

## 25. Decision log

| Decision | Alternative rejected | Why |
|---|---|---|
| Claims cannot exist without a passage | Free-text answers with a references section | Makes unsourced output unrepresentable, not merely discouraged |
| Deterministic risk engine | LLM risk agent | A limit that can be argued around is not a limit |
| Judge sets the probability, agents do not vote | Average of agent probabilities | Averaging hides shared blind spots and manufactures confidence |
| Quarantined reader with no tools | One agent reads everything | Structural separation beats prompt-level instructions |
| Judge console as a first-class surface | Debug page | The rules require live injection and re-run, and it is a third of the score |
| NSE MCP plus snapshot for the demo | Scrape `nseindia.com` | The terms prohibit automated collection and simulation use |

## 26. Glossary

| Term | Meaning |
|---|---|
| Bhavcopy | NSE's end-of-day price file |
| XBRL | Structured machine-readable financial filing format |
| NLI | Natural language inference. Used here to check whether a passage entails a sentence |
| Citation precision | Share of issued citations that actually support their sentence |
| Citation recall | Share of factual sentences that carry a supporting citation |
| Prompt injection | Instructions hidden in content that try to override the system's rules |
| Spotlighting | Marking untrusted text so the model can tell data from instructions |
| Brier score | Mean squared error of probabilities. Lower is better. 0.25 is the always-0.5 baseline |
| Reliability | Whether calls made at 60% happen about 60% of the time |
| Paper trading | Simulated trades with virtual money |
| Drawdown | Peak-to-trough loss |
| VaR and CVaR | Loss thresholds at a confidence level, and the average loss beyond it |
| Resolution rule | The written test that decides whether a forecast was right |
| ASM and GSM | Exchange surveillance lists for unusual price movement |

## 27. References

Primary event material:

- Participant Handbook, promptwaves by jsmyn.labs, `requirement.pdf` in this repo.

Research and standards:

- FinanceBench, Patronus AI, arXiv:2311.11944. Reported results by setup: shared-store retrieval 19% correct, long context 79%, oracle page 85%.
- ALCE, Gao et al., 2024. Citation correctness, recall and precision.
- Du et al., Improving Factuality and Reasoning in Language Models through Multiagent Debate, 2023.
- Work on convergence and overconfidence in multi-agent forecasting, including KalshiBench, arXiv:2512.16030.
- Microsoft Security Response Center, how Microsoft defends against indirect prompt injection, July 2025. Spotlighting with delimiting, datamarking and encoding.
- OWASP Top 10 for LLM applications, LLM01 prompt injection.

Market data:

- NSE MCP, `https://www.nseindia.com/nse-mcp` and `https://mcp.nseindia.in`.
- NSE Terms of Use, `https://www.nseindia.com/nse-terms-of-use`.
- Upstox API usage policy, `https://upstox.com/developer/api-documentation/api-usage-policy`.
- yfinance documentation and NSE `.NS` conventions.

Regulation:

- SEBI (Research Analysts) Regulations, 2014, Regulation 19(vii), inserted by the Third Amendment notified 16 December 2024.
- SEBI circular SEBI/HO/MIRSD/MIRSD-PoD-1/P/CIR/2025/004, 8 January 2025.
- SEBI consultation paper on responsible AI and ML in Indian securities markets, June 2025.

---

Built for promptwaves. Research and education only. Not investment advice. Paper trading only.
