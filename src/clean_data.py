"""Two-grain cleaning pipeline.

Produces two canonical tables and never one flat table:

* ``clean_quotes``      — one row per ``quotation_number`` (15,000 rows)
* ``clean_part_lines``  — one row per deduplicated *part* line (charges removed)

plus ``lines`` (every deduplicated line, charges included) for audits and a
``hygiene`` dictionary that documents every data trap with before/after counts.

Why two grains: a quote is won or lost as a whole (opportunity status), while
price, list discount, part family and stock are properties of a line. Joining
``quote_lines → vessels → installed_equipment`` on ``imo_number`` fans 74,329
lines out to ~303,810 rows (every line repeated once per equipment unit on the
ship) and silently re-weights every statistic. So ``installed_equipment`` joins
to lines only on ``equipment_number`` (1:1), and ship-level equipment features
are aggregated per ``imo_number`` *before* they meet a quote.

Run directly to write inspection copies to ``build/``::

    python -m src.clean_data
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd

from .ai_enrichment import (
    CHARGE_MATERIALS,
    check_taxonomy_coverage,
    load_customer_map,
    load_part_taxonomy,
    taxonomy_frame,
    write_json,
)
from .paths import BUILD_DIR, OUTPUTS_DIR, csv_dir, ensure_dirs

os.environ.setdefault("PYTHONUTF8", "1")

EXTRACT_DATE = pd.Timestamp("2026-11-15")
MIGRATION_DATE = pd.Timestamp("2025-09-12")

WON_STATUSES = ("Closed Won", "Invoiced", "PO Received")
LOST_STATUSES = ("Closed Lost",)
NON_DECISION_STATUSES = ("Inactive", "Quote Follow-up", "Cancelled")

TIER_LABELS = {
    "A - MacGregor Priority Account": "A",
    "B - Grow Account": "B",
    "C - Recurring Account": "C",
    "D - Account": "D",
}


@dataclass
class CleanData:
    quotes: pd.DataFrame
    part_lines: pd.DataFrame
    lines: pd.DataFrame
    hygiene: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def _read(name: str) -> pd.DataFrame:
    """Read a raw CSV as strings (IDs such as material_number stay text)."""
    return pd.read_csv(csv_dir() / name, encoding="utf-8", dtype=str, keep_default_na=False)


def load_raw() -> dict[str, pd.DataFrame]:
    return {
        "quote_lines": _read("quote_lines.csv"),
        "customers": _read("customers.csv"),
        "account_classification": _read("account_classification.csv"),
        "vessels": _read("vessels.csv"),
        "installed_equipment": _read("installed_equipment.csv"),
        "stock": _read("stock.csv"),
        "plants": _read("plants.csv"),
    }


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.mask(s == ""), errors="coerce")


def _date(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s.mask(s == ""), format="%Y-%m-%d", errors="coerce")


def _blank_to_na(s: pd.Series) -> pd.Series:
    return s.mask(s == "")


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build(verbose: bool = False) -> CleanData:
    raw = load_raw()
    ql_raw = raw["quote_lines"]
    hyg: dict = {"source_rows": {k: int(len(v)) for k, v in raw.items()}}

    # -- Trap 0: the fan-out we refuse to create ---------------------------------
    fan = ql_raw[["imo_number"]].merge(
        raw["installed_equipment"][["imo_number"]], on="imo_number", how="left"
    )
    hyg["fanout"] = {
        "naive_join": "quote_lines → vessels → installed_equipment on imo_number",
        "rows_before": int(len(ql_raw)),
        "rows_after": int(len(fan)),
        "multiplier": round(len(fan) / len(ql_raw), 2),
        "fix": "installed_equipment joined on equipment_number (1:1); ship-level counts aggregated per imo_number before joining quotes",
    }

    # -- Trap 1: exact duplicate lines ------------------------------------------
    exact_dup = ql_raw.duplicated(keep="first")
    key_dup = ql_raw.duplicated(["quotation_number", "line_item"], keep="first")
    if int(exact_dup.sum()) != int(key_dup.sum()):
        raise ValueError("Conflicting duplicates: same (quotation_number, line_item) with different content")
    lines = ql_raw.loc[~exact_dup].copy()
    hyg["duplicates"] = {
        "exact_duplicate_rows": int(exact_dup.sum()),
        "quotes_affected": int(ql_raw.loc[exact_dup, "quotation_number"].nunique()),
        "rows_before": int(len(ql_raw)),
        "rows_after": int(len(lines)),
    }

    # -- typing -----------------------------------------------------------------
    for c in ("quantity", "net_price_eur", "net_value_eur", "global_base_price_eur", "sales_order_value_eur"):
        lines[c] = _num(lines[c])
    lines["line_item"] = _num(lines["line_item"]).astype("Int64")
    for c in ("creation_date", "valid_to", "customer_request_date", "sales_order_date"):
        lines[c] = _date(lines[c])
    for c in ("imo_number", "equipment_number", "loss_reason", "rejection_reason", "sales_order_number"):
        lines[c] = _blank_to_na(lines[c])
    lines["material_number"] = lines["material_number"].astype(str)

    # -- Trap 2: missing net_value_eur ------------------------------------------
    raw_missing = int((ql_raw["net_value_eur"] == "").sum())
    miss = lines["net_value_eur"].isna()
    present = ~miss
    deviation = (lines.loc[present, "quantity"] * lines.loc[present, "net_price_eur"] - lines.loc[present, "net_value_eur"]).abs()
    lines["net_value_recomputed"] = miss
    lines.loc[miss, "net_value_eur"] = (lines.loc[miss, "quantity"] * lines.loc[miss, "net_price_eur"]).round(2)
    hyg["net_value"] = {
        "missing_raw_rows": raw_missing,
        "missing_after_dedup": int(miss.sum()),
        "rule": "net_value_eur = quantity × net_price_eur",
        "max_abs_deviation_on_populated_rows_eur": float(round(deviation.max(), 6)),
        "populated_rows_checked": int(present.sum()),
    }

    # -- Trap 3: charges are not parts ------------------------------------------
    lines["is_charge"] = lines["material_number"].isin(CHARGE_MATERIALS)
    charge_counts = lines.loc[lines.is_charge, "material_number"].value_counts().to_dict()
    hyg["charges"] = {
        "charge_lines": int(lines.is_charge.sum()),
        "by_type": {k: int(v) for k, v in charge_counts.items()},
        "part_lines": int((~lines.is_charge).sum()),
        "distinct_part_materials": int(lines.loc[~lines.is_charge, "material_number"].nunique()),
        "distinct_materials_incl_charges": int(lines["material_number"].nunique()),
    }

    # -- equipment (1:1 on equipment_number) and IMO backfill --------------------
    ie = raw["installed_equipment"].copy()
    ie_small = ie[["equipment_number", "imo_number", "equipment_type", "year_installed"]].rename(
        columns={"imo_number": "imo_from_equipment"}
    )
    n_before = len(lines)
    lines = lines.merge(ie_small, on="equipment_number", how="left", validate="m:1")
    assert len(lines) == n_before, "equipment join must not change the row count"
    imo_missing_parts = lines["imo_number"].isna() & ~lines["is_charge"]
    backfill = imo_missing_parts & lines["imo_from_equipment"].notna()
    conflict = lines["imo_number"].notna() & lines["imo_from_equipment"].notna() & (lines["imo_number"] != lines["imo_from_equipment"])
    lines.loc[backfill, "imo_number"] = lines.loc[backfill, "imo_from_equipment"]
    quote_imo = lines.dropna(subset=["imo_number"]).groupby("quotation_number")["imo_number"].agg(lambda s: s.mode().iat[0])
    multi_imo = lines.dropna(subset=["imo_number"]).groupby("quotation_number")["imo_number"].nunique()
    still_missing = lines["imo_number"].isna()
    lines.loc[still_missing, "imo_number"] = lines.loc[still_missing, "quotation_number"].map(quote_imo)
    hyg["imo_backfill"] = {
        "raw_lines_missing_imo": int((ql_raw["imo_number"] == "").sum()),
        "part_lines_backfilled_from_equipment": int(backfill.sum()),
        "charge_lines_filled_from_quote": int((still_missing & lines["imo_number"].notna()).sum()),
        "imo_conflicts_between_line_and_equipment": int(conflict.sum()),
        "quotes_with_more_than_one_imo": int((multi_imo > 1).sum()),
        "lines_still_missing_imo": int(lines["imo_number"].isna().sum()),
    }

    # -- Trap 4: customer entity resolution -------------------------------------
    cmap = load_customer_map()
    cmap_df = pd.DataFrame([e.model_dump() for e in cmap.entries])
    unknown = sorted(set(lines["customer_name"]) - set(cmap_df["raw_name"]))
    if unknown:
        raise ValueError(f"customer names missing from mappings/customer_entity_map.json: {unknown[:5]}")
    id_of = dict(zip(cmap_df.raw_name, cmap_df.sap_customer_id))
    lines["customer_name_raw"] = lines["customer_name"]
    lines["sap_customer_id"] = lines["customer_name_raw"].map(id_of)

    customers = raw["customers"]
    vessels = raw["vessels"]
    master_id_by_name = dict(zip(customers.customer_name, customers.sap_customer_id))
    manager_by_imo = dict(zip(vessels.imo_number, vessels.ship_manager))
    ambiguous = cmap_df[cmap_df["alternative_ids"].map(len) > 0]
    amb_resolved = 0
    amb_quotes = 0
    for _, row in ambiguous.iterrows():
        cands = {row.sap_customer_id, *row.alternative_ids}
        mask = lines["customer_name_raw"] == row.raw_name
        for qn, grp in lines.loc[mask].groupby("quotation_number"):
            amb_quotes += 1
            mgr_ids = {master_id_by_name.get(manager_by_imo.get(i)) for i in grp["imo_number"].dropna()}
            hit = cands & mgr_ids
            if len(hit) == 1:
                chosen = hit.pop()
                if chosen != row.sap_customer_id:
                    amb_resolved += 1
                lines.loc[lines["quotation_number"] == qn, "sap_customer_id"] = chosen

    cust = customers.rename(columns={"customer_name": "customer_master_name"})
    lines = lines.merge(cust, on="sap_customer_id", how="left", validate="m:1")
    acct = raw["account_classification"][["sap_customer_id", "customer_classification", "top_parent_account", "key_account_manager"]]
    lines = lines.merge(acct, on="sap_customer_id", how="left", validate="m:1")
    lines["customer_classification"] = lines["customer_classification"].fillna("Unclassified")
    lines["account_tier"] = lines["customer_classification"].map(TIER_LABELS).fillna("Unclassified")
    lines["top_parent_account"] = lines["top_parent_account"].fillna(lines["customer_master_name"])
    lines["key_account_manager"] = lines["key_account_manager"].fillna("No KAM")
    by_method = cmap_df.groupby("match_method").size().to_dict()
    hyg["customers"] = {
        "raw_name_variants": int(lines["customer_name_raw"].nunique()),
        "master_records": int(len(customers)),
        "resolved_ids": int(lines["sap_customer_id"].nunique()),
        "match_methods": {k: int(v) for k, v in by_method.items()},
        "ambiguous_strings": int(len(ambiguous)),
        "ambiguous_quotes": int(amb_quotes),
        "ambiguous_quotes_reassigned_by_vessel_manager": int(amb_resolved),
        "lines_not_exact_master_name": int((lines["customer_name_raw"] != lines["customer_master_name"]).sum()),
        "classified_accounts": int(raw["account_classification"]["sap_customer_id"].nunique()),
    }

    # -- vessel-level features aggregated BEFORE joining ------------------------
    ves_eq = ie.groupby("imo_number").agg(
        n_eq_units=("equipment_number", "size"),
        n_eq_types=("equipment_type", "nunique"),
        has_air_compressor=("equipment_type", lambda s: bool((s == "Air compressor").any())),
        eq_type_list=("equipment_type", lambda s: "; ".join(sorted(set(s)))),
    ).reset_index()
    ves = vessels[["imo_number", "ship_type", "ship_type_detail", "build_year", "deadweight_t", "ship_manager"]].copy()
    ves["build_year"] = _num(ves["build_year"])
    ves["deadweight_t"] = _num(ves["deadweight_t"])
    ves = ves.merge(ves_eq, on="imo_number", how="left", validate="1:1")

    # -- stock (part lines only; snapshot) ---------------------------------------
    stock = raw["stock"].copy()
    stock["unrestricted_qty"] = _num(stock["unrestricted_qty"])
    snap = stock["snapshot_date"].unique().tolist()
    stock_k = stock[["material_number", "plant", "unrestricted_qty"]]
    lines = lines.merge(stock_k, on=["material_number", "plant"], how="left", validate="m:1")
    lines.loc[lines["is_charge"], "unrestricted_qty"] = np.nan
    lines["stock_status"] = np.select(
        [lines["is_charge"], lines["unrestricted_qty"].isna(), lines["unrestricted_qty"] > 0],
        ["Charge", "Not in stock table", "In stock (qty > 0)"],
        default="Listed, zero stock",
    )
    part_mats = set(lines.loc[~lines["is_charge"], "material_number"])
    hyg["stock"] = {
        "snapshot_dates": snap,
        "stock_rows": int(len(stock)),
        "part_materials_quoted": len(part_mats),
        "part_materials_found_in_stock_table": len(part_mats & set(stock["material_number"])),
        "materials_incl_charges_quoted": int(lines["material_number"].nunique()),
        "note": "Single snapshot taken after every quote was decided (look-ahead bias).",
    }

    # -- plants ------------------------------------------------------------------
    lines = lines.merge(raw["plants"], on="plant", how="left", validate="m:1")

    # -- part taxonomy (AI cache, validated) --------------------------------------
    tax = load_part_taxonomy()
    missing_desc = check_taxonomy_coverage(tax, lines["material_description"].unique())
    if missing_desc:
        raise ValueError(f"part_taxonomy.json is missing descriptions: {missing_desc[:5]}")
    tf = taxonomy_frame(tax)[["material_description", "base_family", "variant", "engineering_category", "equipment_domain", "copyability_tier", "is_charge"]]
    tf = tf.rename(columns={"is_charge": "taxonomy_is_charge"})
    lines = lines.merge(tf, on="material_description", how="left", validate="m:1")
    if (lines["taxonomy_is_charge"] != lines["is_charge"]).any():
        raise ValueError("taxonomy charge flag disagrees with material_number charge flag")
    lines = lines.drop(columns="taxonomy_is_charge")

    # -- Trap 5: dates — SAP migration batch & post-extract orders --------------
    lines["is_migration_batch"] = lines["creation_date"] == MIGRATION_DATE
    lines["valid_to_before_creation"] = lines["valid_to"] < lines["creation_date"]
    lines["order_before_creation"] = lines["sales_order_date"] < lines["creation_date"]
    lines["order_after_extract"] = lines["sales_order_date"] > EXTRACT_DATE
    lines["request_to_quote_days"] = (lines["creation_date"] - lines["customer_request_date"]).dt.days
    mig = lines["is_migration_batch"]
    long_turn = lines["request_to_quote_days"] > 30
    hyg["dates"] = {
        "migration_date": MIGRATION_DATE.date().isoformat(),
        "migration_quotes": int(lines.loc[mig, "quotation_number"].nunique()),
        "migration_lines": int(mig.sum()),
        "valid_to_before_creation_lines": int(lines["valid_to_before_creation"].sum()),
        "valid_to_before_creation_in_migration": int((lines["valid_to_before_creation"] & mig).sum()),
        "order_before_creation_lines": int(lines["order_before_creation"].sum()),
        "order_before_creation_in_migration": int((lines["order_before_creation"] & mig).sum()),
        "max_turnaround_days_all": int(lines["request_to_quote_days"].max()),
        "max_turnaround_days_excl_migration": int(lines.loc[~mig, "request_to_quote_days"].max()),
        "lines_turnaround_over_30d": int(long_turn.sum()),
        "share_over_30d_from_migration": float(round((long_turn & mig).sum() / max(long_turn.sum(), 1), 4)),
        "extract_date": EXTRACT_DATE.date().isoformat(),
        "order_after_extract_lines": int(lines["order_after_extract"].sum()),
        "order_after_extract_quotes": int(lines.loc[lines["order_after_extract"], "quotation_number"].nunique()),
        "creation_date_min": lines["creation_date"].min().date().isoformat(),
        "creation_date_max": lines["creation_date"].max().date().isoformat(),
        "request_date_coverage_lines": float(round(lines["customer_request_date"].notna().mean(), 4)),
    }

    # -- Trap 6: outcome definitions --------------------------------------------
    status = lines["opportunity_status"]
    flag = lines["open_flag"]
    lines["outcome"] = np.select(
        [
            status.isin(WON_STATUSES),
            status.isin(LOST_STATUSES),
            flag.eq("Open QT"),
            status.isin(NON_DECISION_STATUSES),
        ],
        ["Won", "Lost", "Open", "Abandoned"],
        default="Unknown",
    )
    if (lines["outcome"] == "Unknown").any():
        raise ValueError(f"Unmapped statuses: {lines.loc[lines.outcome == 'Unknown', 'opportunity_status'].unique()}")
    lines["decided"] = lines["outcome"].isin(["Won", "Lost"])
    lines["quote_won"] = lines["outcome"].eq("Won")
    lines["line_won"] = lines["sales_order_number"].notna()

    # -- line-level price features (parts only) ----------------------------------
    is_part = ~lines["is_charge"]
    med = lines.loc[is_part].groupby("material_number")["net_price_eur"].median()
    lines["material_median_price"] = lines["material_number"].map(med).where(is_part)
    lines["rel_price"] = (lines["net_price_eur"] / lines["material_median_price"]).where(is_part)
    lines["list_price_gap"] = (lines["net_price_eur"] / lines["global_base_price_eur"] - 1).where(is_part)

    lines = lines.merge(ves, on="imo_number", how="left", validate="m:1")
    lines = lines.sort_values(["quotation_number", "line_item"]).reset_index(drop=True)

    quotes = _build_quotes(lines)
    part_lines = lines.loc[~lines["is_charge"]].reset_index(drop=True)

    # outcome summary
    oc = quotes["outcome"].value_counts().to_dict()
    st = quotes.groupby(["outcome", "opportunity_status"]).size()
    won_lines_any_lost = quotes.loc[quotes["outcome"] == "Won", "partial_win_all_lines"].sum()
    hyg["outcomes"] = {
        "quotes": int(len(quotes)),
        "won": int(oc.get("Won", 0)),
        "lost": int(oc.get("Lost", 0)),
        "abandoned": int(oc.get("Abandoned", 0)),
        "open": int(oc.get("Open", 0)),
        "decided": int(oc.get("Won", 0) + oc.get("Lost", 0)),
        "decided_win_rate": float(round(oc.get("Won", 0) / (oc.get("Won", 0) + oc.get("Lost", 0)), 4)),
        "by_status": {f"{o} | {s}": int(n) for (o, s), n in st.items()},
        "won_quotes_with_unconverted_lines": int(won_lines_any_lost),
        "won_quotes_with_unconverted_part_lines": int(quotes.loc[quotes["outcome"] == "Won", "partial_win_parts"].sum()),
        "won_quotes_with_sales_order": int(quotes.loc[quotes["outcome"] == "Won", "has_sales_order"].sum()),
        "non_won_quotes_with_sales_order": int(quotes.loc[quotes["outcome"] != "Won", "has_sales_order"].sum()),
    }
    hyg["grains"] = {
        "clean_quotes_rows": int(len(quotes)),
        "clean_part_lines_rows": int(len(part_lines)),
        "all_lines_rows": int(len(lines)),
    }

    if verbose:
        import pprint

        pprint.pprint(hyg, width=140)
    return CleanData(quotes=quotes, part_lines=part_lines, lines=lines, hygiene=hyg)


def _mode(s: pd.Series):
    m = s.dropna().mode()
    return m.iat[0] if len(m) else np.nan


def _build_quotes(lines: pd.DataFrame) -> pd.DataFrame:
    """Collapse lines to exactly one row per quotation_number."""
    first_cols = [
        "creation_date", "valid_to", "customer_request_date", "customer_name_raw", "sap_customer_id",
        "customer_master_name", "country", "account_group", "customer_classification", "account_tier",
        "top_parent_account", "key_account_manager", "plant", "plant_name", "service_package",
        "opportunity_status", "open_flag", "loss_reason", "outcome", "decided", "quote_won",
        "is_migration_batch", "request_to_quote_days",
    ]
    g = lines.groupby("quotation_number", sort=True)
    q = g[first_cols].first()
    # sanity: quote-level fields really are constant within a quote
    for c in ("opportunity_status", "service_package", "plant", "customer_name_raw", "creation_date"):
        if (g[c].nunique(dropna=False) > 1).any():
            raise ValueError(f"{c} varies within a quote")

    parts = lines.loc[~lines["is_charge"]]
    gp = parts.groupby("quotation_number")
    q["imo_number"] = g["imo_number"].agg(_mode)
    q["sales_group"] = g["sales_group"].agg(_mode)
    q["n_sales_groups"] = g["sales_group"].nunique()
    q["n_lines"] = g.size()
    q["n_part_lines"] = gp.size().reindex(q.index).fillna(0).astype(int)
    q["n_charge_lines"] = q["n_lines"] - q["n_part_lines"]
    q["total_value_eur"] = g["net_value_eur"].sum().round(2)
    q["parts_value_eur"] = gp["net_value_eur"].sum().reindex(q.index).fillna(0).round(2)
    q["mean_rel_price"] = gp["rel_price"].mean().reindex(q.index)
    q["max_rel_price"] = gp["rel_price"].max().reindex(q.index)
    q["value_weighted_rel_price"] = (
        (parts["rel_price"] * parts["net_value_eur"]).groupby(parts["quotation_number"]).sum()
        / gp["net_value_eur"].sum()
    ).reindex(q.index)
    q["mean_list_price_gap"] = gp["list_price_gap"].mean().reindex(q.index)
    q["share_lines_with_list_price"] = gp["global_base_price_eur"].apply(lambda s: s.notna().mean()).reindex(q.index)
    q["n_part_families"] = gp["base_family"].nunique().reindex(q.index).fillna(0).astype(int)
    q["n_eq_types_quoted"] = gp["equipment_type"].nunique().reindex(q.index).fillna(0).astype(int)
    q["share_high_copyability"] = gp["copyability_tier"].apply(lambda s: (s == "High - Commodity/Wear").mean()).reindex(q.index)
    q["share_in_stock"] = gp["stock_status"].apply(lambda s: (s == "In stock (qty > 0)").mean()).reindex(q.index)
    q["n_lines_won"] = g["line_won"].sum().astype(int)
    q["n_part_lines_won"] = gp["line_won"].sum().reindex(q.index).fillna(0).astype(int)
    q["has_sales_order"] = q["n_lines_won"] > 0
    q["partial_win_all_lines"] = q["quote_won"] & (q["n_lines_won"] < q["n_lines"])
    q["partial_win_parts"] = q["quote_won"] & (q["n_part_lines_won"] < q["n_part_lines"])
    q["sales_order_value_eur"] = g["sales_order_value_eur"].sum().round(2)
    q["order_after_extract"] = g["order_after_extract"].any()
    q["valid_days"] = (q["valid_to"] - q["creation_date"]).dt.days
    q["has_request_date"] = q["customer_request_date"].notna()
    # turnaround usable only outside the migration batch
    q["turnaround_days"] = q["request_to_quote_days"].where(~q["is_migration_batch"])

    # vessel attributes (already aggregated per imo)
    vcols = ["ship_type", "ship_type_detail", "build_year", "deadweight_t", "ship_manager", "n_eq_units", "n_eq_types", "has_air_compressor"]
    vmap = lines.drop_duplicates("imo_number").set_index("imo_number")[vcols]
    q = q.join(vmap, on="imo_number")

    # prior relationship: decided wins/quotes of the same customer created strictly earlier
    q = q.reset_index()
    q = q.sort_values(["sap_customer_id", "creation_date", "quotation_number"])
    grp = q.groupby("sap_customer_id", sort=False)
    q["prior_quotes"] = grp.cumcount()
    q["_won_int"] = q["quote_won"].astype(int)
    # exclude same-day quotes from "prior": cumulative wins up to the previous calendar day
    daily = q.groupby(["sap_customer_id", "creation_date"])["_won_int"].sum().groupby(level=0).cumsum()
    daily_prev = daily.groupby(level=0).shift(1).fillna(0)
    q["prior_wins"] = pd.MultiIndex.from_frame(q[["sap_customer_id", "creation_date"]]).map(daily_prev.to_dict()).astype(int)
    q = q.drop(columns="_won_int").sort_values("quotation_number").reset_index(drop=True)
    return q


@lru_cache(maxsize=1)
def build_cached() -> CleanData:
    return build()


def main() -> None:
    ensure_dirs()
    data = build(verbose=True)
    data.quotes.to_csv(BUILD_DIR / "clean_quotes.csv", index=False, encoding="utf-8")
    data.part_lines.to_csv(BUILD_DIR / "clean_part_lines.csv", index=False, encoding="utf-8")
    write_json(OUTPUTS_DIR / "data_hygiene.json", data.hygiene)
    print(f"clean_quotes: {len(data.quotes):,} rows | clean_part_lines: {len(data.part_lines):,} rows")


if __name__ == "__main__":
    main()
