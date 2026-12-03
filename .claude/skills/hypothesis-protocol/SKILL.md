---
name: hypothesis-protocol
description: Use whenever you compute, change, cite or review a result for any of the 16 sales beliefs (H1–H16) in data/hypotheses.csv — in src/evaluate_hypotheses.py, outputs/findings.json, outputs/CORRELATIONS_BRIEF.md, the UI copy or the README. Enforces grain choice, naive-vs-controlled comparison, n, effect sizes, p-values and explicit "What the data cannot say" notes.
---

# Hypothesis Protocol — testing a sales belief

A sales manager will act on every verdict we publish. A verdict that is wrong, or
right for the wrong reason, costs money. Every one of the 16 beliefs goes through
the same seven steps, and nothing is published until all seven are written down
in `outputs/findings.json`.

## The seven steps

1. **Restate the belief as a testable claim.**
   "We quote too slowly" → "Decided quotes with a longer request-to-quote
   turnaround have a lower win rate."
   Name the outcome (decided win rate unless stated) and the driver variable.

2. **Choose the grain explicitly — and say why.**
   - `clean_quotes` (one row per `quotation_number`, 15,000 rows) for anything
     that is a property of the quote: outcome, turnaround, total value, line
     count, account, plant, sales group.
   - `clean_part_lines` (deduplicated part lines, charges excluded) for anything
     that is a property of the part: same-part relative price, list-price
     discount, part family, copyability, stock.
   - Never analyse on a fanned-out join. `installed_equipment` joins to lines
     only on `equipment_number`; vessel-level equipment features are aggregated
     per `imo_number` *before* they touch a quote.
   - Record the grain in `findings.json → hypotheses[i].grain`.

3. **Define the population and the outcome.**
   - Decided quotes only: Won (`Closed Won`, `Invoiced`, `PO Received`) vs
     Decided Lost (`Closed Lost`). Abandoned/non-decision (`Inactive`, closed
     `Quote Follow-up`, `Cancelled`) and `Open QT` are excluded from the
     denominator and analysed separately (H16).
   - Time and turnaround analyses exclude the SAP migration batch
     (`creation_date == 2025-09-12`). Say so in the finding.
   - Part-line analyses use line-level outcome (`line_won` = has a sales order
     on that line) inside decided quotes, and say so.

4. **Naive Sales View first.** Report the raw, one-variable comparison the
   sales team would see in a pivot table: bucket win rates with `n` per bucket.

5. **Confounder-Controlled Reality second.** Re-test with the obvious
   confounders held fixed. Minimum control set for quote-level beliefs:
   product line (`service_package`, especially `GSD Compressors`), line count,
   account tier, relative price. For part-level beliefs: stratify by
   `service_package` and show the belief *outside* Compressors. Use the
   multivariate logistic regression (statsmodels `Logit`) and report the
   coefficient / odds ratio and p-value for the driver.

6. **Effect size, sample size, significance — always together.**
   - `n` for every bucket (quotes or lines — name the unit).
   - Effect size in percentage points (pp) of win rate between the extreme
     buckets, plus odds ratio where a model is used.
   - p-value from chi-square (buckets), Mann-Whitney/Spearman (ordinal), or the
     LR / Wald test (model). Write `p < 0.0001` rather than `0.0`.
   - A tiny p-value on a 1 pp gap is *not* a business finding. Say so.

7. **What the Data Cannot Say.** Every finding carries at least one honest
   limitation: missing columns (no salesperson ID, no quoted lead time),
   look-ahead bias (stock snapshot is 2026-11-15), survivorship bias
   (loss reasons are picked after the fact), coverage gaps (list price on
   ~23% of lines, request date on ~45%), unobserved competitors, etc.

## Verdict vocabulary (exactly one per belief)

| Verdict | Meaning |
|---|---|
| `Confirmed` | Raw effect holds after controls, meaningful size, significant. |
| `Partly true` | Real but smaller than believed, or holds only in a segment. |
| `Myth / Confounded` | Raw effect exists but disappears once the confounder is controlled. |
| `Refuted` | No meaningful effect even in the raw view, or the opposite direction. |
| `Cannot test` | Data needed is missing; say what proxy was used and why it is weak. |

## Grounding rule

Every number that appears in a narrative (`findings.json → *.narrative`,
the UI copy, the brief) must be traceable to a numeric field in
`outputs/findings.json`. `tests/test_narrative_grounding.py` enforces this —
never hand-type a number into copy.

## Checklist before publishing a belief

- [ ] Testable claim written
- [ ] Grain named and justified
- [ ] Population + exclusions stated (decided only, 2025-09-12 excluded where relevant)
- [ ] Naive view with `n` per bucket
- [ ] Controlled view with confounders named
- [ ] Effect size (pp and/or OR) + p-value
- [ ] Verdict from the vocabulary above
- [ ] "What the data cannot say" note
- [ ] Sales manager action (one sentence, imperative)
