"""The AI narrative layer may only say numbers that the statistics produced."""
from __future__ import annotations

import copy

import pytest

from src.ai_enrichment import NARRATIVE_CACHE_PATH, facts_hash, load_narrative_cache, read_json
from src.evaluate_hypotheses import apply_narratives
from src.grounding import GroundingIndex, extract_numbers
from src.schemas import NarrativeCache, NarrativeItem


# --- the parser ---------------------------------------------------------------

def test_number_parser_formats():
    toks = {t: v for t, v, _ in extract_numbers("€23,289 vs €572; 44.4% in 0–3 days; p = 0.62")}
    assert toks == {"23,289": 23289.0, "572": 572.0, "44.4": 44.4, "0": 0.0, "3": 3.0, "0.62": 0.62}


def test_parser_skips_codes_and_refs():
    # H1, Q5, Y2, M07, DN50, MK2 are identifiers, not claims
    assert extract_numbers("H1 Q5 Y2 M07-A DN50 MK2") == []


def test_grounding_matches_rates_gaps_and_precision():
    idx = GroundingIndex({"rate": 0.4442, "gap_pp": -19.35, "p": 0.622, "label": "0–3 days"})
    assert idx.ungrounded("44.4% vs a gap of 19.4 pp (p = 0.62) in 0–3 days") == []
    assert idx.ungrounded("44.5%") == ["44.5"]       # wrong rounding is rejected
    assert idx.ungrounded("roughly 44%") == []         # coarser precision of a real value is allowed
    assert idx.ungrounded("roughly 45%") == ["45"]     # but it must round correctly
    assert idx.ungrounded("99.9% of quotes") == ["99.9"]


def test_grounding_checks_dates():
    idx = GroundingIndex({"note": "snapshot 2026-11-15"})
    assert idx.ungrounded("taken on 2026-11-15") == []
    assert idx.ungrounded("taken on 2026-11-16") == ["2026-11-16"]


# --- the shipped copy ------------------------------------------------------------

def test_every_shipped_narrative_is_grounded(findings):
    for h in findings["hypotheses"]:
        idx = GroundingIndex({k: v for k, v in h.items() if k not in ("headline", "narrative", "action", "template_narrative")}, findings["meta"])
        for field in ("headline", "narrative", "action"):
            assert idx.ungrounded(h[field]) == [], f"{h['id']} {field}: {h[field]}"


def test_executive_summary_is_grounded(findings):
    idx = GroundingIndex({k: v for k, v in findings.items() if k != "executive_summary"})
    assert idx.ungrounded(findings["executive_summary"]) == []


def test_template_narratives_are_grounded(result):
    """The deterministic fallback copy must pass the same check."""
    for h in result["hypotheses"]:
        text = h.get("template_narrative", h["narrative"])
        idx = GroundingIndex({k: v for k, v in h.items() if k not in ("headline", "narrative", "action", "template_narrative")}, result["meta"])
        assert idx.ungrounded(text) == [], f"{h['id']} template: {text}"


# --- the cache contract ---------------------------------------------------------

def test_committed_cache_is_valid_and_complete():
    cache = NarrativeCache.model_validate(read_json(NARRATIVE_CACHE_PATH))
    assert [i.id for i in cache.items] == [f"H{i}" for i in range(1, 17)]


def test_committed_cache_matches_current_facts(result):
    cache = NarrativeCache.model_validate(read_json(NARRATIVE_CACHE_PATH))
    assert cache.facts_hash == facts_hash(result["_facts"]), (
        "Statistics changed since the narratives were written: run `python run_pipeline.py --refresh-ai` "
        "(needs ANTHROPIC_API_KEY); until then the report falls back to templates."
    )
    assert result["meta"]["narratives_grounded"] == 16


def test_stale_cache_is_ignored():
    assert load_narrative_cache("0000000000000000") is None


@pytest.fixture()
def fresh_payload(result):
    out = copy.deepcopy({k: v for k, v in result.items() if k != "_facts"})
    for h in out["hypotheses"]:  # start from template copy, as evaluate() does
        h["narrative"] = h.get("template_narrative", h["narrative"])
    return out


def test_hallucinated_number_is_rejected(fresh_payload):
    h1 = next(h for h in fresh_payload["hypotheses"] if h["id"] == "H1")
    template = h1["narrative"]
    bad = NarrativeCache(
        version="test", generated_by="test", facts_hash="x",
        executive_summary="We win 97.31% of quotes.",
        items=[NarrativeItem(id="H1", headline="Price wins 61.27% of deals.", narrative="Invented.", action="Cut prices by 17.35%.")],
    )
    apply_narratives(fresh_payload, bad)
    assert h1["narrative_source"] == "template"
    assert h1["narrative"] == template
    assert set(h1["narrative_rejected"]["tokens"]) == {"61.27", "17.35"}
    assert "97.31" not in fresh_payload["executive_summary"]


def test_grounded_copy_is_accepted(fresh_payload):
    h1 = next(h for h in fresh_payload["hypotheses"] if h["id"] == "H1")
    good = NarrativeCache(
        version="test", generated_by="test", facts_hash="x",
        executive_summary="We win 40.2% of 13,262 decided quotes.",
        items=[NarrativeItem(id="H1", headline="44.4% vs 25.1%.", narrative="The lowest-priced fifth wins 44.4%.", action="Check prices.")],
    )
    apply_narratives(fresh_payload, good)
    assert h1["narrative_source"] == "claude-cache"
    assert fresh_payload["executive_summary"] == "We win 40.2% of 13,262 decided quotes."
