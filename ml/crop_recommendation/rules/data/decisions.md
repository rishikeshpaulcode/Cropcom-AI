# CropCom AI development data

Use the files in `data/` as inputs to the planned build. All 31 crop labels have six rows each in `ranges.csv`. The 44 rows in `seasons.csv` cover 22 crops. The log records each crop and rule, including skipped season checks. No runtime rules file is included.

## Reading the filter results

Section 8 makes seasonal coverage important. Once a crop has a season row, every unlisted state and season combination is excluded. These records reflect historical reporting. They cannot establish that cultivation elsewhere is impossible. For example, grapes have only an Andhra Pradesh Kharif record in this extract. The filter will exclude grapes in Maharashtra. Use this data for software tests only.

The following crops have no qualifying rows. Their season checks should be skipped.

| Crop IDs | Reason |
|---|---|
| Tea, Coffee, Rubber, Coconut, apple, watermelon | Annual records, records outside the window or no qualifying seasonal area |
| Peas | The combined peas and beans category cannot establish pea area. Separate vegetable pea records did not qualify. |
| Adzuki Beans, muskmelon | No separate seasonal area series identified |

## How the values were chosen

- EcoCrop optimal and absolute bounds map directly to ideal and tolerable limits. Temperature is interpreted as growing-season °C for development. Confirm the input period before deployment. Use pearl millet (bajra), white jute, Arabica coffee, upland cotton, sweet orange and generic banana as representative labels. The log lists all scientific names and EcoPort codes.
- TNAU available-soil N, P and K medium-class lower limits are shared across crops. Verify soil-test units before use. Fertilizer doses and oxide equivalents are different measures. The cap of 10000 is a test setting.
- Water is true for grapes, muskmelon, papaya and watermelon based on explicit irrigation instructions in the selected guides. A false flag means a rainfed system is documented somewhere. Local water needs vary. Per the plan, a failed water check excludes the crop.
- The season cutoff is 100 hectares per year on average over a five-year window. District areas are summed per state, crop and season, then divided by five. Missing annual records contribute zero to this screening calculation. Summer maps to Zaid. Whole Year, Autumn and Winter are left unmapped. Historical territorial boundaries may differ from current ones. Both former DH territories map to DH.
- Use a minimum of three and maximum of five crops for shortlist tests. These values are outside the data files.

## Seasonal data provenance

The DES PDF in the plan was unavailable. The primary extract is [India Agriculture Crop Production](https://www.kaggle.com/datasets/pyatakov/india-agriculture-crop-production) by Oleg Pyatakov, compiled from Ministry of Agriculture and Farmers Welfare statistics. The 2014–15 through 2018–19 window avoids the two final years flagged as incomplete. The source declares [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Its adapted entries are shared under that license. The adaptation aggregates district areas, selects qualifying combinations and remaps labels. Review licensing before commercial use.

For crops without a separate primary series, the [historical district CSV](https://github.com/Vishnukurra101/crop-production-india/blob/main/crop_production.csv) provides a secondary window of 2010–2014. Its provenance and reuse terms require verification before release. Each crop uses one season source. See the log for area means, labels and URLs. Review seasonal coverage and irrigation assumptions with an agricultural specialist before farmer use.
