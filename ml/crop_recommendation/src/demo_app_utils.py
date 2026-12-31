"""Inference and suitability-shortlist helpers for the crop demo app."""

import math
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

if __package__:
    from .demo_app_models import CropRecommendation, FarmerInput
    from .utilities.rule_filter import filter_crop_probabilities, load_rules
else:
    from demo_app_models import CropRecommendation, FarmerInput
    from utilities.rule_filter import filter_crop_probabilities, load_rules


PIPELINE_PATH = (
    Path(__file__).resolve().parent / "pipelines" / "Crop_Recommendation_Pipeline.pkl"
)
SHORTLIST_LIMIT = 5


class SoilClimatePreprocessor(BaseEstimator, TransformerMixin):
    """Notebook-compatible soil encoder and feature-order aligner."""

    def __init__(
        self, feature_names: tuple[str, ...], soil_column: str = "soil"
    ) -> None:
        """Store the fitted feature schema used by the serialized pipeline."""
        self.feature_names = feature_names
        self.soil_column = soil_column

    def _validate_input(self, data: pd.DataFrame) -> None:
        """Check that the inference frame has the required non-null columns."""
        if not isinstance(data, pd.DataFrame):
            raise TypeError("Input must be a pandas DataFrame.")
        if data.columns.has_duplicates:
            raise ValueError("Input dataframe column names must be unique.")

        soil_prefix = f"{self.soil_column}_"
        numeric_features = [
            name for name in self.feature_names if not name.startswith(soil_prefix)
        ]
        required_columns = [*numeric_features, self.soil_column]
        missing_columns = sorted(set(required_columns) - set(data.columns))
        if missing_columns:
            raise ValueError(f"Missing required input columns: {missing_columns}")
        if data[required_columns].isna().any().any():
            raise ValueError("Input measurements must not contain missing values.")

    def fit(self, data: pd.DataFrame, target: Any = None) -> "SoilClimatePreprocessor":
        """Validate input while retaining the artifact's pre-fitted schema."""
        self._validate_input(data)
        return self

    def transform(self, data: pd.DataFrame) -> pd.DataFrame:
        """One-hot encode soil types and align columns with the fitted model."""
        self._validate_input(data)
        soil_prefix = f"{self.soil_column}_"
        soil_features = [
            name for name in self.feature_names if name.startswith(soil_prefix)
        ]
        if not soil_features:
            raise ValueError("The model feature names contain no one-hot soil columns.")

        known_soils = {name[len(soil_prefix) :] for name in soil_features}
        unseen_soils = set(data[self.soil_column].astype(str).unique()) - known_soils
        if unseen_soils:
            raise ValueError(f"Unseen soil categories: {sorted(unseen_soils)}")

        numeric_features = [
            name for name in self.feature_names if not name.startswith(soil_prefix)
        ]
        encoded = pd.get_dummies(
            data.loc[:, [*numeric_features, self.soil_column]],
            columns=[self.soil_column],
            dtype=int,
        )
        return encoded.reindex(columns=list(self.feature_names), fill_value=0)


class CropProbabilityOutput(BaseEstimator):
    """Notebook-compatible adapter returning crop-name probabilities."""

    def __init__(self, model: Any, class_names: tuple[str, ...]) -> None:
        """Store the fitted classifier and its crop labels."""
        self.model = model
        self.class_names = class_names
        self.classes_ = np.asarray(class_names)

    def fit(self, data: pd.DataFrame, target: Any = None) -> "CropProbabilityOutput":
        """Validate the wrapped classifier without fitting it again."""
        if not hasattr(self.model, "predict_proba") or not hasattr(
            self.model, "classes_"
        ):
            raise ValueError(
                "The wrapped model must be fitted and support predict_proba."
            )
        if len(self.model.classes_) != len(self.class_names):
            raise ValueError("Crop names must match the model's probability classes.")
        return self

    def predict_proba(
        self, data: pd.DataFrame
    ) -> dict[str, float] | list[dict[str, float]]:
        """Return one probability mapping per row, or a single mapping."""
        probabilities = np.asarray(self.model.predict_proba(data), dtype=float)
        if probabilities.shape != (len(data), len(self.class_names)):
            raise RuntimeError(
                "The model returned probabilities with an unexpected shape."
            )

        results = [
            dict(zip(self.class_names, (float(value) for value in row)))
            for row in probabilities
        ]
        return results[0] if len(results) == 1 else results


class _NotebookPipelineUnpickler(pickle.Unpickler):
    """Resolve custom pipeline classes saved from the training notebook."""

    NOTEBOOK_CLASSES = {
        "SoilClimatePreprocessor": SoilClimatePreprocessor,
        "CropProbabilityOutput": CropProbabilityOutput,
    }

    def find_class(self, module: str, name: str) -> Any:
        """Map notebook-local classes to their app-compatible definitions."""
        if module == "__main__" and name in self.NOTEBOOK_CLASSES:
            return self.NOTEBOOK_CLASSES[name]
        return super().find_class(module, name)


