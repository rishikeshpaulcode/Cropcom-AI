"""Evaluate crop suitability rules loaded from rules.json."""

import json
import math
from pathlib import Path
from typing import Any

from .models import (
    CropProbability,
    FarmerData,
    RuleExclusion,
    RuleFilterPipeline,
    RuleResult,
    RuleWarning,
)


RULES_PATH = Path(__file__).resolve().parents[2] / "rules" / "rules.json"
FIELD_MAP = {
    "season": ("state", "season"),
    "soil_ph": ("soil_ph",),
    "temperature_c": ("temperature_c",),
    "water": ("irrigation_available",),
    "nitrogen": ("nitrogen",),
    "phosphorus": ("phosphorus",),
    "potassium": ("potassium",),
}


def load_rules(path: Path | None = None) -> dict[str, Any]:
    """Load and validate the rule-filter document."""
    rules_path = path or RULES_PATH
    try:
        document = json.loads(rules_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Rules file not found: {rules_path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in rules file: {rules_path}") from exc

    validate_rules_document(document)
    return document


def validate_rules_document(document: dict[str, Any]) -> None:
    """Validate rule references and range containment."""
    rules = document.get("rules")
    crops = document.get("crops")
    if not isinstance(rules, dict) or not isinstance(crops, dict):
        raise ValueError("rules.json must contain 'rules' and 'crops' objects")

    for crop_name, crop_rules in crops.items():
        if not isinstance(crop_rules, dict):
            raise ValueError(f"Invalid rules for crop: {crop_name}")
        for rule_name, entry in crop_rules.items():
            if rule_name not in rules:
                raise ValueError(
                    f"Crop '{crop_name}' has unknown rule '{rule_name}'"
                )
            rule_definition = rules[rule_name]
            if not isinstance(rule_definition, dict):
                raise ValueError(f"Invalid definition for rule: {rule_name}")
            rule_type = rule_definition.get("type")
            if rule_type not in ("range", "flag", "category"):
                raise ValueError(f"Unsupported type for rule '{rule_name}'")
            outside = rule_definition.get("outsideTolerable")
            if outside not in ("exclude", "warn"):
                raise ValueError(
                    f"Invalid outsideTolerable for rule '{rule_name}'"
                )
            if not isinstance(rule_definition.get("correctable"), bool):
                raise ValueError(f"Invalid correctable setting for rule '{rule_name}'")

            if rule_type == "range" and isinstance(entry, dict):
                ideal = entry.get("ideal")
                tolerable = entry.get("tolerable")
                if (
                    not isinstance(ideal, list)
                    or not isinstance(tolerable, list)
                    or len(ideal) != 2
                    or len(tolerable) != 2
                ):
                    raise ValueError(
                        f"Invalid range bounds for '{crop_name}.{rule_name}'"
                    )
                if not all(
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(value)
                    for value in ideal + tolerable
                ):
                    raise ValueError(
                        f"Invalid range bounds for '{crop_name}.{rule_name}'"
                    )
                if not (
                    tolerable[0] <= ideal[0] <= ideal[1] <= tolerable[1]
                ):
                    raise ValueError(
                        f"Tolerable range must contain ideal range "
                        f"for '{crop_name}.{rule_name}'"
                    )


def _as_farmer_dict(
    farmer: dict[str, Any] | FarmerData,
) -> dict[str, Any]:
    """Convert supported farmer input types to a raw dictionary."""
    if isinstance(farmer, FarmerData):
        return farmer.model_dump()
    if not isinstance(farmer, dict):
        raise TypeError("Farmer data must be a dictionary or FarmerData")
    return farmer


def _required_inputs(
    farmer: dict[str, Any],
) -> tuple[str | None, str | None, list[str]]:
    """Validate required state and season inputs."""
    input_errors: list[str] = []
    state = farmer.get("state")
    season = farmer.get("season")
    if state is None or state == "":
        input_errors.append("state: missing required input")
        state = None
    elif not isinstance(state, str):
        input_errors.append("state: invalid required input")
        state = None
    if season is None or season == "":
        input_errors.append("season: missing required input")
        season = None
    elif season not in ("Kharif", "Rabi", "Zaid"):
        input_errors.append("season: invalid required input")
        season = None
    return state if isinstance(state, str) else None, (
        season if isinstance(season, str) else None
    ), input_errors


def _numeric_value(
    farmer: dict[str, Any],
    field: str,
    input_errors: list[str],
) -> tuple[float | None, bool]:
    """Return a valid numeric value or mark it missing."""
    value = farmer.get(field)
    if value is None:
        return None, False
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value < 0
    ):
        input_errors.append(f"{field}: invalid value")
        return None, True
    return float(value), True


def _range_outcome(
    crop: str,
    rule_name: str,
    entry: dict[str, Any],
    definition: dict[str, Any],
    farmer: dict[str, Any],
    input_errors: list[str],
) -> tuple[str, RuleWarning | RuleExclusion | None]:
    """Evaluate one range rule."""
    value, present = _numeric_value(
        farmer,
        FIELD_MAP[rule_name][0],
        input_errors,
    )
    if not present or value is None:
        return "SKIP", None

    ideal = entry["ideal"]
    tolerable = entry["tolerable"]
    if ideal[0] <= value <= ideal[1]:
        return "PASS", None
    if tolerable[0] <= value <= tolerable[1]:
        if value < ideal[0]:
            direction = "below_ideal"
            message = (
                f"{rule_name}: {value:g} is below the ideal range "
                f"{ideal[0]:g} to {ideal[1]:g}"
            )
        else:
            direction = "above_ideal"
            message = (
                f"{rule_name}: {value:g} is above the ideal range "
                f"{ideal[0]:g} to {ideal[1]:g}"
            )
        return "WARN", RuleWarning(
            rule=rule_name,
            correctable=definition["correctable"],
            direction=direction,
            value=value,
            message=message,
        )

    if value < tolerable[0]:
        direction = "below_tolerable"
        message = (
            f"{rule_name}: {value:g} is below the tolerable minimum "
            f"{tolerable[0]:g}"
        )
    else:
        direction = "above_tolerable"
        message = (
            f"{rule_name}: {value:g} is above the tolerable maximum "
            f"{tolerable[1]:g}"
        )

    if definition["outsideTolerable"] == "warn":
        return "WARN", RuleWarning(
            rule=rule_name,
            correctable=definition["correctable"],
            direction=direction,
            value=value,
            message=message,
        )
    return "EXCLUDE", RuleExclusion(
        rule=rule_name,
        direction=direction,
        value=value,
        message=message,
    )


def _flag_outcome(
    rule_name: str,
    entry: dict[str, Any],
    definition: dict[str, Any],
    farmer: dict[str, Any],
    input_errors: list[str],
) -> tuple[str, RuleWarning | RuleExclusion | None]:
    """Evaluate one irrigation flag rule."""
    have = farmer.get("irrigation_available")
    if have is None:
        return "SKIP", None
    if not isinstance(have, bool):
        input_errors.append("irrigation_available: invalid value")
        return "SKIP", None

    need = entry.get("irrigation_required")
    if not isinstance(need, bool):
        raise ValueError("water.irrigation_required must be a boolean")
    if not need or have:
        return "PASS", None

    message = "water: this crop needs irrigation and none is available"
    if definition["outsideTolerable"] == "warn":
        return "WARN", RuleWarning(
            rule=rule_name,
            correctable=definition["correctable"],
            direction="irrigation_missing",
            value=have,
            message=message,
        )
    return "EXCLUDE", RuleExclusion(
        rule=rule_name,
        direction="irrigation_missing",
        value=have,
        message=message,
    )


def _category_outcome(
    rule_name: str,
    entry: dict[str, Any],
    definition: dict[str, Any],
    state: str,
    season: str,
) -> tuple[str, RuleWarning | RuleExclusion | None]:
    """Evaluate one season/category rule."""
    states = entry.get("states")
    if not isinstance(states, dict) or not states:
        return "SKIP", None
    if season in states.get(state, []):
        return "PASS", None

    message = f"season: not grown in {state} during {season}"
    if definition["outsideTolerable"] == "warn":
        return "WARN", RuleWarning(
            rule=rule_name,
            correctable=definition["correctable"],
            direction="not_listed",
            value=f"{state}/{season}",
            message=message,
        )
    return "EXCLUDE", RuleExclusion(
        rule=rule_name,
        direction="not_listed",
        value=f"{state}/{season}",
        message=message,
    )


def evaluate_crop(
    farmer: dict[str, Any] | FarmerData,
    crop: str,
    rules: dict[str, Any] | None = None,
) -> RuleResult:
    """Evaluate one crop and return its suitability result."""
    document = rules or load_rules()
    validate_rules_document(document)
    farmer_data = _as_farmer_dict(farmer)
    state, season, input_errors = _required_inputs(farmer_data)

    if state is None or season is None:
        return RuleResult(
            crop=crop,
            status="excluded",
            tier=None,
            warnings=[],
            exclusions=[],
            notChecked=[],
            inputErrors=input_errors,
        )

    crops = document["crops"]
    if crop not in crops:
        raise ValueError(f"Unknown crop: {crop}")

    crop_rules = crops[crop]
    warnings: list[RuleWarning] = []
    exclusions: list[RuleExclusion] = []
    not_checked: list[str] = []

    for rule_name, definition in document["rules"].items():
        if rule_name not in crop_rules:
            not_checked.append(rule_name)
            continue
        entry = crop_rules[rule_name]
        rule_type = definition["type"]

        if rule_type == "range":
            outcome, detail = _range_outcome(
                crop,
                rule_name,
                entry,
                definition,
                farmer_data,
                input_errors,
            )
        elif rule_type == "flag":
            outcome, detail = _flag_outcome(
                rule_name,
                entry,
                definition,
                farmer_data,
                input_errors,
            )
        else:
            if not isinstance(entry, dict):
                outcome, detail = "SKIP", None
            else:
                outcome, detail = _category_outcome(
                    rule_name,
                    entry,
                    definition,
                    state,
                    season,
                )

        if outcome == "SKIP":
            not_checked.append(rule_name)
        elif outcome == "WARN" and isinstance(detail, RuleWarning):
            warnings.append(detail)
        elif outcome == "EXCLUDE" and isinstance(detail, RuleExclusion):
            exclusions.append(detail)

    if exclusions:
        status = "excluded"
        tier = None
    elif not warnings:
        status = "pass"
        tier = 1
    elif any(not warning.correctable for warning in warnings):
        status = "pass_with_warnings"
        tier = 2
    else:
        status = "pass_with_warnings"
        tier = 1

    return RuleResult(
        crop=crop,
        status=status,
        tier=tier,
        warnings=warnings,
        exclusions=exclusions,
        notChecked=not_checked,
        inputErrors=input_errors,
    )


def evaluate_suitability_tier(
    farmer: dict[str, Any] | FarmerData,
    crop: str,
    rules: dict[str, Any] | None = None,
) -> RuleResult:
    """Return the suitability result for a crop."""
    return evaluate_crop(farmer, crop, rules)


def filter_crop_probabilities(
    farmer: dict[str, Any] | FarmerData,
    probabilities: dict[str, float],
    rules: dict[str, Any] | None = None,
) -> RuleFilterPipeline:
    """Sort probabilities and partition crops by rule-filter tier."""
    document = rules or load_rules()
    validate_rules_document(document)
    tier_1: list[CropProbability] = []
    tier_2: list[CropProbability] = []
    excluded: list[CropProbability] = []

    for crop in sorted(
        probabilities,
        key=lambda name: probabilities[name],
        reverse=True,
    ):
        probability = probabilities[crop]
        if (
            not isinstance(probability, (int, float))
            or isinstance(probability, bool)
            or not math.isfinite(probability)
        ):
            raise ValueError(f"Invalid probability for crop: {crop}")
        item = CropProbability(
            crop=crop,
            probability=float(probability),
            result=evaluate_crop(farmer, crop, document),
        )
        if item.result.status == "excluded":
            excluded.append(item)
        elif item.result.tier == 1:
            tier_1.append(item)
        elif item.result.tier == 2:
            tier_2.append(item)

    return RuleFilterPipeline(
        tier_1=tier_1,
        tier_2=tier_2,
        excluded=excluded,
    )