# Correlations Brief — Why do we win or lose quotes?

_Generated 2026-12-03 15:17 UTC from `outputs/findings.json`. Dummy data (extract dated 2026-11-15)._

## 1. Baseline and definitions

- Quotes: **15,000**; decided (Won + Closed Lost): **13,262**; won: **5,335**.
- Decided quote win rate: **40.23%**. Decided part-line win rate: **33.80%** (60,683 lines).
- Decided win rate = Won (Closed Won, Invoiced, PO Received) / (Won + Closed Lost). Abandoned and open quotes are excluded from the denominator.
- Grains: `clean_quotes` (one row per quotation_number) and `clean_part_lines` (deduplicated part lines, charges removed). No flat table.

## 2. Data hygiene (six traps)

| Trap | What we found | What we did |
|---|---|---|
| Join fan-out | Joining quote lines to vessels and installed equipment on IMO number turns 74,329 lines into 303,810 rows (4.09×). | Equipment joined only on equipment_number (1:1); ship-level counts aggregated per IMO before joining quotes. Two tables: clean_quotes and clean_part_lines. |
| Duplicate lines | 60 exact duplicate (quotation_number, line_item) rows. | Dropped: 74,329 → 74,269 lines. |
| Missing line values | 8,620 lines have no net_value_eur (8,611 after de-duplication). | Recomputed as quantity × net_price_eur; the rule reproduces every populated value exactly. |
| Charges posing as parts | FREIGHT, HANDLING and DOC appear as materials on 5,245 lines. | Flagged as charges and excluded from part counts, pricing and stock joins; 4,000 of 4,003 quoted materials then match stock. |
| Customer name variants | 469 spellings of 240 SAP customers (upper case, 'LIMITED.' vs 'Ltd.', 'AS' vs 'A/S'). | Resolved by rules into mappings/customer_entity_map.json; 1 ambiguous string resolved per quote from the vessel's ship manager (5 of 13 quotes reassigned). |
| SAP migration batch | 663 quotes (3,309 lines) carry creation date 2025-09-12: valid-to before creation on 3,158 lines, order before creation on 1,079, turnarounds up to 835 days. All turnarounds over 30 days come from this date. | Flagged and excluded from time and turnaround analyses; 21 lines with an order date after the 2026-11-15 extract also flagged. |
| What counts as won or lost | Nine statuses across SAP and Salesforce. 1,411 closed quotes never reached a decision and 327 are still open. | Won = Closed Won, Invoiced, PO Received (5,335). Lost = Closed Lost (7,927). Decided win rate = 40.23%. 1,630 won quotes were only partly ordered. |

## 3. Verdicts at a glance

| Ref | Business title | Raw view | Verdict | Key comparison | Effect | p |
|---|---|---|---|---|---:|---|
| H1 | Unit Price Premium (Same-Part Baseline) | Looks weak | **Confirmed** | Priced highest vs same part: 25.1% vs Priced lowest vs same part: 44.4% | -19.4 pp | p < 0.0001 |
| H2 | List-Price Discount Depth | Looks true | **Confirmed** | 10%+ above list (outside Compressors): 26.5% vs 10%+ below list (outside Compressors): 49.2% | -22.7 pp | p < 0.0001 |
| H3 | Quote Turnaround Speed | Looks true | **Confirmed** | Model: every quote answered in 12 days: 26.0% vs Model: every quote answered in 2 days: 42.5% | -16.5 pp | p < 0.0001 |
| H4 | Competitor-Leaning Accounts | Looks true | **Confirmed** | Actual win rate, 10 below-expectation accounts: 16.6% vs Model-expected rate for the same quotes: 36.9% | -20.4 pp | — |
| H5 | Aftermarket Copyability of Spare Parts | Looks true | **Myth / Confounded** | High copyability (outside Compressors): 36.1% vs Low copyability (outside Compressors): 34.7% | +1.4 pp | p = 0.041 |
| H6 | Line-Item Complexity | Looks true | **Confirmed** | Model: every quote with 13 part lines: 34.5% vs Model: every quote with 1 part line: 45.2% | -10.6 pp | p < 0.0001 |
| H7 | Shipboard Portfolio Coverage | Looks true | **Myth / Confounded** | 3 types (non-compressor quotes): 39.8% vs 2 types (non-compressor quotes): 43.0% | -3.2 pp | p = 0.060 |
| H8 | Total Quote Value (EUR Size Illusion) | Looks true | **Myth / Confounded** | Model: every quote worth €23,289: 40.6% vs Model: every quote worth €572: 39.8% | +0.8 pp | p = 0.62 |
| H9 | Account Tier & Repeat Relationship | Looks true | **Confirmed** | Model: every quote to an unclassified account: 35.5% vs Model: every quote to an A · Priority account: 51.6% | -16.1 pp | — |
| H10 | Salesperson & Team Performance | Looks true | **Cannot test** | Model: every quote handled by M07-A: 35.5% vs Model: every quote handled by M06-B: 43.2% | -7.7 pp | p = 0.28 |
| H11 | Compressor Product-Line Gap | Looks true | **Confirmed** | Model: every quote as a Compressor quote: 31.8% vs Model: every quote as a standard Spare Parts quote: 42.5% | -10.7 pp | p < 0.0001 |
| H12 | Compounding Risk Factors | Looks true | **Confirmed** | Model: all 3 risk factors: 27.5% vs Model: none of the 3: 50.8% | -23.3 pp | p = 0.76 |
| H13 | Service Package Structure | Looks true | **Myth / Confounded** | Lowest non-compressor (GSD Spare Parts): 42.5% vs Highest non-compressor (GSD Spare Parts Express): 43.2% | -0.7 pp | p = 0.56 |
| H14 | Stock Availability (Stocked vs Bought-In) | Looks true | **Cannot test** | Not in stock table (non-compressor): 34.0% vs In stock (non-compressor): 36.9% | -2.8 pp | p < 0.0001 |
| H15 | Delivery Lead Time | Cannot test | **Cannot test** | GSD Spare Parts Express: 43.2% vs GSD Spare Parts (standard): 42.5% | +0.7 pp | p = 0.56 |
| H16 | Abandoned Projects in the 'Lost' Pile | Looks true | **Confirmed** | No reason defined (blank or 'not defined'): 49.6% vs Expired: 16.0% | — | — |