def load_recommender_pipeline(path: Path = PIPELINE_PATH) -> Any:
    """Load the saved crop pipeline or raise a clear artifact error."""
    if not path.is_file():
        raise FileNotFoundError(f"Crop recommender pipeline not found: {path}")

    try:
        with path.open("rb") as pipeline_file:
            pipeline = _NotebookPipelineUnpickler(pipeline_file).load()
    except (
        AttributeError,
        ImportError,
        EOFError,
        pickle.UnpicklingError,
        ValueError,
    ) as exc:
        raise RuntimeError(
            f"Unable to load crop recommender pipeline at {path}: {exc}"
        ) from exc
    if not callable(getattr(pipeline, "predict_proba", None)):
        raise RuntimeError(
            f"Loaded crop recommender pipeline has no predict_proba method: {path}"
        )
    return pipeline


def get_state_codes(rules: dict[str, Any] | None = None) -> list[str]:
    """Return state codes with season data in the rule document."""
    document = load_rules() if rules is None else rules
    state_codes: set[str] = set()
    for crop_rules in document["crops"].values():
        season_rules = crop_rules.get("season")
        if not isinstance(season_rules, dict):
            continue
        states = season_rules.get("states")
        if isinstance(states, dict):
            state_codes.update(states)
    if not state_codes:
        raise ValueError("No state codes are available in the crop rules.")
    return sorted(state_codes)


def _build_model_input(data: FarmerInput) -> pd.DataFrame:
    """Create the one-row frame expected by the recommender pipeline."""
    return pd.DataFrame(
        [
            {
                "temperature": data.temperature_c,
                "humidity": data.humidity,
                "rainfall": data.rainfall,
                "ph": data.soil_ph,
                "N": data.nitrogen,
                "P": data.phosphorus,
                "K": data.potassium,
                "soil": data.soil_type,
            }
        ]
    )


def _get_probability_mapping(
    pipeline: Any, model_input: pd.DataFrame
) -> dict[str, float]:
    """Predict and validate the single-row crop probability mapping."""
    predict_proba = getattr(pipeline, "predict_proba", None)
    if not callable(predict_proba):
        raise TypeError("The recommender pipeline must expose predict_proba.")
    probabilities = predict_proba(model_input)
    if isinstance(probabilities, list):
        if len(probabilities) != 1:
            raise ValueError("The recommender must return one row of probabilities.")
        probabilities = probabilities[0]
    if not isinstance(probabilities, dict):
        raise TypeError("The recommender must return crop probabilities as a dict.")

    validated: dict[str, float] = {}
    for crop, probability in probabilities.items():
        if not isinstance(crop, str) or not crop:
            raise ValueError("The recommender returned an invalid crop label.")
        if (
            not isinstance(probability, (int, float))
            or isinstance(probability, bool)
            or not math.isfinite(probability)
            or not 0 <= probability <= 1
        ):
            raise ValueError(f"Invalid probability returned for crop: {crop}")
        validated[crop] = float(probability)
    return validated


def get_recommendations(
    data: FarmerInput,
    pipeline: Any | None = None,
    rules: dict[str, Any] | None = None,
) -> list[CropRecommendation]:
    """Return up to five eligible crops, Tier 1 first within the shortlist."""
    active_pipeline = load_recommender_pipeline() if pipeline is None else pipeline
    probabilities = _get_probability_mapping(
        active_pipeline,
        _build_model_input(data),
    )
    farmer = {
        "state": data.state,
        "season": data.season,
        "soil_ph": data.soil_ph,
        "temperature_c": data.temperature_c,
        "nitrogen": data.nitrogen,
        "phosphorus": data.phosphorus,
        "potassium": data.potassium,
        "irrigation_available": data.irrigation_available,
    }
    filtered = filter_crop_probabilities(farmer, probabilities, rules)
    eligible = sorted(
        [*filtered.tier_1, *filtered.tier_2],
        key=lambda item: item.probability,
        reverse=True,
    )[:SHORTLIST_LIMIT]
    return [
        CropRecommendation(
            crop=item.crop,
            probability=item.probability,
            tier=item.result.tier,
        )
        for item in sorted(
            (item for item in eligible if item.result.tier == 1),
            key=lambda item: item.probability,
            reverse=True,
        )
    ] + [
        CropRecommendation(
            crop=item.crop,
            probability=item.probability,
            tier=item.result.tier,
        )
        for item in sorted(
            (item for item in eligible if item.result.tier == 2),
            key=lambda item: item.probability,
            reverse=True,
        )
    ]
