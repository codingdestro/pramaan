# Satya UI port

Status: proposed. Source: `hasishinfant/satya` frontend at commit `main`, read on 2026-12-11.
Scope: the server-rendered surfaces in `src/pramaan/api`.
Mode: explanation and reference. The implementation plan is the last section.

## 1. Goal

Bring the parts of Satya's interface that make evidence inspectable into Pramaan: the teal glass surfaces, the verdict-first layout, the evidence flow, the analyst debate, and the reasoning ladder. Keep Pramaan's stack. A person should see one probability, the path that produced it, and every citation behind it without leaving the page.

The smallest change that meets the goal is a template and stylesheet port plus one additive API contract change. It is not a React application, a new route, or a new research stage.

## 2. What Satya does that Pramaan does not

Satya ships a React 18 and Vite single-page application over a FastAPI backend. Pramaan ships Jinja templates, HTMX fragments, and one local stylesheet. The interface ideas transfer. The runtime does not.

| Satya surface | What it does | Pramaan decision |
|---|---|---|
| Top bar with symbol search and pills | One search, one primary action, feed count | Port. Search submits `GET /`. Nav stays. |
| Verdict hero, full width | Probability, gauge, statement, metrics, reasoning | Port as a compact hero above the flow. Pramaan has one probability and a base rate, not a price series. |
| Evidence Flow SVG | Source, Gatekeeper, Reasoning, Impact | Port as responsive HTML columns with a decorative ribbon. No hand-laid SVG. |
| Bull, Bear and Skeptic cards | Three analyst views on accepted evidence | Port as Bull, Bear and Risk. The data already exists and is currently discarded. |
| Citation chips | Open the exact passage | Keep Pramaan's dialog and evidence page. Restyle. |
| Gatekeeper rejected panel | Show why an item was blocked | Port from `admissions`, `quarantined` and `suspicious`. |
| Reasoning ladder | Every move from 50% to the final number | Port a two-rung ladder: base rate to evidence-adjusted final. Do not invent steps. |
| Scenarios and tested edge | Bull, base and bear cases with rupees | Omit. Pramaan does not compute them. |
| Calibration chart | Held-out Brier score | Omit. Pramaan has no calibration artifact in the API. |
| Price sparkline | Recent closes | Omit. Pramaan's verdict view has no series. |
| Hindi summary and read-aloud | Language tabs and speech | Port read-aloud in the browser. Omit Hindi. |
| How it works journey | Seven steps for a first-time user | Port as a collapsible explanation of Pramaan's pipeline. |
| Paper portfolio | Positions, limits, VaR, stress, ledger | Port the limit and stress presentation to `/risk`. No new ledger. |
| News feed drawer | Add news or upload a document, then re-run | Keep the console form. Do not add a drawer. |

## 3. Data honesty rules

The UI shows only values the backend computes.

1. A probability is shown with one decimal. A value below 1 never rounds to 100.0%.
2. A base rate is shown only when `base_rate_n > 0` and `base_rate` is present. Otherwise the copy is `No base rate supplied`.
3. The reasoning ladder has a base-rate rung only when a base rate exists. The evidence adjustment is arithmetic: `probability - base_rate`. Label it as such.
4. Rejected items show the admission reason or the injection pattern. The UI does not invent a reason.
5. An empty panel says what is missing and what to do next. It does not show a placeholder number.
6. No price chart, scenario card or calibration score appears without a backing field.

## 4. Design tokens

Use a teal glass palette, with a light and a dark theme. The page is light teal. Cards are deep teal glass. In dark mode the page is near black teal and the cards are slightly lighter. Mint is the accent. Amber and rose are status colours.

```css
:root {
  color-scheme: light;
  --page-1: #d9efec; --page-2: #b7dcd7; --page-3: #8fc9c2;
  --page-ink: #0b2b2a; --page-muted: #3d5f5c; --page-edge: rgba(11, 43, 42, 0.24);
  --panel: rgba(12, 53, 50, 0.92); --panel-strong: rgba(8, 38, 36, 0.96);
  --inset: rgba(3, 24, 23, 0.52); --pill: rgba(14, 58, 55, 0.86);
  --ink: #effcf9; --ink-2: #d6f0eb; --muted: #b5d8d3;
  --ok: #5eead4; --warn: #fcd34d; --bad: #fda4af; --info: #a7c4c1; --sand: #99f6e4;
  --edge: rgba(255, 255, 255, 0.18); --edge-soft: rgba(255, 255, 255, 0.09);
  --control-line: rgba(255, 255, 255, 0.48);
  --focus-panel: #ccfbf1; --focus-page: #0f766e; --link: #0f5f59;
  --r-panel: 18px; --r-card: 12px; --r-pill: 10px;
  --font-ui: "Manrope", ui-sans-serif, system-ui, sans-serif;
  --font-num: "Barlow Condensed", "Arial Narrow", ui-sans-serif, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --page-1: #0b2624; --page-2: #061817; --page-3: #123b37;
    --page-ink: #e6fffb; --page-muted: #a7cfc9; --page-edge: rgba(230, 255, 251, 0.18);
    --panel: rgba(10, 44, 41, 0.94); --panel-strong: rgba(6, 32, 30, 0.97);
    --inset: rgba(2, 18, 17, 0.62); --pill: rgba(12, 52, 49, 0.94);
    --ink: #effcf9; --ink-2: #d6f0eb; --muted: #a7cfc9;
    --edge: rgba(255, 255, 255, 0.2); --edge-soft: rgba(255, 255, 255, 0.1);
    --control-line: rgba(255, 255, 255, 0.5);
    --link: #99f6e4; --focus-page: #5eead4;
  }
}
```