## 4. Belief by belief

### H1 · Unit Price Premium (Same-Part Baseline) — Confirmed

*Belief:* We lose because our price is too high. *Claim tested:* Part lines priced above what we normally charge for the same part are won less often.

*Grain:* clean_part_lines (decided quotes). Price is a property of a line. Comparing raw EUR mixes cheap O-rings with pumps, so each line is compared with the median price of the same material_number. *Population:* 60,683 part lines on decided quotes; line outcome = line has a sales order.

**Naive sales view — Raw EUR unit price (the pivot sales would build):** Most expensive fifth (EUR) 31.6% (n=12,137) vs Cheapest fifth (EUR) 35.3% (n=12,138); gap -3.7 pp, p < 0.0001.

**Controlled reality — Price vs median of the exact same part, plus quote-level logit:** Priced highest vs same part 25.1% (n=12,137) vs Priced lowest vs same part 44.4% (n=12,137); gap -19.4 pp.
Method: Relative price = net_price_eur / median net_price_eur of the same material_number. Quote-level logistic regression controls for line count, quote value, product line, account tier and sales office.

| Bucket | n | Rate |
|---|---:|---:|
| Q1 · -37% to -9% | 12,137 | 44.4% |
| Q2 · -9% to -2% | 12,136 | 36.9% |
| Q3 · -2% to +2% | 12,137 | 32.8% |
| Q4 · +2% to +10% | 12,136 | 29.8% |
| Q5 · +10% to +69% | 12,137 | 25.1% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_quote_prem10 | 0.746 [0.720–0.772] | p < 0.0001 |
| logit_line_prem10 | 0.768 [0.738–0.799] | p < 0.0001 |

*What the data cannot say:* We never see the competitor's price, so this shows our price relative to ourselves, not to the market. A high premium can also signal an urgent or one-off buyer; the data shows association, not that a price cut alone would win the order. Unclassified accounts are quoted higher relative prices than classified ones, so some of the price effect overlaps with account type (the regression separates them).

*Action:* Before a quote goes out, flag any line priced 10% or more above that part's usual price and ask for a reason.

### H2 · List-Price Discount Depth — Confirmed

*Belief:* Our discount is too low. *Claim tested:* Lines sold at a deeper discount to the global list price are won more often.

*Grain:* clean_part_lines with a global base price (decided quotes). Discount is defined per line against that part's list price, and only exists where a list price exists. *Population:* 15,271 decided part lines with a list price (25.1% of part lines; 23.4% of all lines).

**Naive sales view — Discount vs global list price:** 10%+ above list 24.6% (n=3,587) vs 10%+ below list 46.9% (n=2,230); gap -22.3 pp, p < 0.0001.

**Controlled reality — Same comparison outside Compressors, plus a model with both price measures:** 10%+ above list (outside Compressors) 26.5% (n=2,826) vs 10%+ below list (outside Compressors) 49.2% (n=1,680); gap -22.7 pp.
Method: Bands re-tested outside GSD Compressors. A line-level logit (quote-clustered errors) holds discount-to-list and same-part premium together to see which one carries the signal.

