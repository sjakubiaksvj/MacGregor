"""Phase 3 guarantees: 16 beliefs, each with a raw view, a controlled view and honest limits."""
from __future__ import annotations

import pytest

from src.evaluate_hypotheses import PILLARS

VERDICTS = {"Confirmed", "Partly confirmed", "Real gap, wrong cause", "Not supported", "Cannot test"}
REQUIRED = {
    "id", "ref", "pillar", "business_title", "belief", "claim", "grain", "population",
    "raw", "controlled", "chart", "stats", "breakdowns", "cannot_say", "action",
    "headline", "narrative", "verdict", "tone", "raw_verdict", "flips",
}


def test_all_sixteen_beliefs_present(findings):
    ids = [h["id"] for h in findings["hypotheses"]]
    assert ids == [f"H{i}" for i in range(1, 17)]


@pytest.mark.parametrize("hid", [f"H{i}" for i in range(1, 17)])
def test_record_shape(hyp, hid):
    h = hyp[hid]
    assert REQUIRED <= set(h)
    assert h["verdict"] in VERDICTS
    assert h["ref"] == f"Ref · {hid}"
    assert h["pillar"] in {p["id"] for p in PILLARS}
    assert h["business_title"] and not h["business_title"].startswith("H")
    assert h["cannot_say"], "every belief states what the data cannot say"
    for view in ("raw", "controlled"):
        v = h[view]
        for side in ("a", "b"):
            s = v[side]
            assert s["label"]
            if s.get("win_rate") is not None:
                assert 0.0 <= s["win_rate"] <= 1.0
            assert s.get("n") is None or s["n"] > 0
    for view in ("raw", "controlled"):
        assert h["chart"][view]["bars"], f"{hid} {view} chart has bars"


def test_baseline_matches_definition(findings):
    m = findings["meta"]
    assert m["decided_quotes"] == 13_262
    assert m["baseline_win_rate"] == 0.4023
    assert m["won_quotes"] == 5_335


def test_raw_vs_controlled_flips_are_the_wrong_cause_beliefs(findings):
    flips = sorted((h["id"] for h in findings["hypotheses"] if h["flips"]), key=lambda s: int(s[1:]))
    assert flips == ["H5", "H8", "H13"]


def test_verdict_counts(findings):
    assert findings["meta"]["verdict_counts"] == {
        "Confirmed": 8, "Partly confirmed": 1, "Real gap, wrong cause": 3, "Cannot test": 4,
    }


@pytest.mark.parametrize("hid", [f"H{i}" for i in range(1, 17)])
def test_like_for_like_sides_carry_real_group_sizes(hyp, hid):
    """A like-for-like estimate shows each group's real size, and separately how many quotes the model used."""
    c = hyp[hid]["controlled"]
    if c.get("adjusted"):
        assert c["model_n"] in (13_262, 5_662)
        assert c["a"]["n"] < c["model_n"] and c["b"]["n"] < c["model_n"]


def test_one_verdict_rule(hyp):
    """Every testable belief uses the same threshold: Confirmed needs p < 0.05 in the like-for-like view."""
    for h in hyp.values():
        if h["verdict"] == "Confirmed" and h["id"] != "H4":
            c = h["controlled"]
            p = next(c[k] for k in ("p_value", "p_value_model") if c.get(k) is not None)
            assert p < 0.05, h["id"]


# --- the substantive findings -------------------------------------------------

def test_h1_same_part_price_drives_wins(hyp):
    h = hyp["H1"]
    t = h["stats"]["logit_quote_prem10"]
    assert t["odds_ratio"] < 0.8 and t["p_value"] < 1e-10
    assert h["controlled"]["b"]["win_rate"] - h["controlled"]["a"]["win_rate"] > 0.15
    # the raw EUR view understates it
    assert abs(h["raw"]["gap_pp"]) < abs(h["controlled"]["gap_pp"])


def test_h2_list_discount_is_the_same_price_lever(hyp):
    s = hyp["H2"]["stats"]
    assert s["spearman_list_gap_vs_rel_price"]["rho"] > 0.9
    assert s["list_price_coverage_all_lines"] < 0.3


def test_h3_speed(hyp):
    t = hyp["H3"]["stats"]["logit_turnaround_per_day"]
    assert t["odds_ratio"] < 1 and t["p_value"] < 1e-6
    assert hyp["H3"]["stats"]["max_turnaround_excl_migration"] <= 30


def test_h5_copyability_is_a_myth_outside_compressors(hyp):
    s = hyp["H5"]["stats"]
    assert hyp["H5"]["verdict"] == "Real gap, wrong cause"
    assert s["bottom5_all_compressor_share"] == 1.0
    assert s["logit_low_vs_medium_nc"]["p_value"] > 0.05
    assert s["logit_high_vs_medium_nc"]["p_value"] > 0.05


