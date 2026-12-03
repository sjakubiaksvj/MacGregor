# Why do we win or lose quotes?

The sales organisation listed 16 beliefs about why quotes are lost. This project tests each of them against the quote export and
says which hold up, which are myths and which this data cannot answer.

**The result is one file: [`MacGregor-Quote-Audit.html`](MacGregor-Quote-Audit.html).** Double-click it. It works offline
(no server, no network, fonts and data inlined) in any current browser on Windows and macOS. It is aimed at a regional sales manager reading
alone. Analysts get the long form in [`outputs/CORRELATIONS_BRIEF.md`](outputs/CORRELATIONS_BRIEF.md).

> All data is dummy data made up for the assignment. No company, person, ship or number in it is real.

## The answer in one paragraph

We win **40.2%** of 13,262 decided quotes. **9** beliefs hold up, **4** are myths once product line and line count are
taken into account, and **3** cannot be tested with this export. The two levers a sales manager controls are:

- **Price against the same part.** The lowest-priced fifth of lines wins 44.4%; the highest-priced fifth wins 25.1%.
- **Speed.** Quotes answered in 0–3 days win 42.7%; quotes answered after 11–30 days win 22.2%.

The biggest single problem is the **Compressor product line**. It wins 31.7% against 42.7% elsewhere, in every office, at the
same relative price. Three of the four myths are that same compressor effect showing up under another name.

| Ref | Belief (as sales wrote it) | Pivot table says | Controlled verdict | Why |
|---|---|---|---|---|
| H1 | Our price is too high | Looks weak | **Confirmed** | Measured against the *same part's* usual price, it is the strongest lever (44.4% vs 25.1%). |
| H2 | Our discount is too low | Looks true | **Confirmed** | Deeper discounts win more. It is the same lever as H1; list prices exist for only 25% of part lines. |
| H3 | We quote too slowly | Looks true | **Confirmed** | 42.7% within 0–3 days vs 22.2% after 11–30 days. Holds after controls. |
| H4 | Certain customers prefer competitors | Looks true | **Confirmed** | 10 accounts win far below what their price and mix predict (434 quotes). |
| H5 | Some part categories are uncompetitive | Looks true | **Myth** | The five worst part families are all compressor parts. Outside Compressors, copyable parts win as often as proprietary ones. |
| H6 | Complex quotes are harder to win | Looks true | **Confirmed** | 1 line wins 43.9%, 11+ lines win 32.1%. Holds after controls. |
| H7 | We don't offer enough of the portfolio | Looks true | **Myth** | Every ship with 3 equipment types carries an air compressor. The gap disappears outside Compressors. |
| H8 | Large quotes win less | Looks true | **Myth** | A size illusion: big quotes have many lines. With line count held, euro value has no effect (p = 0.62). |
| H9 | Existing relationships increase win rate | Looks true | **Confirmed** | Priority accounts win 53.4%, unclassified 33.6%. Prior wins add to that. |
| H10 | Some salespeople perform differently | Looks true | **Cannot test** | No salesperson ID in the export. Sales groups add nothing beyond office (p = 0.28). |
| H11 | We are uncompetitive on certain products | Looks true | **Confirmed** | Compressors: 31.7% vs 42.7%, the same after price, size, account and office are controlled. |
| H12 | Combinations of factors drive losses | Looks true | **Confirmed** | 52.1% with none of slow / over-priced / complex, 28.6% with all three. The risks add up but do not multiply (interaction p = 0.76). |
| H13 | Service package type changes the outcome | Looks true | **Myth** | Outside Compressors the three packages win within 0.7 pp of each other (p = 0.85). |
| H14 | Bought-in items lose more than stocked items | Looks true | **Cannot test** | The only stock file was taken after every quote closed, so it cannot explain the outcomes. |
| H15 | Long delivery times lose quotes | Cannot test | **Cannot test** | The export has no quoted lead time. The proxies are reported but do not decide the question. |
| H16 | Many "lost" quotes are abandoned projects | Looks true | **Confirmed** | 1,411 closed quotes never reached a decision. 49.6% of Closed Lost quotes have no usable loss reason. |

The page has a switch at the top: **Sales Intuition (Raw View) ↔ Controlled Statistical Reality**. It turns the whole report
between "what a pivot table shows" and "what survives controls". H5, H7, H8 and H13 change verdict when you flip it.

