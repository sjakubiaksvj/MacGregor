"""Render outputs/CORRELATIONS_BRIEF.md from findings.json (analyst-facing)."""
from __future__ import annotations

from .paths import OUTPUTS_DIR
from .stats_utils import p_label


def _pct(x, d=1):
    return "—" if x is None else f"{x * 100:.{d}f}%"


def _pp(x):
    return "—" if x is None else f"{x:+.1f} pp"


def _or(t):
    if not t:
        return "—"
    return f"{t['odds_ratio']:.3f} [{t['or_ci_low']:.3f}–{t['or_ci_high']:.3f}]"


def _bars(bars, unit=None) -> list[str]:
    rows = ["| Bucket | n | Rate |", "|---|---:|---:|"]
    for b in bars:
        rate = b.get("win_rate")
        if rate is None and b.get("odds_ratio") is not None:
            rows.append(f"| {b['label']} | {b.get('n') or '—'} | OR {b['odds_ratio']:.3f} |")
        else:
            rows.append(f"| {b['label']} | {b.get('n', 0):,} | {_pct(rate)} |")
    return rows


def write_brief(f: dict) -> str:
    m, h = f["meta"], f["hygiene"]
    L: list[str] = []
    L += [
        "# Correlations Brief — Why do we win or lose quotes?",
        "",
        f"_Generated {m['generated_at']} from `outputs/findings.json`. Dummy data (extract dated {m['data_extract_date']})._",
        "",
        "## 1. Baseline and definitions",
        "",
        f"- Quotes: **{m['quotes']:,}**; decided (Won + Closed Lost): **{m['decided_quotes']:,}**; won: **{m['won_quotes']:,}**.",
        f"- Decided quote win rate: **{_pct(m['baseline_win_rate'], 2)}**. Decided part-line win rate: **{_pct(m['line_baseline_win_rate'], 2)}** ({m['decided_part_lines']:,} lines).",
        f"- {m['outcome_definition']}",
        "- Grains: `clean_quotes` (one row per quotation_number) and `clean_part_lines` (deduplicated part lines, charges removed). No flat table.",
        "",
        "## 2. Data hygiene (outcome definition, join fan-out and five more traps)",
        "",
        "| Trap | What we found | What we did |",
        "|---|---|---|",
    ]
    for t in f["data_traps"]:
        L.append(f"| {t['title']} | {t['what']} | {t['fix']} |")
    L += ["", "## 3. Verdicts at a glance", "", "| Ref | Business title | Simple pivot | Verdict | Key comparison | Effect | p |", "|---|---|---|---|---|---:|---|"]
    for x in f["hypotheses"]:
        c = x["controlled"]
        a, b = c.get("a", {}), c.get("b", {})
        comp = f"{a.get('label', '')}: {_pct(a.get('win_rate'))} vs {b.get('label', '')}: {_pct(b.get('win_rate'))}"
        # "is not None", not "or": a p-value of 0.0 is a real (very strong) result, not a missing one
        p = next((c[k] for k in ("p_value", "p_value_model", "p_value_test", "p_value_interaction") if c.get(k) is not None), None)
        L.append(f"| {x['id']} | {x['business_title']} | {x['raw_verdict']} | **{x['verdict']}** | {comp} | {_pp(c.get('gap_pp'))} | {p_label(p) if p is not None else '—'} |")
    L += ["", "## 4. Belief by belief", ""]
    for x in f["hypotheses"]:
        r, c, s = x["raw"], x["controlled"], x["stats"]
        L += [
            f"### {x['id']} · {x['business_title']} — {x['verdict']}",
            "",
            f"*Belief:* {x['belief']}. *Claim tested:* {x['claim']}",
            "",
            f"*Grain:* {x['grain']}. {x['grain_reason']} *Population:* {x['population']}",
            "",
            f"**Naive sales view — {r['title']}:** {r['a']['label']} {_pct(r['a']['win_rate'])} (n={r['a']['n']:,}) vs {r['b']['label']} {_pct(r['b']['win_rate'])} (n={r['b']['n']:,})"
            + (f"; gap {_pp(r.get('gap_pp'))}, {p_label(r.get('p_value'))}." if r.get("p_value") is not None else "."),
            "",
            f"**Like-for-like — {c['title']}:** {c['a']['label']} {_pct(c['a']['win_rate'])} (n={c['a']['n']:,}) vs {c['b']['label']} {_pct(c['b']['win_rate'])} (n={c['b']['n']:,})"
            + (f"; gap {_pp(c.get('gap_pp'))}." if c.get("gap_pp") is not None else "."),
            f"Method: {c.get('method', '')}",
            "",
        ]
        bars = x["chart"]["controlled"]["bars"] if len(x["chart"]["controlled"]["bars"]) <= 10 else x["chart"]["raw"]["bars"][:10]
        L += _bars(bars) + [""]
        model_terms = {k: v for k, v in s.items() if isinstance(v, dict) and "odds_ratio" in v}
        if model_terms:
            L += ["| Model term | Odds ratio [95% CI] | p |", "|---|---:|---|"]
            for k, v in model_terms.items():
                L.append(f"| {k} | {_or(v)} | {p_label(v['p_value'])} |")
            L.append("")
        L += ["*What the data cannot say:* " + " ".join(x["cannot_say"]), "", f"*Action:* {x['action']}", ""]
    mm = f["models"]
    L += ["## 5. Multivariate logistic regression (quote level)", "", f"`{mm['main']['formula']}` — n = {mm['main']['n']:,}, pseudo-R² = {mm['main']['pseudo_r2']:.4f}", "",
          "| Term | Odds ratio [95% CI] | p |", "|---|---:|---|"]
    for t in mm["main"]["terms"]:
        L.append(f"| {mm['pretty_terms'].get(t['term'], t['term'])} | {_or(t)} | {p_label(t['p_value'])} |")
    L += ["", f"Turnaround model (n = {mm['time']['n']:,}): " + "; ".join(
        f"{mm['pretty_terms'].get(t['term'], t['term'])} OR {t['odds_ratio']:.3f} ({p_label(t['p_value'])})" for t in mm["time"]["terms"] if not t["term"].startswith("C(")), ""]
    L += ["### Likelihood-ratio tests", "", "| Test | LR | df | p |", "|---|---:|---:|---|"]
    for k, v in mm["lr_tests"].items():
        L.append(f"| {k} | {v['lr_stat']} | {v['dof']} | {p_label(v['p_value'])} |")
    L += ["", "## 6. Confounders that explain the myths", "",
          "- **GSD Compressors** is the single biggest confounder: it explains the 'uncompetitive part categories' (H5), the 'portfolio coverage' gap (H7: every 3-equipment-type ship carries an air compressor) and the packaging spread (H13).",
          "- **Line count** explains the 'large quotes lose' belief (H8): value has no effect once the number of part lines is in the model.",
          "- **Account type and price** overlap: unclassified customers are quoted above the same-part median (H1/H9), so part of the tier gap is a price gap.",
          "",
          "## 7. What the data cannot say (overall)", "",
          "- No competitor prices, no competitor identity, no quoted lead time, no salesperson ID.",
          "- Stock is a single snapshot taken after every quote was decided (look-ahead bias).",
          "- Loss reasons are chosen after the fact by the salesperson and are blank or undefined for about half of Closed Lost quotes.",
          "- All results are associations in observational data; none is a controlled experiment.",
          ""]
    text = "\n".join(L)
    with open(OUTPUTS_DIR / "CORRELATIONS_BRIEF.md", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return text
