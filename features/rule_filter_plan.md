# Rule Filter: Plan

Feature of CropCom AI's crop recommendation. This plan covers the rule filter only.

## 1. Purpose

The filter removes crops that are not feasible for the farmer's situation. It does not rank crops, so scoring stays with the models.

It runs before the shortlist. Score all crops with the recommender, discard those that fail, then take the top 3–5.

## 2. Where it fits

1. Get the recommender's probability for every crop.
2. Run the rule filter and remove excluded crops.
3. Sort Tier 1 crops by recommender probability.
4. Take Tier 1 crops up to the maximum shortlist size, for example 5.
5. If the shortlist has fewer than the minimum size, for example 3, fill the remaining slots from Tier 2, again sorted by recommender probability.
6. Attach each crop's warnings to the shortlist result.

| Tier | Crops |
|---|---|
| Tier 1 | Pass, or only correctable warnings |
| Tier 2 | At least one non-correctable warning |
| Removed | Excluded |

## 3. Finalized reference data

These values are fixed inputs. Every CSV and JSON file must use them exactly as written.

### 3.1 Crops (31)

```
['rice', 'wheat', 'Mung Bean', 'Tea', 'millet', 'maize', 'Lentil', 'Jute', 'Coffee', 'Cotton', 'Ground Nut', 'Peas', 'Rubber', 'Sugarcane', 'Tobacco', 'Kidney Beans', 'Moth Beans', 'Coconut', 'Black gram', 'Adzuki Beans', 'Pigeon Peas', 'Chickpea', 'banana', 'grapes', 'apple', 'mango', 'muskmelon', 'orange', 'papaya', 'pomegranate', 'watermelon']
```

These are the `crop_id` values. Matching is case-sensitive and the spelling must be identical to the recommender's labels.

### 3.2 State codes (36)

```
State_Name,State_Code
Andhra Pradesh,AP
Arunachal Pradesh,AR
Assam,AS
Bihar,BR
Chhattisgarh,CG
Goa,GA
Gujarat,GJ
Haryana,HR
Himachal Pradesh,HP
Jharkhand,JH
Karnataka,KA
Kerala,KL
Madhya Pradesh,MP
Maharashtra,MH
Manipur,MN
Meghalaya,ML
Mizoram,MZ
Nagaland,NL
Odisha,OD
Punjab,PB
Rajasthan,RJ
Sikkim,SK
Tamil Nadu,TN
Telangana,TS
Tripura,TR
Uttar Pradesh,UP
Uttarakhand,UK
West Bengal,WB
Andaman and Nicobar Islands,AN
Chandigarh,CH
Dadra and Nagar Haveli and Daman and Diu,DH
Delhi,DL
Jammu and Kashmir,JK
Ladakh,LA
Lakshadweep,LD
Puducherry,PY
```

The app must send the same code when the farmer selects a state. Datasets that use state names need a name-to-code lookup.

### 3.3 Seasons

```
["Kharif", "Rabi", "Zaid"]
```

Use these spellings and capitalization exactly.

## 4. Runtime inputs

| Input | Used by rule | Required |
|---|---|---|
| State code | `season` | Yes |
| Season | `season` | Yes |
| Soil pH | `soil_ph` | No |
| Temperature (°C) | `temperature_c` | No |
| Nitrogen, phosphorus, potassium (kg/ha) | `nitrogen`, `phosphorus`, `potassium` | No |
| Irrigation available (true or false) | `water` | No |

If state or season is missing, stop and ask for it. A missing optional input skips its rule, and the rule is listed as "not checked". A missing input never excludes a crop.

## 5. Required files

### 5.1 Layout (proposed)

```text
rule_filter/
├── data/
│   ├── rule_definitions.json   # rule settings, written by hand
│   ├── ranges.csv              # range and water rows, one per crop and rule
│   ├── seasons.csv             # season rows, one per crop and season
│   └── thresholds_log.csv      # optional: where each number came from; not read by the script
├── build_rules.py              # CSV and JSON in, rules.json out
└── rules.json                  # generated; never edited by hand
```

`rules.json` is bundled with the app. The runtime evaluator and shortlist function live in the app code and read only `rules.json`.

### 5.2 `rule_definitions.json`