## Run it

You need **Python 3.11+**. Node.js (22 LTS or newer) is needed only to rebuild the page, because the committed HTML is already
built. The pipeline was built and tested on Windows 11 with Python 3.15.2 and Node 26.14. The macOS commands are the same
apart from the venv activation line; they have not been run on a Mac.

**Windows (PowerShell)**

```powershell
python run_pipeline.py --open
```

**macOS (Terminal)**

```bash
python3 run_pipeline.py --open
```

**With uv** (optional; either OS)

```bash
uv run python run_pipeline.py --open
```

On first run without uv, `run_pipeline.py` creates `.venv`, installs `requirements.txt` into it and restarts itself there. A full
rebuild takes about 20–30 seconds after the first `npm ci`.

| Flag | What it does |
|---|---|
| `--open` | Open the report when done. |
| `--desktop` | Also copy the HTML to the Desktop. On Windows the Desktop comes from `SHGetFolderPathW`, so OneDrive redirection works. |
| `--test` | Run pytest before the UI build. |
| `--skip-ui` | Statistics only. Keeps the existing HTML, so Node is not needed. |
| `--refresh-ai` | Regenerate the Claude caches through the API. Needs `ANTHROPIC_API_KEY`. Without the key it says so and keeps the committed caches. |

**Tests and browser QA**

```bash
python -m pytest                          # 70 tests: data quality, every belief, grounding of AI copy
python -m playwright install chromium     # once
python qa/browser_qa.py                   # headless Chromium over file://, screenshots to qa/screenshots/
```

`qa/browser_qa.py` fails on any of these:

- a console error or page error, or any network request;
- the reality switch not flipping H5/H7/H8/H13;
- the analysis drawer not opening with its charts;
- Ctrl+K search not finding a belief by its `H` number;
- hash deep links not working;
- horizontal overflow on a 390 px phone viewport.

**Where the data comes from.** The loaders read `$MACGREGOR_CSV_DIR` if it is set, then `data/csv/`, then `./csv/`. `data/` is
never written to; a test checks that.

## How it works

```
data/csv/*.csv ──► src/clean_data.py ──► clean_quotes      (15,000 rows, one per quote)   ┐
mappings/*.json ─┘  fan-out + 6 traps     clean_part_lines  (69,024 rows, one per part line)├─► src/evaluate_hypotheses.py ─► outputs/findings.json ─► ui/ (Vite) ─► MacGregor-Quote-Audit.html
                    fixed, audited                                                          ┘   16 handlers, logits, LR tests     outputs/CORRELATIONS_BRIEF.md
```

| Module | Role |
|---|---|
| `src/clean_data.py` | Builds the two grains and writes `outputs/data_hygiene.json`, which records every fix with its numbers. |
| `src/ai_enrichment.py`, `src/schemas.py` | The AI layer: part taxonomy, customer entity map, narrative cache. Every artefact is validated by Pydantic v2. |
| `src/evaluate_hypotheses.py` | One handler per belief. Each returns claim, grain, population, raw view, controlled view, verdict, what the data cannot say, and an action. |
| `src/stats_utils.py` | Two-proportion z, chi-square with Cramér's V, Spearman, statsmodels logits, LR tests, g-computation adjusted rates. |
| `src/grounding.py` | Checks that every number in AI-written copy appears in the facts it describes. |
| `src/brief.py` | Renders the analyst brief from `findings.json`. |
| `ui/` | React 19 + TypeScript + Vite + Tailwind v4, built into one HTML file by `vite-plugin-singlefile`. Uses vaul (drawer), cmdk (Ctrl/Cmd+K), recharts, NumberFlow and sonner. |
| `run_pipeline.py` | Clean → evaluate → (tests) → UI build → copy the HTML to the repo root (and the Desktop). |

### Method

- **Outcome.** Decided win rate = Won (Closed Won, Invoiced, PO Received) / (Won + Closed Lost) = **40.23%**. Abandoned quotes
  (Inactive, closed Quote Follow-up, Cancelled) and open quotes are not counted as losses. H16 shows what changes if they were.
- **Two grains, never one flat table.** Quote-level beliefs (speed, size, account, package) use `clean_quotes`. Part-level
  beliefs (price, discount, part family, stock) use `clean_part_lines`, where a line is won if it has a sales order.
