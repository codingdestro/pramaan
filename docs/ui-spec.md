# Frontend and accessibility spec

Status: UI-001 to UI-009 implemented. UI-010 partial. Manual axe and focus checks pass; the Playwright/axe CI gate remains open.
Scope: the server-rendered HTMX surfaces in `src/pramaan/api`.
Target: WCAG 2.2 AA, usable keyboard-only and on a 390 px screen, in light and dark mode.

## 1. Goal

A person can open the console, paste an item, start a run, read the verdict, open every citation, add a correction, and inspect risk and cost without a mouse, without guessing what a control does, and without hitting a dead end on a small screen.

The current frontend is a thin demo surface. It has good bones and several defects that break the demo for keyboard and screen reader users. This spec keeps the paper-like visual language, the four pages, and HTMX. It does not add a SPA or a component framework.

## 2. What exists

Pages and routes:

- `/` latest verdict for a symbol, default `DEMO.NS`.
- `/console` run form, polling result, feed form, diff, evidence drawer.
- `/cost` stage and run cost tables.
- `/risk` hardcoded paper portfolio, limits and stress.
- `/evidence/{claim_id}` evidence fragment.
- `/console/run/{run_id}`, `/console/diff/{run_id}`, `/console/feed/{run_id}` HTMX fragments.

Files:

- `src/pramaan/api/templates/base.html`
- `src/pramaan/api/templates/console.html`
- `src/pramaan/api/templates/verdict.html`
- `src/pramaan/api/templates/cost.html`
- `src/pramaan/api/templates/risk.html`
- `src/pramaan/api/templates/partials/run.html`
- `src/pramaan/api/templates/partials/diff.html`
- `src/pramaan/api/templates/partials/evidence.html`
- `src/pramaan/api/templates/partials/missing.html`
- `src/pramaan/api/static/app.css`
- `src/pramaan/api/ui.py`
- `tests/test_console.py`

Current strengths to keep:

- `main`, `header`, `nav`, `article`, `section` and `aside` landmarks exist.
- `html lang="en"`, a viewport meta tag, and page titles exist.
- Form controls use wrapping labels, so they have accessible names.
- Tables use `thead`, `tbody` and `th`.
- Body ink and muted text pass AA. Measured contrast is 16.74:1 for ink on the page and 5.35:1 for muted text on the page.
- No meaning is carried by color alone today.
- HTMX and CSS are local. There is no third-party runtime script.
- The surface is small enough to fix without a rewrite.

## 3. Audit findings

Method: static review of every template, stylesheet and route; axe-core 4.10.2 in headless Chrome 161 at 1440x1000 and 390x844, light and dark emulation; computed styles, target sizes, focus and page overflow checks; screenshots. This was not a screen reader session and not user testing.