Defines each rule once for all crops. Only the `rules` block is copied into `rules.json`.

```json
{
  "rules": {
    "season":        { "type": "category", "correctable": false, "outsideTolerable": "exclude" },
    "soil_ph":       { "type": "range", "unit": "pH",    "correctable": false, "outsideTolerable": "exclude" },
    "temperature_c": { "type": "range", "unit": "°C",    "correctable": false, "outsideTolerable": "exclude" },
    "water":         { "type": "flag",                   "correctable": false, "outsideTolerable": "exclude" },
    "nitrogen":      { "type": "range", "unit": "kg/ha", "correctable": true,  "outsideTolerable": "warn" },
    "phosphorus":    { "type": "range", "unit": "kg/ha", "correctable": true,  "outsideTolerable": "warn" },
    "potassium":     { "type": "range", "unit": "kg/ha", "correctable": true,  "outsideTolerable": "warn" }
  }
}
```

| Field | Meaning |
|---|---|
| `type` | `range` (numbers), `flag` (true or false), or `category` (season by state) |
| `unit` | Unit of the numbers. Must match the farmer's input |
| `correctable` | `true` if the farmer can fix the problem within the season. Decides the tier |
| `outsideTolerable` | What happens outside the tolerable range: `exclude` removes the crop, `warn` only adds a warning |

### 5.3 `ranges.csv`

One row per crop and rule, for every rule of type `range` or `flag`.

| Column | Range rows | Water row |
|---|---|---|
| `crop_id` | A crop from section 3.1 | Same |
| `rule` | `soil_ph`, `temperature_c`, `nitrogen`, `phosphorus` or `potassium` | `water` |
| `ideal_min`, `ideal_max` | Numbers | Blank |
| `tolerable_min`, `tolerable_max` | Numbers | Blank |
| `unit` | Same as in `rule_definitions.json` | Blank |
| `irrigation_required` | Blank | `true` or `false` |

```csv
crop_id,rule,ideal_min,ideal_max,tolerable_min,tolerable_max,unit,irrigation_required
crop_a,soil_ph,6.0,7.5,5.0,8.5,pH,
crop_a,temperature_c,20,32,15,38,°C,
crop_a,water,,,,,,false
```

The values above are placeholders.

### 5.4 `seasons.csv`

One row per crop and season. The `states` column holds one or more state codes joined by `|`.

| Column | Content |
|---|---|
| `crop_id` | A crop from section 3.1 |
| `season` | One of `Kharif`, `Rabi`, `Zaid` |
| `states` | State codes from section 3.2, for example `MH|KA|TN` |

```csv
crop_id,season,states
crop_a,Kharif,MH|KA|TN
crop_a,Rabi,PB|UP
crop_b,Rabi,MH|KA|PB|UP
```

A crop grown in several seasons has one row for each season. The same state may appear in more than one of its rows, but only once per season.

### 5.5 `thresholds_log.csv` (optional)

Not read by the script. It records where each number came from.

```csv
crop_id,rule,source,date_accessed
crop_a,soil_ph,Source name or link,2026-12-26
```

## 6. Rules for creating the CSV data

### 6.1 General

1. Use UTF-8 and a single header row, with the column names exactly as in sections 5.3 and 5.4.
2. Use only `crop_id` values from section 3.1, state codes from section 3.2 and season names from section 3.3.
3. Put no comments, notes or extra columns in the CSVs. Write notes in `thresholds_log.csv`.
4. Use `.` as the decimal separator and no thousands separators.
5. Never guess a value. If a number cannot be sourced, **leave out the whole row**, not just the cell. The rule is then "not checked" for that crop.
6. Do not leave a numeric cell blank in a range row. The script stops with an error if it finds one.

### 6.2 Sources

Every number must come from a published source or from the project's own data, and must be listed in `thresholds_log.csv`.

