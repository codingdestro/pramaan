# Frontend and accessibility tickets

Status: UI-001 to UI-009 implemented. UI-010 is partial. Semantic and contrast tests are in `tests/test_console.py` and `tests/test_accessibility.py`. Axe in light, dark and mobile plus the evidence focus path were verified manually. A Playwright/axe gate in `make ci` remains open. The target and acceptance contract live in `docs/ui-spec.md`.

Priorities: P0 blocks a usable demo. P1 blocks the accessibility target. P2 improves resilience and discovery.

Sequence:

| Order | Ticket | Reason |
|---|---|---|
| 1 | UI-001 | Shell, theme, focus and control foundation. |
| 2 | UI-002, UI-003 | Console input and run status. |
| 3 | UI-004, UI-005, UI-010 | Verdict, evidence and the test harness. |
| 4 | UI-006, UI-007 | Cost and risk. |
| 5 | UI-008, UI-009 | History, search and resilience. |
| 6 | UI-010 | Final accessibility gate. |

---

## UI-001 Foundation, theme and controls

Priority: P0
Tag: A11Y
Depends on: none
Files: `src/pramaan/api/templates/base.html`, `src/pramaan/api/static/app.css`, `tests/test_console.py`

Change:

- Add a skip link as the first focusable element, targeting `main`.
- Give the nav `aria-label="Primary"` and mark the active page with `aria-current="page"` and a visible state.
- Add `:focus-visible` at 3:1 against page, card and chip backgrounds.
- Style form controls explicitly. Use `font: inherit`, 16 px, a 44 px minimum height, visible borders and a primary button style.
- Define `.error`, `.success`, `.warning` and `.status` styles. Pair every status color with text.
- Add a light and dark token set. Implement `@media (prefers-color-scheme: dark)` and keep body, cards, inputs and buttons on the same theme.
- Set `color-scheme` to the active theme. Do not advertise dark support while the page stays light.
- Raise `--line` or add a separate `--control-line` token to at least 3:1 against the card for interactive boundaries.
- Constrain prose to 65 to 75 characters. Keep tables and forms wider.
- Make the header and nav wrap on mobile. Targets are at least 44 px high.

Acceptance:

- Dark nav links and all body text pass 4.5:1. Axe reports zero serious or critical violations in light and dark.
- `--control-line` is at least 3:1 on the card. The chip boundary is visible.
- Inputs, selects, textareas and buttons render at 16 px or more and at least 44 px high.
- At 390 px, the header and nav wrap without clipping or page-level horizontal scroll.
- Keyboard Tab reaches the skip link first, then the nav, then the page content. A visible focus ring is present on every focusable control.
- The active nav item is visible and announced.
- `tests/test_console.py` still passes.

Verify:

```bash
make ci
```

Manual: load `/console`, `/`, `/cost` and `/risk` in light and dark at 1440 and 390. Run axe. Tab through every control.

---

## UI-002 Console input model

Priority: P0
Tag: UX, TRUST
Depends on: UI-001
Files: `src/pramaan/api/templates/console.html`, `src/pramaan/api/templates/partials/run.html`, `src/pramaan/api/ui.py`, `src/pramaan/api/static/app.css`, `tests/test_console.py`

Change:

- Set the tier default explicitly to `user_supplied`. The current select submits `exchange_filing` because the first option is selected by the browser.
- Replace raw enum values with human labels and one-line descriptions. Use a select or a radio group. Keep the value in the submitted form.
- Add optional base rate, base rate n and horizon fields. Pass them into `RunRequest`.
- If base rate n is 0, do not show a 50% base rate anywhere. Copy says `No base rate supplied`.
- Make the item field optional and explain that an empty item uses stored filings. Add a `Use sample` action with a table example.
- Add visible help text for symbol and tier. Use a datalist or suggestions for symbols.
- Add a visible required marker in text, not only an asterisk.
- Replace raw `str(ValidationError)` with human field errors. Use `aria-invalid` and `aria-describedby` per field. Focus the first invalid field.
- Preserve entered values after a validation error.
- Add `hx-disabled-elt` to the submit button while a run starts. Add an `aria-busy` state.
- Lay out the form as a responsive grid. One column below 640 px. Controls span the full width. The primary action is full width on mobile.
- Add `action="/console/run"` and `method="post"` as a no-JS fallback.

Acceptance:

- The computed tier value on first load is `user_supplied`.
- Every field has a visible label and help text.
- An invalid symbol returns a human message, marks the field, and focuses it. No Pydantic text is visible.
- The base rate, n and horizon reach the run request and appear in the verdict.
- An empty item is allowed and the help copy explains the stored-filing path.
- The form is one column at 390 px, no control is clipped, and the Start button is at least 44 px high.
- A second submit is disabled while the first request is pending.

Verify:

```bash
uv run pytest tests/test_console.py -q
```

Manual: load `/console`, confirm the tier value, submit an invalid symbol, submit an empty item, submit a valid table item at 390 px.

---

## UI-003 Run lifecycle and announcements

Priority: P0
Tag: A11Y, UX
Depends on: UI-001
Files: `src/pramaan/api/templates/partials/run.html`, `src/pramaan/api/static/app.css`, `tests/test_console.py`

Change:

- Add a stable status region outside the HTMX swap target with `role="status"`, `aria-live="polite"` and `aria-atomic="true"`.
- Set `aria-busy="true"` on the run container while queued or running.
- Announce state transitions once: queued, running with the current stage, done, failed. Do not announce the whole verdict on every poll.
- On done, move focus to the verdict heading or a short summary region.
- On failure, use `role="alert"`, focus the error summary, and show a retry button.
- Disable the submit button while pending. Add `hx-sync` or an equivalent guard against double submission.
- Show elapsed time and a short `Researching` message. Stop polling on done or failed.
- Add a visible `Retry` action on failure. Do not retry automatically.
- Keep the status region alive across `outerHTML` swaps.

Acceptance:

- A screen reader announces the run start, completion and failure.
- Focus moves to the verdict after completion and to the error summary after failure.
- Double-clicking Start creates one run.
- The status region is not swapped away by the polling partial.
- Polling stops when the run is done or failed.

Verify:

```bash
uv run pytest tests/test_console.py -q
```

Manual: run with a fake service, use Tab and Enter to start, observe the live region in a screen reader, force a failed run and check the alert.

---

## UI-004 Verdict trust and readability

Priority: P1
Tag: TRUST, UX
Depends on: UI-002
Files: `src/pramaan/api/templates/verdict.html`, `src/pramaan/api/templates/partials/run.html`, `src/pramaan/api/schemas.py`, `src/pramaan/api/pipeline.py`, `src/pramaan/api/ui.py`, `src/pramaan/api/static/app.css`

Change:

- Show probability to one decimal. Never round a value below 1 to 100% or a value above 0 to 0%.
- Show `Base rate 48% from 25 resolved questions`. When n is 0, show `No base rate supplied`. Never show `50% over n=0`.
- Add run metadata to the home verdict: run id, as-of with timezone, tier, horizon, and cost when available. Add the fields to the view model if needed.
- Show the grade with its target: `8.2, inside the 8-10 target`, `10.1, above target`, or `7.4, below target`.
- Show `Policy passed` or a prominent `Blocked by policy: <rule>` badge. Do not render a failed policy as ordinary muted text.
- Keep the disclosure list visible.
- Give each section a heading and a stable anchor.
- Use absolute dates, not only a bare date.
- Keep the replay badge and make it say `Offline replay`.

Acceptance:

- A 0.999 probability renders as `99.9%`, not `100%`.
- A run with n=0 shows `No base rate supplied`.
- The home verdict shows run id and as-of.
- The policy result is visible as text and style, not color alone.
- The grade line states the target and whether the value is inside it.
- Screen reader heading order is h1, h2, h3 without skips.

Verify:

```bash
uv run pytest tests/test_console.py -q
```

Manual: load `/` with a n=0 run, a 0.999 run and a failed policy run.

---

## UI-005 Citation actions and evidence

Priority: P1
Tag: A11Y, TRUST
Depends on: UI-001, UI-003
Files: `src/pramaan/api/templates/verdict.html`, `src/pramaan/api/templates/partials/run.html`, `src/pramaan/api/templates/partials/evidence.html`, `src/pramaan/api/static/app.css`, `src/pramaan/api/ui.py`, `tests/test_console.py`

Change:

- Replace the raw claim id chip with a descriptive action: visible `Evidence` or the predicate, and `aria-label="Show evidence for net profit 140 crore"`.
- Set `type="button"` explicitly. Current chips resolve to `type=submit`.
- Make the target at least 24x24, preferably 44 px high.
- Open evidence in a labelled dialog or a labelled region with `aria-modal`, `aria-labelledby` and a close button.
- Move focus into the dialog. Trap focus while open. Escape closes. Focus returns to the citation.
- Scroll the dialog into view. The current drawer top is 861 px and focus stays on the chip.
- Render every passage, not only `claim.passages[0]`.
- Show source title, URL as a link, source, fetched date, page, character offsets, tier and content hash.
- Show the claim status.
- Render table passages as a table or a preformatted block. The current pipe table collapses into one paragraph.
- Direct `/evidence/{claim_id}` renders a full page with the base layout. A missing claim returns 404.

Acceptance:

- A citation has a meaningful accessible name and a visible label that is not a claim id.
- The chip is at least 24 px high.
- The dialog opens with focus inside, closes on Escape, and returns focus to the citation.
- All passages are visible with source and page metadata.
- A table passage is readable, not a run-on pipe string.
- The direct evidence URL has `html lang`, a title and the base layout.
- No `clm_...` text is visible to the user.
- Axe reports no serious or critical issues on the evidence page.

Verify:

```bash
uv run pytest tests/test_console.py -q
```

Manual: keyboard to a citation, open with Enter, Tab through the dialog, Escape, confirm focus return. Run at 390 px.

---

## UI-006 Tables, cost and number formatting

Priority: P1
Tag: A11Y, UX
Depends on: UI-001
Files: `src/pramaan/api/templates/cost.html`, `src/pramaan/api/templates/risk.html`, `src/pramaan/api/static/app.css`, `src/pramaan/api/ui.py`, `tests/test_console.py`

Change:

- Add a `<caption>` to every table and `scope="col"` to every header. Add `scope="row"` where the row is a named entity.
- Wrap scrollable tables in `role="region"`, `tabindex="0"` and an `aria-label`.
- Right-align numeric columns and use tabular numerals.
- Format cost with four to six decimals or adaptive precision. Stop showing `$0.00000000` for zero-cost stages.
- Format tokens with thousands separators.
- Add the symbol column and a link from each run row to its verdict or run.
- Show `n` next to p50 and p95, and explain that failed runs are excluded.
- Make the price source a link. Add `Estimated list rate, not an invoice`.
- Add an empty state when there are no completed runs.
- At 390 px, keep each table in a named scroll region or stack the rows. No page-level horizontal scroll.
- Remove all-zero rows from the stage table or mark them as `no usage`.

Acceptance:

- No page-level horizontal scroll at 390 px. The cost table is 359 px wide or inside a named scroll region.
- Every table has a caption and scoped headers.
- A run row shows symbol, status and a link.
- Costs are readable at a glance. Tokens have separators.
- p50 and p95 show `n`.
- The empty cost page gives the next action.

Verify:

```bash
uv run pytest tests/test_console.py -q
```

Manual: load `/cost` at 390 px, scroll each table with the keyboard, check the empty state with a temp DB.

---

## UI-007 Risk exposure and limits

Priority: P1
Tag: TRUST, UX
Depends on: UI-001
Files: `src/pramaan/api/templates/risk.html`, `src/pramaan/api/ui.py`, `src/pramaan/api/static/app.css`, `tests/test_console.py`

Change:

- Add a `Demo portfolio` badge and an as-of date.
- Show current exposure next to every limit: position, sector, new position, turnover, drawdown, cash buffer, liquidity.
- Show `Within limit` or `Breach` as text, not color alone. The current demo holds 30% in each name while max position is 8% and max sector is 25%, and the page does not show either breach.
- Show drawdown against max drawdown.
- Add a glossary for ADV, NAV, drawdown, p50 and p95.
- Format stress loss with a currency symbol and thousands separators.
- Give every stress scenario a human label and show loss, loss percent and NAV after.
- Add table captions and scopes. Keep the table in a named scroll region on mobile.

Acceptance:

- The page shows 30% current versus 8% max for each position and 25% max for the sector, and marks both breaches.
- Every limit shows current, max and status.
- Stress values have units and good number formatting.
- The demo portfolio is clearly labelled.
- No page-level horizontal scroll at 390 px.
- A screen reader reads the table caption, headers and cells.

Verify:

```bash
uv run pytest tests/test_console.py -q
```

Manual: load `/risk` at 1440 and 390; confirm the breach is visible; tab through the table region.

---

## UI-008 Symbol search and run history

