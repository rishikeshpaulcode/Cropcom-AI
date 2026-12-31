"""Tests for demo-app inference and shortlist behavior."""

import pandas as pd
import pytest

from ml.crop_recommendation.src.demo_app_models import FarmerInput
from ml.crop_recommendation.src.demo_app_utils import (
    _build_model_input,
    get_recommendations,
)

RULES = {
    "rules": {
        "season": {
            "type": "category",
            "correctable": False,
            "outsideTolerable": "exclude",
        },
        "soil_ph": {
            "type": "range",
            "correctable": False,
            "outsideTolerable": "exclude",
        },
    },
    "crops": {
        "tier-1-a": {
            "season": {"states": {"MH": ["Kharif"]}},
            "soil_ph": {"ideal": [5.0, 6.0], "tolerable": [4.0, 7.0]},
        },
        "tier-2-b": {
            "season": {"states": {"MH": ["Kharif"]}},
            "soil_ph": {"ideal": [6.0, 7.0], "tolerable": [5.0, 8.0]},
        },
        "tier-1-c": {
            "season": {"states": {"MH": ["Kharif"]}},
            "soil_ph": {"ideal": [5.0, 6.0], "tolerable": [4.0, 7.0]},
        },
        "tier-2-d": {
            "season": {"states": {"MH": ["Kharif"]}},
            "soil_ph": {"ideal": [6.0, 7.0], "tolerable": [5.0, 8.0]},
        },
        "tier-1-e": {
            "season": {"states": {"MH": ["Kharif"]}},
            "soil_ph": {"ideal": [5.0, 6.0], "tolerable": [4.0, 7.0]},
        },
        "tier-2-f": {
            "season": {"states": {"MH": ["Kharif"]}},
            "soil_ph": {"ideal": [6.0, 7.0], "tolerable": [5.0, 8.0]},
        },
        "excluded": {
            "season": {"states": {"KA": ["Rabi"]}},
            "soil_ph": {"ideal": [5.0, 6.0], "tolerable": [4.0, 7.0]},
        },
    },
}

FARMER_INPUT = FarmerInput(
    state="MH",
    season="Kharif",
    temperature_c=25,
    humidity=65,
    rainfall=120,
    soil_ph=5.5,
    nitrogen=300,
    phosphorus=40,
    potassium=50,
    soil_type="Loamy Soil",
    irrigation_available=True,
)


class FakePipeline:
    """Return a controlled probability mapping for shortlist tests."""

    def __init__(self, probabilities: dict[str, float]) -> None:
        """Store the probabilities to return during inference."""
        self.probabilities = probabilities

    def predict_proba(self, data: pd.DataFrame) -> dict[str, float]:
        """Return controlled crop scores independent of frame contents."""
        return self.probabilities


def test_model_input_has_pipeline_columns_and_farmer_values():
    """Map app fields to the schema expected by the saved pipeline."""
    model_input = _build_model_input(FARMER_INPUT)

    assert list(model_input.columns) == [
        "temperature",
        "humidity",
        "rainfall",
        "ph",
        "N",
        "P",
        "K",
        "soil",
    ]
    assert model_input.iloc[0].to_dict() == {
        "temperature": 25.0,
        "humidity": 65.0,
        "rainfall": 120.0,
        "ph": 5.5,
        "N": 300.0,
        "P": 40.0,
        "K": 50.0,
        "soil": "Loamy Soil",
    }


def test_shortlist_caps_combined_tiers_and_displays_tier_one_first():
    """Choose the top five eligible crops, then partition Tier 1 before Tier 2."""
    pipeline = FakePipeline(
        {
            "tier-1-a": 0.98,
            "tier-2-b": 0.95,
            "tier-1-c": 0.90,
            "tier-2-d": 0.85,
            "tier-1-e": 0.80,
            "tier-2-f": 0.70,
            "excluded": 0.99,
        }
    )

    recommendations = get_recommendations(FARMER_INPUT, pipeline, RULES)

    assert [(item.crop, item.tier) for item in recommendations] == [
        ("tier-1-a", 1),
        ("tier-1-c", 1),
        ("tier-1-e", 1),
        ("tier-2-b", 2),
        ("tier-2-d", 2),
    ]
    assert [item.probability for item in recommendations] == [
        0.98,
        0.90,
        0.80,
        0.95,
        0.85,
    ]


def test_shortlist_returns_fewer_than_five_eligible_crops():
    """Return all eligible crops when fewer than five pass the rule filter."""
    pipeline = FakePipeline({"tier-1-a": 0.8, "excluded": 0.9})

    recommendations = get_recommendations(FARMER_INPUT, pipeline, RULES)

    assert [(item.crop, item.tier) for item in recommendations] == [("tier-1-a", 1)]


def test_shortlist_is_empty_when_every_crop_is_excluded():
    """Return no recommendations when the suitability rules exclude all crops."""
    pipeline = FakePipeline({"excluded": 0.9})

    recommendations = get_recommendations(FARMER_INPUT, pipeline, RULES)

    assert recommendations == []


@pytest.mark.parametrize("probability", [-0.1, 1.1, float("nan")])
def test_invalid_model_probability_is_reported(probability):
    """Reject model outputs that cannot be valid probabilities."""
    pipeline = FakePipeline({"tier-1-a": probability})

    with pytest.raises(ValueError, match="Invalid probability"):
        get_recommendations(FARMER_INPUT, pipeline, RULES)
