# Cindy's Zillow Module

## Run the pipeline
Open a terminal in the project directory. Use Python 3.11 or newer:

```bash
python3 -m pip install -r requirements-cindy.txt
python3 src/clean_zillow.py
```

The script saves consistently named copies of the original inputs in data/raw without modifying the top-level originals. Outputs are overwritten on each run; no manual CSV editing is required.

## Current team responsibilities
| Member | Responsibility |
|---|---|
| Cindy Zhang | Zillow cleaning, annual housing tables, and housing quality checks |
| Nick Wu | ACS income cleaning and Zillow-to-ACS geographic matching |
| Sally Sun | Mortgage rates, database construction, and pipeline integration |
| Tina Liang | Affordability metrics, analysis, visualization, and final report assembly |

## Deliverables
- src/clean_zillow.py: reproducible cleaning pipeline.
- data/processed/zillow_housing_annual_2019_2024.csv: annual housing table for Sally and Tina; unique key is zillow_region_id + year.
- data/interim/zillow_regions.csv: region metadata for Nick, including original names and ranks from both sources. This is not a completed CBSA crosswalk.
- data/interim/zillow_home_values_monthly_2019_2024.csv: monthly home-value table in long format.
- data/interim/zillow_rents_monthly_2019_2024.csv: monthly rent table in long format.
- reports/zillow_cleaning_summary.md: cleaning rules, observed statistics, field definitions, and a progress report paragraph.
- reports/zillow_cleaning_summary.json: machine-readable statistics and original input hashes.
- reports/zillow_missing_months_2019_2024.csv: missing-month records for all regions.
- reports/zillow_annual_coverage.csv: annual counts of valid observations.
- reports/zillow_coverage_sensitivity.csv: coverage comparison under 10-month and 12-month rules.
- reports/zillow_metadata_conflicts.csv: conflicting names or states for shared identifiers; currently contains headers only because no conflicts were found.
- reports/zillow_st_louis_verification.csv: independent annual-mean verification against the original monthly data.
- reports/cindy_next_steps.md: prioritized additional contributions and acceptance criteria.

## Verification
The built-in validation passed. A complete rerun produced identical hashes for all generated cleaning outputs. A separate synthetic check verified exclusion at 9 observed months and inclusion at 10 months.

## Shared conventions
Annual values require at least 10 valid months per measure. All regions and 2020 are retained; the final sample of approximately 100 metros has not been selected. Home values are in dollars; rents are in dollars per month. Income availability determines whether income-based measures can be calculated for a given year. CBSA matching, income integration, and database construction remain group tasks.

## Input acquisition
The inputs are user-provided Zillow Research snapshots from https://www.zillow.com/research/data/ . The script copies, reads, and transforms local files; it does not download remote data. The actual download date has not been independently verified. Preserve the data/raw snapshots to reproduce these results.

## November 12 extension: run everything
From the Cindy_Zillow directory:

```bash
python3 src/run_cindy_pipeline.py
```

This rebuilds the cleaning outputs, produces the coverage and sample review, independently checks annual values against raw inputs, and runs eight synthetic regression tests. To run tests alone:

```bash
python3 -m unittest discover -s tests -v
```

## New outputs and who should use them
| File | Purpose / recipient |
|---|---|
| reports/zillow_deepening_report.md | English interpretation of all extensions; Cindy and Tina |
| data/interim/zillow_sample_candidates.csv | All 907 regions with five-year and six-year housing eligibility; Nick |
| data/interim/zillow_top100_candidates_for_nick.csv | Top 100 candidates by supplied ZHVI SizeRank; Nick |
| data/processed/zillow_fixed_top100_housing_5years.csv | 500 housing-only records in five analysis years; Sally and Tina |
| data/processed/zillow_fixed_top100_housing_6years.csv | Same 100 candidate regions, including 2020; Tina |
| reports/zillow_threshold_comparison.csv | 10/12-month coverage by scope and period; Tina |
| reports/zillow_threshold_affected_regions.csv | Exact region-years removed under a 12-month rule |
| reports/zillow_rent_missing_patterns.csv | First/last valid months and missingness categories for all supplied ZORI regions |
| reports/zillow_rent_missing_pattern_summary.csv | Counts by missingness category |
| reports/zillow_sample_composition_comparison.csv | Available-each-year versus fixed-candidate unweighted housing means |
| reports/zillow_san_jose_2022_monthly.csv | Original months supporting the missing-month sensitivity example |
| reports/zillow_monthly_change_review.csv | 41 changes flagged for review, not confirmed errors |
| reports/zillow_validation.json | Independent checks of 9,804 source region-year measures |
| reports/zillow_extension_validation.json | Cross-checks of new candidate, pattern, and threshold outputs |
| reports/zillow_deepening_summary.json | Machine-readable extension statistics |
| tests/test_zillow.py | Eight reusable synthetic tests |

The five-year sample remains provisional until Nick confirms ACS coverage and geographic comparability. A complete housing history does not establish complete income data or stable geographic boundaries. Do not edit generated review CSVs to store permanent decisions; keep human decisions in a separate file keyed by source, region ID, and date.

## New scripts
- src/deepen_zillow.py: candidates, fixed samples, missingness patterns, threshold comparison, and change flags.
- src/verify_zillow.py: independent raw-to-output checks; St. Louis is checked here rather than required by the cleaning pipeline.
- src/run_cindy_pipeline.py: one-command rebuild and test entry point.

The original snapshot filenames and data hashes remain recorded in the cleaning summary. All analysis remains in nominal dollars; these outputs are not affordability measures.
