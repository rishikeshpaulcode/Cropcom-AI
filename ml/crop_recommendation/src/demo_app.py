"""Streamlit interface for crop recommendations."""

from typing import Any

import streamlit as st
from pydantic import ValidationError

if __package__:
    from .demo_app_models import FarmerInput
    from .demo_app_utils import get_recommendations, get_state_codes
else:
    from demo_app_models import FarmerInput
    from demo_app_utils import get_recommendations, get_state_codes


@st.cache_resource(show_spinner="Loading crop recommender...")
def _load_pipeline() -> Any:
    """Cache the deserialized recommender for this Streamlit process."""
    if __package__:
        from .demo_app_utils import load_recommender_pipeline
    else:
        from demo_app_utils import load_recommender_pipeline
    return load_recommender_pipeline()


@st.cache_data
def _state_codes() -> list[str]:
    """Cache the state codes supported by the crop-season rules."""
    return get_state_codes()


def main() -> None:
    """Render the farmer input form and shortlisted crop results."""
    st.set_page_config(page_title="Crop Recommender App")
    st.title("Crop Recommender App")
    st.write(
        "Enter soil, climate, and field details to see crops ranked by the "
        "recommender and filtered by suitability."
    )

    try:
        state_codes = _state_codes()
    except (FileNotFoundError, ValueError) as exc:
        st.error(f"Unable to load crop suitability rules: {exc}")
        return

    with st.form("farmer-input", enter_to_submit=False):
        st.subheader("Field and growing conditions")
        state_column, season_column = st.columns(2)
        state = state_column.selectbox(
            "State code",
            options=state_codes,
            help="Select the two-letter state code used by the suitability rules.",
        )
        season = season_column.selectbox(
            "Planting season",
            options=["Kharif", "Rabi", "Zaid"],
        )

        temperature_column, humidity_column, rainfall_column = st.columns(3)
        temperature_c = temperature_column.number_input(
            "Temperature (deg C)",
            value=None,
            step=0.1,
            format="%.1f",
        )
        humidity = humidity_column.number_input(
            "Humidity (%)",
            min_value=0.0,
            max_value=100.0,
            value=None,
            step=0.1,
            format="%.1f",
        )
        rainfall = rainfall_column.number_input(
            "Rainfall (mm)",
            min_value=0.0,
            value=None,
            step=0.1,
            format="%.1f",
        )

        ph_column, soil_column = st.columns(2)
        soil_ph = ph_column.number_input(
            "ph (pH scale)",
            min_value=0.0,
            max_value=14.0,
            value=None,
            step=0.1,
            format="%.1f",
        )
        soil_type = soil_column.selectbox(
            "soil (category)",
            options=[
                "Acidic Soil",
                "Alkaline Soil",
                "Loamy Soil",
                "Neutral Soil",
                "Peaty Soil",
            ],
        )

        nitrogen_column, phosphorus_column, potassium_column = st.columns(3)
        nitrogen = nitrogen_column.number_input(
            "N (ratio)",
            min_value=0.0,
            value=None,
            step=1.0,
            format="%.1f",
        )
        phosphorus = phosphorus_column.number_input(
            "P (ratio)",
            min_value=0.0,
            value=None,
            step=1.0,
            format="%.1f",
        )
        potassium = potassium_column.number_input(
            "K (ratio)",
            min_value=0.0,
            value=None,
            step=1.0,
            format="%.1f",
        )
        irrigation_available = st.selectbox(
            "Irrigation available",
            options=[None, True, False],
            format_func=lambda value: {
                None: "Unknown / not provided",
                True: "Yes",
                False: "No",
            }[value],
        )
        submitted = st.form_submit_button("Recommend crops", type="primary")

    if not submitted:
        return

    try:
        farmer = FarmerInput(
            state=state,
            season=season,
            temperature_c=temperature_c,
            humidity=humidity,
            rainfall=rainfall,
            soil_ph=soil_ph,
            nitrogen=nitrogen,
            phosphorus=phosphorus,
            potassium=potassium,
            soil_type=soil_type,
            irrigation_available=irrigation_available,
        )
        recommendations = get_recommendations(farmer, pipeline=_load_pipeline())
    except ValidationError as exc:
        st.error(f"Please correct the farmer input values: {exc}")
        return
    except (FileNotFoundError, RuntimeError, TypeError, ValueError) as exc:
        st.error(f"Unable to generate crop recommendations: {exc}")
        return

    st.subheader("Recommended crops")
    if not recommendations:
        st.info("No suitable crops were found for the entered conditions.")
        return

    for index, recommendation in enumerate(recommendations):
        st.header(recommendation.crop.capitalize())
        tier_color = "green" if recommendation.tier == 1 else "orange"
        tier_column, probability_column = st.columns(2)
        tier_column.badge(f"Tier {recommendation.tier}", color=tier_color)
        probability_column.badge(
            f"{recommendation.probability * 100:.1f}%",
            color="blue",
        )
        if index < len(recommendations) - 1:
            st.divider()


if __name__ == "__main__":
    main()
