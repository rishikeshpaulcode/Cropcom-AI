# Rule Filter: Warning Classification

Scope: how to compare a farmer's data with `rules.json` and decide, for each crop, the result, the warnings, and the tier.

Keywords MUST, MUST NOT and MAY are used as in RFC 2119.

## 1. Definitions

| Term | Meaning |
|---|---|
| Rule | One entry under `crops.<crop>` in `rules.json`, for example `soil_ph`. Its settings are in the top-level `rules` block |
| Ideal range | `[ideal_min, ideal_max]`, both ends inclusive |
| Tolerable range | `[tolerable_min, tolerable_max]`, both ends inclusive. It always contains the ideal range |
| Outcome | The result of one rule for one crop: `PASS`, `WARN`, `EXCLUDE` or `SKIP` |
| Correctable warning | A `WARN` outcome from a rule whose `correctable` is `true` |
| Non-correctable warning | A `WARN` outcome from a rule whose `correctable` is `false` |

## 2. Core rule

**Whether a warning is correctable is decided only by the rule that produced it.** The agent MUST read `rules.<rule_name>.correctable` from `rules.json`. It MUST NOT infer it from the size of the difference, the crop, or the farmer's other values.

The agent MUST also read `rules.<rule_name>.outsideTolerable` (`"exclude"` or `"warn"`) and MUST NOT hard-code it.

## 3. Inputs

```python
class FarmerData(BaseModel):
    state: str
    season: Literal["Kharif", "Rabi", "Zaid"]
    soil_ph: float | None = None
    temperature_c: float | None = None
    nitrogen: float | None = None       # kg/ha
    phosphorus: float | None = None     # kg/ha
    potassium: float | None = None      # kg/ha
    irrigation_available: bool | None = None
```

Mapping from rule name to farmer field:

| Rule name | Farmer field |
|---|---|
| `season` | `state` and `season` |
| `soil_ph` | `soil_ph` |
| `temperature_c` | `temperature_c` |
| `water` | `irrigation_available` |
| `nitrogen`, `phosphorus`, `potassium` | the field with the same name |

If `state` or `season` is missing, the agent MUST stop and report an input error. It MUST NOT evaluate any crop.

An optional field is **missing** if it is `undefined` or `null`. It is **invalid** if it is not a finite number (or not a boolean for `irrigation_available`), or if a numeric nutrient, pH or temperature value is less than 0 for N, P, K or pH. Invalid values MUST be treated as missing for evaluation, and MUST be reported in `inputErrors`. They MUST NOT produce a warning or an exclusion.

## 4. Outcome of one rule

Evaluate every rule that exists for the crop in `rules.json`. A rule that is absent for the crop is not evaluated and is listed in `notChecked`.

Let `bad(rule)` mean: `EXCLUDE` if `rules.<rule>.outsideTolerable == "exclude"`, otherwise `WARN`.

### 4.1 `type: "range"` (`soil_ph`, `temperature_c`, `nitrogen`, `phosphorus`, `potassium`)

Let `v` be the farmer's value.

| # | Condition | Outcome |
|---|---|---|
| R1 | `v` is missing or invalid | `SKIP` |
| R2 | `ideal_min <= v <= ideal_max` | `PASS` |
| R3 | `v` not in ideal, and `tolerable_min <= v <= tolerable_max` | `WARN` |
| R4 | `v < tolerable_min` or `v > tolerable_max` | `bad(rule)` |

### 4.2 `type: "flag"` (`water`)

Let `need = crops.<crop>.water.irrigation_required` and `have = irrigation_available`.

| # | Condition | Outcome |
|---|---|---|
| F1 | `have` is missing or invalid | `SKIP` |
| F2 | `need == false` | `PASS` |
| F3 | `need == true` and `have == true` | `PASS` |
| F4 | `need == true` and `have == false` | `bad(rule)` |

### 4.3 `type: "category"` (`season`)

