# Cindy - Zillow Cleaning and Handoff Notes

## Completed work
- Preserved the supplied originals and saved unchanged, consistently named copies in data/raw. SHA-256 hashes are recorded in the accompanying JSON file.
- Retained RegionType=msa and all 72 months from January 2019 through December 2024; reshaped wide tables into long format.
- Validated identifiers, unique keys, numeric types, positive values, date coverage, and merge row counts. No invalid numeric values requiring correction were found.
- Preserved missing values without zero filling or interpolation. Annual means require at least 10 valid months per measure; observation counts are retained.
- Joined housing tables on Zillow RegionID using an outer join to preserve differences in source coverage.
- Retained 2020. The final sample of approximately 100 metros has not been selected, and ACS/CBSA matching has not been performed.

## Observed statistics
| Measure | ZHVI home values | ZORI rents |
|---|---:|---:|
| Original rows, including national aggregate | 895 | 741 |
| Metropolitan regions | 894 | 740 |
| Monthly records, including missing values | 64368 | 53280 |
| Missing monthly values | 18 | 25068 |
| Valid annual values | 5362 | 2284 |
| Annual records with fewer than 10 valid months | 2 | 2156 |

The merged table contains 907 regions and 5442 region-year records. Of these, 2251 have valid annual values for both housing measures. These are housing-only records, not the final affordability sample; income has not been matched.

## Fields and units
- zillow_region_id: string identifier assigned by Zillow, not a CBSA code.
- region_name / state_name: ZHVI metadata where available, otherwise ZORI metadata.
- home_value: annual mean of available monthly ZHVI values, in dollars; not an average transaction price.
- monthly_rent: annual mean of available monthly ZORI values, in dollars per month; not yet multiplied by 12.
- home_months_observed / rent_months_observed: valid monthly observation counts; zero when the source has no record.
- housing_source: both / left_only / right_only identifies source coverage. Both does not guarantee complete numeric values.
- complete_housing: both annual housing values are valid; does not indicate income availability.
- metadata_source / metadata_review_required: selected metadata source and review flag.
- The region table retains each source's original names, state fields, and SizeRank. Do not describe these ranks as 2019 population ranks.

## Geographic review and team handoff
There are 0 shared identifiers with conflicting names or state fields. See zillow_metadata_conflicts.csv, which contains only headers if there are no conflicts. Matching names do not establish geographic equivalence with ACS.
- Cindy: Zillow cleaning, housing coverage checks, and housing data documentation.
- Nick: ACS income cleaning and geographic matching; use data/interim/zillow_regions.csv to build and review the crosswalk.
- Sally: mortgage rates, database construction, and pipeline integration after geographic mapping.
- Tina: affordability metrics, analysis, visualization, and final report assembly. Multiply monthly_rent by 12 when calculating annual rent-to-income ratios.

## Validation and coverage sensitivity
All built-in cleaning checks passed. Run python3 src/verify_zillow.py for the independent St. Louis calculation and full-table raw-to-output checks. See zillow_validation.json and zillow_st_louis_verification.csv for that separate validation. December values and annual means must not be confused.
See zillow_coverage_sensitivity.csv for the sample coverage comparison under 10-month and 12-month thresholds. This is a coverage comparison, not an affordability or ranking sensitivity analysis.

## Progress report paragraph
We cleaned the Zillow ZHVI and ZORI datasets by retaining metropolitan-area records from January 2019 through December 2024 and reshaping monthly columns into long-format tables. We validated region-month uniqueness and numeric values, documented missing observations, and calculated annual means requiring at least 10 valid months per measure. Missing values were preserved rather than replaced with zeros. An outer join produced 5,442 region-year records across 907 Zillow regions; 2,251 records have valid annual values for both housing measures. These are housing-only records and have not yet been matched to ACS income. We retained source coverage, monthly observation counts, and geographic metadata for subsequent matching and database integration.

## Remaining group work
ACS matching, selection of the final approximately 100 metros, income and mortgage integration, SQLite storage, affordability metrics, the dashboard, and the final one-page group PDF are outside the completed Cindy module.

## Reproduction
Run python3 src/clean_zillow.py from the project root. Existing raw copies are reused; outputs are regenerated in a fixed order. Python and pandas are required. This run used pandas 3.1.0.