| Bucket | n | Rate |
|---|---:|---:|
| 10%+ below list | 1,680 | 49.2% |
| 0–10% below list | 3,727 | 40.4% |
| 0–10% above list | 3,625 | 33.9% |
| 10%+ above list | 2,826 | 26.5% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_gap10_alone | 0.736 [0.702–0.772] | p < 0.0001 |
| logit_gap10_with_prem10 | 0.763 [0.685–0.851] | p < 0.0001 |
| logit_prem10_with_gap10 | 0.956 [0.860–1.062] | p = 0.40 |

*What the data cannot say:* Only 23.4% of lines carry a list price, and those parts may not be typical. Competitor discounts are not in the data, so 'our discount is too low compared with theirs' cannot be tested directly. Discount to list and premium to the same-part median are two views of the same price decision; they cannot be separated cleanly.

*Action:* Use the same-part price check as the discount guide, and quote against list price only where one exists.

### H3 · Quote Turnaround Speed — Confirmed

*Belief:* We quote too slowly. *Claim tested:* Quotes that take longer from customer request to quote creation are won less often.

*Grain:* clean_quotes (decided, with a logged request date, migration batch excluded). Turnaround is a property of the whole quote: request date and creation date are the same on every line. *Population:* 5,662 decided quotes with a customer request date; 609 decided quotes from the 2025-09-12 SAP migration batch excluded.

**Naive sales view — Request-to-quote turnaround:** 11–30 days 22.2% (n=162) vs 0–3 days 42.7% (n=3,668); gap -20.4 pp, p < 0.0001.

**Controlled reality — Model-adjusted win rate: typical slow vs typical fast answer, all else as observed:** Model: every quote answered in 12 days 26.0% (n=5,662) vs Model: every quote answered in 2 days 42.5% (n=5,662); gap -16.5 pp.
Method: Quote-level logistic regression on turnaround days with relative price, line count, value, product line, account tier and sales office. Adjusted rates = average predicted win probability if every quote had the given turnaround (median of the 0–3 and 11–30 day buckets).

| Bucket | n | Rate |
|---|---:|---:|
| GSD Compressors · fast | 811 | 36.2% |
| GSD Service Package · fast | 735 | 43.3% |
| GSD Spare Parts · fast | 1,412 | 44.3% |
| GSD Spare Parts Express · fast | 710 | 46.2% |
| GSD Compressors · slow | 120 | 16.7% |
| GSD Service Package · slow | 106 | 36.8% |
| GSD Spare Parts · slow | 229 | 31.4% |
| GSD Spare Parts Express · slow | 117 | 34.2% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_turnaround_per_day | 0.925 [0.905–0.946] | p < 0.0001 |

*What the data cannot say:* The customer request date is logged on only 45.2% of lines; quotes without it may behave differently. We do not know when the competitor answered, so 'whoever answers first wins' cannot be checked directly. The 2025-09-12 migration batch shows turnarounds up to 835 days that are an artefact; it is excluded.

*Action:* Set a 3-day target for every quote request and review anything still open after 3 days each morning.

### H4 · Competitor-Leaning Accounts — Confirmed

*Belief:* Certain customers prefer competitors. *Claim tested:* Some customers win far less often than their price, product mix and account tier would predict.

*Grain:* clean_quotes aggregated per SAP customer (accounts with 20+ decided quotes). Preference for a competitor is a property of the customer; 20 decided quotes is the minimum for a stable rate. *Population:* 214 accounts with 20+ decided quotes (12,858 decided quotes).

**Naive sales view — Spread of account win rates:** Lowest account (100438) 3.2% (n=31) vs Highest account (101533) 67.7% (n=31).

**Controlled reality — 10 accounts winning significantly less than the model predicts:** Actual win rate, 10 below-expectation accounts 16.6% (n=434) vs Model-expected rate for the same quotes 36.9% (n=434); gap -20.4 pp.
Method: Expected wins per account from the quote-level logit (price premium, line count, value, product line, account tier, office). z = (observed − expected) / binomial SD; |z| > 2.58 ≈ p < 0.01.

| Bucket | n | Rate |
|---|---:|---:|
| 100438 | 31 | 3.2% |
| 100049 | 57 | 15.8% |
| 101571 | 31 | 25.8% |
| 101159 | 34 | 8.8% |
| 101291 | 67 | 20.9% |
| 101296 | 35 | 14.3% |
| 101317 | 26 | 11.5% |
| 101326 | 61 | 24.6% |
| 101128 | 45 | 15.6% |
| 101050 | 47 | 14.9% |

*What the data cannot say:* We see that these customers rarely order from us, not who they buy from instead or why. A low rate can mean the customer uses our quote as a price benchmark (see H16 'budget quote'), not that they prefer a competitor. Accounts with fewer than 20 decided quotes are left out; their rates are too noisy to judge.

*Action:* Review the below-expectation accounts with their key account manager before quoting them again.

### H5 · Aftermarket Copyability of Spare Parts — Myth / Confounded

*Belief:* Certain spare-part categories are structurally uncompetitive. *Claim tested:* Some part categories, especially easy-to-copy wear parts, are won much less often.

