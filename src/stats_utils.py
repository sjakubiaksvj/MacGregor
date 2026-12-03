"""Small, well-tested statistical helpers shared by the hypothesis engine."""
from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

warnings.filterwarnings("ignore", category=FutureWarning)


def r4(x) -> float | None:
    """Round to 4 decimals and convert numpy scalars to float; None for NaN."""
    if x is None:
        return None
    try:
        xf = float(x)
    except (TypeError, ValueError):
        return None
    if math.isnan(xf) or math.isinf(xf):
        return None
    return round(xf, 4)


def r2(x) -> float | None:
    v = r4(x)
    return None if v is None else round(v, 2)


def pval(p) -> float | None:
    """p-values keep more precision so tiny values do not collapse to 0."""
    if p is None:
        return None
    p = float(p)
    if math.isnan(p):
        return None
    return float(f"{p:.3g}")


def p_label(p: float | None) -> str:
    if p is None:
        return "n/a"
    if p < 0.0001:
        return "p < 0.0001"
    if p < 0.001:
        return f"p = {p:.4f}"
    return f"p = {p:.3f}" if p < 0.1 else f"p = {p:.2f}"


def bucket_table(df: pd.DataFrame, by: str, outcome: str, order: list | None = None) -> list[dict]:
    """Win rate and n per bucket, in display order."""
    g = df.groupby(by, observed=True)[outcome].agg(["size", "sum", "mean"])
    if order is not None:
        g = g.reindex([o for o in order if o in g.index])
    return [
        {"label": str(idx), "n": int(row["size"]), "wins": int(row["sum"]), "win_rate": r4(row["mean"])}
        for idx, row in g.iterrows()
    ]


def chi2_test(df: pd.DataFrame, by: str, outcome: str) -> dict:
    ct = pd.crosstab(df[by], df[outcome])
    if ct.shape[0] < 2 or ct.shape[1] < 2:
        return {"test": "chi-square", "chi2": None, "dof": None, "p_value": None}
    chi2, p, dof, _ = stats.chi2_contingency(ct)
    n = ct.values.sum()
    cramers_v = math.sqrt(chi2 / (n * (min(ct.shape) - 1)))
    return {"test": "chi-square", "chi2": r2(chi2), "dof": int(dof), "p_value": pval(p), "cramers_v": r4(cramers_v)}


def two_prop(a_wins: int, a_n: int, b_wins: int, b_n: int) -> dict:
    """Two-proportion z-test (a vs b) with gap in percentage points."""
    pa, pb = a_wins / a_n, b_wins / b_n
    pool = (a_wins + b_wins) / (a_n + b_n)
    se = math.sqrt(pool * (1 - pool) * (1 / a_n + 1 / b_n))
    z = (pa - pb) / se if se > 0 else float("nan")
    p = 2 * stats.norm.sf(abs(z))
    return {"test": "two-proportion z", "gap_pp": r2((pa - pb) * 100), "z": r2(z), "p_value": pval(p)}


def spearman(x: pd.Series, y: pd.Series) -> dict:
    m = x.notna() & y.notna()
    rho, p = stats.spearmanr(x[m], y[m])
    return {"test": "Spearman", "rho": r4(rho), "p_value": pval(p), "n": int(m.sum())}


def _safe_exp(x: float) -> float | None:
    """exp() that returns None instead of overflowing (unstable, near-separated terms)."""
    try:
        return math.exp(float(x))
    except OverflowError:
        return None


@dataclass
class LogitResult:
    formula: str
    n: int
    llf: float
    params: pd.Series
    pvalues: pd.Series
    conf_int: pd.DataFrame
    pseudo_r2: float
    result: object

    def term(self, name: str) -> dict:
        if name not in self.params.index:
            raise KeyError(f"{name} not in model; available: {list(self.params.index)}")
        b = float(self.params[name])
        lo, hi = self.conf_int.loc[name]
        return {
            "term": name,
            "coef": r4(b),
            "odds_ratio": r4(_safe_exp(b)),
            "or_ci_low": r4(_safe_exp(lo)),
            "or_ci_high": r4(_safe_exp(hi)),
            "p_value": pval(self.pvalues[name]),
        }

    def table(self) -> list[dict]:
        return [self.term(t) for t in self.params.index if t != "Intercept"]


def fit_logit(formula: str, data: pd.DataFrame, cluster: str | None = None) -> LogitResult:
    """Logistic regression; cluster-robust SEs when lines are nested in quotes."""
    model = smf.logit(formula, data=data)
    if cluster:
        groups = pd.factorize(data.loc[model.data.row_labels, cluster])[0]
        res = model.fit(disp=False, maxiter=200, cov_type="cluster", cov_kwds={"groups": groups})
    else:
        res = model.fit(disp=False, maxiter=200)
    return LogitResult(
        formula=formula,
        n=int(res.nobs),
        llf=float(res.llf),
        params=res.params,
        pvalues=res.pvalues,
        conf_int=res.conf_int(),
        pseudo_r2=float(res.prsquared),
        result=res,
    )


def adjusted_rate(res: LogitResult, data: pd.DataFrame, overrides: dict) -> float:
    """Average predicted win probability if every row had ``overrides`` (g-computation).

    All other covariates keep their observed values, so the result is the
    model's answer to "what if only this factor changed?".
    """
    d = data.copy()
    for k, v in overrides.items():
        d[k] = v
    return float(np.asarray(res.result.predict(d)).mean())


def adjusted_compare(res: LogitResult, data: pd.DataFrame, a_label: str, a_over: dict, b_label: str, b_over: dict, p_value,
                     *, a_n: int, b_n: int) -> dict:
    """Like-for-like rates. ``n`` on each side is the real number of quotes in that group;
    ``model_n`` is how many quotes the estimate averages over (all of them)."""
    a = adjusted_rate(res, data, a_over)
    b = adjusted_rate(res, data, b_over)
    n = int(res.n)
    return {
        "a": {"label": a_label, "n": int(a_n), "win_rate": r4(a), "adjusted": True},
        "b": {"label": b_label, "n": int(b_n), "win_rate": r4(b), "adjusted": True},
        "gap_pp": r2((a - b) * 100),
        "p_value": pval(p_value),
        "adjusted": True,
        "model_n": n,
    }


def lr_test(restricted: LogitResult, full: LogitResult) -> dict:
    """Likelihood-ratio test for nested logits fitted on the same rows."""
    if restricted.n != full.n:
        raise ValueError("LR test needs both models on identical rows")
    stat = 2 * (full.llf - restricted.llf)
    dof = len(full.params) - len(restricted.params)
    p = 1 - stats.chi2.cdf(stat, dof)
    return {"test": "likelihood ratio", "lr_stat": r2(stat), "dof": int(dof), "p_value": pval(p)}


def account_residuals(df: pd.DataFrame, expected: pd.Series, id_col: str, outcome: str, min_n: int) -> pd.DataFrame:
    """Observed vs model-expected wins per account, with a z-score."""
    d = df.assign(_exp=expected, _var=expected * (1 - expected))
    g = d.groupby(id_col).agg(n=(outcome, "size"), wins=(outcome, "sum"), exp=("_exp", "sum"), var=("_var", "sum"))
    g = g[g["n"] >= min_n].copy()
    g["win_rate"] = g["wins"] / g["n"]
    g["expected_rate"] = g["exp"] / g["n"]
    g["z"] = (g["wins"] - g["exp"]) / np.sqrt(g["var"])
    return g.sort_values("z")


def add_const_safe(x):
    return sm.add_constant(x, has_constant="add")
