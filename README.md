# Pramaan

Pramaan is an evidence-first research desk for Indian equities. It reads filings, prices and news, extracts claims that point to a document passage, checks each claim against its source, and produces a cited verdict with a probability, a resolution rule and a base rate. The name comes from प्रमाण, which means proof.

Pramaan is research software. It does not place trades and it does not give investment advice.

## What it does

- Researches a listed company at a given time and returns facts with document ids and passage offsets.
- Debates the evidence with a bull analyst, a bear analyst and a risk analyst, then has a judge write the thesis and preserve dissent.
- Commits to a probability with a written resolution rule and a stated base rate.
- Rejects content that tries to plant instructions or pass rumour as fact.
- Evaluates paper orders against deterministic position, sector and drawdown limits.
- Explains the call in plain language and links each sentence to its evidence.

## How it works

```mermaid
flowchart TD
  U[Filings, prices, news, user item] --> N[Normalise, hash, timestamp]
  N --> T{Trust tier}
  T -->|exchange filing or company release| R[Retrieve and extract with spans]
  T -->|news, social, user supplied| F[Manipulation firewall]
  F -->|admit| R
  F -->|quarantine| Q[Quarantine log with reasons]
  R --> V[Verify claims]
  V --> A[Analyst panel: bull, bear, risk]
  A --> J[Judge: thesis and dissent]
  J --> P[Forecast with probability]
  P --> E[Plain-language explainer]
  E --> G[Policy check]
  G --> O[Verdict and evidence views]
```

| Stage                 | Work                                                      | Method                                               |
| --------------------- | --------------------------------------------------------- | ---------------------------------------------------- |
| Intake                | Fetch, normalise, hash, timestamp and deduplicate         | Deterministic                                        |
| Trust tagging         | Assign a tier and a privilege set                         | Rules and source metadata                            |
| Firewall              | Scan text for injection patterns                          | Pattern rules and Unicode normalization              |
| Routing and retrieval | Select documents for the symbol, then search passages     | Deterministic routing and full-text search           |
| Extraction            | Facts, entities and numbers with spans                    | Parsers for XBRL and tables, a small model for prose |
| Verification          | Entailment, numeric reconciliation and conflict detection | Entailment model and code                            |
| Analyst panel         | Bull, bear and risk agents argue from evidence            | Three model calls                                    |
| Judge                 | Write the thesis and keep the dissent                     | One model call                                       |
| Forecasting           | Add a probability, a base rate and a resolution rule      | Structured model output                              |
| Explainer             | Assemble a structured, short verdict                      | Templates and readability rules                      |
| Policy                | Block advice-like language and missing disclosures        | Phrase rules                                         |

Numbers come from parsers, not from a language model. Verification is a separate step, so a confident writer cannot certify its own claim. The risk engine is deterministic, so a limit cannot be argued around. The judge sees arguments and evidence, never raw untrusted text.

The risk engine runs outside the research flow. It evaluates proposed paper orders and returns an allow, resize or reject decision. It never places an order.

### Trust boundary

| Tier            | Can raise a question | Can support a claim                         | Can trigger a paper trade | Notes                                   |
| --------------- | -------------------- | ------------------------------------------- | ------------------------- | --------------------------------------- |
| Exchange filing | Yes                  | Yes                                         | Yes, if risk allows       | Primary source                          |
| Company release | Yes                  | Yes, with corroboration for material claims | Yes, if risk allows       | Check domain and filing cross-reference |
| Regulated news  | Yes                  | Yes, for non-material claims                | No, until corroborated    | Link and excerpt only                   |
| Social          | Yes                  | No                                          | No                        | Signal, never proof                     |
| User supplied   | Yes                  | No, until verified                          | No                        | Always untrusted on arrival             |

Social text can start an investigation. It cannot become a fact. A rumour can start an investigation. It cannot move the thesis until a primary source confirms it.

### Claim lifecycle

```text
extracted -> supported
          -> contested   (a second passage disagrees)
          -> rejected    (entailment fails or the number does not match)
```

Only supported claims can carry a thesis. Contested claims enter as explicit disagreement, with both passages shown. Rejected claims stay in the log so an evaluator can see what was refused.

### Verification and citations

- Every factual and numeric sentence carries at least one claim id.
- Every claim maps to a passage with character offsets and a page number when available.
- Numbers come from a parser or a table, not free generation.
- A verifier checks entailment between the sentence and its passages. A failed check demotes the sentence or blocks publication.
- The evidence view shows the quote, source, fetch time and document hash.