| Finding | Evidence | Impact | Ticket |
|---|---|---|---|
| Tier default is wrong | The select has no `selected` option. Computed value is `exchange_filing`, not the route default `user_supplied`. | Pasted text is treated as an exchange filing. This changes trust and the verdict. | UI-002 |
| Dark mode fails contrast | Four nav links are `rgb(158,158,255)` on `rgb(247,245,241)`, 2.19:1. axe reports four serious `color-contrast` nodes. | Navigation is unreadable when the OS is dark. | UI-001 |
| Dark mode mixes themes | Body stays light, but native inputs render dark: white text on `rgb(59,59,59)` while the page is `rgb(247,245,241)`. | Controls look broken and the active theme is ambiguous. | UI-001 |
| Card and chip borders are too faint | `--line #d8d2c8` on `--card #fffdf8` is 1.48:1. The chip uses that border. | The chip boundary falls below 3:1 non-text contrast. | UI-001 |
| Form controls are 13.33 px | Input, select, textarea and button compute to 13.33 px while body text is 16 px. | iOS zooms on focus. Labels and values feel mismatched. | UI-001 |
| Primary targets are too short | Start button 78x21. Tier select 128x19. Citation chips 88x20. Nav links 46x17. | Pointer targets are below the 24x24 AA minimum and are hard to hit. | UI-001, UI-005 |
| Mobile form is cramped | Form is one inline row. At 390 px, labels and controls separate, the tier control is hard to find, and the textarea is 201 px wide in a 359 px card. | The main task is awkward on a phone. | UI-001, UI-002 |
| Cost tables break reflow | At 390 px, tables are 426 px and 493 px inside a 359 px card. The layout viewport expands to 530 px, so the page scrolls sideways. | Cost is unreadable on a phone. | UI-006 |
| No live regions or skip link | Every page reports zero `[aria-live]`, `[role=status]`, `[role=alert]`; zero skip links. | Polling, completion and errors are silent to a screen reader. | UI-001, UI-003 |
| Evidence drawer is not a dialog | Drawer has no role, label or live region. After a citation click, focus stays on the chip. Drawer top is 861 px and scroll is 0. | A keyboard or screen reader user does not know evidence opened or where it is. | UI-005 |
| Citation chips are raw ids | Five citation chips expose raw ids such as `clm_5b0ea7`; no `aria-label`; default `type=submit`; 20 px high. | The action has no meaning and can submit a form if nested. | UI-005 |
| Errors are unstyled and raw | `.error` is used in three templates but is not defined in CSS. Validation returns `str(ValidationError)`. | Errors are visually silent and expose internal detail. | UI-001, UI-002, UI-009 |
| Tables lack captions and scopes | Both cost tables and the risk table have no `caption`; every `th` has an empty `scope`. | Association depends on visual position. | UI-006 |
| Base rate reads as data when it is not | Live home shows `Base rate 50% over n=0`. The console has no base-rate input, so the default is displayed as if measured. | It overstates evidence and weakens trust. | UI-002, UI-004 |
| Evidence only shows the first passage | `claim.passages[0]` is rendered. Source URL, page, offsets, tier and claim status are unused. Table passages collapse into one pipe-delimited paragraph. | The reviewer cannot verify the source or see all support. | UI-005 |
| Risk hides the breach | The demo portfolio holds 30% in each name. The page lists `max position 8%` and `max sector 25%` but shows no current exposure or breach. | The risk screen can look compliant when it is not. | UI-007 |
| Cost rows omit symbol and links | `RunCostRow.symbol` is unused. Run ids are raw text. Costs use eight decimals. | Cost is hard to scan and cannot be traced to a verdict. | UI-006 |
| No symbol lookup or run history | Home reads one query parameter. Console has no recent runs. | Users cannot return to a run or compare symbols without editing the URL. | UI-008 |
| No-JS and HTMX errors have no fallback | Forms have no `action` or `method`; no error handler; partials are not full documents. | A network error or disabled JavaScript leaves a dead form. | UI-009 |
| Axe alone passes light mode | Light pages report zero axe violations even with the findings above. | The test harness must cover keyboard, reflow, dark mode and manual checks. | UI-010 |

Measured token contrast:

| Pair | Ratio | Verdict |
|---|---|---|
| `--ink` on `--bg` | 16.74:1 | Pass |
| `--ink` on `--card` | 17.93:1 | Pass |
| `--muted` on `--bg` | 5.35:1 | Pass |
| `--muted` on `--card` | 5.73:1 | Pass |
| `--accent` on `--bg` | 7.29:1 | Pass |
| `--warn` on `--bg` | 6.32:1 | Pass |
| `--line` on `--card` | 1.48:1 | Fail for UI boundaries |
| Dark nav link on page | 2.19:1 | Fail |

## 4. Users and jobs

Demo operator. Runs a filing on stage, shows the verdict and evidence, feeds a correction, shows the diff, risk and cost, then replays offline. Needs one obvious action, visible state, and no surprise when a key is missing.

Reviewer. Checks a verdict sentence against its source. Needs a readable citation label, an evidence panel with focus, the full passage, source, page, hash and claim status.

Risk reviewer. Checks current exposure against limits and reads stress loss. Needs current versus limit, a clear breach label and units.