*Grain:* clean_part_lines (decided quotes) with the AI part taxonomy. Part category is a property of the line; the 177 descriptions were grouped into 29 families and a copyability tier by the audited AI taxonomy. *Population:* 60,683 decided part lines in 29 part families.

**Naive sales view — Lowest-winning part families vs the rest:** 5 lowest-winning part families 26.8% (n=13,683) vs All other families 35.8% (n=47,000); gap -9.1 pp, p < 0.0001.

**Controlled reality — Copyable vs proprietary parts, outside the Compressor product line:** High copyability (outside Compressors) 36.1% (n=25,800) vs Low copyability (outside Compressors) 34.7% (n=5,768); gap +1.4 pp.
Method: All five lowest families are compressor parts, so the test is repeated outside GSD Compressors, by copyability tier, with a line-level logit controlling for price premium and product line.

| Bucket | n | Rate |
|---|---:|---:|
| High - Commodity/Wear | 25,800 | 36.1% |
| Medium | 15,432 | 35.8% |
| Low - Proprietary/Complex | 5,768 | 34.7% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_high_vs_medium_nc | 1.016 [0.974–1.060] | p = 0.46 |
| logit_low_vs_medium_nc | 0.954 [0.894–1.017] | p = 0.15 |

*What the data cannot say:* Copyability is a judgement made by the AI taxonomy (rationale per family in mappings/part_taxonomy.json), not a measured market fact. We cannot see which competitor won or whether it sold a copied part. The compressor families are only sold in the Compressor product line, so 'compressor parts' and 'compressor business' cannot be separated.

*Action:* Stop treating wear parts as a lost cause; put the effort into the Compressor line, where the real gap is.

### H6 · Line-Item Complexity — Confirmed

*Belief:* Complex quotes are harder to win. *Claim tested:* Quotes with more part lines are won less often.

*Grain:* clean_quotes (decided). Complexity is a property of the quote; charges (freight, handling, documents) are not counted as lines. *Population:* 13,262 decided quotes.

**Naive sales view — Number of part lines on the quote:** 11+ part lines 32.1% (n=1,130) vs 1 part line 43.9% (n=2,967); gap -11.8 pp, p < 0.0001.

**Controlled reality — Model-adjusted: line count changed, value, price, product line and account kept as observed:** Model: every quote with 13 part lines 34.5% (n=13,262) vs Model: every quote with 1 part line 45.2% (n=13,262); gap -10.6 pp.
Method: Quote-level logistic regression with log2(part lines), log2(total value), same-part price premium, product line, account tier and sales office. Adjusted rates = average predicted win probability with every quote set to 1 line vs the median of the 11+ group.

| Bucket | n | Rate |
|---|---:|---:|
| Value Q1 · 1 line | 1,808 | 45.0% |
| Value Q2 · 1 line | 662 | 43.5% |
| Value Q3 · 1 line | 302 | 41.1% |
| Value Q4 · 1 line | 132 | 42.4% |
| Value Q5 · 1 line | 63 | 33.3% |
| Value Q4 · 11+ lines | 206 | 35.4% |
| Value Q5 · 11+ lines | 907 | 31.3% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_log2_lines_raw | 0.894 [0.869–0.921] | p < 0.0001 |
| logit_log2_lines_controlled | 0.882 [0.843–0.921] | p < 0.0001 |

*What the data cannot say:* Line count is a proxy for complexity; we do not know how many lines the customer compared item by item. Won quotes are often only partly ordered (see Data Trust: partial wins), so 'won' does not mean every line converted.

*Action:* Give every quote with 11+ part lines a named owner and a scheduled follow-up call.

### H7 · Shipboard Portfolio Coverage — Myth / Confounded

*Belief:* We don't offer enough of the portfolio. *Claim tested:* Ships where we cover more of the installed equipment are won more often (customers want one supplier).

*Grain:* clean_quotes (decided) with ship equipment aggregated per IMO before joining. Portfolio coverage is a property of the ship; equipment counts are aggregated per imo_number first, so no quote is duplicated. *Population:* 13,262 decided quotes on 1,376 ships.

**Naive sales view — Ships with more MacGregor equipment types:** Ships with 3 MacGregor equipment types 33.9% (n=3,124) vs Ships with 2 types 42.2% (n=10,138); gap -8.3 pp, p < 0.0001.

**Controlled reality — Same comparison outside the Compressor product line:** 3 types (non-compressor quotes) 39.8% (n=920) vs 2 types (non-compressor quotes) 43.0% (n=9,360); gap -3.2 pp.
Method: Every 3-type ship carries an air compressor, so 3-type ships attract compressor quotes. Re-tested outside GSD Compressors and in the quote-level logit with product line and other controls.

