"""Pydantic contracts for every AI-produced or AI-reviewed artefact.

Anything an LLM writes into ``mappings/`` is validated against these models
before the pipeline will use it; a cache that fails validation stops the build.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CopyabilityTier = Literal[
    "High - Commodity/Wear",
    "Medium",
    "Low - Proprietary/Complex",
    "Not applicable - Charge",
]

EngineeringCategory = Literal[
    "Seals & gaskets",
    "Bearings & bushings",
    "Friction & wear parts",
    "Filtration",
    "Hydraulic consumables",
    "Hydraulic valves",
    "Hydraulic power",
    "Electrical components",
    "Control electronics",
    "Structural & running gear",
    "Lifting gear (rope & sheaves)",
    "Compressor wear parts",
    "Compressor valves",
    "Non-part charge",
]

EquipmentDomain = Literal[
    "Air compressor",
    "Hatch cover",
    "Crane & winch",
    "Hatch cover / RoRo access",
    "General hydraulics",
    "General electrical",
    "Not applicable",
]


class PartTaxonomyEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    material_description: str = Field(description="Exact string as it appears in quote_lines.csv (whitespace preserved).")
    base_family: str = Field(description="Part family with the size/variant suffix removed, e.g. 'Unloader valve'.")
    variant: str = Field(description="Variant suffix such as 'DN50', 'MK2', 'kit', 'complete', 'type B' or '' for none.")
    engineering_category: EngineeringCategory
    equipment_domain: EquipmentDomain
    copyability_tier: CopyabilityTier
    is_charge: bool
    rationale: str = Field(min_length=20, description="One or two sentences a sales manager can audit.")

    @field_validator("base_family")
    @classmethod
    def _family_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("base_family must not be blank")
        return v

    @model_validator(mode="after")
    def _charge_consistency(self) -> "PartTaxonomyEntry":
        if self.is_charge != (self.copyability_tier == "Not applicable - Charge"):
            raise ValueError(f"{self.material_description!r}: is_charge and copyability tier disagree")
        if self.is_charge != (self.engineering_category == "Non-part charge"):
            raise ValueError(f"{self.material_description!r}: is_charge and category disagree")
        return self


class PartTaxonomy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str
    generated_by: str
    method: str
    entries: list[PartTaxonomyEntry]

    @model_validator(mode="after")
    def _unique(self) -> "PartTaxonomy":
        seen = [e.material_description for e in self.entries]
        if len(seen) != len(set(seen)):
            raise ValueError("duplicate material_description in taxonomy")
        # Every variant of a family must share one tier and category (consistency audit).
        fam: dict[str, tuple[str, str]] = {}
        for e in self.entries:
            key = (e.copyability_tier, e.engineering_category)
            if e.base_family in fam and fam[e.base_family] != key:
                raise ValueError(f"family {e.base_family!r} has inconsistent tier/category across variants")
            fam[e.base_family] = key
        return self


# --- LLM response shapes (structured outputs) ---------------------------------

class FamilyClassification(BaseModel):
    """One part family as returned by Claude during ``--refresh-ai``."""

    base_family: str
    engineering_category: EngineeringCategory
    equipment_domain: EquipmentDomain
    copyability_tier: CopyabilityTier
    rationale: str


class FamilyClassificationBatch(BaseModel):
    families: list[FamilyClassification]


MatchMethod = Literal[
    "exact",
    "case_insensitive",
    "legal_suffix_normalised",
    "ambiguous_case_insensitive",
]


class CustomerEntityEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_name: str
    sap_customer_id: str = Field(pattern=r"^\d{6}$")
    master_name: str
    match_method: MatchMethod
    confidence: float = Field(ge=0.0, le=1.0)
    alternative_ids: list[str] = Field(default_factory=list)
    note: str = ""


class CustomerEntityMap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str
    generated_by: str
    method: str
    entries: list[CustomerEntityEntry]

    @model_validator(mode="after")
    def _unique(self) -> "CustomerEntityMap":
        names = [e.raw_name for e in self.entries]
        if len(names) != len(set(names)):
            raise ValueError("duplicate raw_name in customer entity map")
        return self


class CustomerAdjudication(BaseModel):
    """Claude's verdict for an ambiguous customer string (``--refresh-ai``)."""

    raw_name: str
    chosen_sap_customer_id: str
    reasoning: str


class NarrativeItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    headline: str
    narrative: str
    action: str


class NarrativeBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    executive_summary: str
    items: list[NarrativeItem]


class NarrativeCache(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str
    generated_by: str
    facts_hash: str
    executive_summary: str
    items: list[NarrativeItem]