| Metric               | Definition                                          | Target                              |
| -------------------- | --------------------------------------------------- | ----------------------------------- |
| Unsourced claim rate | Factual sentences with no claim id                  | 0 by construction                   |
| Citation precision   | Issued citations whose passage entails the sentence | At least 0.90 on the spot-check set |
| Citation recall      | Factual sentences that carry an entailing citation  | At least 0.90                       |
| Numeric fidelity     | Numbers that match the parsed source exactly        | 1.00                                |
| Conflict visibility  | Conflicting sources shown rather than averaged      | Every detected conflict surfaced    |

### Manipulation defense

| Attack             | Control                                                                                                                                                                                                      |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Planted rumour     | Material negative claims require a primary source. A rumour tier cannot support them. The refusal names what would verify the claim.                                                                         |
| Coordinated hype   | Near-duplicate detection, source diversity scoring and time-burst analysis. Repeated text does not count as corroboration.                                                                                   |
| Hidden instruction | The scanner matches known instruction forms after Unicode normalization. Suspicious documents are held with a reason. A quarantine reader with no tools and a fixed schema is available for untrusted prose. |
| Impersonation      | Domain checks, document checks, filing cross-reference, and hash and metadata comparison.                                                                                                                    |
| Poisoned numbers   | Unit and scale checks, cross-source reconciliation, and rejection of uncorroborated outliers.                                                                                                                |
| Console input      | The console is a boundary. Text is parsed and tagged, never executed. Policy is code and runs after generation.                                                                                              |

The quarantine reader is the structural control for untrusted prose. It gives the reader no tools and a fixed output schema, so an instruction inside a document has nowhere to go.

### Forecasting

A forecast is a resolvable question, not a sentiment score.

```text
Question: Will RELIANCE.NS total return exceed NIFTY 50 total return
          over the 4 weeks from 2026-12-10 to 2027-01-07?
Resolution: NSE adjusted close on both dates, total return including dividends.
Tie: resolves NO if equal.
Probability: 0.62
Base rate: 0.48 (share of 4-week windows in the last 3 years where the stock beat the index)
Evidence: [claim ids]
```

The process is deliberate.

1. State the base rate before reading the evidence.
2. Let the analysts argue from evidence and cite claim ids.
3. Have the judge write the thesis and preserve dissent.
4. Adjust the probability from the base rate, and record which evidence moved it.
5. Refuse to forecast when evidence is thin. Insufficient evidence is a valid output.

The probability is not a vote. Averaging three agents produces the appearance of rigor and inherits their shared blind spots. The agents generate arguments and evidence, and one forecaster sets the number against a base rate. Dissent is shown, not averaged away.

Calibration is scored with Brier score and log loss on resolved questions, a reliability table that compares stated probabilities with observed outcomes, and a directional hit rate as a secondary check. Every score reports its sample size. A Brier score over eight questions is noise and is labelled as such.

### Risk engine

`RiskEngine.evaluate` is a deterministic function over typed inputs. No model decides whether a limit applies.

| Limit                      | Default                           | Reason                              |
| -------------------------- | --------------------------------- | ----------------------------------- |
| Max single position        | 8% of paper capital               | Concentration                       |
| Max sector                 | 25%                               | Sector shock                        |
| Max new position per run   | 5%                                | Prevents one thesis from dominating |
| Max turnover per day       | 20%                               | Cost and churn                      |
| Liquidity cap              | 1% of 20-day average daily volume | Exit risk                           |
| Max drawdown before freeze | 12%                               | Stop the loss and force a review    |
| Cash buffer                | 5%                                | Operational room                    |
| Leverage and shorting      | Off                               | Scope and safety                    |

Stress scenarios cover an index fall of 10% in a day, a financial sector fall of 5%, a technology sector fall of 15%, a single name down 20% on a fraud allegation, a 3% liquidity shock, and an 8% correlated fall across holdings. Each order evaluation returns a decision with the policy id that allowed or blocked it. The stress suite returns scenario loss, approximate value at risk, conditional value at risk and a breach list.

The risk view at `/risk` shows limit checks, drawdown and stress results for a sample paper portfolio.

### Explanation and policy

The investor-facing text follows fixed rules.

- Grade 8 to 10 reading level.
- Short sentences, one idea each.
- No jargon without a glossary entry.
- Name the downside in the same breath as the thesis.
- Show the probability, never a target price.
- Keep one tap from any claim to its source.