| Bucket | n | Rate |
|---|---:|---:|
| 2 types | 9,360 | 43.0% |
| 3 types | 920 | 39.8% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_eq3_raw | 0.703 [0.646–0.765] | p < 0.0001 |
| logit_eq3_controlled | 0.898 [0.803–1.005] | p = 0.061 |

*What the data cannot say:* installed_equipment lists only MacGregor equipment; we cannot see the rest of the ship or what other suppliers already serve it. Every ship has 2 or 3 types, so there is no 'one supplier for everything' group to compare against.

*Action:* Do not bundle extra equipment into a quote to 'cover the ship'; nothing in the data says it helps.

### H8 · Total Quote Value (EUR Size Illusion) — Myth / Confounded

*Belief:* Large quotes have lower win probability. *Claim tested:* Larger quotes (by EUR value) have a lower win probability.

*Grain:* clean_quotes (decided). Quote value is the sum of all lines on the quote. *Population:* 13,262 decided quotes.

**Naive sales view — Total quote value in EUR:** Largest fifth of quotes (EUR) 34.9% (n=2,653) vs Smallest fifth (EUR) 44.5% (n=2,653); gap -9.6 pp, p < 0.0001.

**Controlled reality — Model-adjusted: value changed, line count, price, product line and account kept as observed:** Model: every quote worth €23,289 40.6% (n=13,262) vs Model: every quote worth €572 39.8% (n=13,262); gap +0.8 pp.
Method: Bigger quotes usually have more lines. The logit includes log2(value) and log2(lines) together. Adjusted rates = average predicted win probability with every quote set to the median value of the smallest vs the largest fifth.

| Bucket | n | Rate |
|---|---:|---:|
| Q1 · €9 to €1,203 | 2,653 | 39.8% |
| Q2 · €1,203 to €3,272 | 2,652 | 40.1% |
| Q3 · €3,272 to €6,984 | 2,652 | 40.3% |
| Q4 · €6,984 to €14,723 | 2,652 | 40.4% |
| Q5 · €14,723 to €299,217 | 2,653 | 40.6% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_log2_value_raw | 0.931 [0.915–0.946] | p < 0.0001 |
| logit_log2_value_controlled | 1.007 [0.981–1.033] | p = 0.62 |

*What the data cannot say:* We cannot see whether large quotes were formally tendered; 'negotiated harder' is not recorded. Value and line count are strongly linked, so the data supports 'many lines' as the risk, not 'big euros'.

*Action:* Never discount a quote just because it is large; manage it by its line count and its price premium.

### H9 · Account Tier & Repeat Relationship — Confirmed

*Belief:* Existing customer relationships increase win rate. *Claim tested:* Customers with a stronger relationship (higher account tier, more past wins) are won more often.

*Grain:* clean_quotes (decided). Account tier and prior wins are properties of the customer at the time of the quote. *Population:* 13,262 decided quotes; prior wins = won quotes of the same SAP customer created on an earlier day.

**Naive sales view — Key-account tier:** Unclassified accounts 33.6% (n=4,507) vs A · Priority accounts 53.4% (n=1,144); gap -19.8 pp, p < 0.0001.

**Controlled reality — Model-adjusted: tier changed, price, size, product line and office kept as observed:** Model: every quote to an unclassified account 35.5% (n=13,262) vs Model: every quote to an A · Priority account 51.6% (n=13,262); gap -16.1 pp.
Method: Tier coefficients from the quote-level logit (reference tier C; LR test for tier as a whole) and a second model adding log(1 + prior wins). Adjusted rates = average predicted win probability with every quote assigned to the tier.

| Bucket | n | Rate |
|---|---:|---:|
| 0 prior wins | 699 | 34.5% |
| 1–2 | 1,367 | 34.5% |
| 3–5 | 1,856 | 35.6% |
| 6–10 | 2,310 | 38.3% |
| 11+ | 7,030 | 43.8% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_prior_wins | 1.119 [1.087–1.152] | p < 0.0001 |

*What the data cannot say:* The account classification is today's; we do not know each customer's tier on the day of each quote. Prior wins only count quotes in this extract (from 2023); older history is invisible. Tier is partly a result of winning: customers become Priority accounts because they buy from us.

*Action:* Protect Priority accounts, and quote unclassified customers at the same-part benchmark, not above it.

### H10 · Salesperson & Team Performance — Cannot test

*Belief:* Some salespeople perform differently. *Claim tested:* Win rates depend on who handles the quote.

*Grain:* clean_quotes (decided); sales_group = most frequent group on the quote's lines. There is no salesperson field. sales_group is the closest proxy, but it changes between lines on most quotes. *Population:* 13,262 decided quotes across 16 sales groups.

**Naive sales view — Sales group (team) win rates:** Lowest team (M07-A) 29.8% (n=215) vs Highest team (M06-B) 43.7% (n=563); gap -13.9 pp, p = 0.0004.

