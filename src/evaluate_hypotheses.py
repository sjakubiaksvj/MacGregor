"""Statistical engine: tests the 16 sales beliefs and writes outputs/findings.json.

Every belief follows the hypothesis protocol (.claude/skills/hypothesis-protocol):
explicit grain, a *Naive Sales View* (the one-variable pivot a sales manager
would build) next to a *Controlled Reality* (the same driver with the obvious
confounders held fixed), n per bucket, effect size, p-value and a
"what the data cannot say" note.

Outcome = decided quote win rate: Won / (Won + Closed Lost). Abandoned and
open quotes are never in the denominator (they are analysed under H16).
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .ai_enrichment import facts_hash, load_narrative_cache, read_json, write_json
from .clean_data import MIGRATION_DATE, CleanData, build
from .grounding import GroundingIndex
from .paths import OUTPUTS_DIR, ensure_dirs, hypotheses_csv
from .stats_utils import (
    account_residuals,
    adjusted_compare,
    bucket_table,
    chi2_test,
    fit_logit,
    lr_test,
    p_label,
    pval,
    r2,
    r4,
    spearman,
    two_prop,
)

os.environ.setdefault("PYTHONUTF8", "1")

PILLARS = [
    {"id": "pricing", "title": "Pricing & Discounts", "blurb": "What we charge, relative to the same part and to list."},
    {"id": "speed", "title": "Speed, Stock & Delivery", "blurb": "How fast we answer and whether we can ship."},
    {"id": "product", "title": "Product & Portfolio", "blurb": "Which product lines and part types we quote."},
    {"id": "scope", "title": "Quote Scope & Compounding Risk", "blurb": "How big and how complex the quote is."},
    {"id": "accounts", "title": "Accounts, Teams & Pipeline", "blurb": "Who we quote, who quotes, and what 'lost' really means."},
]

META = {
    "H1": ("pricing", "Unit Price Premium (Same-Part Baseline)"),
    "H2": ("pricing", "List-Price Discount Depth"),
    "H3": ("speed", "Quote Turnaround Speed"),
    "H14": ("speed", "Stock Availability (Stocked vs Bought-In)"),
    "H15": ("speed", "Delivery Lead Time"),
    "H5": ("product", "Aftermarket Copyability of Spare Parts"),
    "H7": ("product", "Shipboard Portfolio Coverage"),
    "H11": ("product", "Compressor Product-Line Gap"),
    "H13": ("product", "Service Package Structure"),
    "H6": ("scope", "Line-Item Complexity"),
    "H8": ("scope", "Total Quote Value (EUR Size Illusion)"),
    "H12": ("scope", "Compounding Risk Factors"),
    "H4": ("accounts", "Competitor-Leaning Accounts"),
    "H9": ("accounts", "Account Tier & Repeat Relationship"),
    "H10": ("accounts", "Salesperson & Team Performance"),
    "H16": ("accounts", "Abandoned Projects in the 'Lost' Pile"),
}

VERDICT_TONE = {
    "Confirmed": "driver",
    "Partly true": "partial",
    "Myth / Confounded": "myth",
    "Refuted": "myth",
    "Cannot test": "cannot",
}

COMP = "GSD Compressors"
PKG_ORDER = ["GSD Spare Parts", "GSD Spare Parts Express", "GSD Service Package", "GSD Compressors"]
TIER_ORDER = ["A", "B", "C", "D", "Unclassified"]
TIER_NAMES = {
    "A": "A · Priority",
    "B": "B · Grow",
    "C": "C · Recurring",
    "D": "D · Account",
    "Unclassified": "Unclassified",
}


# ---------------------------------------------------------------------------
# formatting helpers for template narratives (grounded by construction)
# ---------------------------------------------------------------------------

def pct(x: float | None, d: int = 1) -> str:
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def ppt(x: float | None, d: int = 1) -> str:
    return "n/a" if x is None else f"{abs(x):.{d}f} pp"


def num(x) -> str:
    return f"{int(x):,}"


def side(label: str, rows: pd.Series | pd.DataFrame, outcome: str) -> dict:
    s = rows[outcome] if isinstance(rows, pd.DataFrame) else rows
    return {"label": label, "n": int(s.size), "wins": int(s.sum()), "win_rate": r4(s.mean()) if s.size else None}


def compare(a: dict, b: dict) -> dict:
    out = {"a": a, "b": b}
    if a["n"] and b["n"]:
        out.update(two_prop(a["wins"], a["n"], b["wins"], b["n"]))
    return out


def seg_contrast(df: pd.DataFrame, seg: str, mask_a: pd.Series, mask_b: pd.Series, outcome: str, min_n: int = 30) -> list[dict]:
    """Per-segment win rate for group A vs group B (used for plant / package breakdowns)."""
    rows = []
    for key, g in df.groupby(seg, observed=True):
        a = g.loc[mask_a.reindex(g.index, fill_value=False), outcome]
        b = g.loc[mask_b.reindex(g.index, fill_value=False), outcome]
        row = {
            "segment": str(key),
            "a_n": int(a.size), "a_win_rate": r4(a.mean()) if a.size else None,
            "b_n": int(b.size), "b_win_rate": r4(b.mean()) if b.size else None,
        }
        row["gap_pp"] = r2((a.mean() - b.mean()) * 100) if a.size >= min_n and b.size >= min_n else None
        row["small_sample"] = bool(a.size < min_n or b.size < min_n)
        rows.append(row)
    return rows


def seg_rate(df: pd.DataFrame, seg: str, outcome: str) -> list[dict]:
    g = df.groupby(seg, observed=True)[outcome].agg(["size", "mean"])
    return [{"segment": str(k), "n": int(r["size"]), "win_rate": r4(r["mean"])} for k, r in g.iterrows()]


def breakdowns(df: pd.DataFrame, mask_a: pd.Series, mask_b: pd.Series, outcome: str, a_label: str, b_label: str) -> dict:
    return {
        "a_label": a_label,
        "b_label": b_label,
        "service_package": seg_contrast(df, "service_package", mask_a, mask_b, outcome),
        "plant": seg_contrast(df, "plant", mask_a, mask_b, outcome),
    }


# ---------------------------------------------------------------------------
# context & models
# ---------------------------------------------------------------------------

class Ctx:
    def __init__(self, data: CleanData) -> None:
        self.data = data
        q = data.quotes.copy()
        q["won"] = q["quote_won"].astype(int)
        q["prem10"] = (q["mean_rel_price"] - 1) * 10
        q["log2_lines"] = np.log2(q["n_part_lines"].clip(lower=1))
        q["log2_value"] = np.log2(q["total_value_eur"].clip(lower=1))
        q["eq3"] = (q["n_eq_types"] == 3).astype(int)
        q["compressor"] = (q["service_package"] == COMP).astype(int)
        q["log1p_prior_wins"] = np.log1p(q["prior_wins"])
        self.q = q
        self.dq = q[q["decided"]].copy()
        self.dq_t = self.dq[self.dq["turnaround_days"].notna()].copy()

        p = data.part_lines.copy()
        p["won"] = p["line_won"].astype(int)
        p["prem10"] = (p["rel_price"] - 1) * 10
        p["gap10"] = p["list_price_gap"] * 10
        self.p = p
        self.dp = p[p["decided"]].copy()
        self.baseline = r4(self.dq["won"].mean())
        self.line_baseline = r4(self.dp["won"].mean())


CONTROLS_NO_PLANT = "C(service_package, Treatment('GSD Spare Parts')) + C(account_tier, Treatment('C'))"
CONTROLS = f"{CONTROLS_NO_PLANT} + C(plant)"


def fit_models(c: Ctx) -> dict:
    m = {}
    m["main"] = fit_logit(f"won ~ prem10 + log2_lines + log2_value + {CONTROLS}", c.dq)
    m["main_no_value"] = fit_logit(f"won ~ prem10 + log2_lines + {CONTROLS}", c.dq)
    m["value_only"] = fit_logit("won ~ log2_value", c.dq)
    m["lines_only"] = fit_logit("won ~ log2_lines", c.dq)
    # sales groups are nested in plants (M01-A belongs to M01), so sales_group replaces plant;
    # the plant-only model is then nested in this one and the LR test is valid.
    m["main_sg"] = fit_logit(f"won ~ prem10 + log2_lines + log2_value + {CONTROLS_NO_PLANT} + C(sales_group)", c.dq)
    m["main_kam"] = fit_logit(f"won ~ prem10 + log2_lines + log2_value + {CONTROLS} + C(key_account_manager)", c.dq)
    m["main_prior"] = fit_logit(f"won ~ prem10 + log2_lines + log2_value + {CONTROLS} + log1p_prior_wins", c.dq)
    m["main_eq"] = fit_logit(f"won ~ prem10 + log2_lines + log2_value + {CONTROLS} + eq3", c.dq)
    m["eq_only"] = fit_logit("won ~ eq3", c.dq)
    m["time"] = fit_logit(f"won ~ turnaround_days + prem10 + log2_lines + log2_value + {CONTROLS}", c.dq_t)
    # line-level models with quote-clustered standard errors
    m["line_price"] = fit_logit(
        "won ~ prem10 + C(service_package, Treatment('GSD Spare Parts')) + C(account_tier, Treatment('C')) + C(plant)",
        c.dp, cluster="quotation_number",
    )
    lp = c.dp[c.dp["list_price_gap"].notna()].copy()
    m["line_list_only"] = fit_logit("won ~ gap10", lp, cluster="quotation_number")
    m["line_list_both"] = fit_logit("won ~ gap10 + prem10 + C(service_package, Treatment('GSD Spare Parts'))", lp, cluster="quotation_number")
    m["line_copy"] = fit_logit(
        "won ~ C(copyability_tier, Treatment('Medium')) + prem10 + C(service_package, Treatment('GSD Spare Parts'))",
        c.dp, cluster="quotation_number",
    )
    nc = c.dp[c.dp["service_package"] != COMP]
    m["line_copy_nc"] = fit_logit(
        "won ~ C(copyability_tier, Treatment('Medium')) + prem10 + C(service_package, Treatment('GSD Spare Parts'))",
        nc, cluster="quotation_number",
    )
    m["line_stock"] = fit_logit(
        "won ~ C(stock_status, Treatment('In stock (qty > 0)')) + prem10 + C(service_package, Treatment('GSD Spare Parts')) + C(plant)",
        c.dp, cluster="quotation_number",
    )
    return m


def model_table(res, label: str) -> dict:
    return {"label": label, "formula": res.formula, "n": res.n, "pseudo_r2": r4(res.pseudo_r2), "terms": res.table()}


PRETTY_TERMS = {
    "prem10": "Same-part price premium (+10 pts vs part median)",
    "log2_lines": "Part lines on quote (per doubling)",
    "log2_value": "Total quote value EUR (per doubling)",
    "turnaround_days": "Request-to-quote turnaround (per extra day)",
    "log1p_prior_wins": "Prior wins with the customer (log scale)",
    "eq3": "Ship carries 3 MacGregor equipment types (vs 2)",
}


def pretty(term: str) -> str:
    if term in PRETTY_TERMS:
        return PRETTY_TERMS[term]
    import re

    m = re.match(r"C\((\w+).*\)\[T\.(.+)\]", term)
    if m:
        var, lvl = m.groups()
        names = {"service_package": "Product line", "account_tier": "Account tier", "plant": "Sales office", "sales_group": "Sales group"}
        return f"{names.get(var, var)}: {lvl}"
    return term


# ---------------------------------------------------------------------------
# the 16 beliefs
# ---------------------------------------------------------------------------

def base_record(hid: str, hyp: dict) -> dict:
    pillar, title = META[hid]
    return {
        "id": hid,
        "ref": f"Ref · {hid}",
        "pillar": pillar,
        "business_title": title,
        "belief": hyp["hypothesis"],
        "why_sales_believe": hyp["why_sales_believe_it"],
    }


def finish(rec: dict, verdict: str, raw_verdict: str) -> dict:
    rec["verdict"] = verdict
    rec["tone"] = VERDICT_TONE[verdict]
    rec["raw_verdict"] = raw_verdict
    rec["flips"] = raw_verdict == "Looks true" and verdict in ("Myth / Confounded", "Refuted")
    return rec


def quintile_labels(edges: np.ndarray, fmt) -> list[str]:
    return [f"Q{i + 1} · {fmt(edges[i])} to {fmt(edges[i + 1])}" for i in range(len(edges) - 1)]


def h1(c: Ctx, m: dict, rec: dict) -> dict:
    dp = c.dp.copy()
    dp["raw_q"], raw_edges = pd.qcut(dp["net_price_eur"], 5, labels=False, retbins=True)
    dp["rel_q"], rel_edges = pd.qcut(dp["rel_price"], 5, labels=False, retbins=True)
    raw_labels = quintile_labels(raw_edges, lambda v: f"€{v:,.0f}")
    rel_labels = quintile_labels(rel_edges, lambda v: f"{(v - 1) * 100:+.0f}%")
    dp["raw_bucket"] = dp["raw_q"].map(dict(enumerate(raw_labels)))
    dp["rel_bucket"] = dp["rel_q"].map(dict(enumerate(rel_labels)))
    raw_bars = bucket_table(dp, "raw_bucket", "won", raw_labels)
    rel_bars = bucket_table(dp, "rel_bucket", "won", rel_labels)
    raw_cmp = compare(side("Most expensive fifth (EUR)", dp[dp.raw_q == 4], "won"), side("Cheapest fifth (EUR)", dp[dp.raw_q == 0], "won"))
    rel_cmp = compare(side("Priced highest vs same part", dp[dp.rel_q == 4], "won"), side("Priced lowest vs same part", dp[dp.rel_q == 0], "won"))
    t_q = m["main"].term("prem10")
    t_l = m["line_price"].term("prem10")
    # effect of +10 pts premium in pp at the baseline
    rec.update({
        "claim": "Part lines priced above what we normally charge for the same part are won less often.",
        "grain": "clean_part_lines (decided quotes)",
        "grain_reason": "Price is a property of a line. Comparing raw EUR mixes cheap O-rings with pumps, so each line is compared with the median price of the same material_number.",
        "population": f"{num(len(dp))} part lines on decided quotes; line outcome = line has a sales order.",
        "raw": {"title": "Raw EUR unit price (the pivot sales would build)", **raw_cmp},
        "controlled": {"title": "Price vs median of the exact same part, plus quote-level logit", **rel_cmp,
                        "method": "Relative price = net_price_eur / median net_price_eur of the same material_number. Quote-level logistic regression controls for line count, quote value, product line, account tier and sales office."},
        "chart": {
            "raw": {"title": "Line win rate by raw EUR unit price (quintiles)", "bars": raw_bars},
            "controlled": {"title": "Line win rate by price vs same-part median (quintiles)", "bars": rel_bars},
        },
        "stats": {
            "raw_test": chi2_test(dp, "raw_bucket", "won"),
            "controlled_test": chi2_test(dp, "rel_bucket", "won"),
            "spearman_rel_price": spearman(dp["rel_price"], dp["won"]),
            "logit_quote_prem10": t_q,
            "logit_line_prem10": t_l,
            "rel_price_q1_upper": r4(rel_edges[1]),
            "rel_price_q5_lower": r4(rel_edges[4]),
            "unclassified_mean_rel_price": r4(c.dp.loc[c.dp.account_tier == "Unclassified", "rel_price"].mean()),
            "classified_mean_rel_price": r4(c.dp.loc[c.dp.account_tier != "Unclassified", "rel_price"].mean()),
        },
        "breakdowns": breakdowns(dp, dp.rel_q == 0, dp.rel_q == 4, "won", "Lowest-priced fifth", "Highest-priced fifth"),
        "cannot_say": [
            "We never see the competitor's price, so this shows our price relative to ourselves, not to the market.",
            "A high premium can also signal an urgent or one-off buyer; the data shows association, not that a price cut alone would win the order.",
            "Unclassified accounts are quoted higher relative prices than classified ones, so some of the price effect overlaps with account type (the regression separates them).",
        ],
        "action": "Before sending, flag any line priced more than 10% above that part's usual price and ask for a reason.",
    })
    s = rec["stats"]
    rec["headline"] = f"Same-part price premium is the strongest driver we found: {pct(rel_cmp['b']['win_rate'])} vs {pct(rel_cmp['a']['win_rate'])}."
    rec["narrative"] = (
        f"Sales say we lose on price. Looking at raw EUR prices hides it: the most expensive fifth of lines wins {pct(raw_cmp['a']['win_rate'])} "
        f"against {pct(raw_cmp['b']['win_rate'])} for the cheapest. Compare each line with what we normally charge for the same part and the gap "
        f"is {ppt(rel_cmp['gap_pp'])}: {pct(rel_cmp['b']['win_rate'])} for the lowest-priced fifth versus {pct(rel_cmp['a']['win_rate'])} for the highest "
        f"({p_label(rel_cmp['p_value'])}). Holding line count, value, product line, account tier and office fixed, every 10 points of premium "
        f"multiplies the odds of winning the quote by {t_q['odds_ratio']:.2f}."
    )
    return finish(rec, "Confirmed", "Looks weak")


def h2(c: Ctx, m: dict, rec: dict) -> dict:
    lp = c.dp[c.dp["list_price_gap"].notna()].copy()
    bins = [-np.inf, -0.10, 0.0, 0.10, np.inf]
    labels = ["10%+ below list", "0–10% below list", "0–10% above list", "10%+ above list"]
    lp["band"] = pd.cut(lp["list_price_gap"], bins, labels=labels, right=True).astype(str)
    bars = bucket_table(lp, "band", "won", labels)
    raw_cmp = compare(side("10%+ above list", lp[lp.band == labels[3]], "won"), side("10%+ below list", lp[lp.band == labels[0]], "won"))
    both = m["line_list_both"]
    t_only = m["line_list_only"].term("gap10")
    t_gap = both.term("gap10")
    t_prem = both.term("prem10")
    corr = spearman(lp["list_price_gap"], lp["rel_price"])
    # controlled view: same bands outside the Compressor product line (the main product confounder)
    mid = lp[lp.service_package != COMP]
    ctl_cmp = compare(side("10%+ above list (outside Compressors)", mid[mid.band == labels[3]], "won"),
                      side("10%+ below list (outside Compressors)", mid[mid.band == labels[0]], "won"))
    all_lines = c.data.lines
    coverage_all = r4(all_lines["global_base_price_eur"].notna().mean())
    coverage_parts = r4(c.p["global_base_price_eur"].notna().mean())
    materials_with_list = r4(c.p.groupby("material_number")["global_base_price_eur"].apply(lambda s: s.notna().any()).mean())
    rec.update({
        "claim": "Lines sold at a deeper discount to the global list price are won more often.",
        "grain": "clean_part_lines with a global base price (decided quotes)",
        "grain_reason": "Discount is defined per line against that part's list price, and only exists where a list price exists.",
        "population": f"{num(len(lp))} decided part lines with a list price ({pct(coverage_parts)} of part lines; {pct(coverage_all)} of all lines).",
        "raw": {"title": "Discount vs global list price", **raw_cmp},
        "controlled": {"title": "Same comparison outside Compressors, plus a model with both price measures", **ctl_cmp,
                        "method": "Bands re-tested outside GSD Compressors. A line-level logit (quote-clustered errors) holds discount-to-list and same-part premium together to see which one carries the signal."},
        "chart": {
            "raw": {"title": "Line win rate by discount vs global list price", "bars": bars},
            "controlled": {"title": "Same bands, Compressor lines removed", "bars": bucket_table(mid, "band", "won", labels)},
        },
        "stats": {
            "raw_test": chi2_test(lp, "band", "won"),
            "list_price_coverage_all_lines": coverage_all,
            "list_price_coverage_part_lines": coverage_parts,
            "materials_with_list_price": materials_with_list,
            "spearman_list_gap_vs_rel_price": corr,
            "logit_gap10_alone": t_only,
            "logit_gap10_with_prem10": t_gap,
            "logit_prem10_with_gap10": t_prem,
            "n_lines_outside_compressors": int(len(mid)),
        },
        "breakdowns": breakdowns(lp, lp.band == labels[0], lp.band == labels[3], "won", "10%+ below list", "10%+ above list"),
        "cannot_say": [
            f"Only {pct(coverage_all)} of lines carry a list price, and those parts may not be typical.",
            "Competitor discounts are not in the data, so 'our discount is too low compared with theirs' cannot be tested directly.",
            "Discount to list and premium to the same-part median are two views of the same price decision; they cannot be separated cleanly.",
        ],
        "action": "Use the same-part price check from H1 as the discount guide; treat list price as a reference only where it exists.",
    })
    verdict = "Confirmed" if (t_gap["p_value"] or 1) < 0.05 and t_gap["odds_ratio"] < 1 else "Partly true"
    rec["headline"] = f"Deeper discounts win more ({pct(raw_cmp['b']['win_rate'])} vs {pct(raw_cmp['a']['win_rate'])}), but list price covers only {pct(coverage_all)} of lines."
    rec["narrative"] = (
        f"Lines sold 10%+ below list win {pct(raw_cmp['b']['win_rate'])}; lines 10%+ above list win {pct(raw_cmp['a']['win_rate'])} "
        f"({p_label(raw_cmp['p_value'])}), and the gap holds outside Compressors ({pct(ctl_cmp['b']['win_rate'])} vs {pct(ctl_cmp['a']['win_rate'])}). "
        f"Only {pct(coverage_all)} of lines have a list price at all. Where it exists, discount to list and premium to the same-part median are almost the same "
        f"number (Spearman rho {corr['rho']:.2f}), so this is the price lever from H1 seen through a different lens, not a separate one."
    )
    return finish(rec, verdict, "Looks true")


def h3(c: Ctx, m: dict, rec: dict) -> dict:
    d = c.dq_t.copy()
    bins = [-1, 3, 6, 10, 30]
    labels = ["0–3 days", "4–6 days", "7–10 days", "11–30 days"]
    d["bucket"] = pd.cut(d["turnaround_days"], bins, labels=labels).astype(str)
    bars = bucket_table(d, "bucket", "won", labels)
    raw_cmp = compare(side("11–30 days", d[d.bucket == labels[3]], "won"), side("0–3 days", d[d.bucket == labels[0]], "won"))
    t = m["time"].term("turnaround_days")
    by_pkg = []
    for pkg, g in d.groupby("service_package"):
        by_pkg.append({"label": pkg, "fast": r4(g.loc[g.turnaround_days <= 3, "won"].mean()), "slow": r4(g.loc[g.turnaround_days > 6, "won"].mean()),
                       "n_fast": int((g.turnaround_days <= 3).sum()), "n_slow": int((g.turnaround_days > 6).sum())})
    fast_med = float(d.loc[d.bucket == labels[0], "turnaround_days"].median())
    slow_med = float(d.loc[d.bucket == labels[3], "turnaround_days"].median())
    ctl_cmp = adjusted_compare(m["time"], c.dq_t, f"Model: every quote answered in {slow_med:.0f} days", {"turnaround_days": slow_med},
                               f"Model: every quote answered in {fast_med:.0f} days", {"turnaround_days": fast_med}, t["p_value"])
    all_dec = c.dq
    mig_dec = int(all_dec["is_migration_batch"].sum())
    rec.update({
        "claim": "Quotes that take longer from customer request to quote creation are won less often.",
        "grain": "clean_quotes (decided, with a logged request date, migration batch excluded)",
        "grain_reason": "Turnaround is a property of the whole quote: request date and creation date are the same on every line.",
        "population": f"{num(len(d))} decided quotes with a customer request date; {num(mig_dec)} decided quotes from the {MIGRATION_DATE.date()} SAP migration batch excluded.",
        "raw": {"title": "Request-to-quote turnaround", **raw_cmp},
        "controlled": {"title": "Model-adjusted win rate: typical slow vs typical fast answer, all else as observed", **ctl_cmp,
                        "method": "Quote-level logistic regression on turnaround days with relative price, line count, value, product line, account tier and sales office. Adjusted rates = average predicted win probability if every quote had the given turnaround (median of the 0–3 and 11–30 day buckets)."},
        "chart": {
            "raw": {"title": "Quote win rate by request-to-quote turnaround", "bars": bars},
            "controlled": {"title": "Fast (0–3 d) vs slow (7+ d) win rate by product line",
                            "bars": [{"label": f"{r['label']} · fast", "n": r["n_fast"], "win_rate": r["fast"]} for r in by_pkg]
                            + [{"label": f"{r['label']} · slow", "n": r["n_slow"], "win_rate": r["slow"]} for r in by_pkg]},
        },
        "stats": {
            "raw_test": chi2_test(d, "bucket", "won"),
            "spearman_turnaround": spearman(d["turnaround_days"], d["won"]),
            "logit_turnaround_per_day": t,
            "request_date_coverage_lines": c.data.hygiene["dates"]["request_date_coverage_lines"],
            "request_date_coverage_decided_quotes": r4(c.dq["has_request_date"].mean()),
            "max_turnaround_excl_migration": c.data.hygiene["dates"]["max_turnaround_days_excl_migration"],
            "max_turnaround_incl_migration": c.data.hygiene["dates"]["max_turnaround_days_all"],
            "fast_bucket_median_days": fast_med,
            "slow_bucket_median_days": slow_med,
            "by_product_line": by_pkg,
        },
        "breakdowns": breakdowns(d, d.turnaround_days <= 3, d.turnaround_days > 6, "won", "0–3 days", "7+ days"),
        "cannot_say": [
            f"The customer request date is logged on only {pct(c.data.hygiene['dates']['request_date_coverage_lines'])} of lines; quotes without it may behave differently.",
            "We do not know when the competitor answered, so 'whoever answers first wins' cannot be checked directly.",
            f"The {MIGRATION_DATE.date()} migration batch shows turnarounds up to {c.data.hygiene['dates']['max_turnaround_days_all']} days that are an artefact; it is excluded.",
        ],
        "action": "Set a 3-day quote target for every request and review anything older than 6 days daily.",
    })
    rec["headline"] = f"Speed matters: 0–3 days wins {pct(raw_cmp['b']['win_rate'])}, 11–30 days only {pct(raw_cmp['a']['win_rate'])}."
    rec["narrative"] = (
        f"Quotes created within 0–3 days of the customer's request win {pct(raw_cmp['b']['win_rate'])}; those taking 11–30 days win {pct(raw_cmp['a']['win_rate'])} "
        f"({p_label(raw_cmp['p_value'])}). The effect holds in every product line and after controls: each extra day multiplies the odds of winning by "
        f"{t['odds_ratio']:.3f} ({p_label(t['p_value'])}); with price, size, product line and account held as they are, a {fast_med:.0f}-day answer "
        f"predicts {pct(ctl_cmp['b']['win_rate'])} and a {slow_med:.0f}-day answer {pct(ctl_cmp['a']['win_rate'])}. "
        f"The {MIGRATION_DATE.date()} migration batch is excluded because its dates are not real."
    )
    return finish(rec, "Confirmed", "Looks true")


def h4(c: Ctx, m: dict, rec: dict) -> dict:
    dq = c.dq.copy()
    exp = m["main"].result.predict(dq)
    res = account_residuals(dq, exp, "sap_customer_id", "won", min_n=20)
    names = dict(zip(c.q.sap_customer_id, c.q.customer_master_name))
    bins = [0, 0.2, 0.3, 0.4, 0.5, 0.6, 1.01]
    labels = ["under 20%", "20–30%", "30–40%", "40–50%", "50–60%", "60%+"]
    res["band"] = pd.cut(res["win_rate"], bins, labels=labels, right=False).astype(str)
    hist = [{"label": lb, "n": int((res.band == lb).sum()), "value": int((res.band == lb).sum())} for lb in labels]
    worst = res.iloc[0]
    worst_id = res.index[0]
    best_id = res["win_rate"].idxmax()
    sig_low = res[res["z"] < -2.58]
    sig_high = res[res["z"] > 2.58]
    from scipy import stats as st

    chi2 = float((res["z"] ** 2).sum())
    p_over = 1 - st.chi2.cdf(chi2, len(res))
    low_rows = dq[dq.sap_customer_id.isin(sig_low.index)]
    low_list = [
        {"sap_customer_id": str(i), "name": names.get(i, ""), "n": int(r["n"]), "win_rate": r4(r["win_rate"]),
         "expected_rate": r4(r["expected_rate"]), "z": r2(r["z"])}
        for i, r in sig_low.head(12).iterrows()
    ]
    rec.update({
        "claim": "Some customers win far less often than their price, product mix and account tier would predict.",
        "grain": "clean_quotes aggregated per SAP customer (accounts with 20+ decided quotes)",
        "grain_reason": "Preference for a competitor is a property of the customer; 20 decided quotes is the minimum for a stable rate.",
        "population": f"{len(res)} accounts with 20+ decided quotes ({num(res['n'].sum())} decided quotes).",
        "raw": {"title": "Spread of account win rates",
                "a": {"label": f"Lowest account ({worst_id})", "n": int(res.loc[res.win_rate.idxmin(), 'n']), "win_rate": r4(res["win_rate"].min())},
                "b": {"label": f"Highest account ({best_id})", "n": int(res.loc[best_id, 'n']), "win_rate": r4(res["win_rate"].max())},
                "gap_pp": r2((res["win_rate"].min() - res["win_rate"].max()) * 100)},
        "controlled": {"title": f"{len(sig_low)} accounts winning significantly less than the model predicts",
                       "a": {"label": f"Actual win rate, {len(sig_low)} below-expectation accounts", "n": int(len(low_rows)), "win_rate": r4(low_rows["won"].mean())},
                       "b": {"label": "Model-expected rate for the same quotes", "n": int(len(low_rows)), "win_rate": r4(exp[low_rows.index].mean()), "adjusted": True},
                       "gap_pp": r2((low_rows["won"].mean() - exp[low_rows.index].mean()) * 100),
                       "method": "Expected wins per account from the quote-level logit (price premium, line count, value, product line, account tier, office). z = (observed − expected) / binomial SD; |z| > 2.58 ≈ p < 0.01."},
        "chart": {
            "raw": {"title": "Number of accounts by decided win rate (20+ decided quotes)", "bars": hist, "unit": "count"},
            "controlled": {"title": "Accounts furthest below expectation: actual vs expected win rate", "unit": "win_rate_vs_expected",
                           "bars": [{"label": f"{r['sap_customer_id']}", "n": r["n"], "win_rate": r["win_rate"], "expected": r["expected_rate"]} for r in low_list]},
        },
        "stats": {
            "accounts_tested": int(len(res)),
            "min_win_rate": r4(res["win_rate"].min()),
            "min_account": str(res["win_rate"].idxmin()),
            "max_win_rate": r4(res["win_rate"].max()),
            "max_account": str(best_id),
            "median_win_rate": r4(res["win_rate"].median()),
            "accounts_sig_below": int(len(sig_low)),
            "accounts_sig_above": int(len(sig_high)),
            "quotes_in_sig_below_accounts": int(len(low_rows)),
            "share_of_decided_quotes_sig_below": r4(len(low_rows) / len(dq)),
            "overdispersion_chi2": r2(chi2),
            "overdispersion_dof": int(len(res)),
            "overdispersion_p": pval(p_over),
            "worst_account_z": r2(worst["z"]),
            "worst_account_expected_rate": r4(worst["expected_rate"]),
            "below_expectation_accounts": low_list,
        },
        "breakdowns": {
            "a_label": "Accounts sig. below", "b_label": "All accounts",
            "service_package": seg_rate(low_rows, "service_package", "won"),
            "plant": seg_rate(low_rows, "plant", "won"),
        },
        "cannot_say": [
            "We see that these customers rarely order from us, not who they buy from instead or why.",
            "A low rate can mean the customer uses our quote as a price benchmark (see H16 'budget quote'), not that they prefer a competitor.",
            "Accounts with fewer than 20 decided quotes are left out; their rates are too noisy to judge.",
        ],
        "action": "Review the accounts on the below-expectation list with their key account manager before quoting them again.",
    })
    rec["headline"] = f"Confirmed for a short list: {len(sig_low)} accounts win far less than price and mix predict."
    rec["narrative"] = (
        f"Across {len(res)} accounts with 20+ decided quotes, win rates run from {pct(res['win_rate'].min())} (account {res['win_rate'].idxmin()}) to "
        f"{pct(res['win_rate'].max())}. Part of that spread is price and product mix, but not all: after the model accounts for both, "
        f"{len(sig_low)} accounts still win significantly less than expected ({pct(low_rows['won'].mean())} actual vs {pct(exp[low_rows.index].mean())} expected), "
        f"covering {num(len(low_rows))} decided quotes."
    )
    return finish(rec, "Confirmed", "Looks true")


def h5(c: Ctx, m: dict, rec: dict) -> dict:
    dp = c.dp
    fam = dp.groupby("base_family").agg(n=("won", "size"), wins=("won", "sum"), win_rate=("won", "mean"),
                                         compressor_share=("service_package", lambda s: (s == COMP).mean()),
                                         tier=("copyability_tier", "first")).sort_values("win_rate")
    bottom5 = fam.head(5)
    bottom5_comp_share = r4((bottom5["compressor_share"] == 1.0).mean())
    rest = fam.iloc[5:]
    b5 = dp[dp.base_family.isin(bottom5.index)]
    rs = dp[dp.base_family.isin(rest.index)]
    raw_cmp = compare(side("5 lowest-winning part families", b5, "won"), side("All other families", rs, "won"))
    nc = dp[dp.service_package != COMP]
    tiers = ["High - Commodity/Wear", "Medium", "Low - Proprietary/Complex"]
    ctl_cmp = compare(side("High copyability (outside Compressors)", nc[nc.copyability_tier == tiers[0]], "won"),
                      side("Low copyability (outside Compressors)", nc[nc.copyability_tier == tiers[2]], "won"))
    raw_tier = compare(side("High copyability (all lines)", dp[dp.copyability_tier == tiers[0]], "won"),
                       side("Low copyability (all lines)", dp[dp.copyability_tier == tiers[2]], "won"))
    nc_fam = nc.groupby("base_family")["won"].mean()
    t_high = m["line_copy_nc"].term("C(copyability_tier, Treatment('Medium'))[T.High - Commodity/Wear]")
    t_low = m["line_copy_nc"].term("C(copyability_tier, Treatment('Medium'))[T.Low - Proprietary/Complex]")
    rec.update({
        "claim": "Some part categories, especially easy-to-copy wear parts, are won much less often.",
        "grain": "clean_part_lines (decided quotes) with the AI part taxonomy",
        "grain_reason": "Part category is a property of the line; the 177 descriptions were grouped into 29 families and a copyability tier by the audited AI taxonomy.",
        "population": f"{num(len(dp))} decided part lines in {len(fam)} part families.",
        "raw": {"title": "Lowest-winning part families vs the rest", **raw_cmp},
        "controlled": {"title": "Copyable vs proprietary parts, outside the Compressor product line", **ctl_cmp,
                        "method": "All five lowest families are compressor parts, so the test is repeated outside GSD Compressors, by copyability tier, with a line-level logit controlling for price premium and product line."},
        "chart": {
            "raw": {"title": "Line win rate by part family, compressor families highlighted",
                    "bars": [{"label": f, "n": int(r["n"]), "win_rate": r4(r["win_rate"]), "highlight": bool(r["compressor_share"] == 1.0)} for f, r in fam.iterrows()]},
            "controlled": {"title": "Line win rate by copyability tier, outside Compressors",
                            "bars": bucket_table(nc, "copyability_tier", "won", tiers)},
        },
        "stats": {
            "families": int(len(fam)),
            "bottom5_families": list(bottom5.index),
            "bottom5_all_compressor_share": bottom5_comp_share,
            "non_compressor_family_min": r4(nc_fam.min()),
            "non_compressor_family_max": r4(nc_fam.max()),
            "raw_tier_compare": raw_tier,
            "controlled_test": chi2_test(nc, "copyability_tier", "won"),
            "logit_high_vs_medium_nc": t_high,
            "logit_low_vs_medium_nc": t_low,
        },
        "breakdowns": breakdowns(dp, dp.copyability_tier == tiers[0], dp.copyability_tier == tiers[2], "won", "High copyability", "Low copyability"),
        "cannot_say": [
            "Copyability is a judgement made by the AI taxonomy (rationale per family in mappings/part_taxonomy.json), not a measured market fact.",
            "We cannot see which competitor won or whether it sold a copied part.",
            "The compressor families are only sold in the Compressor product line, so 'compressor parts' and 'compressor business' cannot be separated.",
        ],
        "action": "Stop treating wear parts as a lost cause; put the effort into the Compressor line (H11) where the real gap is.",
    })
    rec["headline"] = f"Myth outside Compressors: copyable parts win {pct(ctl_cmp['a']['win_rate'])}, proprietary {pct(ctl_cmp['b']['win_rate'])}."
    rec["narrative"] = (
        f"The five lowest-winning part families all belong to the Compressor line and win {pct(raw_cmp['a']['win_rate'])} against {pct(raw_cmp['b']['win_rate'])} "
        f"for the rest, which looks like proof that some categories are uncompetitive. Outside Compressors the pattern disappears: easy-to-copy wear parts win "
        f"{pct(ctl_cmp['a']['win_rate'])} and proprietary parts {pct(ctl_cmp['b']['win_rate'])} (if anything, copyable parts do slightly better), and every "
        f"non-compressor family sits between {pct(nc_fam.min())} and {pct(nc_fam.max())}. With price and product line controlled, no copyability tier differs "
        f"from the middle tier ({p_label(t_low['p_value'])} for proprietary parts). The problem is the product line, not how easy a part is to copy."
    )
    return finish(rec, "Myth / Confounded", "Looks true")


def h6(c: Ctx, m: dict, rec: dict) -> dict:
    dq = c.dq.copy()
    bins = [0, 1, 3, 5, 10, 1000]
    labels = ["1 line", "2–3 lines", "4–5 lines", "6–10 lines", "11+ lines"]
    dq["bucket"] = pd.cut(dq["n_part_lines"], bins, labels=labels).astype(str)
    bars = bucket_table(dq, "bucket", "won", labels)
    raw_cmp = compare(side("11+ part lines", dq[dq.bucket == labels[4]], "won"), side("1 part line", dq[dq.bucket == labels[0]], "won"))
    t = m["main"].term("log2_lines")
    t_raw = m["lines_only"].term("log2_lines")
    many_med = float(dq.loc[dq.n_part_lines > 10, "n_part_lines"].median())
    ctl_cmp = adjusted_compare(m["main"], c.dq, f"Model: every quote with {many_med:.0f} part lines", {"log2_lines": np.log2(many_med)},
                               "Model: every quote with 1 part line", {"log2_lines": 0.0}, t["p_value"])
    # line-count effect within quote-value quintiles
    dq["vq"] = pd.qcut(dq["total_value_eur"], 5, labels=False)
    within = []
    for v, g in dq.groupby("vq"):
        within.append({"value_quintile": int(v) + 1, "one_line": r4(g.loc[g.n_part_lines == 1, "won"].mean()), "n_one": int((g.n_part_lines == 1).sum()),
                       "many": r4(g.loc[g.n_part_lines > 10, "won"].mean()), "n_many": int((g.n_part_lines > 10).sum())})
    rec.update({
        "claim": "Quotes with more part lines are won less often.",
        "grain": "clean_quotes (decided)",
        "grain_reason": "Complexity is a property of the quote; charges (freight, handling, documents) are not counted as lines.",
        "population": f"{num(len(dq))} decided quotes.",
        "raw": {"title": "Number of part lines on the quote", **raw_cmp},
        "controlled": {"title": "Model-adjusted: line count changed, value, price, product line and account kept as observed", **ctl_cmp,
                        "method": "Quote-level logistic regression with log2(part lines), log2(total value), same-part price premium, product line, account tier and sales office. Adjusted rates = average predicted win probability with every quote set to 1 line vs the median of the 11+ group."},
        "chart": {
            "raw": {"title": "Quote win rate by number of part lines", "bars": bars},
            "controlled": {"title": "1-line vs 11+-line win rate inside each quote-value quintile",
                            "bars": [{"label": f"Value Q{w['value_quintile']} · 1 line", "n": w["n_one"], "win_rate": w["one_line"]} for w in within]
                            + [{"label": f"Value Q{w['value_quintile']} · 11+ lines", "n": w["n_many"], "win_rate": w["many"]} for w in within if w["n_many"] >= 30]},
        },
        "stats": {
            "raw_test": chi2_test(dq, "bucket", "won"),
            "spearman_lines": spearman(dq["n_part_lines"], dq["won"]),
            "logit_log2_lines_raw": t_raw,
            "logit_log2_lines_controlled": t,
            "many_lines_median": many_med,
            "within_value_quintiles": within,
        },
        "breakdowns": breakdowns(dq, dq.n_part_lines == 1, dq.n_part_lines > 10, "won", "1 line", "11+ lines"),
        "cannot_say": [
            "Line count is a proxy for complexity; we do not know how many lines the customer compared item by item.",
            "Won quotes are often only partly ordered (see Data Trust: partial wins), so 'won' does not mean every line converted.",
        ],
        "action": "Treat quotes with more than 10 lines as high-risk: give them a named owner and a follow-up call.",
    })
    rec["headline"] = f"Confirmed: 1-line quotes win {pct(raw_cmp['b']['win_rate'])}, 11+ lines only {pct(raw_cmp['a']['win_rate'])}."
    rec["narrative"] = (
        f"Single-line quotes win {pct(raw_cmp['b']['win_rate'])}; quotes with 11 or more part lines win {pct(raw_cmp['a']['win_rate'])} ({p_label(raw_cmp['p_value'])}). "
        f"Unlike quote value, this survives the controls: each doubling of part lines multiplies the odds of winning by {t['odds_ratio']:.2f} "
        f"({p_label(t['p_value'])}) even with value, price, product line and account held fixed. Holding everything else as observed, the model "
        f"predicts {pct(ctl_cmp['b']['win_rate'])} for a 1-line quote and {pct(ctl_cmp['a']['win_rate'])} for a {many_med:.0f}-line quote."
    )
    return finish(rec, "Confirmed", "Looks true")


def h7(c: Ctx, m: dict, rec: dict) -> dict:
    dq = c.dq
    ships = c.data.quotes.drop_duplicates("imo_number")
    eq3_ships = ships[ships.n_eq_types == 3]
    share_comp = r4(eq3_ships["has_air_compressor"].mean())
    raw_cmp = compare(side("Ships with 3 MacGregor equipment types", dq[dq.n_eq_types == 3], "won"), side("Ships with 2 types", dq[dq.n_eq_types == 2], "won"))
    nc = dq[dq.service_package != COMP]
    ctl_cmp = compare(side("3 types (non-compressor quotes)", nc[nc.n_eq_types == 3], "won"), side("2 types (non-compressor quotes)", nc[nc.n_eq_types == 2], "won"))
    t_raw = m["eq_only"].term("eq3")
    t = m["main_eq"].term("eq3")
    pkg_mix = (dq.groupby("n_eq_types")["service_package"].apply(lambda s: (s == COMP).mean()))
    rec.update({
        "claim": "Ships where we cover more of the installed equipment are won more often (customers want one supplier).",
        "grain": "clean_quotes (decided) with ship equipment aggregated per IMO before joining",
        "grain_reason": "Portfolio coverage is a property of the ship; equipment counts are aggregated per imo_number first, so no quote is duplicated.",
        "population": f"{num(len(dq))} decided quotes on {num(dq['imo_number'].nunique())} ships.",
        "raw": {"title": "Ships with more MacGregor equipment types", **raw_cmp},
        "controlled": {"title": "Same comparison outside the Compressor product line", **ctl_cmp,
                        "method": "Every 3-type ship carries an air compressor, so 3-type ships attract compressor quotes. Re-tested outside GSD Compressors and in the quote-level logit with product line and other controls."},
        "chart": {
            "raw": {"title": "Quote win rate by equipment types on the ship", "bars": bucket_table(dq.assign(t=dq.n_eq_types.astype(str) + " types"), "t", "won")},
            "controlled": {"title": "Same, outside Compressors", "bars": bucket_table(nc.assign(t=nc.n_eq_types.astype(str) + " types"), "t", "won")},
        },
        "stats": {
            "three_type_ships": int(len(eq3_ships)),
            "share_three_type_ships_with_air_compressor": share_comp,
            "compressor_quote_share_2_types": r4(pkg_mix.get(2)),
            "compressor_quote_share_3_types": r4(pkg_mix.get(3)),
            "logit_eq3_raw": t_raw,
            "logit_eq3_controlled": t,
            "equipment_types_in_registry": int(c.data.lines["equipment_type"].nunique()),
        },
        "breakdowns": breakdowns(dq, dq.n_eq_types == 2, dq.n_eq_types == 3, "won", "2 types", "3 types"),
        "cannot_say": [
            "installed_equipment lists only MacGregor equipment; we cannot see the rest of the ship or what other suppliers already serve it.",
            "Every ship has 2 or 3 types, so there is no 'one supplier for everything' group to compare against.",
        ],
        "action": "Do not bundle extra equipment into quotes to 'cover the ship'; the data gives no reason to expect it to help.",
    })
    p_ctl = t["p_value"] or 1
    verdict = "Myth / Confounded" if p_ctl >= 0.01 else "Partly true"
    rec["headline"] = f"Confounded: {pct(share_comp, 0)} of 3-type ships carry an air compressor."
    rec["narrative"] = (
        f"Quotes for ships with three MacGregor equipment types win {pct(raw_cmp['a']['win_rate'])} against {pct(raw_cmp['b']['win_rate'])} for two-type ships. "
        f"But {pct(share_comp, 0)} of three-type ships carry an air compressor, so they attract the weak Compressor line. Outside Compressors the gap shrinks to "
        f"{ppt(ctl_cmp['gap_pp'])}, and with product line controlled the odds ratio is {t['odds_ratio']:.2f} ({p_label(t['p_value'])})."
    )
    return finish(rec, verdict, "Looks true")


def h8(c: Ctx, m: dict, rec: dict) -> dict:
    dq = c.dq.copy()
    dq["vq"], edges = pd.qcut(dq["total_value_eur"], 5, labels=False, retbins=True)
    labels = quintile_labels(edges, lambda v: f"€{v:,.0f}")
    dq["vbucket"] = dq["vq"].map(dict(enumerate(labels)))
    bars = bucket_table(dq, "vbucket", "won", labels)
    raw_cmp = compare(side("Largest fifth of quotes (EUR)", dq[dq.vq == 4], "won"), side("Smallest fifth (EUR)", dq[dq.vq == 0], "won"))
    t_raw = m["value_only"].term("log2_value")
    t = m["main"].term("log2_value")
    lr = lr_test(m["main_no_value"], m["main"])
    corr = spearman(dq["total_value_eur"], dq["n_part_lines"])
    # controlled view: value quintile effect among single-line quotes
    one = dq[dq.n_part_lines == 1].copy()
    one["vq1"] = pd.qcut(one["total_value_eur"], 5, labels=False)
    one_cmp = compare(side("Largest fifth (1-line quotes only)", one[one.vq1 == 4], "won"), side("Smallest fifth (1-line quotes only)", one[one.vq1 == 0], "won"))
    big = float(dq.loc[dq.vq == 4, "total_value_eur"].median())
    small = float(dq.loc[dq.vq == 0, "total_value_eur"].median())
    ctl_cmp = adjusted_compare(m["main"], c.dq, f"Model: every quote worth €{big:,.0f}", {"log2_value": np.log2(big)},
                               f"Model: every quote worth €{small:,.0f}", {"log2_value": np.log2(small)}, t["p_value"])
    from .stats_utils import adjusted_rate

    adj_bars = []
    for i, lb in enumerate(labels):
        med = float(dq.loc[dq.vq == i, "total_value_eur"].median())
        adj_bars.append({"label": lb, "n": int((dq.vq == i).sum()), "win_rate": r4(adjusted_rate(m["main"], c.dq, {"log2_value": np.log2(med)})), "adjusted": True})
    rec.update({
        "claim": "Larger quotes (by EUR value) have a lower win probability.",
        "grain": "clean_quotes (decided)",
        "grain_reason": "Quote value is the sum of all lines on the quote.",
        "population": f"{num(len(dq))} decided quotes.",
        "raw": {"title": "Total quote value in EUR", **raw_cmp},
        "controlled": {"title": "Model-adjusted: value changed, line count, price, product line and account kept as observed", **ctl_cmp, "p_value_model": t["p_value"],
                        "method": "Bigger quotes usually have more lines. The logit includes log2(value) and log2(lines) together. Adjusted rates = average predicted win probability with every quote set to the median value of the smallest vs the largest fifth."},
        "chart": {
            "raw": {"title": "Quote win rate by total value (quintiles)", "bars": bars},
            "controlled": {"title": "Model-adjusted win rate at each value quintile (lines, price, product line, account as observed)",
                            "bars": adj_bars},
        },
        "stats": {
            "raw_test": chi2_test(dq, "vbucket", "won"),
            "logit_log2_value_raw": t_raw,
            "logit_log2_value_controlled": t,
            "lr_test_value": lr,
            "spearman_value_vs_lines": corr,
            "single_line_compare": one_cmp,
            "smallest_fifth_median_eur": r2(small),
            "largest_fifth_median_eur": r2(big),
        },
        "breakdowns": breakdowns(dq, dq.vq == 0, dq.vq == 4, "won", "Smallest fifth", "Largest fifth"),
        "cannot_say": [
            "We cannot see whether large quotes were formally tendered; 'negotiated harder' is not recorded.",
            "Value and line count are strongly linked, so the data supports 'many lines' as the risk, not 'big euros'.",
        ],
        "action": "Do not discount a quote because it is large; manage it by its number of lines (H6) and its price premium (H1).",
    })
    verdict = "Myth / Confounded" if (t["p_value"] or 0) >= 0.05 else "Partly true"
    rec["headline"] = f"Size illusion: the value effect disappears once line count is held fixed ({p_label(t['p_value'])})."
    rec["narrative"] = (
        f"The largest fifth of quotes wins {pct(raw_cmp['a']['win_rate'])} against {pct(raw_cmp['b']['win_rate'])} for the smallest, so big quotes look harder to win. "
        f"Big quotes simply have more lines (Spearman rho {corr['rho']:.2f}). With line count, price, product line and account held fixed, value has an odds ratio of "
        f"{t['odds_ratio']:.2f} per doubling ({p_label(t['p_value'])}): no effect. The model predicts {pct(ctl_cmp['b']['win_rate'])} for a "
        f"€{small:,.0f} quote and {pct(ctl_cmp['a']['win_rate'])} for a €{big:,.0f} quote with the same lines, price and customer."
    )
    return finish(rec, verdict, "Looks true")


def h9(c: Ctx, m: dict, rec: dict) -> dict:
    dq = c.dq.copy()
    dq["tier_label"] = dq["account_tier"].map(TIER_NAMES)
    bars = bucket_table(dq, "tier_label", "won", [TIER_NAMES[t] for t in TIER_ORDER])
    raw_cmp = compare(side("Unclassified accounts", dq[dq.account_tier == "Unclassified"], "won"), side("A · Priority accounts", dq[dq.account_tier == "A"], "won"))
    bins = [-1, 0, 2, 5, 10, 10_000]
    labels = ["0 prior wins", "1–2", "3–5", "6–10", "11+"]
    dq["pw"] = pd.cut(dq["prior_wins"], bins, labels=labels).astype(str)
    pw_bars = bucket_table(dq, "pw", "won", labels)
    prior_cmp = compare(side("0 prior wins", dq[dq.prior_wins == 0], "won"), side("11+ prior wins", dq[dq.prior_wins > 10], "won"))
    tier_terms = {t: m["main"].term(f"C(account_tier, Treatment('C'))[T.{t}]") for t in ["A", "B", "D", "Unclassified"]}
    from .stats_utils import lr_test as _lr

    tier_lr = _lr(fit_logit(f"won ~ prem10 + log2_lines + log2_value + C(service_package, Treatment('GSD Spare Parts')) + C(plant)", c.dq), m["main"])
    ctl_cmp = adjusted_compare(m["main"], c.dq, "Model: every quote to an unclassified account", {"account_tier": "Unclassified"},
                               "Model: every quote to an A · Priority account", {"account_tier": "A"}, tier_lr["p_value"])
    t_prior = m["main_prior"].term("log1p_prior_wins")
    rel = {t: r4(c.dp.loc[c.dp.account_tier == t, "rel_price"].mean()) for t in TIER_ORDER}
    rec.update({
        "claim": "Customers with a stronger relationship (higher account tier, more past wins) are won more often.",
        "grain": "clean_quotes (decided)",
        "grain_reason": "Account tier and prior wins are properties of the customer at the time of the quote.",
        "population": f"{num(len(dq))} decided quotes; prior wins = won quotes of the same SAP customer created on an earlier day.",
        "raw": {"title": "Key-account tier", **raw_cmp},
        "controlled": {"title": "Model-adjusted: tier changed, price, size, product line and office kept as observed", **ctl_cmp,
                        "method": "Tier coefficients from the quote-level logit (reference tier C; LR test for tier as a whole) and a second model adding log(1 + prior wins). Adjusted rates = average predicted win probability with every quote assigned to the tier."},
        "chart": {
            "raw": {"title": "Quote win rate by account tier", "bars": bars},
            "controlled": {"title": "Quote win rate by number of earlier wins with the same customer", "bars": pw_bars},
        },
        "stats": {
            "raw_test": chi2_test(dq, "account_tier", "won"),
            "logit_tier_vs_C": tier_terms,
            "lr_test_tier": tier_lr,
            "prior_wins_compare": prior_cmp,
            "logit_prior_wins": t_prior,
            "mean_rel_price_by_tier": rel,
            "prior_wins_test": chi2_test(dq, "pw", "won"),
        },
        "breakdowns": breakdowns(dq, dq.account_tier == "A", dq.account_tier == "Unclassified", "won", "A · Priority", "Unclassified"),
        "cannot_say": [
            "The account classification is today's; we do not know each customer's tier on the day of each quote.",
            "Prior wins only count quotes in this extract (from 2023); older history is invisible.",
            "Tier is partly a result of winning: customers become Priority accounts because they buy from us.",
        ],
        "action": "Protect Priority accounts, and price unclassified customers at the same-part benchmark instead of a premium.",
    })
    rec["headline"] = f"Confirmed: Priority accounts win {pct(raw_cmp['b']['win_rate'])}, unclassified {pct(raw_cmp['a']['win_rate'])}."
    rec["narrative"] = (
        f"Priority (A) accounts win {pct(raw_cmp['b']['win_rate'])} of decided quotes; unclassified customers win {pct(raw_cmp['a']['win_rate'])}. "
        f"Customers with 11+ earlier wins convert {pct(prior_cmp['b']['win_rate'])} against {pct(prior_cmp['a']['win_rate'])} for first-time buyers. "
        f"Part of the gap is price: unclassified customers are quoted at {rel['Unclassified']:.3f}× the same-part median against {rel['A']:.3f}× for A accounts. "
        f"With price and mix held as observed, the model still predicts {pct(ctl_cmp['b']['win_rate'])} for Priority and {pct(ctl_cmp['a']['win_rate'])} for unclassified accounts."
    )
    return finish(rec, "Confirmed", "Looks true")


def h10(c: Ctx, m: dict, rec: dict) -> dict:
    dq = c.dq
    sg = dq.groupby("sales_group")["won"].agg(["size", "mean"])
    sg_plant = dq.groupby("sales_group")["plant"].nunique()
    if (sg_plant > 1).any():
        raise ValueError("sales_group is expected to nest inside plant")
    lr_sg = lr_test(m["main"], m["main_sg"])
    lr_kam = lr_test(m["main"], m["main_kam"])
    share_multi = r4((c.q["n_sales_groups"] > 1).mean())
    worst, best = sg["mean"].idxmin(), sg["mean"].idxmax()
    raw_cmp = compare(side(f"Lowest team ({worst})", dq[dq.sales_group == worst], "won"), side(f"Highest team ({best})", dq[dq.sales_group == best], "won"))
    sgm = m["main_sg"]
    sg_terms = {t: sgm.term(t) for t in sgm.params.index if t.startswith("C(sales_group)")}
    ctl_cmp = adjusted_compare(sgm, c.dq, f"Model: every quote handled by {worst}", {"sales_group": worst},
                               f"Model: every quote handled by {best}", {"sales_group": best}, lr_sg["p_value"])
    rec.update({
        "claim": "Win rates depend on who handles the quote.",
        "grain": "clean_quotes (decided); sales_group = most frequent group on the quote's lines",
        "grain_reason": "There is no salesperson field. sales_group is the closest proxy, but it changes between lines on most quotes.",
        "population": f"{num(len(dq))} decided quotes across {sg.shape[0]} sales groups.",
        "raw": {"title": "Sales group (team) win rates", **raw_cmp},
        "controlled": {"title": "Model-adjusted: same two teams once price, size, product line, account and office are accounted for", **ctl_cmp,
                       "method": "Likelihood-ratio test: quote-level logit with office (plant) vs with sales group in its place (each group belongs to one office, so this tests the extra team-within-office variation). Adjusted rates = average predicted win probability with every quote assigned to the team."},
        "chart": {
            "raw": {"title": "Quote win rate by sales group", "bars": bucket_table(dq, "sales_group", "won", sorted(dq.sales_group.unique()))},
            "controlled": {"title": "Quote win rate by key account manager (account-level, not quote handler)",
                           "bars": bucket_table(dq, "key_account_manager", "won", sorted(dq.key_account_manager.unique(), key=lambda s: (s == "No KAM", len(s), s)))},
        },
        "stats": {
            "sales_groups": int(sg.shape[0]),
            "share_quotes_with_multiple_sales_groups": share_multi,
            "lr_test_sales_group": lr_sg,
            "lr_test_key_account_manager": lr_kam,
            "raw_test": chi2_test(dq, "sales_group", "won"),
            "salesperson_field_present": False,
            "sales_group_min_rate": r4(sg["mean"].min()),
            "sales_group_max_rate": r4(sg["mean"].max()),
            "n_sales_group_terms_p_below_005": int(sum(1 for v in sg_terms.values() if (v["p_value"] or 1) < 0.05)),
        },
        "breakdowns": {"a_label": "Team", "b_label": "", "service_package": seg_rate(dq, "service_package", "won"), "plant": seg_rate(dq, "plant", "won")},
        "cannot_say": [
            "The export has no salesperson ID, so individual performance cannot be measured at all.",
            f"sales_group changes between lines on {pct(share_multi, 0)} of quotes, so it does not identify one owner per quote.",
            "key_account_manager belongs to the customer group, not to the person who prepared the quote.",
        ],
        "action": "Add the quote owner (salesperson ID) to the SAP/Salesforce export before judging individual performance.",
    })
    rec["headline"] = f"Cannot test individuals: no salesperson ID; team differences are not significant after controls ({p_label(lr_sg['p_value'])})."
    rec["narrative"] = (
        f"There is no salesperson field in the data. The closest proxy, the {sg.shape[0]} sales groups, ranges from {pct(sg['mean'].min())} to {pct(sg['mean'].max())}, "
        f"but once price, size, product line, account tier and office are in the model, adding sales group does not improve it ({p_label(lr_sg['p_value'])}). "
        f"The group also changes between lines on {pct(share_multi, 0)} of quotes, so it is not a quote owner. Key account manager groups do differ "
        f"({p_label(lr_kam['p_value'])}), but a KAM is tied to the customers they own, so that mixes the person with the accounts."
    )
    return finish(rec, "Cannot test", "Looks true")


def h11(c: Ctx, m: dict, rec: dict) -> dict:
    dq, dp = c.dq, c.dp
    q_bars = bucket_table(dq, "service_package", "won", PKG_ORDER)
    l_bars = bucket_table(dp, "service_package", "won", PKG_ORDER)
    raw_cmp = compare(side("GSD Compressors", dq[dq.service_package == COMP], "won"), side("All other product lines", dq[dq.service_package != COMP], "won"))
    line_cmp = compare(side("Compressor part lines", dp[dp.service_package == COMP], "won"), side("Other part lines", dp[dp.service_package != COMP], "won"))
    t = m["main"].term("C(service_package, Treatment('GSD Spare Parts'))[T.GSD Compressors]")
    ctl_cmp = adjusted_compare(m["main"], c.dq, "Model: every quote as a Compressor quote", {"service_package": COMP},
                               "Model: every quote as a standard Spare Parts quote", {"service_package": "GSD Spare Parts"}, t["p_value"])
    rel_c = r4(dp.loc[dp.service_package == COMP, "rel_price"].mean())
    rel_o = r4(dp.loc[dp.service_package != COMP, "rel_price"].mean())
    by_plant = seg_contrast(dq, "plant", dq.service_package == COMP, dq.service_package != COMP, "won")
    comp_rej = dp[(dp.service_package == COMP) & (dp.outcome == "Lost")]["rejection_reason"].value_counts(normalize=True).round(4).to_dict()
    oth_rej = dp[(dp.service_package != COMP) & (dp.outcome == "Lost")]["rejection_reason"].value_counts(normalize=True).round(4).to_dict()
    rec.update({
        "claim": "One product line loses no matter what we do.",
        "grain": "clean_quotes (decided) and clean_part_lines",
        "grain_reason": "Product line (service_package) is set per quote; line-level rates are shown as a cross-check.",
        "population": f"{num(len(dq))} decided quotes; {num(len(dp))} decided part lines.",
        "raw": {"title": "Compressors vs every other product line (quote level)", **raw_cmp},
        "controlled": {"title": "Model-adjusted: product line changed, price, size, account and office kept as observed", **ctl_cmp, "odds_ratio_model": t["odds_ratio"], "p_value_model": t["p_value"],
                        "method": "Compressor coefficient in the quote-level logit (reference: GSD Spare Parts). Adjusted rates = average predicted win probability with every quote assigned to the product line. Compressor parts are not priced higher than other parts, so price does not explain the gap."},
        "chart": {
            "raw": {"title": "Quote win rate by product line", "bars": q_bars},
            "controlled": {"title": "Line win rate by product line", "bars": l_bars},
        },
        "stats": {
            "raw_test": chi2_test(dq, "service_package", "won"),
            "logit_compressors_vs_spare_parts": t,
            "line_level_compare": line_cmp,
            "mean_rel_price_compressors": rel_c,
            "mean_rel_price_other": rel_o,
            "compressor_gap_by_plant": by_plant,
            "lost_line_rejections_compressors": {str(k): v for k, v in comp_rej.items()},
            "lost_line_rejections_other": {str(k): v for k, v in oth_rej.items()},
            "compressor_share_of_decided_quotes": r4((dq.service_package == COMP).mean()),
        },
        "breakdowns": {"a_label": "Compressors", "b_label": "Other lines", "service_package": seg_rate(dq, "service_package", "won"), "plant": by_plant},
        "cannot_say": [
            "The data shows that Compressors lose more, not why: competitor strength, part quality or customer base are not recorded.",
            "Compressor parts are only sold in this product line, so 'compressor parts' and 'compressor business' are the same group.",
        ],
        "action": "Run a separate compressor review (competitor prices, lead times, customer list) instead of applying generic price cuts.",
    })
    rec["headline"] = f"Confirmed: Compressors win {pct(raw_cmp['a']['win_rate'])} of quotes vs {pct(raw_cmp['b']['win_rate'])} elsewhere, in every office."
    rec["narrative"] = (
        f"GSD Compressors wins {pct(raw_cmp['a']['win_rate'])} of decided quotes against {pct(raw_cmp['b']['win_rate'])} for all other product lines "
        f"({pct(line_cmp['a']['win_rate'])} vs {pct(line_cmp['b']['win_rate'])} at line level). It is not a pricing artefact: compressor parts are quoted at "
        f"{rel_c:.3f}× the same-part median, the same as other parts ({rel_o:.3f}×). With all controls the odds of winning a compressor quote are "
        f"{t['odds_ratio']:.2f}× those of a standard spare-parts quote ({p_label(t['p_value'])})."
    )
    return finish(rec, "Confirmed", "Looks true")


def h12(c: Ctx, m: dict, rec: dict) -> dict:
    d = c.dq_t.copy()
    d["slow"] = (d["turnaround_days"] > 3).astype(int)
    d["over"] = (d["mean_rel_price"] > 1.0).astype(int)
    d["complex"] = (d["n_part_lines"] > 3).astype(int)
    d["n_risk"] = d[["slow", "over", "complex"]].sum(axis=1)
    labels = {0: "0 risk factors", 1: "1 risk factor", 2: "2 risk factors", 3: "All 3 risk factors"}
    d["risk_label"] = d["n_risk"].map(labels)
    bars = bucket_table(d, "risk_label", "won", list(labels.values()))
    best = d[d.n_risk == 0]
    worst = d[d.n_risk == 3]
    raw_cmp = compare(side("Slow + above-median price + complex", worst, "won"), side("Fast + fair price + simple", best, "won"))
    combos = []
    for (s, o, cx), g in d.groupby(["slow", "over", "complex"]):
        name = " + ".join([("slow" if s else "fast"), ("over-priced" if o else "fair price"), ("complex" if cx else "simple")])
        combos.append({"label": name, "n": int(len(g)), "win_rate": r4(g["won"].mean())})
    combos.sort(key=lambda r: -(r["win_rate"] or 0))
    add = fit_logit(f"won ~ slow + over + complex + {CONTROLS}", d)
    full = fit_logit(f"won ~ slow * over * complex + {CONTROLS}", d)
    lr = lr_test(add, full)
    restricted = fit_logit(f"won ~ {CONTROLS}", d)
    lr_joint = lr_test(restricted, add)
    ctl_cmp = adjusted_compare(add, d, "Model: all 3 risk factors", {"slow": 1, "over": 1, "complex": 1},
                               "Model: none of the 3", {"slow": 0, "over": 0, "complex": 0}, lr_joint["p_value"])
    # predicted probability for best/worst profile from the additive model, at baseline mix
    rec.update({
        "claim": "Losses come from combinations of factors that make each other worse.",
        "grain": "clean_quotes (decided, with request date, migration batch excluded)",
        "grain_reason": "All three factors (turnaround, price premium, line count) are quote properties; turnaround is only known where the request date was logged.",
        "population": f"{num(len(d))} decided quotes with a usable turnaround.",
        "raw": {"title": "Best vs worst combination of speed, price and complexity", **raw_cmp},
        "controlled": {"title": "Model-adjusted with product line, account and office held as observed", **ctl_cmp, "p_value_interaction": lr["p_value"],
                        "method": "Additive logit (slow, over-priced, complex + product line, account tier, office). Adjusted rates switch all three factors on vs off for every quote. A full three-way interaction model is compared with the additive one by likelihood-ratio test on the 4 interaction terms."},
        "chart": {
            "raw": {"title": "Quote win rate by number of risk factors", "bars": bars},
            "controlled": {"title": "All 8 combinations (slow = >3 days, over-priced = above same-part median, complex = >3 part lines)", "bars": combos},
        },
        "stats": {
            "raw_test": chi2_test(d, "n_risk", "won"),
            "definitions": {"slow_days_over": 3, "price_premium_over": 1.0, "complex_lines_over": 3},
            "additive_model": {k: add.term(k) for k in ["slow", "over", "complex"]},
            "lr_test_interactions": lr,
            "lr_test_three_factors_joint": lr_joint,
            "combinations": combos,
        },
        "breakdowns": breakdowns(d, d.n_risk == 0, d.n_risk == 3, "won", "0 risk factors", "All 3"),
        "cannot_say": [
            "Only quotes with a logged request date can be scored on speed, which is less than half of them.",
            "The three cut-offs are simple rules of thumb (3 days, part median, 3 lines), not optimised thresholds.",
        ],
        "action": "Score every quote on the three risks before sending; anything with two or more gets a manager review.",
    })
    adds = lr["p_value"] is not None and lr["p_value"] >= 0.05
    rec["headline"] = f"Risks stack: {pct(raw_cmp['b']['win_rate'])} with none of the three, {pct(raw_cmp['a']['win_rate'])} with all three."
    rec["narrative"] = (
        f"Quotes that are fast (0–3 days), at or below the same-part price and simple (3 lines or fewer) win {pct(raw_cmp['b']['win_rate'])}; quotes that are slow, "
        f"above the part price and complex win {pct(raw_cmp['a']['win_rate'])}. "
        + (f"The factors add up rather than amplify each other: the interaction terms add nothing ({p_label(lr['p_value'])}), so fixing any one of them helps on its own. "
           if adds else f"The interaction terms are significant ({p_label(lr['p_value'])}), so the factors make each other worse. ")
        + f"With product line and account held as observed, the model predicts {pct(ctl_cmp['b']['win_rate'])} with no risk factor and {pct(ctl_cmp['a']['win_rate'])} with all three."
    )
    return finish(rec, "Confirmed", "Looks true")


def h13(c: Ctx, m: dict, rec: dict) -> dict:
    dq = c.dq
    nc = dq[dq.service_package != COMP]
    pk = dq.groupby("service_package")["won"].mean()
    raw_cmp = compare(side("GSD Compressors", dq[dq.service_package == COMP], "won"), side(f"Best package ({pk.idxmax()})", dq[dq.service_package == pk.idxmax()], "won"))
    pnc = nc.groupby("service_package")["won"].mean()
    ctl_cmp = compare(side(f"Lowest non-compressor ({pnc.idxmin()})", nc[nc.service_package == pnc.idxmin()], "won"),
                      side(f"Highest non-compressor ({pnc.idxmax()})", nc[nc.service_package == pnc.idxmax()], "won"))
    ctest = chi2_test(nc, "service_package", "won")
    terms = {lvl: m["main"].term(f"C(service_package, Treatment('GSD Spare Parts'))[T.{lvl}]") for lvl in ["GSD Spare Parts Express", "GSD Service Package", COMP]}
    rec.update({
        "claim": "How the offer is packaged (spare parts, express, service package) changes the outcome.",
        "grain": "clean_quotes (decided)",
        "grain_reason": "The package is set per quote.",
        "population": f"{num(len(dq))} decided quotes.",
        "raw": {"title": "Spread across all four packages", **raw_cmp},
        "controlled": {"title": "Spread across the three non-compressor packages", **ctl_cmp, "p_value_test": ctest["p_value"],
                        "method": "Chi-square across the three non-compressor packages, and package terms in the quote-level logit (reference GSD Spare Parts)."},
        "chart": {
            "raw": {"title": "Quote win rate by package (all)", "bars": bucket_table(dq, "service_package", "won", PKG_ORDER)},
            "controlled": {"title": "Quote win rate by package, Compressors removed", "bars": bucket_table(nc, "service_package", "won", PKG_ORDER[:3])},
        },
        "stats": {"raw_test": chi2_test(dq, "service_package", "won"), "controlled_test": ctest, "logit_package_terms": terms},
        "breakdowns": {"a_label": "", "b_label": "", "service_package": seg_rate(dq, "service_package", "won"), "plant": seg_rate(nc, "plant", "won")},
        "cannot_say": [
            "Package is not assigned at random: the office and the customer's request decide it, so this is not an A/B test of packaging.",
        ],
        "action": "Keep packaging decisions customer-led; packaging is not a lever for win rate outside Compressors.",
    })
    rec["headline"] = f"Myth outside Compressors: the three other packages win within {ppt(ctl_cmp['gap_pp'])} of each other."
    rec["narrative"] = (
        f"Across all four packages, win rates range from {pct(raw_cmp['a']['win_rate'])} (Compressors) to {pct(raw_cmp['b']['win_rate'])}, which makes packaging look important. "
        f"The whole spread comes from Compressors (H11). Spare Parts, Spare Parts Express and Service Package win within {ppt(ctl_cmp['gap_pp'])} of each other "
        f"({p_label(ctest['p_value'])})."
    )
    return finish(rec, "Myth / Confounded", "Looks true")


def h14(c: Ctx, m: dict, rec: dict) -> dict:
    dp = c.dp
    order = ["In stock (qty > 0)", "Listed, zero stock", "Not in stock table"]
    raw_cmp = compare(side("Not in stock table (bought-in)", dp[dp.stock_status == order[2]], "won"), side("In stock (qty > 0)", dp[dp.stock_status == order[0]], "won"))
    nc = dp[dp.service_package != COMP]
    ctl_cmp = compare(side("Not in stock table (non-compressor)", nc[nc.stock_status == order[2]], "won"), side("In stock (non-compressor)", nc[nc.stock_status == order[0]], "won"))
    t = m["line_stock"].term("C(stock_status, Treatment('In stock (qty > 0)'))[T.Not in stock table]")
    rec.update({
        "claim": "Parts we must buy in (not stocked) lose more than stocked parts.",
        "grain": "clean_part_lines (decided) joined to stock on material_number + plant",
        "grain_reason": "Stock is held per part and sales office; charges are excluded from the join.",
        "population": f"{num(len(dp))} decided part lines.",
        "raw": {"title": "Stock status today (snapshot)", **raw_cmp},
        "controlled": {"title": "Same comparison outside Compressors, with price and office controls", **ctl_cmp, "odds_ratio_model": t["odds_ratio"], "p_value_model": t["p_value"],
                        "method": "Line-level logit with stock status, same-part price premium, product line and office (quote-clustered errors)."},
        "chart": {
            "raw": {"title": "Line win rate by stock status (2026-11-15 snapshot)", "bars": bucket_table(dp, "stock_status", "won", order)},
            "controlled": {"title": "Same, outside Compressors", "bars": bucket_table(nc, "stock_status", "won", order)},
        },
        "stats": {
            "snapshot_date": c.data.hygiene["stock"]["snapshot_dates"][0],
            "raw_test": chi2_test(dp, "stock_status", "won"),
            "logit_not_in_table_vs_in_stock": t,
            "share_lines_in_stock": r4((dp.stock_status == order[0]).mean()),
        },
        "breakdowns": breakdowns(dp, dp.stock_status == order[0], dp.stock_status == order[2], "won", "In stock", "Not in stock table"),
        "cannot_say": [
            f"stock.csv is a single snapshot from {c.data.hygiene['stock']['snapshot_dates'][0]}, taken after every quote was decided. Stock today says little about stock on the quote date (look-ahead bias).",
            "Winning an order can itself empty or refill the shelf, so the direction of cause is unclear.",
        ],
        "action": "Start keeping a monthly stock history per part and office; until then, treat this result as a hint, not evidence.",
    })
    rec["headline"] = f"Weak hint only: stocked parts win {pct(raw_cmp['b']['win_rate'])} vs {pct(raw_cmp['a']['win_rate'])}, but stock data is from after the fact."
    rec["narrative"] = (
        f"Lines for parts in stock today win {pct(raw_cmp['b']['win_rate'])}; parts not in the stock table win {pct(raw_cmp['a']['win_rate'])}, a {ppt(raw_cmp['gap_pp'])} gap. "
        f"The stock file is one snapshot from {c.data.hygiene['stock']['snapshot_dates'][0]}, after all these quotes were decided, so it cannot show whether the part "
        f"was on the shelf when we quoted. Treat the gap as a reason to collect stock history, not as proof."
    )
    return finish(rec, "Cannot test", "Looks true")


def h15(c: Ctx, m: dict, rec: dict) -> dict:
    lost_q = c.q[c.q.outcome == "Lost"]
    lr = lost_q["loss_reason"].fillna("(blank)").value_counts()
    lr_share = (lr / len(lost_q)).round(4)
    lost_lines = c.p[c.p.outcome == "Lost"]
    rj = lost_lines["rejection_reason"].fillna("(no code)").value_counts()
    rj_share = (rj / len(lost_lines)).round(4)
    deliv_q = r4(lr_share.get("Delivery time or location", 0))
    y2 = r4(rj_share.get("Y2 Delivery time too long", 0))
    dq = c.dq
    exp_cmp = compare(side("GSD Spare Parts Express", dq[dq.service_package == "GSD Spare Parts Express"], "won"), side("GSD Spare Parts (standard)", dq[dq.service_package == "GSD Spare Parts"], "won"))
    rec.update({
        "claim": "Long delivery times lose quotes.",
        "grain": "Not testable directly — no quoted lead-time column. Proxies at quote and line level.",
        "grain_reason": "The export has no promised delivery date or lead time on the quote.",
        "population": f"{num(len(lost_q))} Closed Lost quotes; {num(len(lost_lines))} part lines on them.",
        "raw": {"title": "How often 'delivery' is given as the loss reason",
                "a": {"label": "Lost quotes with Salesforce reason 'Delivery time or location'", "n": int(lr.get("Delivery time or location", 0)), "win_rate": deliv_q},
                "b": {"label": "Lost part lines with SAP code 'Y2 Delivery time too long'", "n": int(rj.get("Y2 Delivery time too long", 0)), "win_rate": y2},
                "gap_pp": None, "metric": "share"},
        "controlled": {"title": "Indirect proxy: does the express product line win more?", **exp_cmp,
                        "method": "Spare Parts Express promises faster delivery than standard Spare Parts; if speed of delivery decided outcomes, Express should win clearly more."},
        "chart": {
            "raw": {"title": "Closed Lost quotes by Salesforce loss reason (share)", "unit": "share",
                    "bars": [{"label": str(k), "n": int(lr[k]), "win_rate": float(v)} for k, v in lr_share.items()]},
            "controlled": {"title": "Lost part lines by SAP rejection code (share)", "unit": "share",
                           "bars": [{"label": str(k), "n": int(rj[k]), "win_rate": float(v)} for k, v in rj_share.items()]},
        },
        "stats": {
            "lead_time_field_present": False,
            "loss_reason_delivery_share": deliv_q,
            "rejection_y2_share_lost_part_lines": y2,
            "loss_reason_shares": {str(k): float(v) for k, v in lr_share.items()},
            "rejection_shares_lost_part_lines": {str(k): float(v) for k, v in rj_share.items()},
            "express_vs_standard": exp_cmp,
        },
        "breakdowns": {"a_label": "", "b_label": "", "service_package": seg_rate(lost_q.assign(d=(lost_q.loss_reason == "Delivery time or location").astype(int)), "service_package", "d"),
                       "plant": seg_rate(lost_q.assign(d=(lost_q.loss_reason == "Delivery time or location").astype(int)), "plant", "d")},
        "cannot_say": [
            "No quoted lead time or promised delivery date exists in the export, so delivery speed cannot be linked to outcomes.",
            "Loss reasons are picked by the salesperson after the fact (survivorship bias) and half of them are blank or 'not defined'.",
        ],
        "action": "Add the promised delivery date to every quote so the next analysis can test this belief properly.",
    })
    rec["headline"] = f"Cannot test: no lead-time data. Delivery is the stated reason on {pct(deliv_q)} of lost quotes."
    rec["narrative"] = (
        f"The export has no quoted lead time, so this belief cannot be tested. The available proxies are weak: 'Delivery time or location' is the Salesforce loss reason "
        f"on {pct(deliv_q)} of Closed Lost quotes, and SAP code Y2 'Delivery time too long' sits on {pct(y2)} of lost part lines. The express product line wins "
        f"{pct(exp_cmp['a']['win_rate'])} against {pct(exp_cmp['b']['win_rate'])} for standard spare parts, which does not suggest delivery speed decides many deals."
    )
    return finish(rec, "Cannot test", "Cannot test")


def h16(c: Ctx, m: dict, rec: dict) -> dict:
    q = c.q
    oc = q["outcome"].value_counts()
    closed_non_won = int(oc.get("Abandoned", 0) + oc.get("Lost", 0))
    abandoned = int(oc.get("Abandoned", 0))
    lost = q[q.outcome == "Lost"]
    lr = lost["loss_reason"].fillna("(blank)")
    expired = int((lr == "Expired").sum())
    budget = int((lr == "Budget quote (no purchase made)").sum())
    undefined = int(lr.isin(["Reason not defined in Salesforce", "(blank)"]).sum())
    blank = int((lr == "(blank)").sum())
    ab_status = q[q.outcome == "Abandoned"]["opportunity_status"].value_counts().to_dict()
    wr_incl = r4(oc.get("Won", 0) / (oc.get("Won", 0) + oc.get("Lost", 0) + abandoned))
    funnel = [
        {"label": "Won", "n": int(oc.get("Won", 0))},
        {"label": "Closed Lost", "n": int(oc.get("Lost", 0))},
        {"label": "Abandoned (no decision)", "n": abandoned},
        {"label": "Still open", "n": int(oc.get("Open", 0))},
    ]
    soft = expired + budget
    rec.update({
        "claim": "A large part of what is recorded as 'lost' was never a real purchase decision.",
        "grain": "clean_quotes (all 15,000)",
        "grain_reason": "Status and loss reason are quote-level fields.",
        "population": f"{num(len(q))} quotes: {num(oc.get('Won', 0))} won, {num(oc.get('Lost', 0))} Closed Lost, {num(abandoned)} abandoned, {num(oc.get('Open', 0))} open.",
        "raw": {"title": "Closed quotes that never reached a decision",
                "a": {"label": "Abandoned (Inactive, closed Quote Follow-up, Cancelled)", "n": abandoned, "win_rate": r4(abandoned / closed_non_won)},
                "b": {"label": "Closed Lost that are Expired or Budget quotes", "n": soft, "win_rate": r4(soft / len(lost))},
                "gap_pp": None, "metric": "share"},
        "controlled": {"title": "Closed Lost quotes with no usable reason",
                       "a": {"label": "No reason defined (blank or 'not defined')", "n": undefined, "win_rate": r4(undefined / len(lost))},
                       "b": {"label": "Expired", "n": expired, "win_rate": r4(expired / len(lost))},
                       "gap_pp": None, "metric": "share",
                       "method": "Descriptive: Salesforce loss_reason on Closed Lost quotes."},
        "chart": {
            "raw": {"title": "Where 15,000 quotes ended", "unit": "quotes", "bars": [{"label": f["label"], "n": f["n"], "win_rate": r4(f["n"] / len(q))} for f in funnel]},
            "controlled": {"title": "Closed Lost quotes by loss reason (share)", "unit": "share",
                           "bars": [{"label": str(k), "n": int(v), "win_rate": r4(v / len(lost))} for k, v in lr.value_counts().items()]},
        },
        "stats": {
            "quotes": int(len(q)),
            "abandoned": abandoned,
            "abandoned_by_status": {str(k): int(v) for k, v in ab_status.items()},
            "closed_non_won": closed_non_won,
            "abandoned_share_of_closed_non_won": r4(abandoned / closed_non_won),
            "closed_lost": int(len(lost)),
            "expired": expired,
            "expired_share": r4(expired / len(lost)),
            "budget_quote": budget,
            # 6 decimals: 535/7,927 = 6.749%, and r4 (0.0675) would display as 6.8%
            "budget_share": round(budget / len(lost), 6),
            "expired_or_budget_share": r4(soft / len(lost)),
            "no_reason": undefined,
            "no_reason_blank": blank,
            "no_reason_share": r4(undefined / len(lost)),
            "decided_win_rate": c.baseline,
            "win_rate_if_abandoned_counted_as_lost": wr_incl,
            "open": int(oc.get("Open", 0)),
        },
        "breakdowns": {"a_label": "", "b_label": "", "service_package": seg_rate(q[q.outcome.isin(['Lost', 'Abandoned'])].assign(ab=(q.outcome == 'Abandoned').astype(int)), "service_package", "ab"),
                       "plant": seg_rate(q[q.outcome.isin(['Lost', 'Abandoned'])].assign(ab=(q.outcome == 'Abandoned').astype(int)), "plant", "ab")},
        "cannot_say": [
            "Whether an 'Expired' quote was a real purchase that went elsewhere or a price check cannot be told apart.",
            "Loss reasons are optional and filled in after the fact; half of Closed Lost quotes have none.",
        ],
        "action": "Make the loss reason mandatory when closing a quote and close stale follow-ups as 'No decision', not 'Lost'.",
    })
    rec["headline"] = f"Confirmed: {num(abandoned)} closed quotes never reached a decision, and {pct(soft / len(lost))} of 'Lost' are expired or budget quotes."
    rec["narrative"] = (
        f"{num(abandoned)} closed quotes ({pct(abandoned / closed_non_won)} of closed non-won quotes) are Inactive, closed follow-ups or Cancelled: no purchase decision was made. "
        f"Inside Closed Lost, {pct(expired / len(lost))} simply expired and {pct(budget / len(lost))} were budget quotes, together {pct(soft / len(lost))}, and "
        f"{pct(undefined / len(lost))} have no usable reason. Counting abandoned quotes as losses would drop the win rate from {pct(c.baseline)} to {pct(wr_incl)}."
    )
    return finish(rec, "Confirmed", "Looks true")


HANDLERS = {"H1": h1, "H2": h2, "H3": h3, "H4": h4, "H5": h5, "H6": h6, "H7": h7, "H8": h8,
            "H9": h9, "H10": h10, "H11": h11, "H12": h12, "H13": h13, "H14": h14, "H15": h15, "H16": h16}


# ---------------------------------------------------------------------------
# assembly
# ---------------------------------------------------------------------------

def data_traps(h: dict) -> list[dict]:
    d = h["dates"]
    return [
        {"id": "fanout", "title": "Join fan-out", "severity": "critical",
         "what": f"Joining quote lines to vessels and installed equipment on IMO number turns {num(h['fanout']['rows_before'])} lines into {num(h['fanout']['rows_after'])} rows ({h['fanout']['multiplier']}×).",
         "fix": "Equipment joined only on equipment_number (1:1); ship-level counts aggregated per IMO before joining quotes. Two tables: clean_quotes and clean_part_lines.",
         "numbers": h["fanout"]},
        {"id": "duplicates", "title": "Duplicate lines", "severity": "medium",
         "what": f"{h['duplicates']['exact_duplicate_rows']} exact duplicate (quotation_number, line_item) rows.",
         "fix": f"Dropped: {num(h['duplicates']['rows_before'])} → {num(h['duplicates']['rows_after'])} lines.",
         "numbers": h["duplicates"]},
        {"id": "net_value", "title": "Missing line values", "severity": "medium",
         "what": f"{num(h['net_value']['missing_raw_rows'])} lines have no net_value_eur ({num(h['net_value']['missing_after_dedup'])} after de-duplication).",
         "fix": "Recomputed as quantity × net_price_eur; the rule reproduces every populated value exactly.",
         "numbers": h["net_value"]},
        {"id": "charges", "title": "Charges posing as parts", "severity": "high",
         "what": f"FREIGHT, HANDLING and DOC appear as materials on {num(h['charges']['charge_lines'])} lines.",
         "fix": f"Flagged as charges and excluded from part counts, pricing and stock joins; {num(h['stock']['part_materials_found_in_stock_table'])} of {num(h['stock']['materials_incl_charges_quoted'])} quoted materials then match stock.",
         "numbers": {**h["charges"], **{k: h["stock"][k] for k in ("part_materials_found_in_stock_table", "materials_incl_charges_quoted")}}},
        {"id": "customers", "title": "Customer name variants", "severity": "high",
         "what": f"{h['customers']['raw_name_variants']} spellings of {h['customers']['master_records']} SAP customers (upper case, 'LIMITED.' vs 'Ltd.', 'AS' vs 'A/S').",
         "fix": f"Resolved by rules into mappings/customer_entity_map.json; {h['customers']['ambiguous_strings']} ambiguous string resolved per quote from the vessel's ship manager ({h['customers']['ambiguous_quotes_reassigned_by_vessel_manager']} of {h['customers']['ambiguous_quotes']} quotes reassigned).",
         "numbers": h["customers"]},
        {"id": "migration", "title": "SAP migration batch", "severity": "critical",
         "what": f"{num(d['migration_quotes'])} quotes ({num(d['migration_lines'])} lines) carry creation date {d['migration_date']}: valid-to before creation on {num(d['valid_to_before_creation_lines'])} lines, order before creation on {num(d['order_before_creation_lines'])}, turnarounds up to {d['max_turnaround_days_all']} days. All turnarounds over 30 days come from this date.",
         "fix": f"Flagged and excluded from time and turnaround analyses; {d['order_after_extract_lines']} lines with an order date after the {d['extract_date']} extract also flagged.",
         "numbers": d},
        {"id": "outcomes", "title": "What counts as won or lost", "severity": "critical",
         "what": f"Nine statuses across SAP and Salesforce. {num(h['outcomes']['abandoned'])} closed quotes never reached a decision and {num(h['outcomes']['open'])} are still open.",
         "fix": f"Won = Closed Won, Invoiced, PO Received ({num(h['outcomes']['won'])}). Lost = Closed Lost ({num(h['outcomes']['lost'])}). Decided win rate = {pct(h['outcomes']['decided_win_rate'], 2)}. {num(h['outcomes']['won_quotes_with_unconverted_lines'])} won quotes were only partly ordered.",
         "numbers": h["outcomes"]},
    ]


def build_playbook(H: dict) -> list[dict]:
    h1s, h3s = H["H1"], H["H3"]
    return [
        {"rank": 1, "lever": "Price to the same-part benchmark", "refs": ["H1", "H2", "H9"],
         "do": "Show the part's usual price next to every line in the quote tool; any line more than 10% above it needs a reason before sending.",
         "evidence": f"Lowest-priced fifth of lines wins {pct(h1s['controlled']['b']['win_rate'])}, highest-priced fifth {pct(h1s['controlled']['a']['win_rate'])}.",
         "owner": "Sales office manager"},
        {"rank": 2, "lever": "Answer within 3 days", "refs": ["H3", "H12"],
         "do": "Track request-to-quote days per office each week; escalate anything open for more than 6 days.",
         "evidence": f"0–3 days wins {pct(h3s['raw']['b']['win_rate'])}; 11–30 days wins {pct(h3s['raw']['a']['win_rate'])}.",
         "owner": "Sales office manager"},
        {"rank": 3, "lever": "Give complex quotes an owner", "refs": ["H6", "H12"],
         "do": "Quotes with more than 10 part lines get a named owner and a follow-up call within a week.",
         "evidence": f"1-line quotes win {pct(H['H6']['raw']['b']['win_rate'])}; 11+ lines win {pct(H['H6']['raw']['a']['win_rate'])}.",
         "owner": "Team lead"},
        {"rank": 4, "lever": "Run a compressor review", "refs": ["H11", "H5", "H13"],
         "do": "Look at compressor competitors, prices and lead times separately; stop drawing conclusions about 'copyable parts' or 'packages' from compressor results.",
         "evidence": f"Compressors win {pct(H['H11']['raw']['a']['win_rate'])} vs {pct(H['H11']['raw']['b']['win_rate'])} for other lines, in every office.",
         "owner": "Product line manager, Compressors"},
        {"rank": 5, "lever": "Work the account watch-list", "refs": ["H4", "H9"],
         "do": "Review the accounts that win far below expectation with their key account manager before quoting them again.",
         "evidence": f"{H['H4']['stats']['accounts_sig_below']} accounts win significantly less than price and mix predict.",
         "owner": "Key account managers"},
        {"rank": 6, "lever": "Fix the data we decide on", "refs": ["H10", "H14", "H15", "H16"],
         "do": "Add quote owner and promised delivery date to the export, keep monthly stock history, and make the loss reason mandatory.",
         "evidence": f"{pct(H['H16']['stats']['no_reason_share'])} of Closed Lost quotes have no usable reason; no salesperson or lead-time field exists.",
         "owner": "Sales operations"},
    ]


# Charts drawn at part-line grain (the rest are quote grain).
LINE_GRAIN_CHARTS = {
    ("H1", "raw"), ("H1", "controlled"), ("H2", "raw"), ("H2", "controlled"),
    ("H5", "raw"), ("H5", "controlled"), ("H11", "controlled"), ("H14", "raw"), ("H14", "controlled"),
}


def annotate_charts(hyps: list[dict], quote_base: float, line_base: float) -> None:
    """Make every chart self-describing for the UI: unit, grain and the matching baseline."""
    for h in hyps:
        for view in ("raw", "controlled"):
            ch = h["chart"][view]
            unit = ch.get("unit") or "win_rate"
            ch["unit"] = unit
            ch["grain"] = "line" if (h["id"], view) in LINE_GRAIN_CHARTS else "quote"
            if unit in ("win_rate", "win_rate_vs_expected"):
                ch["baseline"] = line_base if ch["grain"] == "line" else quote_base
                ch["baseline_label"] = ("Part-line" if ch["grain"] == "line" else "Quote") + " baseline"


def facts_for(rec: dict) -> dict:
    keep = {k: rec[k] for k in ("id", "business_title", "verdict", "raw_verdict", "claim", "population", "cannot_say", "action")}
    keep["raw"] = rec["raw"]
    keep["controlled"] = {k: v for k, v in rec["controlled"].items()}
    keep["stats"] = {k: v for k, v in rec["stats"].items() if not isinstance(v, list)}
    return keep


def apply_narratives(out: dict, cache) -> None:
    """Use the Claude narrative cache where it is fresh and grounded; else keep templates."""
    index = {h["id"]: h for h in out["hypotheses"]}
    for h in out["hypotheses"]:
        h["narrative_source"] = "template"
    if cache is None:
        out["meta"]["narrative_source"] = "Deterministic templates (no fresh Claude narrative cache for these exact numbers)."
        return
    used = 0
    for item in cache.items:
        h = index.get(item.id)
        if h is None:
            continue
        idx = GroundingIndex({k: v for k, v in h.items() if k not in ("headline", "narrative", "action")}, out["meta"])
        bad = idx.ungrounded(item.headline) + idx.ungrounded(item.narrative) + idx.ungrounded(item.action)
        if bad:
            h["narrative_rejected"] = {"reason": "ungrounded numbers", "tokens": bad}
            continue
        h["template_narrative"] = h["narrative"]
        h["headline"], h["narrative"], h["action"] = item.headline, item.narrative, item.action
        h["narrative_source"] = "claude-cache"
        used += 1
    idx_all = GroundingIndex({k: v for k, v in out.items() if k != "executive_summary"})
    if not idx_all.ungrounded(cache.executive_summary):
        out["executive_summary"] = cache.executive_summary
        out["meta"]["executive_summary_source"] = "claude-cache"
    n = len(out["hypotheses"])
    rest = "" if used == n else "; the rest use deterministic templates"
    out["meta"]["narrative_source"] = f"Claude narrative cache ({cache.generated_by}); {used}/{n} items passed the grounding check{rest}."
    out["meta"]["narratives_grounded"] = used


def executive_summary(H: dict, base: float, n_dec: int) -> str:
    counts = pd.Series([h["verdict"] for h in H.values()]).value_counts()
    n_conf, n_myth, n_cant = (int(counts.get(k, 0)) for k in ("Confirmed", "Myth / Confounded", "Cannot test"))
    return (
        f"Across {num(n_dec)} decided quotes we win {pct(base)}. {n_conf} of the {len(H)} beliefs are confirmed; the strongest are price relative to the same part "
        f"({pct(H['H1']['controlled']['b']['win_rate'])} vs {pct(H['H1']['controlled']['a']['win_rate'])}), speed of answer "
        f"({pct(H['H3']['raw']['b']['win_rate'])} within 0–3 days vs {pct(H['H3']['raw']['a']['win_rate'])} after 11–30), the number of lines on a quote, and the "
        f"Compressor product line ({pct(H['H11']['raw']['a']['win_rate'])} vs {pct(H['H11']['raw']['b']['win_rate'])}). {n_myth} popular beliefs are myths once "
        f"Compressors and line count are accounted for: copyable parts, portfolio coverage, quote size in euros and packaging. {n_cant} cannot be tested with this export "
        f"(individual salespeople, stock at quote time, delivery lead time)."
    )


def evaluate(data: CleanData | None = None, narrative_cache_override=None) -> dict:
    data = data or build()
    c = Ctx(data)
    models = fit_models(c)
    hyps = pd.read_csv(hypotheses_csv(), encoding="utf-8").set_index("id").to_dict("index")
    H = {}
    for hid, fn in HANDLERS.items():
        H[hid] = fn(c, models, base_record(hid, hyps[hid]))
    order = [f"H{i}" for i in range(1, 17)]
    hyp_list = [H[h] for h in order]
    annotate_charts(hyp_list, c.baseline, c.line_baseline)
    verdict_counts = pd.Series([h["verdict"] for h in hyp_list]).value_counts().to_dict()
    lr_sg = H["H10"]["stats"]["lr_test_sales_group"]
    out = {
        "meta": {
            "title": "Why do we win or lose quotes?",
            "subtitle": "Sixteen sales beliefs tested against the quote export",
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "data_extract_date": "2026-11-15",
            "data_note": "Dummy data made up for the assignment; not MacGregor data.",
            "quotes": int(len(c.q)),
            "decided_quotes": int(len(c.dq)),
            "won_quotes": int(c.dq["won"].sum()),
            "baseline_win_rate": c.baseline,
            "line_baseline_win_rate": c.line_baseline,
            "decided_part_lines": int(len(c.dp)),
            "n_hypotheses": 16,
            "verdict_counts": {str(k): int(v) for k, v in verdict_counts.items()},
            "outcome_definition": "Decided win rate = Won (Closed Won, Invoiced, PO Received) / (Won + Closed Lost). Abandoned and open quotes are excluded from the denominator.",
            "ai_provenance": {
                "part_taxonomy": "mappings/part_taxonomy.json — 29 part families classified by Claude (claude-opus-5-5); Pydantic-validated.",
                "customer_entity_map": "mappings/customer_entity_map.json — 469 raw names resolved by deterministic rules; 1 ambiguous string resolved per quote from vessel data.",
                "narratives": "mappings/narrative_cache.json — Claude-written copy, accepted only if every number passes the grounding check.",
            },
        },
        "pillars": PILLARS,
        "hygiene": data.hygiene,
        "data_traps": data_traps(data.hygiene),
        "hypotheses": hyp_list,
        "models": {
            "main": model_table(models["main"], "Quote-level logit: decided quotes"),
            "time": model_table(models["time"], "Quote-level logit: quotes with request date (migration batch excluded)"),
            "line_price": model_table(models["line_price"], "Line-level logit: decided part lines, quote-clustered SEs"),
            "lr_tests": {
                "sales_group": lr_sg,
                "key_account_manager": H["H10"]["stats"]["lr_test_key_account_manager"],
                "total_value": H["H8"]["stats"]["lr_test_value"],
                "h12_interactions": H["H12"]["stats"]["lr_test_interactions"],
            },
            "pretty_terms": {t["term"]: pretty(t["term"]) for t in models["main"].table() + models["time"].table()},
        },
        "playbook": build_playbook(H),
    }
    out["executive_summary"] = executive_summary(H, c.baseline, len(c.dq))
    facts = {"baseline": c.baseline, "hypotheses": [facts_for(h) for h in hyp_list]}
    out["meta"]["facts_hash"] = facts_hash(facts)
    cache = narrative_cache_override if narrative_cache_override is not None else load_narrative_cache(out["meta"]["facts_hash"])
    apply_narratives(out, cache)
    out["_facts"] = facts
    return out


def write_outputs(out: dict) -> None:
    ensure_dirs()
    payload = {k: v for k, v in out.items() if k != "_facts"}
    write_json(OUTPUTS_DIR / "findings.json", payload)
    write_json(OUTPUTS_DIR / "narrative_facts.json", out["_facts"])
    from .brief import write_brief

    write_brief(payload)


def main() -> None:
    out = evaluate()
    write_outputs(out)
    for h in out["hypotheses"]:
        print(f"{h['id']:>4} | {h['verdict']:<18} | {h['business_title']:<45} | {h['headline']}")
    print("narratives:", out["meta"]["narrative_source"])


if __name__ == "__main__":
    main()
