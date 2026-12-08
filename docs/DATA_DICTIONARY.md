# Database and analysis inputs

The analysis release adds `affordability_metrics`, keyed by Zillow region ID and year, and the 500-row `analysis_metrics` view. `affordability` remains the integrated input table. The six-year metric CSV contains 600 rows with null 2020 indicators. The five-year metric CSV contains 500 complete observations.

| Added metric field | Unit |
| --- | --- |
| `annual_rent` | Dollars per year, monthly rent times 12 |
| `loan_principal` | Dollars, home value times 0.8 |
| `monthly_principal_interest` | Estimated dollars per month for a 30-year loan at that year's annual-average rate |
| `price_to_income_ratio` | Multiples of annual income |
| `rent_to_income_ratio` | Fraction of annual income; multiply by 100 to display percent |
| `mortgage_payment_burden` | Fraction of annual income; principal and interest only |
| `down_payment_fraction` | 0.20 for the official results |
| `loan_term_years` | 30 for the official results |

All three indicators are null in 2020. A difference of 0.05 in either income-share metric is five percentage points. Rankings use higher values for greater burden. Within a year, mortgage and price-to-income rankings coincide under the common national rate and loan assumptions. See `docs/TINA_HANDOFF.md` for interpretation and limitations.

The SQLite database is `data/processed/housing_affordability.sqlite`. CSV nulls are empty fields; SQL nulls are `NULL`. No missing housing, income, or rate is represented by zero.

## Tables and keys

| Table or view | Key or grain | Meaning |
| --- | --- | --- |
| `metro` | `cbsa_code` | CBSA identifiers and latest available display names; historical labels are retained in income and crosswalk records |
| `zillow_region` | `zillow_region_id` | Zillow source identity and complete source metadata as JSON |
| `geography_crosswalk` | `zillow_region_id, valid_from_year` | Mapping to a CBSA with an inclusive validity window and original review metadata |
| `housing_annual` | `zillow_region_id, year` | All source housing rows with time-specific mapping and coverage flags |
| `income_annual` | `cbsa_code, year` | ACS income estimates and margins of error; 2020 is absent |
| `mortgage_annual` | `year` | National annual rate and observation counts |
| `provisional_sample` | `zillow_region_id` | The 100 source-selected candidate regions and original selection metadata |
| `unmatched_geography` | `zillow_region_id` | Original unmatched-region reasons |
| `affordability` | `zillow_region_id, year` | Integrated housing, income, and mortgage inputs with eligibility flags; indicator calculations are not included |
| `housing_cbsa_annual` | Unique `cbsa_code, year` after screening | Housing records whose geographic screen passes and whose screened mapping is unique |
| `analysis_sample` | Unique Zillow-year and CBSA-year | Selected candidate regions with complete inputs, screened geography, and valid income years |
| `selected_sample_all_years` | `zillow_region_id, year` | All six years for selected regions, including 2020 with null income |
| `pipeline_metadata` | `key` | Raw-file hashes, version, study scope, and geographic policy |

The suggested CBSA-year primary key cannot safely represent the full housing audit universe: unmatched regions have no CBSA, and several candidate mappings share a CBSA. Retaining Zillow-year identity prevents dropped records or arbitrary deduplication. A unique partial index enforces CBSA-year uniqueness among the geographically screened mappings.

## Main numeric fields

| Field | Unit and interpretation |
| --- | --- |
| `home_value` | Annual average of observed monthly ZHVI, nominal dollars; at least 10 months required |
| `monthly_rent` | Annual average of observed monthly ZORI, dollars per month; multiply by 12 for annual rent |
| `home_months_observed` | Number of valid monthly home values, 0-12 |
| `rent_months_observed` | Number of valid monthly rents, 0-12 |
| `median_household_income` | ACS median annual household income in each survey year's dollars; all years have not been converted to 2024 dollars |
| `income_moe` | ACS source margin of error in the same year's dollars |
| `mortgage_rate_pct` | Simple average of valid weekly national 30-year fixed rates, in percentage points; 6.5 means 6.5 percent |
| `mortgage_rate_decimal` | `mortgage_rate_pct / 100`; 6.5 percent becomes 0.065 |
| `monthly_rate_decimal` | `mortgage_rate_pct / 1200` for the planned monthly mortgage formula |
| `weeks_observed` | Valid weekly rate observations used in the annual mean |
| `weeks_missing` | Source weekly rows with missing rate values; no interpolation |
| `source_rows` | Valid plus missing rate rows in that calendar year |

## Eligibility and audit fields

| Field | Meaning |
| --- | --- |
| `mapping_status` | Original crosswalk review status, or `unmatched` |
| `mapping_candidates_for_cbsa_year` | Number of source Zillow mappings targeting this CBSA-year before screening |
| `geography_screen_pass` | Original 99 percent bidirectional 2020-to-2023 land-overlap screen passed; this is not final geography approval |
| `screened_candidates_for_cbsa_year` | Number of mappings to this CBSA-year that pass that screen; must equal one for analysis |
| `income_status` | Valid source estimate, missing income, unmatched geography, or `not_available_2020` |
| `complete_inputs` | Home value, monthly rent, income, and rate are present; completeness alone does not establish geographic eligibility |
| `analysis_eligible` | Complete inputs and no listed exclusion reasons under the provisional geographic policy |
| `in_provisional_sample` | Region belongs to the fixed 100-region candidate set |
| `sample_status` | Always `provisional` in this release |
| `geography_finalized` | Always zero; boundary vintage and earlier delineation checks remain open |
| `exclusion_reasons` | Semicolon-separated missingness and geographic reasons; full audit rows with such flags should not enter analysis |

The full `affordability` table can attach an income estimate to a boundary-review mapping for audit. That does not mean the estimate is geographically appropriate for that Zillow region. Use `analysis_sample` for the selected, screened preliminary data.

## Join rules

1. Start with every source housing row.
2. Match Zillow RegionID and require `year BETWEEN valid_from_year AND valid_to_year`. Overlapping validity windows cause a failure.
3. Left join income on `(cbsa_code, year)`. Retain unmatched housing and the missing 2020 income.
4. Left join the national mortgage rate on `year` only.
5. Apply eligibility and sample membership after preserving all source rows and recording join counts.

## Example use

```python
import sqlite3
import pandas as pd

with sqlite3.connect('data/processed/housing_affordability.sqlite') as db:
    inputs = pd.read_sql_query(
        'SELECT * FROM analysis_sample ORDER BY zillow_region_id, year', db
    )
```

```sql
-- Coverage counts by year
SELECT year, COUNT(*) AS housing_rows,
       SUM(complete_inputs) AS complete_rows,
       SUM(in_provisional_sample * analysis_eligible) AS sample_rows
FROM affordability
GROUP BY year;

-- Full six-year candidate trends with 2020 income explicitly null
SELECT region_name, year, home_value, monthly_rent,
       median_household_income, mortgage_rate_pct
FROM selected_sample_all_years
ORDER BY region_name, year;
```