**Controlled reality — Model-adjusted: same two teams once price, size, product line, account and office are accounted for:** Model: every quote handled by M07-A 35.5% (n=13,262) vs Model: every quote handled by M06-B 43.2% (n=13,262); gap -7.7 pp.
Method: Likelihood-ratio test: quote-level logit with office (plant) vs with sales group in its place (each group belongs to one office, so this tests the extra team-within-office variation). Adjusted rates = average predicted win probability with every quote assigned to the team.

| Bucket | n | Rate |
|---|---:|---:|
| M01-A | 3,754 | 41.6% |
| M01-B | 2,539 | 40.2% |
| M02-A | 904 | 40.5% |
| M02-B | 628 | 37.1% |
| M03-A | 532 | 43.2% |
| M03-B | 343 | 43.4% |
| M04-A | 585 | 39.3% |
| M04-B | 391 | 35.3% |
| M05-A | 245 | 41.6% |
| M05-B | 190 | 35.3% |

*What the data cannot say:* The export has no salesperson ID, so individual performance cannot be measured at all. sales_group changes between lines on 71% of quotes, so it does not identify one owner per quote. key_account_manager belongs to the customer group, not to the person who prepared the quote.

*Action:* Add the quote owner to the SAP and Salesforce export before judging anyone's performance.

### H11 · Compressor Product-Line Gap — Confirmed

*Belief:* We are structurally uncompetitive on certain products. *Claim tested:* One product line loses no matter what we do.

*Grain:* clean_quotes (decided) and clean_part_lines. Product line (service_package) is set per quote; line-level rates are shown as a cross-check. *Population:* 13,262 decided quotes; 60,683 decided part lines.

**Naive sales view — Compressors vs every other product line (quote level):** GSD Compressors 31.7% (n=2,982) vs All other product lines 42.7% (n=10,280); gap -11.0 pp, p < 0.0001.

**Controlled reality — Model-adjusted: product line changed, price, size, account and office kept as observed:** Model: every quote as a Compressor quote 31.8% (n=13,262) vs Model: every quote as a standard Spare Parts quote 42.5% (n=13,262); gap -10.7 pp.
Method: Compressor coefficient in the quote-level logit (reference: GSD Spare Parts). Adjusted rates = average predicted win probability with every quote assigned to the product line. Compressor parts are not priced higher than other parts, so price does not explain the gap.

| Bucket | n | Rate |
|---|---:|---:|
| GSD Spare Parts | 22,941 | 35.8% |
| GSD Spare Parts Express | 12,168 | 36.6% |
| GSD Service Package | 11,891 | 35.1% |
| GSD Compressors | 13,683 | 26.8% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_compressors_vs_spare_parts | 0.620 [0.560–0.685] | p < 0.0001 |

*What the data cannot say:* The data shows that Compressors lose more, not why: competitor strength, part quality or customer base are not recorded. Compressor parts are only sold in this product line, so 'compressor parts' and 'compressor business' are the same group.

*Action:* Run a dedicated compressor review (competitor prices, lead times, customer list) instead of generic price cuts.

### H12 · Compounding Risk Factors — Confirmed

*Belief:* Combinations of factors drive losses. *Claim tested:* Losses come from combinations of factors that make each other worse.

*Grain:* clean_quotes (decided, with request date, migration batch excluded). All three factors (turnaround, price premium, line count) are quote properties; turnaround is only known where the request date was logged. *Population:* 5,662 decided quotes with a usable turnaround.

**Naive sales view — Best vs worst combination of speed, price and complexity:** Slow + above-median price + complex 28.6% (n=490) vs Fast + fair price + simple 52.1% (n=1,025); gap -23.5 pp, p < 0.0001.

**Controlled reality — Model-adjusted with product line, account and office held as observed:** Model: all 3 risk factors 27.5% (n=5,662) vs Model: none of the 3 50.8% (n=5,662); gap -23.3 pp.
Method: Additive logit (slow, over-priced, complex + product line, account tier, office). Adjusted rates switch all three factors on vs off for every quote. A full three-way interaction model is compared with the additive one by likelihood-ratio test on the 4 interaction terms.

| Bucket | n | Rate |
|---|---:|---:|
| fast + fair price + simple | 1,025 | 52.1% |
| fast + fair price + complex | 855 | 45.7% |
| slow + fair price + simple | 525 | 42.3% |
| slow + fair price + complex | 491 | 39.5% |
| fast + over-priced + simple | 915 | 37.2% |
| fast + over-priced + complex | 873 | 34.4% |
| slow + over-priced + simple | 488 | 30.5% |
| slow + over-priced + complex | 490 | 28.6% |

*What the data cannot say:* Only quotes with a logged request date can be scored on speed, which is less than half of them. The three cut-offs are simple rules of thumb (3 days, part median, 3 lines), not optimised thresholds.

*Action:* Check every quote for speed, price and line count before it goes out; two or more risks means a manager review.

