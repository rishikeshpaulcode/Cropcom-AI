# Rule Filter Pipeline

## Requirement

Build a pipeline that filters out crops based on the farmer's field conditions and the crop's requirements. Use the filtering rules from `@rules.json` to canculate suitability Tier for each crop.


## Purpose

The filter removes crops that are not feasible for the farmer's situation. It does not rank crops, so scoring stays with the models.
It runs before the shortlist. Score all crops with the recommender, discard those that fail, then take the top 3–5.


## Suitability Tier Logic

Write a function that takes the farmer's data and the crop's name / id, and returns a what `Suitability Tier` it falls into. The warnings should be classified as either correctable or non-correctable.

Go through the `@rule_filter_warning_classification.md` file to and write the code strictly according to the specifications mentioned there.


## Workflow

1. Get the recommender's probability for every crop (input provided as a python dictionary).
2. Sort the crop porbabilities in descending order.
3. Maintain two lists of crops as pydantic objects: `tier_1` and `tier_2`.
4. For each crop:
    a. Check the suitability tier using the function mentioned above.
    b. If the suitability status is `Tier 1`, add the crop to the `tier_1` list.
    c. If the suitability status is `Tier 2`, add the crop to the `tier_2` list.
    d. If the suitability status is `Excluded`, discard the crop and move on to the next crop.
5. 




## Notes:

- Go through the `@rules.json` file first to understnand its structure and how to use it.
- Create a separate python file to store Pydantic models.
- Input will be provided as a python dictionary, with crop names as keys and their corresponding probability scores as values.
