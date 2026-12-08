# Nick Wu — ACS income and Zillow–ACS geography handoff

Run from the `Nick_ACS` folder:

```bash
python3 src/clean_acs.py
```

Python 3.11 or newer is sufficient; no third-party packages or API key are needed. The script reads saved raw snapshots and overwrites generated CSV/JSON files. It does not redownload data. Raw-file SHA-256 hashes are in `reports/nick_validation.json`.

## Inputs and provenance

The Census API requires a key, so this module uses the public [ACS table-based Summary File](https://www.census.gov/programs-surveys/acs/data/summary-file.html). The input table is B19013 (median household income in the past 12 months) from the **ACS 1-Year Detailed Tables**, for 2019, 2021, 2022, 2023, and 2024. Every year includes estimate and margin of error. The 2019 prototype geography file is Latin-1 CSV and uses `DADSID` to join the data file; 2021–2024 geography files are UTF-8 pipe-delimited and use `GEO_ID`. The retained geography is summary level 310, component 00, with names ending `Metro Area`. 2020 ACS 1-Year income is absent from the project analysis.

Original download paths:

- `https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/1YRData/acsdt1y2019-b19013.dat`
- `https://www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/Geos20191YR.csv`
- For 2021–2024: `https://www2.census.gov/programs-surveys/acs/summary_file/{year}/table-based-SF/data/1YRData/acsdt1y{year}-b19013.dat`
- For 2021–2024: `https://www2.census.gov/programs-surveys/acs/summary_file/{year}/table-based-SF/documentation/Geos{year}1YR.txt`
- [Zillow's published CountyCrossWalk_Zillow.csv](https://files.zillowstatic.com/research/public/CountyCrossWalk_Zillow.csv), which provides `MetroRegionID_Zillow` and `CBSACode`. Its age is not stated in the file.
- [Census 2020-to-2023 CBSA relationship file](https://www2.census.gov/geo/docs/maps-data/data/rel2020/cbsa/acs23_cbsa20_cbsa23_natl.txt). See the [record layout](https://www.census.gov/programs-surveys/geography/technical-documentation/records-layout/CBSA-record-layout.html).
- Cindy's `zillow_sample_candidates.csv`, `zillow_top100_candidates_for_nick.csv`, and `zillow_regions.csv`, copied without edits from the supplied `Cindy_Zillow-20261114T044539Z-1-001.zip`.

## Outputs

| File | Contents |
|---|---|
| `data/processed/income_annual_2019_2024.csv` | All ACS metro income rows; unique `(cbsa_code, year)` |
| `data/interim/geography_crosswalk.csv` | Zillow–ACS mappings for all mapped Zillow regions, with 2019–2022 and 2023–2024 validity windows |
| `data/interim/geography_crosswalk_top100.csv` | Same mapping, restricted to Cindy's original top 100 housing candidates |
| `data/processed/top100_income_coverage.csv` | Five ACS years for the original top 100, including boundary review flags |
| `data/interim/provisional_fixed100_stable_candidates.csv` | Fixed 100-region candidate sample after housing, income, and 2020–2023 geography screening |
| `data/processed/provisional_fixed100_income_5years.csv` | 500 income observations for that fixed candidate sample |
| `reports/unmatched_zillow_regions.csv` | Zillow regions without a verified metro successor, with reason |
| `reports/nick_validation.json` | Row counts, match statistics, and raw hashes |
| `reports/nick_handoff.md` | Interpretation, limitations, and handoff instructions |

The crosswalk has **two rows per Zillow region**. Join on `zillow_region_id` and require `year BETWEEN valid_from_year AND valid_to_year`; then join ACS on `(cbsa_code, year)`. Do not join the crosswalk on `zillow_region_id` alone, as that would duplicate each housing row. ACS income and MOE are annual dollars in each survey year's inflation-adjusted dollars, not all in 2024 dollars. A blank income value indicates suppression or missingness; none are present among retained metro rows in these five snapshots.

`zillow_source_label_differs=True` flags a published Zillow crosswalk name that differs from the supplied Zillow snapshot's name. There are 10 such cases in the original top 100. Their code link is unique, but keep this flag in the audit and inspect the current ACS title before relying on a text label.

## Sample rule and limits

The provisional fixed 100 regions are selected in ascending Zillow ZHVI `SizeRank` among regions with five eligible housing years, five valid ACS income years, a unique mapping in Zillow's published crosswalk, and at least 99% land-area overlap **in both directions** between the 2020 and 2023 CBSA delineations. This is a project screening rule, not a Census threshold. It retains 72 of Cindy's original top 100 and adds 28 lower-ranked housing-eligible regions. These ranks are from the supplied Zillow snapshot, not 2019 population ranks.

This land-area screen cannot prove population composition was unchanged. The downloaded relationship file compares 2020 and 2023 delineations; it does not itself validate 2019-to-2020 comparability. Zillow's published crosswalk identifies region codes but does not document whether the current Zillow time series is re-tabulated to each year's ACS boundaries. The team should review these limits before calling the sample final, especially for endpoint growth comparisons. The original top 100 remains available with all 28 boundary-change flags if the team chooses a different inclusion policy.

The work in this module covers Nick's income cleaning and geographic matching. Sally can join the accepted mapping and income table to Cindy's housing table; Tina can use the selected fixed candidate sample only after the team approves its geographic rule. Nick's report paragraph is in `reports/nick_handoff.md` and should be combined with actual work reported by the other members.