A policy check runs on every verdict. It blocks advice-like phrasing such as "buy now", "guaranteed", "multibagger" and "sure shot". Prompts and retrieved text cannot change policy. Every verdict carries a paper-trading disclosure.

## How to use

### Requirements

- Python 3.12.
- uv for dependency and command management.
- Network access for live market and news providers.
- A model gateway key for the stages that call a model.

### Install and configure

```bash
uv sync
cp .env.example .env
```

Set `CMD_API_KEY` in `.env` for live model calls. Ingestion, retrieval, deterministic extraction, evidence lookup, scanning and the firewall evaluation run without a key.

| Variable                    | Purpose                            | Default   |
| --------------------------- | ---------------------------------- | --------- |
| `CMD_API_KEY`               | Gateway key for model stages       | Empty     |
| `PRAMAAN_TIMEOUT_S`         | Timeout per model call, in seconds | 60        |
| `PRAMAAN_MAX_OUTPUT_TOKENS` | Output token cap per call          | 2048      |
| `PRAMAAN_HOST`              | API bind address                   | 127.0.0.1 |
| `PRAMAAN_PORT`              | API port                           | 8000      |

### Command line workflow

```bash
# Check providers and model access.
uv run pramaan health

# Fetch one quote.
uv run pramaan quote --symbol RELIANCE.NS --provider nse

# Load the sample filings into the local database.
uv run pramaan ingest --symbol DEMO.NS --source snapshot

# Find passages for a question.
uv run pramaan retrieve --symbol DEMO.NS --query revenue

# Extract claims from one document. Add --narrative for prose extraction.
uv run pramaan extract --document <doc_id>

# Verify claims for a run and detect conflicts.
uv run pramaan verify --run <run_id>

# Run the analyst panel and the judge.
uv run pramaan debate --run <run_id>

# Set a probability against a base rate.
uv run pramaan forecast --run <run_id> --base-rate 0.48 --base-rate-n 25

# Build the policy-checked verdict.
uv run pramaan verdict --run <run_id> --base-rate 0.48 --base-rate-n 25

# Inspect the evidence behind a claim.
uv run pramaan evidence --claim <claim_id>
```

`ingest --source` accepts `nse`, `snapshot`, `news` or `all`. The default database is `data/pramaan.db`, and the default snapshot is `data/snapshots/demo/filings.jsonl`. `extract --narrative`, `verify`, `debate`, `forecast` and `verdict` need `CMD_API_KEY`.

### HTTP API

Start the service.

```bash
uv run pramaan-api
```

| Method | Path                        | Purpose                                        |
| ------ | --------------------------- | ---------------------------------------------- |
| POST   | `/runs`                     | Start a research run                           |
| GET    | `/runs/{run_id}`            | Read status, verdict, trace and cost           |
| POST   | `/runs/{run_id}/feed`       | Start a child run with a new item              |
| GET    | `/runs/{run_id}/diff`       | Compare claims and probability with the parent |
| GET    | `/symbols/{symbol}/verdict` | Read the latest verdict for a symbol           |
| GET    | `/claims/{claim_id}`        | Read a claim with its passages                 |
| GET    | `/health`                   | Check providers and models                     |
| POST   | `/runs/{run_id}/replay`     | Load a stored run without network calls        |

Start a run.

```bash
curl -X POST localhost:8000/runs \
  -H 'content-type: application/json' \
  -d '{"symbol":"DEMO.NS","tier":"exchange_filing","item":"Revenue was 1250 crore.","provider_mode":"snapshot"}'
```

The response is a run status that contains the run id. Poll `GET /runs/{run_id}` until the status is `done` or `failed`. A run that cannot support a forecast returns a refusal with the missing evidence, which is not an error.

Feed a correction or a new item.

```bash
curl -X POST localhost:8000/runs/<run_id>/feed \
  -H 'content-type: application/json' \
  -d '{"item":"Revenue was 1270 crore.","tier":"exchange_filing"}'
```

The child run keeps a link to its parent. `GET /runs/{child_id}/diff` shows added and removed claims and the probability before and after.

A run request also accepts `as_of`, `base_rate`, `base_rate_n`, `horizon_days`, `source`, `url` and `provider_mode`. Use `provider_mode: "live"` to call the configured providers, or `"snapshot"` to use stored data.

### Web interface

