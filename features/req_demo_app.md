# Crop Recommender Demo App

## Requirement

Build a demo `Streamlit App` that takes the farmer's data as input and returns a list of recommended crops based on the recommender's output and the suitability tier filter.


## Workflow

1. Get farmer's data as input from the user through the `Streamlit App` (check the `Input Parameters` section for details).
2. Pass the farmer's data to the `@Crop_Recommender_Pineline.pkl` (as a DataFrame) and get the probability scores for each crop (as a python dictionary).
3. Sort the crop porbabilities in descending order.
4. Maintain two lists of crops as pydantic objects: `tier_1` and `tier_2`.
5. For each crop:
    a. Check the suitability tier using the function mentioned above.
    b. If the suitability status is `Tier 1`, add the crop to the `tier_1` list.
    c. If the suitability status is `Tier 2`, add the crop to the `tier_2` list.
    d. If the suitability status is `Excluded`, discard the crop and move on to the next crop.
6. Repeat `Step 5` until we have a total of 5 crops in the `tier_1` and `tier_2` lists combined. If we reach the end of the list of crops before reaching 5, then return whatever crops we have in the lists.
7. Display the shortlisted crops in the `Streamlit App` along with their probability scores and suitability tier status. First display the crops in `tier_1` followed by the crops in `tier_2`. If there are no crops in either tier, display a message indicating that no suitable crops were found.


## Input Parameters

| Feature | Description | Unit |
|---|---|---|
| N | Nitrogen content in soil | ratio |
| P | Phosphorus content in soil | ratio |
| K | Potassium content in soil | ratio |
| temperature | Average temperature | °C |
| humidity | Relative humidity | % |
| rainfall | Rainfall | mm |
| ph | Soil pH value | pH scale |
| soil | Soil type | category |


## Notes:

- Write code for the app inside the `@demo_app.py` file. I should be able to run the app using the command `streamlit run demo_app.py`.
- Use the `@demo_app_utils.py` python file to store utility and helper functions.
- Use the `@demo_app_models.py` python file to store Pydantic models.
- Also crete unit tests for the app in the `@test_demo_app.py` file. Use `pytest` to run the tests.