Rules:

- Type: 16 px body. Form controls use `font: inherit` and at least 16 px.
- Numbers use the condensed stack and `font-variant-numeric: tabular-nums`.
- Targets: 44 px for primary actions and mobile nav, 24 px minimum elsewhere.
- Focus: 2 px ring. Use `--focus-panel` inside a panel and `--focus-page` on the page. Both pass 3:1.
- Motion: one entry transition per panel. Respect `prefers-reduced-motion`.
- Fonts are not fetched from a CDN. The named families are preferred, and system fallbacks carry the layout offline.
- Body line length is 65 to 75 characters for prose.

Contrast targets: panel ink 15:1 or better, panel muted 5:1 or better, page ink 10:1 or better, page muted 4.5:1 or better, non-text borders 3:1 or better. Measure both themes before shipping.

## 5. Shell

`base.html` renders:

1. A skip link to `#main`.
2. A top bar with a circular mark, the word `pramaan`, a symbol search form (`GET /`), the primary nav (Verdict, Console, Cost, Risk) and a `How it works` link to `#how-it-works`.
3. A one-line disclaimer under the bar.
4. `main#main`.
5. A footer with the same disclaimer and links.
6. The evidence `<dialog>`.

The top bar wraps without clipping at 320 px. The active nav link carries `aria-current="page"` and a visible underline. The search input has a visible label for assistive technology and a placeholder that names an example.

## 6. Home verdict page

Route `GET /` with `?symbol=`.

Layout: one stacked column. The verdict hero spans the width. The change card, evidence flow and verdict body follow.

Verdict hero, top to bottom:

1. Symbol, tier and horizon.
2. A two-part summary: the KPI block labelled `Chance to beat NIFTY 50` on the left, and the 0 to 100 meter plus the statement on the right.
3. A compact meta line: run, base rate, cost, readability and policy.
4. `How we got to {probability}` as a disclosure with the reasoning ladder.
5. The resolution rule as a disclosure when present.
6. The disclosures.

Body, top to bottom:

1. `What changed since run #` when the run has a parent. Show added claims, removed claims and the probability move.
2. Evidence Flow.
3. `In plain words` with the Outlook sentence and a `Listen` button.
4. `Judge's thesis` as a folded section.
5. `Bull, Bear and Risk` as a folded section.
6. `Risks` as a folded section.
7. `Kept out of the analysis` as a folded section.
8. Any remaining sections as cards.

The folded sections use `<details>`. The first screen shows the probability, the flow and the plain words. The rest opens on demand.

Empty state: a hero card with `Signal in the noise`, a short description, a `Start a run` button, and quick picks. The picks link to `/console?symbol=...` or start a run form.

## 7. Evidence Flow

Four columns: Source, Gatekeeper, Debate, Impact. This is the Satya mapping from its design spec.

- Source nodes come from `run.sources` and a `Filing URL` node when `run.url` is set.
- Gatekeeper nodes come from `run.admissions`. Admitted and blocked counts are separate. Blocked nodes list reasons. Quarantined and suspicious documents add nodes when no admission row exists.
- Debate nodes come from `verdict.panel`. Bull counts the claim ids cited by the bull arguments. Bear counts the bear citations. Risk counts the risk citations. A `Not cited` node counts verdict claim ids that no analyst cites. When the panel is absent, use one `Judge` node built from the verdict sections so the flow still renders.
- Impact nodes come from the panel stance. Bull is `Raises forecast`, bear is `Lowers forecast`, risk is `Tempers confidence`. Claims in `Not cited` are `Context only`.
- Claim ids in the Debate and Impact columns link to `/evidence/{id}` and open the dialog through HTMX.

Render the columns as an ordered list inside a `figure`. Draw the ribbon with a decorative, `aria-hidden` SVG or CSS gradient. Include a `<details>` with a table that repeats the flow as rows: item, source, gate, used by. The table is the accessible version.

At 700 px the columns become a two by two grid. Each column keeps its heading. A node shows its label and count. Blocked and warning nodes keep their reason. The page does not scroll sideways.

## 8. Reasoning ladder

Rows:

| Row | When | Value |
|---|---|---|
| Base rate | `base_rate_n > 0` | `base_rate` as a percent with `n` |
| Evidence adjustment | base rate present | `probability - base_rate` signed points |
| Final forecast | always | `probability` with one decimal |

