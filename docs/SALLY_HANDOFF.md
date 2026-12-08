# Mortgage rates and database integration handoff

The rates, database, integrated input tables, unified runner, and validation program requested in the work plan are complete. Start with the root README and run `python run_pipeline.py` from the package folder after installing requirements.

## Completed results

- Cleaned the supplied FRED mortgage-rate snapshot. The six annual rates use 313 weekly study-period observations: 52 per year except 53 in 2020. None of the 313 rate values is missing. Rates remain in percentage points and also have explicit annual and monthly decimal conversions.
- Built SQLite tables and indexes for source housing, income, geographic mappings, rates, sample membership, integrated inputs, and provenance.
- Preserved all 5,442 housing rows from 907 Zillow regions through temporal mapping and left joins. Income contains 1,962 source CBSA-year observations. The selected preliminary analysis table contains 500 complete records, covering 100 regions in 2019 and 2021-2024. The six-year selected export contains 600 records and preserves null 2020 income.
- Added a single entry point that rebuilds the existing modules before cleaning rates, constructing the database, and validating outputs. Existing contributor scripts remain unchanged.
- Added independent source-to-database reconciliation, CSV readback checks, 12 integration tests, and saved validation reports. The housing module's existing eight tests also run.

## Geographic issue found during integration

The full crosswalk has 21 shared-CBSA mapping groups in 2023 and 21 in 2024, affecting 86 housing rows in total. Examples include Cleveland and Ashtabula sharing the new Cleveland code, plus very small land-overlap successor candidates for some smaller regions. These source mappings are retained for audit rather than forced into one CBSA-year housing row.

The original geographic screen is applied to identify usable preliminary matches, and screened CBSA-year keys are verified to be unique. This preserves the existing 100-region candidate sample without accepting the unscreened small-overlap alternatives. The full audit table uses Zillow-year identity, while the screened housing view and selected analysis view have unique CBSA-year keys.

No sample has been declared geographically final. The 2019-to-2020 delineation comparison, Zillow boundary vintage, and existing monthly-change flags remain open for group review. National mortgage rates also do not capture regional lending differences.

## Handoff for the next analysis module

Use `data/processed/analysis_inputs_provisional100_5years.csv` or SQLite's `analysis_sample` view. This table already includes housing, income, income margin of error, rates, observation counts, sample membership, and geographic flags. Do not repeat the crosswalk join or inner join the raw modules again.

Calculate the three planned indicators in the analysis module. Annual rent is 12 times `monthly_rent`; income is annual. Use decimal rates in the 30-year mortgage formula and document the 20 percent down payment assumption and excluded taxes, insurance, maintenance, and HOA charges. Missing income must produce missing income-based indicators. No indicator values or plots are fabricated in this delivery.

## Suggested report wording

We cleaned the FRED 30-year mortgage-rate snapshot for 2019-2024 and calculated annual averages from 313 valid weekly observations, retaining observation counts and explicit rate units. We built a reproducible SQLite database that integrates the housing, income, geographic crosswalk, and rate tables. Temporal mappings and left joins preserve all 5,442 housing region-year rows; a fixed provisional sample provides 500 complete input records across 100 regions and five income years. We retained 2020 housing and mortgage data with missing income, documented shared-CBSA mappings, and validated unique screened keys, source values, rate conversions, and join counts. The unified pipeline rebuilds these outputs from the saved raw snapshots. Geographic review and the planned affordability indicators and visualizations remain the next steps.

## Evidence

- `reports/fred_cleaning_summary.json`
- `reports/database_build_summary.json`
- `reports/validation_results.json`
- `reports/data_quality_summary.csv`
- `reports/cbsa_mapping_collisions.csv`
- `reports/reproducibility_check.json`
- `reports/run_logs/`
