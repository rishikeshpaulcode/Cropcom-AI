"""Pydantic models for the crop recommendation demo app."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FarmerInput(BaseModel):
    """Validated recommender and suitability inputs from a farmer."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    state: str = Field(pattern=r"^[A-Z]{2}$")
    season: Literal["Kharif", "Rabi", "Zaid"]
    temperature_c: float
    humidity: float = Field(ge=0, le=100)
    rainfall: float = Field(ge=0)
    soil_ph: float = Field(ge=0, le=14)
    nitrogen: float = Field(ge=0)
    phosphorus: float = Field(ge=0)
    potassium: float = Field(ge=0)
    soil_type: Literal[
        "Acidic Soil",
        "Alkaline Soil",
        "Loamy Soil",
        "Neutral Soil",
        "Peaty Soil",
    ]
    irrigation_available: bool | None = None


class CropRecommendation(BaseModel):
    """A shortlisted crop and its probability and suitability tier."""

    crop: str
    probability: float = Field(ge=0, le=1, allow_inf_nan=False)
    tier: Literal[1, 2]