- **Raw view vs controlled view.** The raw view is the pivot table a sales manager would build. The controlled view asks
  whether the effect survives once product line, account tier, office, price premium, line count and value are held. The main
  model is a quote-level logistic regression. Line-level models use standard errors clustered by quote. Groups of terms are
  tested with likelihood-ratio tests.
- **Readable controlled numbers.** Odds ratios are hard to read, so controlled comparisons are shown as model-adjusted win
  rates (g-computation). Example: "if every quote were a Compressor quote, the model predicts 31.8%; as Spare Parts, 42.5%."
- **Verdict rule.** A belief is *Confirmed* when the controlled effect points the way sales expect and is significant. It is a
  *Myth / Confounded* when the raw gap disappears or reverses under controls. It is *Cannot test* when the needed field does not
  exist or would be read with look-ahead bias. The procedure for adding a belief is in
  `.claude/skills/hypothesis-protocol/SKILL.md`.

## The join fan-out and six data traps

All numbers below are recomputed on every run and shown on the *Data Trust & Hygiene* page.

| # | Trap | What is wrong | Fix |
|---|---|---|---|
| 0 | **Join fan-out** | Joining quote lines → vessels → installed equipment on `imo_number` turns 74,329 lines into 303,810 rows (4.09×). Every count and sum is inflated. | Equipment joined only on `equipment_number` (1:1). Ship-level counts are aggregated per IMO before the join. |
| 1 | **Duplicate lines** | 60 exact duplicate (`quotation_number`, `line_item`) rows. | Dropped: 74,329 → 74,269 lines. |
| 2 | **Missing line values** | 8,620 lines have no `net_value_eur` (8,611 after de-duplication). | Recomputed as quantity × net price. The rule reproduces all 65,658 populated values exactly. |
| 3 | **Charges posing as parts** | FREIGHT, HANDLING and DOC appear as materials on 5,245 lines. | Flagged as charges and excluded from every part-level analysis. |
| 4 | **Customer name variants** | 469 spellings of 240 SAP customers (case, "LIMITED." vs "Ltd.", "AS" vs "A/S"). One string matches two masters. | Resolved into `mappings/customer_entity_map.json`. The ambiguous string is resolved per quote from the ship's manager, which reassigns 5 of 13 quotes. A missing classification becomes tier `Unclassified`. |
| 5 | **SAP migration batch** | 663 quotes (3,309 lines) are dated 2025-09-12. Their valid-to date is before creation on 3,158 lines, the order is before creation on 1,079, and turnarounds run up to 835 days. Every turnaround over 30 days comes from this batch. | Flagged and excluded from all time and turnaround analysis. 21 lines with an order date after the 2026-11-15 extract are also flagged. |
| 6 | **What counts as lost** | Nine statuses across SAP and Salesforce. 1,411 closed quotes never reached a decision. 1,630 won quotes were only partly ordered. | The decided-win-rate definition above. Line-level wins come from sales orders, so partial wins are visible at part level. |

Two more things the data hides. They are handled in the analysis rather than in cleaning:

- **Stock is a single snapshot** taken after every quote was decided. It is never used as a cause, which is why H14 is *Cannot test*.
- **The request date is logged on only about 45% of lines**, so speed (H3, H12) is measured on the 5,662 decided quotes that have one.

## Where AI is used, and why you can trust it

AI does language work. The statistics and verdicts come from deterministic code, so the same CSVs always give the same report.

| Artefact | What Claude does | Guard rail |
|---|---|---|
| `mappings/part_taxonomy.json` | Classifies 177 part descriptions into 29 families, with an engineering category, an equipment domain and a copyability tier. This tier is what H5 tests. | Pydantic schema: fixed vocabulary, one tier per family, full coverage. Charges are fixed by rule, not by the model. |
| `mappings/narrative_cache.json` | Writes the headline and narrative for each belief and the executive summary, from `outputs/narrative_facts.json`. | `src/grounding.py` rejects any copy containing a number that is not in that belief's facts; the deterministic template is used instead. The cache is keyed by a hash of the facts, so any change to the statistics makes it stale and the templates take over. The page labels which copy is which. |
| `mappings/customer_entity_map.json` | Nothing by default. The 469 → 240 mapping is deterministic rules. `--refresh-ai` sends only the ambiguous strings to Claude, with vessel evidence. | Pydantic schema; every mapping keeps its match method. |

