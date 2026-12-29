"""Pydantic models for crop rule-filter results."""

from typing import Literal

from pydantic import BaseModel


class FarmerData(BaseModel):
    """Farmer fields consumed by the crop rule filter."""

    state: str
    season: Literal["Kharif", "Rabi", "Zaid"]
    soil_ph: float | None = None
    temperature_c: float | None = None
    nitrogen: float | None = None
    phosphorus: float | None = None
    potassium: float | None = None
    irrigation_available: bool | None = None


class RuleWarning(BaseModel):
    """Warning produced by a crop rule."""

    rule: str
    correctable: bool
    direction: Literal[
        "below_ideal",
        "above_ideal",
        "below_tolerable",
        "above_tolerable",
        "not_listed",
        "irrigation_missing",
    ]
    value: float | bool | str | None = None
    message: str


class RuleExclusion(BaseModel):
    """Exclusion produced by a crop rule."""

    rule: str
    direction: str
    value: float | bool | str | None = None
    message: str


class RuleResult(BaseModel):
    """Suitability result for one crop."""

    crop: str
    status: Literal["pass", "pass_with_warnings", "excluded"]
    tier: Literal[1, 2] | None
    warnings: list[RuleWarning]
    exclusions: list[RuleExclusion]
    notChecked: list[str]
    inputErrors: list[str]


class CropProbability(BaseModel):
    """A crop, recommender probability, and rule-filter result."""

    crop: str
    probability: float
    result: RuleResult


class RuleFilterPipeline(BaseModel):
    """Partitioned crop recommendations returned by the pipeline helper."""

    tier_1: list[CropProbability]
    tier_2: list[CropProbability]
    excluded: list[CropProbability]
