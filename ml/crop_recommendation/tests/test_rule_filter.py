"""Tests for crop rule-filter behavior."""

import copy

import pytest

from ml.crop_recommendation.src.utilities.rule_filter import (
    evaluate_crop,
    filter_crop_probabilities,
    validate_rules_document,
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
        "temperature_c": {
            "type": "range",
            "correctable": False,
            "outsideTolerable": "exclude",
        },
        "water": {
            "type": "flag",
            "correctable": False,
            "outsideTolerable": "exclude",
        },
        "nitrogen": {
            "type": "range",
            "correctable": True,
            "outsideTolerable": "warn",
        },
    },
    "crops": {
        "crop_a": {
            "soil_ph": {"ideal": [6.0, 7.5], "tolerable": [5.0, 8.5]},
            "temperature_c": {
                "ideal": [20, 32],
                "tolerable": [15, 38],
            },
            "nitrogen": {
                "ideal": [280, 10000],
                "tolerable": [0, 10000],
            },
            "water": {"irrigation_required": True},
            "season": {"states": {"MH": ["Kharif"]}},
        },
        "crop_b": {
            "soil_ph": {"ideal": [6.0, 7.5], "tolerable": [5.0, 8.5]},
        },
    },
}

BASELINE = {
    "state": "MH",
    "season": "Kharif",
    "soil_ph": 6.5,
    "temperature_c": 25,
    "nitrogen": 300,
    "irrigation_available": True,
}


def farmer(**changes):
    """Return baseline farmer data with selected changes."""
    data = copy.deepcopy(BASELINE)
    data.update(changes)
    return data


@pytest.mark.parametrize(
    ("changes", "crop", "status", "tier", "warning_rules", "exclusion_rules"),
    [
        ({}, "crop_a", "pass", 1, [], []),
        (
            {"nitrogen": 200},
            "crop_a",
            "pass_with_warnings",
            1,
            ["nitrogen"],
            [],
        ),
        (
            {"nitrogen": 0},
            "crop_a",
            "pass_with_warnings",
            1,
            ["nitrogen"],
            [],
        ),
        (
            {"soil_ph": 5.5},
            "crop_a",
            "pass_with_warnings",
            2,
            ["soil_ph"],
            [],
        ),
        (
            {"soil_ph": 5.5, "nitrogen": 200},
            "crop_a",
            "pass_with_warnings",
            2,
            ["soil_ph", "nitrogen"],
            [],
        ),
        ({"soil_ph": 6.0}, "crop_a", "pass", 1, [], []),
        (
            {"soil_ph": 5.0},
            "crop_a",
            "pass_with_warnings",
            2,
            ["soil_ph"],
            [],
        ),
        (
            {"soil_ph": 4.99},
            "crop_a",
            "excluded",
            None,
            [],
            ["soil_ph"],
        ),
        (
            {"temperature_c": 40},
            "crop_a",
            "excluded",
            None,
            [],
            ["temperature_c"],
        ),
        (
            {"irrigation_available": False},
            "crop_a",
            "excluded",
            None,
            [],
            ["water"],
        ),
        (
            {"state": "KA"},
            "crop_a",
            "excluded",
            None,
            [],
            ["season"],
        ),
        (
            {"season": "Rabi"},
            "crop_a",
            "excluded",
            None,
            [],
            ["season"],
        ),
        (
            {"soil_ph": 4.5, "temperature_c": 40},
            "crop_a",
            "excluded",
            None,
            [],
            ["soil_ph", "temperature_c"],
        ),
        (
            {"nitrogen": None},
            "crop_a",
            "pass",
            1,
            [],
            [],
        ),
        (
            {"nitrogen": -5},
            "crop_a",
            "pass",
            1,
            [],
            [],
        ),
        (
            {"irrigation_available": None},
            "crop_a",
            "pass",
            1,
            [],
            [],
        ),
        ({}, "crop_b", "pass", 1, [], []),
    ],
)
def test_specification_cases(
    changes,
    crop,
    status,
    tier,
    warning_rules,
    exclusion_rules,
):
    """Cover the core outcomes from the feature specification."""
    result = evaluate_crop(farmer(**changes), crop, RULES)

    assert result.status == status
    assert result.tier == tier
    assert [warning.rule for warning in result.warnings] == warning_rules
    assert [exclusion.rule for exclusion in result.exclusions] == exclusion_rules