### H13 · Service Package Structure — Myth / Confounded

*Belief:* Service package type changes the outcome. *Claim tested:* How the offer is packaged (spare parts, express, service package) changes the outcome.

*Grain:* clean_quotes (decided). The package is set per quote. *Population:* 13,262 decided quotes.

**Naive sales view — Spread across all four packages:** GSD Compressors 31.7% (n=2,982) vs Best package (GSD Spare Parts Express) 43.2% (n=2,613); gap -11.5 pp, p < 0.0001.

**Controlled reality — Spread across the three non-compressor packages:** Lowest non-compressor (GSD Spare Parts) 42.5% (n=5,080) vs Highest non-compressor (GSD Spare Parts Express) 43.2% (n=2,613); gap -0.7 pp.
Method: Chi-square across the three non-compressor packages, and package terms in the quote-level logit (reference GSD Spare Parts).

| Bucket | n | Rate |
|---|---:|---:|
| GSD Spare Parts | 5,080 | 42.5% |
| GSD Spare Parts Express | 2,613 | 43.2% |
| GSD Service Package | 2,587 | 42.7% |

*What the data cannot say:* Package is not assigned at random: the office and the customer's request decide it, so this is not an A/B test of packaging.

*Action:* Let the customer choose the package; it is not a win-rate lever outside Compressors.

### H14 · Stock Availability (Stocked vs Bought-In) — Cannot test

*Belief:* Bought-in items lose more than stocked items. *Claim tested:* Parts we must buy in (not stocked) lose more than stocked parts.

*Grain:* clean_part_lines (decided) joined to stock on material_number + plant. Stock is held per part and sales office; charges are excluded from the join. *Population:* 60,683 decided part lines.

**Naive sales view — Stock status today (snapshot):** Not in stock table (bought-in) 32.3% (n=11,335) vs In stock (qty > 0) 34.7% (n=32,548); gap -2.5 pp, p < 0.0001.

**Controlled reality — Same comparison outside Compressors, with price and office controls:** Not in stock table (non-compressor) 34.0% (n=8,832) vs In stock (non-compressor) 36.9% (n=25,140); gap -2.8 pp.
Method: Line-level logit with stock status, same-part price premium, product line and office (quote-clustered errors).

| Bucket | n | Rate |
|---|---:|---:|
| In stock (qty > 0) | 25,140 | 36.9% |
| Listed, zero stock | 13,028 | 35.1% |
| Not in stock table | 8,832 | 34.0% |

| Model term | Odds ratio [95% CI] | p |
|---|---:|---|
| logit_not_in_table_vs_in_stock | 0.890 [0.849–0.932] | p < 0.0001 |

*What the data cannot say:* stock.csv is a single snapshot from 2026-11-15, taken after every quote was decided. Stock today says little about stock on the quote date (look-ahead bias). Winning an order can itself empty or refill the shelf, so the direction of cause is unclear.

*Action:* Keep a monthly stock history per part and office so the next analysis can test this belief.

### H15 · Delivery Lead Time — Cannot test

*Belief:* Long delivery times lose quotes. *Claim tested:* Long delivery times lose quotes.

*Grain:* Not testable directly — no quoted lead-time column. Proxies at quote and line level.. The export has no promised delivery date or lead time on the quote. *Population:* 7,927 Closed Lost quotes; 38,135 part lines on them.

**Naive sales view — How often 'delivery' is given as the loss reason:** Lost quotes with Salesforce reason 'Delivery time or location' 9.0% (n=713) vs Lost part lines with SAP code 'Y2 Delivery time too long' 13.4% (n=5,092).

**Controlled reality — Indirect proxy: does the express product line win more?:** GSD Spare Parts Express 43.2% (n=2,613) vs GSD Spare Parts (standard) 42.5% (n=5,080); gap +0.7 pp.
Method: Spare Parts Express promises faster delivery than standard Spare Parts; if speed of delivery decided outcomes, Express should win clearly more.

| Bucket | n | Rate |
|---|---:|---:|
| (no code) | 19,071 | 50.0% |
| Y1 Price too high | 7,549 | 19.8% |
| Y2 Delivery time too long | 5,092 | 13.4% |
| Y9 Validity expired | 3,932 | 10.3% |
| Y8 Lost to competitor | 2,491 | 6.5% |

*What the data cannot say:* No quoted lead time or promised delivery date exists in the export, so delivery speed cannot be linked to outcomes. Loss reasons are picked by the salesperson after the fact (survivorship bias) and half of them are blank or 'not defined'.

*Action:* Add the promised delivery date to every quote.

### H16 · Abandoned Projects in the 'Lost' Pile — Confirmed

*Belief:* Many 'lost' quotes are abandoned projects. *Claim tested:* A large part of what is recorded as 'lost' was never a real purchase decision.