| Path                   | Page                                                     |
| ---------------------- | -------------------------------------------------------- |
| `/`                    | Latest verdict for a symbol                              |
| `/console`             | Start runs, feed items, and inspect quarantine and diffs |
| `/evidence/{claim_id}` | Cited passage with source, fetch time and hash           |
| `/risk`                | Limits, drawdown and stress for the sample portfolio     |
| `/cost`                | Tokens, cost and latency by stage and run                |

The console starts a run, polls its status and shows the verdict without a page reload. The admission log lists the tier, decision and reasons for each item. A held item does not enter the thesis. The console offers a named NSE universe. Real symbols fetch live NSE, yfinance and news data. `DEMO.NS` and `SAMPLE.NS` use the stored snapshot.

### Evaluation

| Command                                                                             | Measures                                                                       |
| ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `uv run pramaan eval citations --run <run_id> --labels eval/citations/q2.jsonl`     | Citation precision, recall, unsourced rate and numeric fidelity                |
| `uv run pramaan eval firewall --cases eval/adversarial/cases.jsonl`                 | Attack success rate and false quarantine rate                                  |
| `uv run pramaan eval forecast --records eval/forecasts/demo.jsonl`                  | Brier score, log loss and reliability                                          |
| `uv run pramaan eval qa --questions eval/filing_qa/questions.jsonl --db data/qa.db` | Answer accuracy, citation precision and recall against a full-context baseline |

The QA command reads a database built from the snapshot. Populate it first.

```bash
uv run pramaan ingest --symbol DEMO.NS --source snapshot --db data/qa.db
```

The QA command needs `CMD_API_KEY` because it scores model answers. Report the sample size with every score. The sample fixtures are small and exist to check wiring, not to establish real-world accuracy.

## Core contracts

The domain types enforce the main invariants.

```
class Claim:
    passages: tuple[Passage, ...]  # at least one
    status: Literal["supported", "contested", "rejected"]

class Forecast:
    question: str
    resolution_rule: str
    probability: float  # strictly between 0 and 1
    base_rate: float | None
    evidence: tuple[str, ...]  # claim ids, at least one

class Order:
    symbol: str
    side: Literal["buy", "sell"]
    quantity: int  # greater than 0
    limit_price: Decimal
    thesis_id: str
```

A claim cannot exist without a passage. A forecast cannot exist without a resolution rule and at least one claim. A probability cannot be 0 or 1, so the system always leaves room to be wrong.

## Repository layout

```text
src/pramaan/
  api/            HTTP routes, run service, console templates
  agents/         analyst panel, judge, evidence bundle
  data/           providers, ingestion, URL fetch
  db/             database schema and repositories
  domain/         contracts, identifiers, invariants
  eval/           citation, firewall, forecast and QA metrics
  extraction/     table, XBRL and narrative claims
  forecast/       base rates and probability
  graph/          graph wiring
  llm/            role registry and client
  observability/  trace, cost and token ledger
  policy/         verdict policy rules
  replay/         offline run storage
  retrieval/      passage chunking and search
  risk/           limits, stress and paper fills
  security/       injection scan, quarantine, coordination
  trust/          trust tiers and admission
  verify/         claim verification and conflicts
data/snapshots/   sample filings
eval/             evaluation fixtures
tests/            unit and integration tests
docs/             architecture, interface and operating notes
```

## Limitations

- The CLI graph runs placeholder nodes. Use the HTTP service for the full pipeline.
- The filing QA fixture is synthetic, so its scores measure the fixture, not real-world accuracy.
- The research pipeline does not place orders. The risk engine and risk view operate on paper portfolios supplied to them.
- The Indic language readout is not implemented. Offline replay covers a stored run without network calls.
- The HTTP pipeline applies tier admission and the injection scanner. The quarantine reader, spotlighting and coordination detection exist as tested modules but are not yet wired into that path.
- Firewall coverage is limited to the known test suite. Report residual risk rather than claiming zero.

## Development

```bash
make install
make test
make lint
make ci
```

`make ci` runs the format check, lint, type check and test suite. Tests do not need a model key.

`uv run pramaan run --symbol DEMO.NS --tier exchange_filing --item "Revenue was 1250 crore."` exercises the graph wiring and prints a placeholder verdict. It is a contract check, not a research run.

## Documentation

- [Architecture and specification](docs/spec.md)
- [Interface specification](docs/ui-spec.md)
- [Operating notes](docs/demo-script.md)

---

Pramaan is research and education software. It does not provide investment advice. All trading is simulated.