| Rule | Source | Mapping |
|---|---|---|
| `temperature_c`, `soil_ph` | [FAO EcoCrop](https://www.fao.org/land-water/resources/tools/databases/ecocrop/en) data sheets | Optimal min and max become `ideal_min` and `ideal_max`. Absolute min and max become `tolerable_min` and `tolerable_max` |
| `nitrogen`, `phosphorus`, `potassium` | Soil fertility rating classes | Lower limit of "medium" becomes `ideal_min`. See 6.4 |
| `season` | State-wise, season-wise crop area data | See 6.5 |
| `irrigation_required` | ICAR or state agricultural university crop guides | `true` only where the source says the crop needs irrigation |

If two sources disagree, choose one, write the choice in `thresholds_log.csv`, and do not mix numbers from both sources for one rule.

### 6.3 `ranges.csv` rules

1. A range row needs four numbers with `tolerable_min <= ideal_min <= ideal_max <= tolerable_max`.
2. The `unit` must equal the unit in `rule_definitions.json`.
3. `irrigation_required` must be blank in a range row.
4. A `water` row must have the four range columns and `unit` blank, and `irrigation_required` set to `true` or `false`.
5. Only one row for each crop and rule.
6. A rule must exist in `rule_definitions.json`.

### 6.4 N, P, K rules

1. Soil rating classes are the same for every crop, so use the same four numbers for all crops until crop-specific sources are found.
2. `ideal_min` is the lower limit of the "medium" class. `tolerable_min` is `0`.
3. The classes have no upper limit, so use one fixed cap for `ideal_max` and `tolerable_max`, and use the same cap everywhere. A value of `10000` is suggested.
4. Use the unit `kg/ha`.
5. A value below `ideal_min` then gives a warning, because these rules have `outsideTolerable: warn`.

Two sources list different class limits (see section 10). Pick one and log the choice.

### 6.5 `seasons.csv` rules

1. Include a state in a crop's season row only when the source shows non-trivial area for that crop, state and season. Choose the area limit once, and write it in `thresholds_log.csv`.
2. Join state codes with `|` and no spaces around it.
3. Do not repeat a state code within one crop and season.
4. Convert state names to codes with the table in section 3.2. A source row for "Dadra and Nagar Haveli" or "Daman and Diu" maps to `DH`, which is one combined state.
5. If a source covers only some seasons, write rows only for those seasons. Do not copy one season's states into another.
6. If a crop has no season source, write no `season` rows for it.

## 7. How `rules.json` is generated

`build_rules.py` reads three files and writes one `rules.json` for all crops. Nobody edits `rules.json` by hand.

### 7.1 Steps

1. Set the four path constants at the top of the script to the real file locations, and set `RULES_VERSION`.
2. Run `python build_rules.py`.
3. The script reads `ranges.csv`. For each row:
   - If `irrigation_required` is filled, it stores `{"irrigation_required": true/false}`.
   - Otherwise it stores `{"ideal": [min, max], "tolerable": [min, max]}`, after checking that the tolerable range contains the ideal range.
4. The script reads `seasons.csv`. For each row, it adds the season under every state code in `states`.
5. It copies the `rules` block from `rule_definitions.json`.
6. It writes the whole document, with crops sorted by name, as compact JSON.

### 7.2 Output structure

```json
{
  "schemaVersion": 1,
  "rulesVersion": "2026.12.1",
  "rules": { "season": { "type": "category", "correctable": false, "outsideTolerable": "exclude" } },
  "crops": {
    "crop_a": {
      "soil_ph": { "ideal": [6.0, 7.5], "tolerable": [5.0, 8.5] },
      "water": { "irrigation_required": false },
      "season": { "states": { "MH": ["Kharif"], "PB": ["Rabi"] } }
    }
  }
}
```

A crop appears in `rules.json` if it has at least one row in either CSV. A crop with a rule missing from its object has that rule skipped at runtime.

### 7.3 What the script does not check

The script checks only that each tolerable range contains its ideal range. It does **not** check the following, so the rules in section 6 must be followed by hand:

- Crop IDs, state codes, season names and rule names
- Units
- Duplicate rows or duplicate states in a season
- Blank cells in range rows (these are not reported clearly: the build stops with a Python error)
- The value in `irrigation_required`: only `true` (any capitalization) is stored as true, so a typo is stored as false

Anything outside these cases is written as is.

### 7.4 Rebuild and release

1. Edit the CSVs.
2. Run the script and read the printed crop count.
3. Run the tests in section 9.
4. Bump `RULES_VERSION` and copy `rules.json` into the app.
5. Log the `rulesVersion` with every recommendation.

## 8. Runtime evaluation

The evaluator is a pure function: `(inputs, rules) → result for each crop`. It makes no network calls.

| Rule type | Result |
|---|---|
| `range` | Value in `ideal`: pass. In `tolerable` but outside `ideal`: warning. Outside `tolerable`: exclude or warning, per `outsideTolerable` |
| `flag` (`water`) | If `irrigation_required` is true and the farmer has no irrigation: exclude or warning, per `outsideTolerable` |
| `category` (`season`) | If the crop has season rules and the farmer's state and season are not listed: exclude or warning, per `outsideTolerable`. If the crop has no season rules: not checked |

Combining the results:

- Any exclusion removes the crop.
- Otherwise the crop passes, with its warnings attached.
- A warning from a rule with `correctable: false` puts the crop in Tier 2.
- Every warning and exclusion carries the rule name and a readable message.

Output per crop:

```ts
type RuleResult = {
  crop: string;
  status: "pass" | "pass_with_warnings" | "excluded";
  tier: 1 | 2 | null;
  warnings: { rule: string; message: string; correctable: boolean }[];
  exclusions: { rule: string; message: string }[];
  notChecked: string[];
};
```

## 9. Testing

- Test values exactly at the ideal and tolerable limits.
- Test missing inputs, and a crop with a missing rule.
- Test season checks for a listed state, an unlisted state and a crop with no season rows.
- Test that a nutrient below `ideal_min` gives a correctable warning and keeps the crop in Tier 1.
- Test the shortlist: Tier 1 fills it, Tier 2 is needed, fewer crops than the minimum, no crops, ties.
- Run the build on a small sample, and compare the output with the structure in section 7.2.
- After each build, check that every crop in section 3.1 appears, and that no other crop does.

## 10. Open decisions and known data issues

| Item | Issue |
|---|---|
| Zaid season | One government source of season-wise area has only Kharif and Rabi. A crop with season rows but none for Zaid is excluded in Zaid. Decide whether to skip the season rule in Zaid or find Zaid data |
| N, P, K unit | The class limits are in kg/ha. Confirm that the farmer input and the recommender use the same unit, or convert |
| N, P, K limits | The ICAR IISS article gives N 280 and 560, P 10 and 25, K 120 and 280. TNAU's chart gives N 240 and 480, P 11 and 22, K 110 and 280. Choose one |
| EcoCrop temperature | The sheets show no unit, and the values are probably mean temperatures during growth. Confirm what the farmer's temperature input represents |
| Ambiguous crops | "millet", "Jute", "Coffee" and "Cotton" each cover more than one species. Decide which species each label means |
| Missing sources | Some crops may have no usable temperature, pH or season source. Their rows are left out and the rule is not checked |
| Water rule | Decide whether `irrigation_required: true` should exclude or only warn when the farmer has no irrigation |
| Shortlist size | Set the minimum and maximum |

## 11. Implementation steps

| Step | Task | Result |
|---|---|---|
| 1 | Settle the open decisions in section 10 | A decisions note |
| 2 | Create `rule_definitions.json` | Rule settings |
| 3 | Create `ranges.csv` and `seasons.csv` following section 6 | Source data |
| 4 | Fill `thresholds_log.csv` as each row is added | Source log |
| 5 | Run `build_rules.py` and review the output | `rules.json` |
| 6 | Write the evaluator and the shortlist function | App code |
| 7 | Write the tests from section 9 | Passing tests |
| 8 | Load `rules.json` in the app and connect the farmer inputs | Working feature |
| 9 | Have an agricultural scientist review the CSVs before release | Reviewed rules |
| 10 | Release, and log the rules version with each recommendation | Review data |

## 12. Sources

- [FAO EcoCrop](https://www.fao.org/land-water/resources/tools/databases/ecocrop/en)
- [ICAR IISS: soil fertility rating](https://iiss.icar.gov.in/eMagazine/v4i1/12.pdf)
- [TNAU: soil rating chart](https://agritech.tnau.ac.in/agriculture/agri_soil_rating.html)
- [DES: normal estimates of area, production and yield, 2017-18 to 2021-22](https://desagri.gov.in/wp-content/uploads/2023/05/Normal-Estimates-2017-18-to-2021-22-2-1.pdf)