def test_missing_optional_rule_is_not_checked():
    """Missing nitrogen is skipped and listed as not checked."""
    result = evaluate_crop(farmer(nitrogen=None), "crop_a", RULES)

    assert "nitrogen" in result.notChecked
    assert result.status == "pass"


def test_invalid_optional_rule_is_reported_without_warning():
    """Invalid nitrogen is reported and never produces a warning."""
    result = evaluate_crop(farmer(nitrogen=-5), "crop_a", RULES)

    assert "nitrogen" in result.notChecked
    assert result.inputErrors == ["nitrogen: invalid value"]
    assert result.warnings == []


def test_missing_required_input_stops_crop_evaluation():
    """Missing state or season produces input errors and no crop rules."""
    result = evaluate_crop(farmer(state=None), "crop_a", RULES)

    assert result.inputErrors == ["state: missing required input"]
    assert result.status == "excluded"
    assert result.tier is None
    assert result.warnings == []
    assert result.exclusions == []


def test_crop_b_not_checked_rules_match_specification():
    """A crop without a rule does not evaluate that rule."""
    result = evaluate_crop(BASELINE, "crop_b", RULES)

    assert set(result.notChecked) == {
        "temperature_c",
        "nitrogen",
        "water",
        "season",
    }


def test_null_season_entries_are_not_checked():
    """A season entry with null states and seasons is skipped."""
    rules = copy.deepcopy(RULES)
    rules["crops"]["crop_a"]["season"] = {
        "seasons": None,
        "states": None,
    }

    result = evaluate_crop(BASELINE, "crop_a", rules)

    assert "season" in result.notChecked
    assert result.status == "pass"
    assert result.warnings == []
    assert result.exclusions == []


def test_dynamic_outside_tolerable_setting_is_honored():
    """A changed outside-tolerable setting turns exclusion into warning."""
    rules = copy.deepcopy(RULES)
    rules["rules"]["soil_ph"]["outsideTolerable"] = "warn"
    rules["rules"]["soil_ph"]["correctable"] = True

    result = evaluate_crop(farmer(soil_ph=4.99), "crop_a", rules)

    assert result.status == "pass_with_warnings"
    assert result.tier == 1
    assert result.exclusions == []
    assert result.warnings[0].correctable is True


def test_loading_rejects_unknown_crop_rule():
    """A crop rule unknown to the top-level rules block is rejected."""
    rules = copy.deepcopy(RULES)
    rules["crops"]["crop_a"]["unknown"] = {}

    with pytest.raises(ValueError, match="unknown"):
        validate_rules_document(rules)


def test_loading_rejects_tolerable_range_outside_ideal():
    """An invalid range that does not contain its ideal range is rejected."""
    rules = copy.deepcopy(RULES)
    rules["crops"]["crop_a"]["soil_ph"] = {
        "ideal": [6.0, 7.5],
        "tolerable": [7.0, 8.5],
    }

    with pytest.raises(ValueError, match="Tolerable range"):
        validate_rules_document(rules)


def test_probability_pipeline_partitions_and_sorts_crops():
    """Tier 1 and Tier 2 crops follow probability order; exclusions are removed."""
    result = filter_crop_probabilities(
        farmer(),
        {"crop_b": 0.9, "crop_a": 0.7},
        RULES,
    )

    assert [item.crop for item in result.tier_1] == ["crop_b", "crop_a"]
    assert [item.crop for item in result.tier_2] == []
    assert result.excluded == []


def test_probability_pipeline_keeps_tier_2_before_exclusions():
    """Tier 2 and excluded crops are partitioned without affecting probability order."""
    result = filter_crop_probabilities(
        farmer(soil_ph=5.5, irrigation_available=False),
        {"crop_a": 0.8, "crop_b": 0.6},
        RULES,
    )

    assert result.tier_1 == []
    assert [item.crop for item in result.tier_2] == ["crop_b"]
    assert [item.crop for item in result.excluded] == ["crop_a"]
