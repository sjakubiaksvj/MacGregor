"""Audited AI layer.

Three places where an LLM adds value, each with a deterministic guard rail:

1. **Part taxonomy** (``mappings/part_taxonomy.json``) — Claude classifies the
   29 part families behind the 177 ``material_description`` strings into an
   engineering category, an equipment domain and an aftermarket *copyability*
   tier, with a rationale a sales manager can audit. Splitting a description
   into family + variant is done by code, not by the model, so the model only
   judges what needs judgement. Pydantic enforces the vocabulary and that
   every variant of a family gets the same tier.
2. **Customer entity map** (``mappings/customer_entity_map.json``) — the 469
   raw ``customer_name`` strings are matched to the 240 SAP masters by
   deterministic rules (exact → case-insensitive → legal-suffix normalised).
   Only strings that stay ambiguous after the rules are sent to Claude for
   adjudication, and the pipeline additionally resolves them per quote from
   the vessel's ship manager.
3. **Executive narratives** (``mappings/narrative_cache.json``) — Claude turns
   the computed statistics into plain-English copy. Every number in the copy
   must appear in ``outputs/findings.json`` (grounding check); if the cache is
   stale or fails the check, the pipeline falls back to deterministic templates.

Offline by default: the committed JSON caches are used unless the caller asks
for ``--refresh-ai`` *and* ``ANTHROPIC_API_KEY`` (or another SDK credential)
is available.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from .paths import MAPPINGS_DIR
from .schemas import (
    CustomerAdjudication,
    CustomerEntityEntry,
    CustomerEntityMap,
    FamilyClassificationBatch,
    NarrativeBatch,
    NarrativeCache,
    PartTaxonomy,
    PartTaxonomyEntry,
)

os.environ.setdefault("PYTHONUTF8", "1")

MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

TAXONOMY_PATH = MAPPINGS_DIR / "part_taxonomy.json"
CUSTOMER_MAP_PATH = MAPPINGS_DIR / "customer_entity_map.json"
NARRATIVE_CACHE_PATH = MAPPINGS_DIR / "narrative_cache.json"

CHARGE_MATERIALS = ("FREIGHT", "HANDLING", "DOC")
VARIANT_SUFFIXES = ("type B", "complete", "DN50", "MK2", "kit")


# ---------------------------------------------------------------------------
# JSON helpers (always UTF-8)
# ---------------------------------------------------------------------------

def read_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


# ---------------------------------------------------------------------------
# Deterministic parsing that the LLM never has to do
# ---------------------------------------------------------------------------

def split_description(desc: str) -> tuple[str, str]:
    """Split ``'Unloader valve DN50'`` into ``('Unloader valve', 'DN50')``.

    Raw descriptions carry a trailing space when there is no variant
    (``'Bushing '``); that is preserved in the key but stripped here.
    ``'Compressor overhaul kit kit'`` correctly yields family
    ``'Compressor overhaul kit'`` and variant ``'kit'``. The suffix test runs on
    the *unstripped* string, so ``'Compressor overhaul kit '`` (trailing space,
    no variant) keeps ``kit`` as part of the family name.
    """
    for suf in VARIANT_SUFFIXES:
        if desc.endswith(" " + suf):
            return desc[: -len(suf) - 1].strip(), suf
    return desc.strip(), ""


# ---------------------------------------------------------------------------
# Part taxonomy
# ---------------------------------------------------------------------------

def load_part_taxonomy(path: Path = TAXONOMY_PATH) -> PartTaxonomy:
    return PartTaxonomy.model_validate(read_json(path))


def taxonomy_frame(tax: PartTaxonomy) -> pd.DataFrame:
    return pd.DataFrame([e.model_dump() for e in tax.entries])


def check_taxonomy_coverage(tax: PartTaxonomy, descriptions: Iterable[str]) -> list[str]:
    """Return descriptions present in the data but missing from the cache."""
    known = {e.material_description for e in tax.entries}
    return sorted(set(descriptions) - known)


TAXONOMY_SYSTEM = (
    "You are a marine aftermarket engineer at a cargo-handling equipment OEM "
    "(hatch covers, deck cranes, RoRo access, provision/hose cranes, winches, "
    "lashing systems and air compressors). Classify spare-part families for a "
    "win/loss analysis. 'copyability_tier' means how easily a ship owner can "
    "buy an equivalent part from a non-OEM supplier: 'High - Commodity/Wear' "
    "for standard wear items and catalogue parts made to common specs; "
    "'Medium' for engineered parts that are drawing-specific but machinable "
    "or available from component makers; 'Low - Proprietary/Complex' for "
    "OEM-specific electronics, software-bound or integrated assemblies. "
    "Write the rationale in one or two plain sentences a sales manager can "
    "check. Do not invent facts about specific suppliers."
)


def _client():  # pragma: no cover - only used with credentials
    import anthropic

    return anthropic.Anthropic()


def _parse(client, *, system: str, user: str, output_format, effort: str = "high", max_tokens: int = 16000):
    """One structured-output call with server-side refusal fallback enabled."""
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=max_tokens,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        output_config={"effort": effort},
        system=system,
        messages=[{"role": "user", "content": user}],
        output_format=output_format,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined the request: {response.stop_details}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Structured output was truncated (max_tokens)")
    if response.parsed_output is None:
        raise RuntimeError("Structured output did not validate")
    return response.parsed_output


def refresh_part_taxonomy(descriptions: Iterable[str], charge_descriptions: dict[str, str]) -> PartTaxonomy:  # pragma: no cover
    """Re-classify all part families with Claude and rebuild the cache."""
    descriptions = sorted(set(descriptions))
    part_descs = [d for d in descriptions if d not in charge_descriptions.values()]
    families = sorted({split_description(d)[0] for d in part_descs})
    user = (
        "Classify each of these spare-part families. Return exactly one entry per "
        "family, using the family string verbatim as base_family.\n\n"
        + "\n".join(f"- {f}" for f in families)
    )
    batch: FamilyClassificationBatch = _parse(
        _client(), system=TAXONOMY_SYSTEM, user=user, output_format=FamilyClassificationBatch
    )
    by_family = {f.base_family: f for f in batch.families}
    missing = set(families) - set(by_family)
    if missing:
        raise RuntimeError(f"Claude skipped families: {sorted(missing)}")
    entries = [_charge_entry(d) for d in descriptions if d in charge_descriptions.values()]
    for d in part_descs:
        fam, var = split_description(d)
        f = by_family[fam]
        entries.append(
            PartTaxonomyEntry(
                material_description=d,
                base_family=fam,
                variant=var,
                engineering_category=f.engineering_category,
                equipment_domain=f.equipment_domain,
                copyability_tier=f.copyability_tier,
                is_charge=False,
                rationale=f.rationale,
            )
        )
    tax = PartTaxonomy(
        version=date.today().isoformat(),
        generated_by=f"{MODEL} via Anthropic API structured outputs (refresh-ai)",
        method="Family/variant split by regex; family classified by Claude; validated by Pydantic.",
        entries=sorted(entries, key=lambda e: e.material_description),
    )
    write_json(TAXONOMY_PATH, tax.model_dump())
    return tax


def _charge_entry(desc: str) -> PartTaxonomyEntry:
    return PartTaxonomyEntry(
        material_description=desc,
        base_family=desc.strip(),
        variant="",
        engineering_category="Non-part charge",
        equipment_domain="Not applicable",
        copyability_tier="Not applicable - Charge",
        is_charge=True,
        rationale="Freight, handling and documentation are charges on the quote, not spare parts; excluded from part analyses.",
    )


# ---------------------------------------------------------------------------
# Customer entity resolution
# ---------------------------------------------------------------------------

_SUFFIX_RULES: tuple[tuple[str, str], ...] = (
    (r"\bCO\.?,?\s*(LTD|LIMITED)\.?$", "CO LTD"),
    (r"\bPTE\.?\s*(LTD|LIMITED)\.?$", "PTE LTD"),
    (r"\b(LTD|LIMITED)\.?$", "LTD"),
    (r"\bA/S$", "AS"),
    (r"\bB\.?V\.?$", "BV"),
    (r"\bS\.?A\.?$", "SA"),
    (r"\bINC\.?$", "INC"),
)


def normalise_company(name: str) -> str:
    """Upper-case, collapse whitespace and canonicalise the legal suffix."""
    s = re.sub(r"\s+", " ", name.strip().upper())
    for pat, rep in _SUFFIX_RULES:
        if re.search(pat, s):
            s = re.sub(pat, rep, s)
            break
    s = re.sub(r"[^A-Z0-9 ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def build_customer_entity_map(raw_names: Iterable[str], customers: pd.DataFrame) -> CustomerEntityMap:
    """Resolve raw quote customer strings to SAP master ids by explicit rules."""
    masters = customers[["sap_customer_id", "customer_name"]].astype(str)
    exact = dict(zip(masters.customer_name, masters.sap_customer_id))
    upper = dict(zip(masters.customer_name.str.upper(), masters.sap_customer_id))
    name_of = dict(zip(masters.sap_customer_id, masters.customer_name))
    by_norm: dict[str, list[str]] = {}
    for cid, nm in zip(masters.sap_customer_id, masters.customer_name):
        by_norm.setdefault(normalise_company(nm), []).append(cid)

    entries: list[CustomerEntityEntry] = []
    for raw in sorted(set(raw_names)):
        cands = by_norm.get(normalise_company(raw), [])
        if raw in exact:
            cid, method, conf = exact[raw], "exact", 1.0
        elif raw.upper() in upper and len(cands) <= 1:
            cid, method, conf = upper[raw.upper()], "case_insensitive", 0.99
        elif raw.upper() in upper:
            cid, method, conf = upper[raw.upper()], "ambiguous_case_insensitive", 0.6
        elif len(cands) == 1:
            cid, method, conf = cands[0], "legal_suffix_normalised", 0.95
        else:
            raise ValueError(f"Unresolvable customer name {raw!r} (candidates: {cands})")
        alternatives = [c for c in cands if c != cid] if method == "ambiguous_case_insensitive" else []
        note = ""
        if alternatives:
            alt_names = ", ".join(f"{a} {name_of[a]!r}" for a in alternatives)
            note = (
                "Upper-case string matches this master exactly, but the 'AS' vs 'A/S' suffix rule also "
                f"matches {alt_names}. Resolved per quote from the vessel's ship manager in clean_data.py; "
                "falls back to this id when the vessel gives no signal."
            )
        entries.append(
            CustomerEntityEntry(
                raw_name=raw,
                sap_customer_id=cid,
                master_name=name_of[cid],
                match_method=method,
                confidence=conf,
                alternative_ids=alternatives,
                note=note,
            )
        )
    return CustomerEntityMap(
        version=date.today().isoformat(),
        generated_by="Deterministic rules in src/ai_enrichment.py; ambiguous strings flagged for review",
        method=(
            "1) exact master name; 2) case-insensitive exact; 3) legal-suffix normalisation "
            "(LIMITED./Ltd., A/S/AS, B.V./BV, ...). Strings matching more than one master are kept "
            "with alternative_ids and resolved per quote from vessel ship_manager."
        ),
        entries=entries,
    )


def load_customer_map(path: Path = CUSTOMER_MAP_PATH) -> CustomerEntityMap:
    return CustomerEntityMap.model_validate(read_json(path))


def adjudicate_ambiguous_customers(cmap: CustomerEntityMap, evidence: dict[str, str]) -> CustomerEntityMap:  # pragma: no cover
    """Ask Claude to review only the ambiguous rows, given vessel evidence."""
    updated = []
    for e in cmap.entries:
        if not e.alternative_ids:
            updated.append(e)
            continue
        user = (
            f"Raw customer string on SAP quotes: {e.raw_name!r}.\n"
            f"Candidate SAP masters: {[e.sap_customer_id, *e.alternative_ids]}.\n"
            f"Evidence from the vessels on those quotes (ship_manager counts): {evidence.get(e.raw_name, 'none')}.\n"
            "Pick the single best default id and explain in one sentence."
        )
        verdict: CustomerAdjudication = _parse(
            _client(),
            system="You reconcile customer master data for an SAP/Salesforce sales analysis. Be conservative.",
            user=user,
            output_format=CustomerAdjudication,
            effort="medium",
        )
        if verdict.chosen_sap_customer_id in {e.sap_customer_id, *e.alternative_ids}:
            e = e.model_copy(update={"note": e.note + f" Claude review: {verdict.reasoning}"})
        updated.append(e)
    return cmap.model_copy(update={"entries": updated, "generated_by": cmap.generated_by + "; ambiguous rows reviewed by " + MODEL})


# ---------------------------------------------------------------------------
# Narratives
# ---------------------------------------------------------------------------

def facts_hash(facts: dict) -> str:
    blob = json.dumps(facts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def load_narrative_cache(expected_hash: str, path: Path = NARRATIVE_CACHE_PATH) -> NarrativeCache | None:
    """Return the cached narratives only if they were written for these exact facts."""
    if not path.is_file():
        return None
    cache = NarrativeCache.model_validate(read_json(path))
    return cache if cache.facts_hash == expected_hash else None


NARRATIVE_SYSTEM = (
    "You write for MacGregor regional sales managers who have no analyst beside them. "
    "Plain English, short sentences, no hype words, no emojis, no statistical jargon "
    "without a gloss. You may ONLY use numbers that appear verbatim in the FACTS JSON "
    "(you may format 0.4023 as 40.2%). Never compute new numbers, never round differently, "
    "never claim causation. For each belief give a headline (max 12 words), a narrative "
    "(2-3 sentences: what sales believes, what the data shows raw, what holds after "
    "controls) and one imperative action a sales manager controls."
)


def refresh_narratives(facts: dict) -> NarrativeCache:  # pragma: no cover
    user = "FACTS:\n" + json.dumps(facts, ensure_ascii=False, indent=1)
    batch: NarrativeBatch = _parse(
        _client(), system=NARRATIVE_SYSTEM, user=user, output_format=NarrativeBatch, effort="high", max_tokens=32000
    )
    cache = NarrativeCache(
        version=date.today().isoformat(),
        generated_by=f"{MODEL} via Anthropic API structured outputs (refresh-ai)",
        facts_hash=facts_hash(facts),
        executive_summary=batch.executive_summary,
        items=batch.items,
    )
    write_json(NARRATIVE_CACHE_PATH, cache.model_dump())
    return cache


def credentials_available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