Maintainer. Reruns the accessibility checks. Needs deterministic tests, not a manual screenshot.

## 5. Design principles

- One primary action per page. The console's Start button is the only primary button.
- Evidence is one action away. A citation chip says what it will show, not which row it points at.
- State is visible and announced. Queued, running, done, failed, refused, quarantined and policy-blocked each have text and an announcement.
- Trust is visible. Show symbol, run id, as-of, tier, base rate and n, grade target and policy result.
- Keyboard first. Every action works with Tab, Enter, Space and Escape.
- Small screens are first-class. The page reflows at 320 px without page-level horizontal scrolling.
- Dark mode is a full theme, not a set of native controls on a light page.
- No color-only meaning. Pair every status color with text.
- Keep HTMX. Add progressive enhancement, not a new app.

## 6. Target information architecture

Global shell:

- Skip link to `#main`.
- Brand or home link.
- Primary nav: Verdict, Console, Cost, Risk. Active page has `aria-current="page"` and a visible underline.
- Health indicator, text plus dot: `Providers ok` or `Provider degraded`.
- Header wraps on mobile. Targets are at least 44 px high.

Console:

- H1 `Judge console`.
- Short instruction and a link to the demo script.
- Form with symbol, tier, item, base rate, base rate n and horizon.
- Symbol has a datalist of known symbols and a default of `DEMO.NS`.
- Tier is a select with human labels and one-line descriptions, or a radio group. Default is `user_supplied`.
- Item is a textarea with a sample button and help text. Empty item is allowed and explained: the run uses stored filings.
- Base rate and n are optional. If n is 0, the copy says `No base rate supplied`, not `50%`.
- Submit is disabled while pending. A live status line reports the run state.
- Result region holds the run, verdict, feed form, diff and logs.
- Evidence opens in a labelled dialog.

Verdict:

- H1 `DEMO.NS · 62.4%` with one decimal, never 100% by rounding.
- Metadata line: run id, as-of, tier, horizon, base rate and n, cost.
- Sections: Outlook, Dissent, Risks, Change conditions. Each sentence has a citation action with a readable name.
- Grade line explains `8.2, inside the 8-10 target`.
- Policy line shows `Policy passed` or a prominent `Blocked by policy` badge with the failing rule.
- Disclosures stay visible.
- Replay badge stays.

Evidence:

- Dialog labelled `Evidence for net profit 140 crore`.
- Close button, Escape, focus trap, return focus to the citation.
- All passages, each with source title, URL, source, fetched date, page, character offsets, tier and hash.
- Marked quote. Table passages render as a table or preformatted block, not a collapsed paragraph.
- Claim status visible.

Cost:

- Summary: completed runs `n`, total tokens, estimated cost, p50 and p95 with `n`.
- Stage table and run table.
- Run row shows symbol, status, probability, tokens, cost, duration and a link to the verdict.
- Costs use four to six decimals, or adaptive precision. Tokens use thousands separators.
- Price source is a link. Copy says `Estimated list rate, not an invoice`.
- Empty state: `No completed runs yet. Start one in the console.`

Risk:

- `Demo portfolio` badge and as-of.
- Current exposure versus each limit, with `Within limit` or `Breach` text and value.
- Drawdown versus max drawdown.
- Stress rows with human labels, loss in rupees and percent, NAV after.
- Glossary for ADV, NAV, drawdown, p50 and p95.

History:

- Home has a symbol search form.
- Console shows recent runs with symbol, status, time and a link.
- Direct run URL renders a full page, not a fragment.

## 7. Component contracts

### Form fields

- Visible label, optional help, optional sample.
- Required fields are marked in text, not only with an asterisk.
- Error text is tied with `aria-describedby`; the field gets `aria-invalid="true"`.
- First invalid field receives focus.
- Values survive validation.
- Inputs use `font: inherit` and at least 16 px.
- Controls are at least 44 px high on touch.
- No placeholder-only instruction.

### Run status