`--refresh-ai` calls `claude-opus-5-5` through the Anthropic SDK with structured outputs bound to the Pydantic schemas. The
default run is offline and uses the committed caches. Tests cover the grounding check with a fake hallucinated number, rounding
tolerance, stale caches and the shipped copy.

## AI tools used to build this

- **Claude Code with Claude Opus 5.5** wrote most of the code from a written specification:
  - the Python pipeline, the statistics, the tests, the React UI, the browser QA script and this README;
  - it iterated on test failures and QA screenshots until both were clean.
- **The part taxonomy and the narrative cache were written in-session** by Claude Opus 5.5 inside Claude Code, not through
  API calls. There was no API key on the build machine. Each cache records this in its `generated_by` field.
- **The `--refresh-ai` code path is implemented but was not run against the live API** in this build.
- **The repository includes Claude Code configuration** that a reviewer can use or ignore:
  - `CLAUDE.md`: project rules;
  - `.claude/skills/hypothesis-protocol`: how to add a belief;
  - `.claude/agents/*`: reviewer personas;
  - `.mcp.json`: a Playwright MCP server.
- **The author set the approach in that specification** and is responsible for the verdicts: the outcome definition, the
  two grains, the raw-vs-controlled framing and the page's design direction.

## What the data cannot say

- **Associations, not proof.** Price, speed and account are not randomly assigned. A salesperson may price high where they
  already expect to lose. The controls remove the confounders we can see, not the ones we can't.
- **Most of what decides a quote is not in the export.** The main model's pseudo-R² is 0.04. The levers are real but
  modest. Competitor prices, lead times and who handled the quote would matter and are missing.
- **Many tests, one dataset.** Sixteen beliefs, each with several breakdowns, means some small p-values will happen by
  chance. Read verdicts together with the effect size and the per-office and per-product-line breakdowns in each drawer,
  not as a single p < 0.05.
- **Loss reasons are weak.** 49.6% of Closed Lost quotes have no usable reason, so this report does not lean on them.
- **The denominator changes the level, not the story.** If abandoned quotes are counted as losses, every rate falls by about
  4 pp: 36.4% overall, Compressors 28.5%, the other lines 38.4–39.0%. The Compressor gap and every verdict stay the same.
- **Synthetic data.** The patterns were planted by whoever generated the dataset. The method transfers to real data; the
  numbers do not.

## With more time

- Fix the data, as the Playbook asks sales operations to:
  - add quote owner and promised delivery date to the export;
  - keep monthly stock history;
  - make the loss reason mandatory.

  That would turn H10, H14 and H15 into testable questions.
- Validate the models over time: fit on 2023–2025, check calibration on 2026.
- Have a sales manager review the copy before it goes wide (`.claude/agents/sales-manager-critic.md` is a starting point).

## Repository layout

```
MacGregor-Quote-Audit.html    the deliverable (built, committed)
run_pipeline.py               one command: clean → evaluate → test → build
src/                          Python pipeline (paths, cleaning, AI layer, statistics, grounding, brief)
mappings/                     committed AI caches: part taxonomy, customer map, narrative copy
outputs/                      findings.json (feeds the UI), CORRELATIONS_BRIEF.md, data_hygiene.json, narrative_facts.json
ui/                           React + TS + Vite source of the page
tests/                        pytest: data quality, hypotheses, grounding
qa/browser_qa.py              headless Chromium check of the built page
data/                         the assignment inputs, read-only
build/                        intermediate CSVs (git-ignored, rebuilt on every run)
```

## Troubleshooting

- **`npm was not found`.** Install Node.js from nodejs.org, or run with `--skip-ui` to keep the committed HTML.
- **`Python 3.11+ is required`.** On macOS use `python3`. On Windows, `py -3 run_pipeline.py` picks the newest installed Python.
- **The Desktop copy is not on the Desktop.** On Windows with OneDrive, the Desktop is usually
  `C:\Users\<you>\OneDrive\Desktop`; the script asks Windows for the real path.
- **Characters look wrong in a console.** Everything is written as UTF-8. Use Windows Terminal, or run `chcp 65001` first in
  an old console.