Priority: P2
Tag: UX
Depends on: UI-004
Files: `src/pramaan/api/templates/base.html`, `src/pramaan/api/templates/verdict.html`, `src/pramaan/api/ui.py`, `tests/test_console.py`

Change:

- Add a symbol search form on `/` and a recent-runs list on `/console`.
- Show symbol, status, time, probability and a link for each recent run.
- Make the home empty state explain how to start a run and link to the console.
- Add a full run page at `/console/runs/{run_id}` rather than only the HTMX fragment.
- Link each verdict to its run and each run to its verdict.
- Add a footer with the replay and paper-only note.

Acceptance:

- A user can switch symbols without editing the URL.
- Recent runs are visible after a page reload.
- Every run id is a link.
- The empty home state has a clear next action.
- The full run page has a title and base layout.

Verify:

```bash
uv run pytest tests/test_console.py -q
```

Manual: search `DEMO.NS`, open a recent run, open its verdict, reload.

---

## UI-009 Resilience and progressive enhancement

Priority: P2
Tag: REL
Depends on: UI-002, UI-003
Files: `src/pramaan/api/templates/base.html`, `src/pramaan/api/templates/console.html`, `src/pramaan/api/templates/partials/missing.html`, `src/pramaan/api/static/app.css`, `src/pramaan/api/ui.py`, `tests/test_console.py`

Change:

- Add a global HTMX error handler. A failed request shows a visible error with a retry action and `role="alert"`.
- Return human 404 and 422 pages. Do not expose raw exceptions.
- Make the console form post normally without JavaScript. Detect `HX-Request` and return the fragment for HTMX, otherwise redirect or render a full page.
- Make `/evidence/{claim_id}` and `/console/run/{run_id}` full pages on direct navigation.
- Stop polling when the tab is hidden, or use a slower interval. Resume on visibility.
- Add a retry action for failed runs. Do not retry automatically.
- Show a network-offline message when a request fails.

Acceptance:

- With JavaScript disabled, the console form submits and returns a usable page.
- A 500 from the run endpoint shows an error, not a silent no-op.
- A missing run or claim returns a human 404 page.
- A background tab does not poll every second forever.
- Every error has an action.

Verify:

```bash
uv run pytest tests/test_console.py -q
```

Manual: disable JavaScript, start a run; stop the API mid-run; open an unknown run id.

---

## UI-010 Accessibility test harness

Priority: P1
Tag: TEST
Depends on: UI-001, UI-003, UI-005
Files: `tests/test_accessibility.py`, `tests/test_console.py`, `pyproject.toml`, `Makefile`, `.github/workflows/ci.yml`

Change:

- Add a browser test harness that runs the app with a fake service and no model key.
- Run axe-core on `/`, `/console`, `/cost`, `/risk`, `/evidence/{claim_id}` in light and dark at 1440 and 390.
- Fail on serious or critical violations.
- Add keyboard tests: skip link first, tab order, Enter and Space activation, Escape dialog, focus return, no trap.
- Add reflow tests: 390 and 320 px, no page-level horizontal scroll; 200% zoom.
- Add a no-JS test for the console form.
- Add an HTMX failure test.
- Add a unit test for the contrast tokens and target sizes.
- Add a manual checklist for NVDA or VoiceOver and one mobile screen reader. The checklist lives next to the test or in `docs/ui-spec.md`.
- Wire the harness into `make ci`.

Acceptance:

- `make ci` fails if a serious or critical axe violation appears.
- `make ci` fails if the console has page-level horizontal scroll at 390 px.
- `make ci` fails if the tier default changes from `user_supplied`.
- `make ci` fails if a citation lacks an accessible name or the dialog lacks focus management.
- The browser tests run without `CMD_API_KEY`.
- The manual checklist is documented and has an owner.

Verify:

```bash
make ci
uv run pytest tests/test_accessibility.py -q
```

Manual: run the checklist once per release with NVDA or VoiceOver.

---

## Out of scope

- Indic readout and PRA-072.
- Deployment, Docker and PRA-093.
- Verdict logic, policy rules, risk math, model routing and pricing.
- A visual rebrand.
- Authentication.

## Suggested acceptance gate for the demo

After UI-001, UI-002, UI-003, UI-004 and UI-005 are closed, run the demo script keyboard-only at 390 px in light and dark. If that passes, the frontend is usable for the judged demo. UI-006 to UI-010 can follow without blocking the main run path.