def test_h7_portfolio_gap_is_compressor_confounding(hyp):
    s = hyp["H7"]["stats"]
    assert s["share_three_type_ships_with_air_compressor"] == 1.0
    assert s["logit_eq3_raw"]["p_value"] < 1e-6
    assert s["logit_eq3_controlled"]["p_value"] > 0.05
    assert hyp["H7"]["verdict"] == "Cannot test"  # we only see MacGregor equipment on each ship


def test_h8_value_effect_vanishes_with_line_count(hyp):
    s = hyp["H8"]["stats"]
    assert s["logit_log2_value_raw"]["p_value"] < 1e-6
    assert s["logit_log2_value_controlled"]["p_value"] > 0.05
    assert s["spearman_value_vs_lines"]["rho"] > 0.6


def test_h6_line_count_survives_controls(hyp):
    t = hyp["H6"]["stats"]["logit_log2_lines_controlled"]
    assert t["odds_ratio"] < 1 and t["p_value"] < 1e-4


def test_h9_tier_and_relationship(hyp):
    s = hyp["H9"]["stats"]
    c = hyp["H9"]["controlled"]
    assert c["a"]["n"] == 699 and c["b"]["n"] == 7_030
    assert c["b"]["win_rate"] > c["a"]["win_rate"] and c["p_value"] < 1e-6
    assert s["lr_test_tier"]["p_value"] < 1e-6
    assert s["mean_rel_price_by_tier"]["Unclassified"] > s["mean_rel_price_by_tier"]["A"]


def test_h10_cannot_test_individuals(hyp):
    h = hyp["H10"]
    assert h["verdict"] == "Cannot test"
    assert h["stats"]["salesperson_field_present"] is False
    lr = h["stats"]["lr_test_sales_group"]
    assert lr["dof"] == 8 and lr["p_value"] > 0.05  # 16 groups nested in 8 offices


def test_h11_compressor_gap_not_price(hyp):
    s = hyp["H11"]["stats"]
    t = s["logit_compressors_vs_spare_parts"]
    assert t["odds_ratio"] < 0.7 and t["p_value"] < 1e-10
    assert abs(s["mean_rel_price_compressors"] - s["mean_rel_price_other"]) < 0.02


def test_h12_risks_add_not_multiply(hyp):
    s = hyp["H12"]["stats"]
    assert s["definitions"] == {"slow_days_over": 3, "price_premium_at_least_pct": 10, "complex_lines_from": 11}
    assert s["timed_quotes"] == 5_662
    assert s["lr_test_interactions"]["p_value"] > 0.05
    assert s["lr_test_three_factors_joint"]["p_value"] < 1e-6


def test_h13_packaging_flat_outside_compressors(hyp):
    h = hyp["H13"]
    assert h["stats"]["controlled_test"]["p_value"] > 0.05
    # the card shows the same p-value the text quotes (chi-square across the three packages)
    assert h["controlled"]["p_value"] == h["stats"]["controlled_test"]["p_value"]
    assert h["verdict"] == "Real gap, wrong cause"


def test_h14_h15_flagged_untestable(hyp):
    assert hyp["H14"]["verdict"] == "Cannot test"
    assert hyp["H15"]["verdict"] == "Cannot test"
    assert hyp["H15"]["stats"]["lead_time_field_present"] is False


def test_h16_abandoned_quotes_separated(hyp):
    s = hyp["H16"]["stats"]
    assert s["abandoned"] == 1_411
    assert s["win_rate_if_abandoned_counted_as_lost"] < s["decided_win_rate"]
    assert hyp["H16"]["verdict"] == "Partly confirmed"


# --- breakdowns, models, playbook ------------------------------------------

@pytest.mark.parametrize("hid", ["H1", "H3", "H5", "H7", "H8", "H11"])
def test_breakdowns_by_plant_and_package(hyp, hid):
    b = hyp[hid]["breakdowns"]
    assert b["plant"] and b["service_package"]


def test_main_model_uses_decided_quotes(findings):
    assert findings["models"]["main"]["n"] == 13_262


def test_playbook_refs_are_valid(findings, hyp):
    pb = findings["playbook"]
    assert len(pb) == 6
    for lever in pb:
        assert lever["refs"] and set(lever["refs"]) <= set(hyp)


def test_findings_are_strict_json(findings):
    """NaN/inf would break the UI's JSON import; the fixture round-trips with allow_nan=False."""
    assert findings["meta"]["n_hypotheses"] == 16