Bars show the magnitude of the adjustment against the largest step. The ladder states that the adjustment is arithmetic from the base rate, not a model trace. When no base rate exists, show one final row and the copy `No base rate supplied`.

## 9. Console

Keep every field and its validation. Changes:

- The form is one column. Symbol, tier and item stay visible. Data source, filing URL, base rate, n and horizon sit under `Optional details`.
- Quick picks appear above the symbol field. Each fills the symbol and the provider mode. Real symbols use live providers; the demo fixtures use the snapshot.
- The symbol datalist lists the named NSE universe.
- The primary button is `Start a run`. It disables on submit.
- The run result renders the same verdict body as the home page, not a second copy.
- The run result shows a progress list derived from `run.trace`: Intake, Gatekeeper, Firewall, Extracting claims, Verifying, Debating, Judging, Forecasting, Explaining. Done rows show duration. The next stage shows `running`. Pending rows are muted.
- `ResearchService` publishes each trace event while the run is in progress, so the HTML progress list and the JSON `trace` update before the run ends.
- The feed form and diff keep their semantics and copy.
- Recent runs stay a table with symbol, status, started and probability.

## 10. Cost and risk

Cost keeps the stage and run tables. Add three KPI tiles: completed runs, total tokens, estimated cost. Keep `n`, `p50`, `p95`, the price source link and `Estimated list rate. Not an invoice.`

Risk keeps the limit and stress tables. Add KPI tiles for NAV, drawdown, breaches and stress loss. Draw a horizontal exposure bar per limit with the limit marked. Keep the `Breach` or `Within limit` text. Keep the glossary.

## 11. Evidence, errors and progressive enhancement

- The evidence dialog is a labelled `<dialog>` with a visible close button. Escape closes it and focus returns to the chip.
- The evidence page keeps the full passage, source, page, offsets and hash.
- Errors are human sentences. No Pydantic detail reaches the page.
- HTMX failures show a banner with a retry action.
- Without JavaScript, forms still submit to their `action`, the evidence link opens a full page, and the progress list shows the last known state.
- Read-aloud is hidden until JavaScript confirms `speechSynthesis` exists.

## 12. API contract addition

`VerdictView` gains four optional fields. Defaults keep stored replays and existing clients valid.

```python
question: str | None = None
resolution_rule: str | None = None
thesis: Thesis | None = None
panel: tuple[AgentView, ...] = ()
```

`ResearchService._verdict_view` fills them from `verdict.forecast` and `verdict.thesis`, and receives the analyst panel from `_run`. Reuse the domain models `Thesis` and `AgentView`. Do not duplicate their shape in `schemas.py`.

## 13. Accessibility contract

The existing `docs/ui-spec.md` still applies. This port must keep:

- Landmarks and one `h1` per page.
- Table captions and `scope` attributes.
- Skip link as the first focusable element.
- `aria-current="page"` on the active nav link.
- Live status for runs and alerts for errors.
- Dialog focus management.
- 320 px reflow with no page-level horizontal scroll.
- Light and dark contrast at AA.
- No meaning carried by colour alone.

New components add:

- The gauge is a `meter` with a name and a value.
- The flow has a table alternative.
- The reasoning ladder is an ordered list. Each row reads its label, value and direction.
- The debate cards are sections with headings.
- The read-aloud button uses `aria-pressed`.

## 14. Non-goals

- No React, Vue, Vite or component library.
- No new pages beyond the existing routes.
- No Hindi readout.
- No scenarios, calibration chart or price spark without backend data.
- No change to research logic, policy rules, risk math or the database schema.
- No authentication, deployment or Docker.
- No external font or script request.

## 15. Implementation plan

Blocking first step: this spec.

Workstream A, API contract:
- Add the four optional fields to `VerdictView`.
- Fill them in `_verdict_view`.
- Add API assertions for `thesis`, `panel`, `question` and `resolution_rule`.

Workstream B, interface:
- Replace `static/app.css` with the token and component system.
- Update `base.html`, `app.js`, `ui.py`, and the templates under `templates/`.
- Add a shared verdict body partial used by the home page and the run partial.
- Add UI tests for the new components and keep the existing assertions green.

Verification:
- `uv run pytest`
- `uv run ruff check .`
- `uv run mypy`
- Render `/`, `/console`, a done run, `/cost`, `/risk`, `/evidence/{id}` and inspect the HTML.
- Check light and dark contrast with a script or a browser pass.
- Confirm no external requests from the shell.

## 16. Acceptance

1. The home page shows a compact verdict hero, an evidence flow, a plain-words card, and folded thesis, debate, risks and kept-out sections.
2. The console renders a progress list and the same verdict body.
3. `VerdictView` carries `question`, `resolution_rule`, `thesis` and `panel`; stored replays still load.
4. Every number on screen traces to a backend field. No scenario, calibration or price data is fabricated.
5. `make ci` passes.
6. The existing accessibility assertions in `tests/test_console.py` still pass.