*Grain:* clean_quotes (all 15,000). Status and loss reason are quote-level fields. *Population:* 15,000 quotes: 5,335 won, 7,927 Closed Lost, 1,411 abandoned, 327 open.

**Naive sales view — Closed quotes that never reached a decision:** Abandoned (Inactive, closed Quote Follow-up, Cancelled) 15.1% (n=1,411) vs Closed Lost that are Expired or Budget quotes 22.7% (n=1,802).

**Controlled reality — Closed Lost quotes with no usable reason:** No reason defined (blank or 'not defined') 49.6% (n=3,929) vs Expired 16.0% (n=1,267).
Method: Descriptive: Salesforce loss_reason on Closed Lost quotes.

| Bucket | n | Rate |
|---|---:|---:|
| Reason not defined in Salesforce | 2,993 | 37.8% |
| Expired | 1,267 | 16.0% |
| (blank) | 936 | 11.8% |
| Price | 859 | 10.8% |
| Delivery time or location | 713 | 9.0% |
| Budget quote (no purchase made) | 535 | 6.8% |
| Time to quote | 347 | 4.4% |
| Other reason | 277 | 3.5% |

*What the data cannot say:* Whether an 'Expired' quote was a real purchase that went elsewhere or a price check cannot be told apart. Loss reasons are optional and filled in after the fact; half of Closed Lost quotes have none.

*Action:* Make the loss reason mandatory, and close stale follow-ups as 'No decision' rather than 'Lost'.

## 5. Multivariate logistic regression (quote level)

`won ~ prem10 + log2_lines + log2_value + C(service_package, Treatment('GSD Spare Parts')) + C(account_tier, Treatment('C')) + C(plant)` — n = 13,262, pseudo-R² = 0.0385

| Term | Odds ratio [95% CI] | p |
|---|---:|---|
| Product line: GSD Compressors | 0.620 [0.560–0.685] | p < 0.0001 |
| Product line: GSD Service Package | 0.996 [0.903–1.098] | p = 0.93 |
| Product line: GSD Spare Parts Express | 1.031 [0.935–1.136] | p = 0.54 |
| Account tier: A | 1.578 [1.379–1.805] | p < 0.0001 |
| Account tier: B | 1.228 [1.102–1.368] | p = 0.0002 |
| Account tier: D | 0.715 [0.614–0.833] | p < 0.0001 |
| Account tier: Unclassified | 0.794 [0.725–0.869] | p < 0.0001 |
| Sales office: M02 | 0.984 [0.874–1.109] | p = 0.80 |
| Sales office: M03 | 1.042 [0.899–1.208] | p = 0.58 |
| Sales office: M04 | 0.839 [0.727–0.968] | p = 0.016 |
| Sales office: M05 | 0.985 [0.803–1.209] | p = 0.89 |
| Sales office: M06 | 0.979 [0.865–1.107] | p = 0.73 |
| Sales office: M07 | 0.845 [0.660–1.082] | p = 0.18 |
| Sales office: M08 | 0.924 [0.817–1.046] | p = 0.21 |
| Same-part price premium (+10 pts vs part median) | 0.746 [0.720–0.772] | p < 0.0001 |
| Part lines on quote (per doubling) | 0.882 [0.843–0.921] | p < 0.0001 |
| Total quote value EUR (per doubling) | 1.007 [0.981–1.033] | p = 0.62 |

Turnaround model (n = 5,662): Request-to-quote turnaround (per extra day) OR 0.925 (p < 0.0001); Same-part price premium (+10 pts vs part median) OR 0.740 (p < 0.0001); Part lines on quote (per doubling) OR 0.878 (p = 0.0002); Total quote value EUR (per doubling) OR 1.017 (p = 0.41)

### Likelihood-ratio tests

| Test | LR | df | p |
|---|---:|---:|---|
| sales_group | 9.77 | 8 | p = 0.28 |
| key_account_manager | 28.36 | 11 | p = 0.003 |
| total_value | 0.24 | 1 | p = 0.62 |
| h12_interactions | 1.85 | 4 | p = 0.76 |

## 6. Confounders that explain the myths

- **GSD Compressors** is the single biggest confounder: it explains the 'uncompetitive part categories' (H5), the 'portfolio coverage' gap (H7: every 3-equipment-type ship carries an air compressor) and the packaging spread (H13).
- **Line count** explains the 'large quotes lose' belief (H8): value has no effect once the number of part lines is in the model.
- **Account type and price** overlap: unclassified customers are quoted above the same-part median (H1/H9), so part of the tier gap is a price gap.

## 7. What the data cannot say (overall)

- No competitor prices, no competitor identity, no quoted lead time, no salesperson ID.
- Stock is a single snapshot taken after every quote was decided (look-ahead bias).
- Loss reasons are chosen after the fact by the salesperson and are blank or undefined for about half of Closed Lost quotes.
- All results are associations in observational data; none is a controlled experiment.
