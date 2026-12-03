"""Grounding check: every number written in narrative copy must exist in the data.

A narrative passes when each numeric token it contains can be traced to a
value in the findings block it describes (numeric leaves, or numbers that
appear inside label strings such as ``"0–3 days"``). Percentages are matched
against rates (0.4442 → "44.4%"), gaps are matched by absolute value, and the
precision written in the text is the precision used for the comparison.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

NARRATIVE_KEYS = {"headline", "narrative", "action", "executive_summary", "narrative_source", "summary_text"}
# Thresholds that are part of the statistical vocabulary, not data claims.
CONSTANTS = {0.0001, 0.001, 0.01, 0.05}

_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# A number not glued to a preceding letter/digit (skips H1, Q5, Y2, M07, DN50, MK2).
_NUM = re.compile(r"(?<![A-Za-z0-9_.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?")


def _walk(obj, numbers: list[float], strings: list[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in NARRATIVE_KEYS:
                continue
            _walk(v, numbers, strings)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _walk(v, numbers, strings)
    elif isinstance(obj, bool):
        return
    elif isinstance(obj, (int, float)):
        numbers.append(float(obj))
    elif isinstance(obj, str):
        strings.append(obj)


def extract_numbers(text: str) -> list[tuple[str, float, int]]:
    """Return (token, value, decimals) for each number in ``text``."""
    out = []
    for m in _NUM.finditer(text):
        whole, frac = m.group(1), m.group(2)
        token = m.group(0)
        value = float(whole.replace(",", "") + ("." + frac if frac else ""))
        out.append((token, value, len(frac) if frac else 0))
    return out


class GroundingIndex:
    def __init__(self, *sources) -> None:
        nums: list[float] = []
        strs: list[str] = []
        for s in sources:
            _walk(s, nums, strs)
        self.dates = {d for s in strs for d in _DATE.findall(s)}
        label_nums = [v for s in strs for _, v, _ in extract_numbers(_DATE.sub(" ", s))]
        self.values = nums
        self.label_values = set(label_nums)

    def supports(self, value: float, decimals: int) -> bool:
        if value in CONSTANTS:
            return True
        if decimals == 0 and value in self.label_values:
            return True
        if value in self.label_values:
            return True
        for v in self.values:
            for cand in (v, abs(v), v * 100, abs(v) * 100):
                if round(cand, decimals) == value:
                    return True
            # percent formatting rounds the binary value of v itself (0.0675 -> "6.7%"),
            # which can differ from round(v * 100) at a half-way digit.
            if float(f"{abs(v):.{decimals}%}".rstrip("%")) == value:
                return True
        return False

    def ungrounded(self, text: str) -> list[str]:
        missing = [d for d in _DATE.findall(text) if d not in self.dates]
        for token, value, dec in extract_numbers(_DATE.sub(" ", text)):
            if not self.supports(value, dec):
                missing.append(token)
        return missing


def check_texts(texts: Iterable[str], *sources) -> list[str]:
    idx = GroundingIndex(*sources)
    bad: list[str] = []
    for t in texts:
        bad += idx.ungrounded(t)
    return bad