- Container has `role="status"`, `aria-live="polite"` and `aria-atomic="true"`.
- `aria-busy="true"` while queued or running.
- Text reports the stage when available: `Running: judge`.
- Elapsed time updates at most once per second.
- The final verdict is not announced as one long live region. Move focus to the verdict heading or a short summary.
- Errors use `role="alert"` and focus the error summary.
- Submit is disabled while pending.
- Polling stops on done or failed.
- A retry button appears on failure.

### Citation action

- Use `<button type="button">` or an `<a>` to a full evidence page.
- Accessible name: `Show evidence for net profit 140 crore`.
- Visible label: `Evidence` or a short predicate, not `clm_...`.
- Minimum 24x24, preferably 44 px high.
- Focus visible at 3:1 against both card and page.

### Evidence dialog

- `<dialog>` or `role="dialog" aria-modal="true"` with `aria-labelledby`.
- Opens on citation activation.
- Focus moves to the heading or close button.
- Escape closes; focus returns to the citation.
- A visible close button.
- The page behind does not scroll.
- Direct URL renders a full page with the base layout.
- Missing claim returns 404 with a human message.

### Tables

- `<caption>` names the table.
- `scope="col"` on headers; `scope="row"` where needed.
- Numeric columns right aligned; `font-variant-numeric: tabular-nums`.
- Wrapper `role="region"`, `tabindex="0"`, `aria-label` when horizontal scrolling is possible.
- No page-level horizontal scroll.
- At 390 px, either a scroll region with a visible hint or a stacked card layout.

### Errors, empty, loading

- Error: human sentence, retry action if safe, `role="alert"`.
- Empty: what is missing and the next action.
- Loading: text plus `aria-busy`; no spinner-only state.
- No raw exception, Pydantic error or stack trace in the UI.

### Navigation

- Skip link is the first focusable element.
- `nav aria-label="Primary"`.
- Active link has `aria-current="page"` and a visible state.
- Links have 44 px touch height on mobile.
- Header and nav wrap without clipping.

## 8. Accessibility contract

Target WCAG 2.2 AA. The following criteria are in scope and must be tested.

| Criterion | Requirement |
|---|---|
| 1.3.1 Info and Relationships | Landmarks, headings, labels, table captions and scopes. |
| 1.4.1 Use of Color | Status also has text. |
| 1.4.3 Contrast | 4.5:1 normal text, 3:1 large text. |
| 1.4.4 Resize Text | 200% without loss. |
| 1.4.10 Reflow | 320 CSS px, no page-level two-dimensional scroll. Data tables may scroll inside a named region. |
| 1.4.11 Non-text Contrast | 3:1 for UI boundaries and focus indicators. |
| 1.4.12 Text Spacing | No clipping when spacing is increased. |
| 2.1.1 Keyboard | Every action is keyboard operable. |
| 2.4.1 Bypass Blocks | Skip link. |
| 2.4.3 Focus Order | Logical order; no focus traps except the dialog. |
| 2.4.6 Headings and Labels | Descriptive headings and labels. |
| 2.4.7 Focus Visible | Authored `:focus-visible` at 3:1. |
| 2.5.8 Target Size | 24x24 minimum; 44 px preferred for primary and mobile. |
| 3.3.1 Error Identification | Human error text, field association. |
| 3.3.2 Labels or Instructions | Visible labels and help. |
| 3.3.3 Error Suggestion | Tell the user how to fix the input. |
| 4.1.2 Name, Role, Value | Native controls, dialog semantics, button names. |
| 4.1.3 Status Messages | Live status for run and errors. |

Keyboard map:

- Tab and Shift+Tab move through skip link, nav, form, result, citation actions and drawer.
- Enter or Space activates buttons and links.
- Escape closes the evidence dialog.
- Focus returns to the citation after close.
- No keyboard trap outside the modal dialog.
- The polling result does not steal focus.

Screen reader behavior:

- Page title and h1 announce the page and symbol.
- Skip link lands on `main`.
- Run status changes announce once, not every poll.
- Errors announce and receive focus.
- Citation actions announce the claim, not the id.
- Dialog announces its label and the evidence.
- Tables announce caption, headers and cells.
- Cost and risk values announce units.

Visual:

- Light and dark palettes both pass contrast.
- `color-scheme` matches the active theme. If a dark theme is not implemented, remove `dark` from `color-scheme`.
- Form controls match the page theme.
- Body line length is 65 to 75 characters for prose.
- No page-level horizontal scroll at 320 px or 200% zoom.
- Focus indicator is visible on page, card and chip backgrounds.
- No motion is required. Respect `prefers-reduced-motion` if motion is added.

## 9. Content contract

Tier labels:

| Value | Label | Description |
|---|---|---|
| `exchange_filing` | Exchange filing | Filed with an exchange. Highest trust. |
| `company_release` | Company release | Company communication. |
| `regulated_news` | Regulated news | Licensed news source. |
| `social` | Social | Unverified public post. Lowest trust. |
| `user_supplied` | User supplied | Pasted by the operator. Default. |

Verdict copy:

- Probability: `62.4%`, one decimal. Never round a value below 1 to 100%.
- Base rate: `Base rate 48% from 25 resolved questions`. If n is 0, `No base rate supplied`.
- Grade: `Readability 8.2, inside the 8-10 target`. If outside, `8.2, above target` or `7.4, below target`.
- Policy: `Policy passed` or `Blocked by policy: <rule>`.
- Replay: `Offline replay` with the source run id.
- As-of: absolute date and timezone.

Cost copy:

- `Estimated list rate. Not an invoice.`
- `n=3 completed runs. Failed runs excluded.`
- `p50 27.4 s, p95 39.3 s across 3 runs.`
- `Price source: <url>`.

Risk copy:

- `Demo portfolio. Paper only.`
- `Max position 8%. Current 30%. Breach.`
- `Max sector 25%. Current 30%. Breach.`
- `Max drawdown 15%. Current 0%. Within limit.`
- `Index -10%: loss ₹6,000, NAV after ₹94,000.`

Errors:

- `Symbol must look like DEMO.NS.`
- `Tier is not recognised. Choose a tier from the list.`
- `The run could not start. Try again. If it repeats, check /health.`
- `Evidence is unavailable for this claim. The run may have been replayed without its source rows.`

## 10. Non-goals

- No SPA, React, Vue, Tailwind or component library.
- No new pages beyond a run history and a full evidence page.
- No authentication or multi-user accounts.
- No Hindi or Indic readout. It is skipped.
- No deployment or Docker.
- No change to verdict logic, policy rules or risk math.
- No visual brand redesign beyond tokens, spacing and components in this spec.

## 11. Definition of done

- All P0 and P1 tickets are closed.
- Console can complete a run keyboard-only at 390 px and 200% zoom.
- Axe reports zero serious or critical violations in light and dark at 1440 and 390.
- Manual keyboard and screen reader checks pass: NVDA on Windows or VoiceOver on macOS, plus one mobile screen reader.
- No page-level horizontal scroll at 320 px.
- Every citation opens a labelled dialog with focus management and a full source.
- Base rate, n, grade target and policy result are visible and honest.
- Cost and risk show `n`, units, current versus limit and a link back to the run.
- `make ci` includes the accessibility tests.
- The demo script still runs end to end under three minutes.

## 12. Audit limits

- Axe light mode reported no violations. The defects above are mostly structural, interaction and responsive, so automated checks alone are insufficient.
- Dark mode was emulated with `prefers-color-scheme: dark`; the browser applied dark native controls to a light page. That is a real theme defect, not a screenshot artifact.
- Focus checks used programmatic focus and computed styles. A real keyboard pass and screen reader pass are still required.
- The mobile layout check used a 390x844 emulated viewport. The cost page expanded its layout viewport to 530 px, which is the reflow failure.
- The risk breach is inferred from the hardcoded portfolio and limits, not from a live risk calculation in the page.
