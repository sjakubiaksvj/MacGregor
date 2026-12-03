"""Phase 2 guarantees: two clean grains, six data traps handled, AI caches valid."""
from __future__ import annotations

import pandas as pd
import pytest

from src import paths
from src.ai_enrichment import load_customer_map, load_part_taxonomy
from src.clean_data import EXTRACT_DATE, MIGRATION_DATE

CHARGES = {"FREIGHT", "HANDLING", "DOC"}


# --- grains -------------------------------------------------------------------

def test_quote_grain_is_one_row_per_quote(data):
    q = data.quotes
    assert len(q) == 15_000
    assert q["quotation_number"].is_unique


def test_part_line_grain_excludes_charges(data):
    p = data.part_lines
    assert len(p) == 69_024
    assert not p["is_charge"].any()
    assert not p["material_number"].astype(str).isin(CHARGES).any()
    assert not p.duplicated(["quotation_number", "line_item"]).any()


def test_no_flat_fanout_table(data):
    """The naive IMO join multiplies rows 4.09x; the clean line table must not."""
    fan = data.hygiene["fanout"]
    assert (fan["rows_before"], fan["rows_after"], fan["multiplier"]) == (74_329, 303_810, 4.09)
    assert len(data.lines) == 74_269  # deduplicated raw lines, nothing added by joins
    assert len(data.part_lines) + int(data.lines["is_charge"].sum()) == len(data.lines)
    assert data.quotes["n_lines"].sum() == len(data.lines)


# --- trap 1: duplicates ------------------------------------------------------------

def test_exact_duplicates_removed(data):
    d = data.hygiene["duplicates"]
    assert d["exact_duplicate_rows"] == 60
    assert d["rows_before"] - d["rows_after"] == 60
    assert not data.lines.duplicated(["quotation_number", "line_item"]).any()


# --- trap 2: missing net value -------------------------------------------------

def test_net_value_recomputed(data):
    nv = data.hygiene["net_value"]
    assert nv["missing_raw_rows"] == 8_620
    assert nv["max_abs_deviation_on_populated_rows_eur"] == pytest.approx(0.0, abs=0.01)
    lines = data.lines
    assert int(lines["net_value_recomputed"].sum()) == nv["missing_after_dedup"] == 8_611  # flag
    assert lines["net_value_eur"].notna().all()
    assert (lines["net_value_eur"] - lines["quantity"] * lines["net_price_eur"]).abs().max() < 0.01


# --- trap 3: non-part charges -----------------------------------------------------

def test_charge_lines_flagged(data):
    ch = data.hygiene["charges"]
    assert ch["charge_lines"] == 5_245
    assert ch["by_type"] == {"FREIGHT": 1_818, "HANDLING": 1_743, "DOC": 1_684}
    assert int(data.lines["is_charge"].sum()) == 5_245


# --- trap 4: customer identity ------------------------------------------------

def test_customer_variants_resolve_to_masters(data):
    c = data.hygiene["customers"]
    assert c["raw_name_variants"] == 469
    assert c["resolved_ids"] == 240
    assert data.lines["sap_customer_id"].notna().all()
    assert data.quotes["sap_customer_id"].str.fullmatch(r"\d{6}").all()


def test_unclassified_accounts_get_own_tier(data):
    tiers = set(data.quotes["account_tier"].unique())
    assert tiers == {"A", "B", "C", "D", "Unclassified"}
    assert (data.quotes["account_tier"] == "Unclassified").sum() > 0


# --- trap 5: dates --------------------------------------------------------------

def test_migration_batch_flagged_and_excluded_from_turnaround(data):
    dd = data.hygiene["dates"]
    assert (dd["migration_quotes"], dd["migration_lines"]) == (663, 3_309)
    q = data.quotes
    mig = q["is_migration_batch"]
    assert int(mig.sum()) == 663
    assert (q.loc[mig, "creation_date"] == pd.Timestamp(MIGRATION_DATE)).all()
    assert q.loc[mig, "turnaround_days"].isna().all()
    assert q.loc[~mig, "turnaround_days"].max() <= 30
    assert dd["share_over_30d_from_migration"] == 1.0


def test_orders_after_extract_flagged(data):
    late = data.lines["order_after_extract"]
    assert int(late.sum()) == 21
    assert (data.lines.loc[late, "sales_order_date"] > pd.Timestamp(EXTRACT_DATE)).all()


# --- trap 6: outcome definition ----------------------------------------------------

def test_outcome_definitions(data):
    o = data.quotes["outcome"].value_counts().to_dict()
    assert o == {"Won": 5_335, "Lost": 7_927, "Abandoned": 1_411, "Open": 327}
    dq = data.quotes[data.quotes["decided"]]
    assert len(dq) == 13_262
    assert round(dq["quote_won"].mean(), 4) == 0.4023
    assert data.hygiene["outcomes"]["won_quotes_with_unconverted_lines"] == 1_630
    # abandoned and open quotes never enter the win-rate denominator
    assert not data.quotes.loc[data.quotes["outcome"].isin(["Abandoned", "Open"]), "decided"].any()


# --- AI caches (Pydantic-validated, full coverage) ------------------------------

def test_part_taxonomy_covers_every_description(data):
    tax = load_part_taxonomy()
    assert len(tax.entries) == 177
    known = {e.material_description for e in tax.entries}
    assert set(data.lines["material_description"].unique()) <= known
    assert data.part_lines["copyability_tier"].notna().all()


def test_customer_map_covers_every_raw_name(data):
    cmap = load_customer_map()
    assert len(cmap.entries) == 469
    assert len({e.sap_customer_id for e in cmap.entries}) == 240
    assert set(data.lines["customer_name_raw"].unique()) <= {e.raw_name for e in cmap.entries}


# --- portability -------------------------------------------------------------------

def test_csv_dir_prefers_data_csv():
    assert paths.csv_dir() == (paths.DATA_DIR / "csv").resolve()


def test_csv_dir_falls_back_to_root_csv(tmp_path, monkeypatch):
    (tmp_path / "csv").mkdir()
    (tmp_path / "csv" / "quote_lines.csv").write_text("quotation_number\n", encoding="utf-8")
    monkeypatch.delenv("MACGREGOR_CSV_DIR", raising=False)
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "ROOT", tmp_path)
    assert paths.csv_dir() == (tmp_path / "csv").resolve()


def test_data_folder_untouched():
    """The pipeline never writes into data/ (read-only inputs)."""
    expected = {
        "TASK.md", "DATA_GUIDE.md", "hypotheses.csv", "Home-assignment-guide.pdf", "csv",
    }
    assert {p.name for p in paths.DATA_DIR.iterdir()} == expected
    assert {p.name for p in (paths.DATA_DIR / "csv").iterdir()} == set(paths.CSV_FILES)