| # | Condition | Outcome |
|---|---|---|
| S1 | The crop has no `season` entry | `SKIP` |
| S2 | `season.states[state]` exists and contains the farmer's `season` | `PASS` |
| S3 | Otherwise (the state is not listed, or the season is not in that state's list) | `bad(rule)` |

## 5. Which outcomes are correctable and which are not

Every `WARN` carries `correctable = rules.<rule>.correctable`. With the current `rules.json` settings:

| Rule | `correctable` | `outsideTolerable` | Reason |
|---|---|---|---|
| `nitrogen` | `true` | `warn` | The farmer can add fertilizer |
| `phosphorus` | `true` | `warn` | The farmer can add fertilizer |
| `potassium` | `true` | `warn` | The farmer can add fertilizer |
| `soil_ph` | `false` | `exclude` | Cannot be fixed within the season |
| `temperature_c` | `false` | `exclude` | Cannot be changed by the farmer |
| `water` | `false` | `exclude` | Irrigation cannot be arranged within the season |
| `season` | `false` | `exclude` | The sowing window cannot be moved |

### 5.1 Every condition and its result

| Rule | Farmer value compared with the thresholds | Outcome | Correctable warning? | Non-correctable warning? |
|---|---|---|---|---|
| `nitrogen`, `phosphorus`, `potassium` | In ideal range | `PASS` | No | No |
| `nitrogen`, `phosphorus`, `potassium` | Outside ideal, inside tolerable (below `ideal_min` or above `ideal_max`) | `WARN` | **Yes** | No |
| `nitrogen`, `phosphorus`, `potassium` | Outside tolerable | `WARN` (because `outsideTolerable` is `warn`) | **Yes** | No |
| `nitrogen`, `phosphorus`, `potassium` | Missing or invalid | `SKIP` | No | No |
| `soil_ph`, `temperature_c` | In ideal range | `PASS` | No | No |
| `soil_ph`, `temperature_c` | Outside ideal, inside tolerable | `WARN` | No | **Yes** |
| `soil_ph`, `temperature_c` | Outside tolerable | `EXCLUDE` | No | No |
| `soil_ph`, `temperature_c` | Missing or invalid | `SKIP` | No | No |
| `water` | `need == false`, or `need == true` and `have == true` | `PASS` | No | No |
| `water` | `need == true` and `have == false` | `EXCLUDE` | No | No |
| `water` | `have` missing | `SKIP` | No | No |
| `season` | State and season listed | `PASS` | No | No |
| `season` | State or season not listed | `EXCLUDE` | No | No |
| `season` | Crop has no season entry | `SKIP` | No | No |

### 5.2 If the settings change

The table above follows from the settings in `rules.json`. The agent MUST NOT assume it. For any rule:

- `outsideTolerable == "warn"` turns the "outside tolerable" row into `WARN`, with `correctable` taken from the rule.
- `correctable == true` on `soil_ph`, `temperature_c`, `water` or `season` makes its warnings correctable.
- Rules added later follow the same logic with no code change, as long as they use `range`, `flag` or `category`.

## 6. Result for one crop

Combine the outcomes of all its evaluated rules:

| # | Condition | `status` | `tier` |
|---|---|---|---|
| C1 | At least one `EXCLUDE` | `excluded` | `null` |
| C2 | No `EXCLUDE`, no `WARN` | `pass` | `1` |
| C3 | No `EXCLUDE`, at least one `WARN`, and every `WARN` is correctable | `pass_with_warnings` | `1` |
| C4 | No `EXCLUDE`, and at least one non-correctable `WARN` | `pass_with_warnings` | `2` |

- Rules are evaluated independently. A `SKIP` never changes the status.
- The number of warnings does not change the tier. One non-correctable warning is enough for Tier 2.
- An excluded crop MUST list every exclusion, not just the first one.
- A crop MUST keep all of its warnings, correctable and non-correctable, in its result.

```python
class RuleWarning(BaseModel):
    rule: str
    correctable: bool
    direction: Literal[
        "below_ideal",
        "above_ideal",
        "below_tolerable",
        "above_tolerable",
        "not_listed",
        "irrigation_missing"
    ]
    value: float | bool | str | None = None
    message: str

class RuleExclusion(BaseModel):
    rule: str
    direction: str
    value: float | bool | str | None = None
    message: str

class RuleResult(BaseModel):
    crop: str
    status: Literal["pass", "pass_with_warnings", "excluded"]
    tier: Literal[1, 2] | None
    warnings: list[RuleWarning]
    exclusions: list[RuleExclusion]
    notChecked: list[str]
    inputErrors: list[str]
```

## 7. Pseudocode

```text
function evaluateCrop(crop, farmer, rules_json):
    results = []
    for rule_name in rules_json.rules:
        def = rules_json.rules[rule_name]
        entry = rules_json.crops[crop][rule_name]      # may be absent
        if entry is absent:
            notChecked.add(rule_name); continue
        outcome = evaluateRule(def, entry, farmer)       # sections 4.1 to 4.3
        if outcome == SKIP:
            notChecked.add(rule_name)
        elif outcome == WARN:
            warnings.add({rule: rule_name, correctable: def.correctable, ...})
        elif outcome == EXCLUDE:
            exclusions.add({rule: rule_name, ...})

    if exclusions is not empty:             return status=excluded, tier=null
    if warnings is empty:                   return status=pass, tier=1
    if any(w.correctable == false):         return status=pass_with_warnings, tier=2
    return status=pass_with_warnings, tier=1
```

## 8. Messages

Each warning and exclusion needs a short readable message. Suggested templates:

| Case | Template |
|---|---|
| Below ideal, inside tolerable | `{rule}: {value} is below the ideal range {ideal_min} to {ideal_max}` |
| Above ideal, inside tolerable | `{rule}: {value} is above the ideal range {ideal_min} to {ideal_max}` |
| Below tolerable | `{rule}: {value} is below the tolerable minimum {tolerable_min}` |
| Above tolerable | `{rule}: {value} is above the tolerable maximum {tolerable_max}` |
| Water | `water: this crop needs irrigation and none is available` |
| Season | `season: not grown in {state} during {season}` |

## 9. Test cases

Use this crop and these rule settings. All values are placeholders.

```json
{
  "rules": {
    "season":        { "type": "category", "correctable": false, "outsideTolerable": "exclude" },
    "soil_ph":       { "type": "range", "correctable": false, "outsideTolerable": "exclude" },
    "temperature_c": { "type": "range", "correctable": false, "outsideTolerable": "exclude" },
    "water":         { "type": "flag",  "correctable": false, "outsideTolerable": "exclude" },
    "nitrogen":      { "type": "range", "correctable": true,  "outsideTolerable": "warn" }
  },
  "crops": {
    "crop_a": {
      "soil_ph":       { "ideal": [6.0, 7.5], "tolerable": [5.0, 8.5] },
      "temperature_c": { "ideal": [20, 32],   "tolerable": [15, 38] },
      "nitrogen":      { "ideal": [280, 10000], "tolerable": [0, 10000] },
      "water":         { "irrigation_required": true },
      "season":        { "states": { "MH": ["Kharif"] } }
    },
    "crop_b": {
      "soil_ph":       { "ideal": [6.0, 7.5], "tolerable": [5.0, 8.5] }
    }
  }
}
```

Baseline farmer data: `state "MH"`, `season "Kharif"`, `soil_ph 6.5`, `temperature_c 25`, `nitrogen 300`, `irrigation_available true`. Each case changes only the listed fields.

| # | Change from baseline | Crop | status | tier | warnings (correctable) | exclusions | notChecked |
|---|---|---|---|---|---|---|---|
| 1 | none | crop_a | pass | 1 | none | none | none |
| 2 | `nitrogen 200` | crop_a | pass_with_warnings | 1 | nitrogen (true) | none | none |
| 3 | `nitrogen 0` | crop_a | pass_with_warnings | 1 | nitrogen (true) | none | none |
| 4 | `soil_ph 5.5` | crop_a | pass_with_warnings | 2 | soil_ph (false) | none | none |
| 5 | `soil_ph 5.5`, `nitrogen 200` | crop_a | pass_with_warnings | 2 | soil_ph (false), nitrogen (true) | none | none |
| 6 | `soil_ph 6.0` | crop_a | pass | 1 | none | none | none |
| 7 | `soil_ph 5.0` | crop_a | pass_with_warnings | 2 | soil_ph (false) | none | none |
| 8 | `soil_ph 4.99` | crop_a | excluded | null | none | soil_ph | none |
| 9 | `temperature_c 40` | crop_a | excluded | null | none | temperature_c | none |
| 10 | `irrigation_available false` | crop_a | excluded | null | none | water | none |
| 11 | `state "KA"` | crop_a | excluded | null | none | season | none |
| 12 | `season "Rabi"` | crop_a | excluded | null | none | season | none |
| 13 | `soil_ph 4.5`, `temperature_c 40` | crop_a | excluded | null | none | soil_ph, temperature_c | none |
| 14 | `nitrogen` missing | crop_a | pass | 1 | none | none | nitrogen |
| 15 | `nitrogen -5` | crop_a | pass | 1 | none | none | nitrogen; `inputErrors` lists nitrogen |
| 16 | `irrigation_available` missing | crop_a | pass | 1 | none | none | water |
| 17 | none | crop_b | pass | 1 | none | none | temperature_c, nitrogen, water, season |

## 10. Checks the agent MUST implement

1. Range boundaries are inclusive for both ideal and tolerable ranges (cases 6 and 7).
2. `correctable` and `outsideTolerable` come from `rules.json`, never from constants in code.
3. Tier is decided only by section 6, never by counting warnings.
4. A missing or invalid input is never a warning and never an exclusion.
5. The result lists all warnings and all exclusions.
6. When loading `rules.json`, fail with a clear error if a crop has a rule name that is not in the `rules` block, or if a range has `tolerable` not containing `ideal`.
7. Run the cases in section 9 as unit tests.

## Notes:
- Write the code into the `@src/utilities/rule_filter.py` file.
- Go through the `@rules.json` file first to understnand its structure and how to use it.
- Create a separate python file to store Pydantic models.
- Cosider input to be provided as a python dictionary, with crop names as keys and their corresponding probability scores as values.
- Write a function that takes the farmer's data (as the python dictionaty mentioned in above point) and the crop's name / id, and returns a what `Suitability Tier` it falls into.
