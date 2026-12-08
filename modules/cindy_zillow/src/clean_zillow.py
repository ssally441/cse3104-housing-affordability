"""Rebuild Cindy's Zillow deliverables: python3 src/clean_zillow.py."""
from pathlib import Path
import hashlib
import json
import shutil
import math
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw'
INTERIM = ROOT / 'data/interim'
PROCESSED = ROOT / 'data/processed'
REPORTS = ROOT / 'reports'
MIN_MONTHS = 10
SOURCES = {
    'ZHVI': ('Metro_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month (1).csv', 'zillow_metro_home_values_monthly.csv', 'home_value', 'home_months_observed'),
    'ZORI': ('Metro_zori_uc_sfrcondomfr_sm_month.csv', 'zillow_metro_rents_monthly.csv', 'monthly_rent', 'rent_months_observed'),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def clean(source, filename, value, count):
    raw = pd.read_csv(filename, dtype={'RegionID': 'string'})
    require(set(['RegionID', 'RegionName', 'RegionType', 'SizeRank', 'StateName']).issubset(raw), 'Missing required columns')
    df = raw.loc[raw.RegionType.eq('msa')].copy()
    require(df.RegionID.notna().all() and not df.RegionID.duplicated().any(), 'Invalid region IDs')
    dates = [c for c in df if len(c) == 10 and c[4] == '-' and c[7] == '-' and '2019-01-01' <= c <= '2024-12-31']
    periods = pd.to_datetime(dates, errors='raise').to_period('M')
    require(set(periods) == set(pd.period_range('2019-01', '2024-12', freq='M')) and len(periods) == 72, 'Expected exactly 72 distinct months')
    meta = df[['RegionID', 'RegionName', 'StateName', 'SizeRank']].rename(columns={'RegionID': 'zillow_region_id', 'RegionName': 'region_name', 'StateName': 'state_name', 'SizeRank': 'size_rank'})
    long = df.melt(id_vars=['RegionID'], value_vars=dates, var_name='date', value_name=value).rename(columns={'RegionID': 'zillow_region_id'})
    long['date'] = pd.to_datetime(long.date)
    numeric = pd.to_numeric(long[value], errors='coerce')
    require(not (long[value].notna() & numeric.isna()).any(), f'{source}: unexpected non-numeric value')
    require(numeric.dropna().map(math.isfinite).all(), f'{source}: non-finite value')
    require(numeric.dropna().gt(0).all(), f'{source}: non-positive value')
    long[value] = numeric
    long['year'] = long.date.dt.year
    require(not long.duplicated(['zillow_region_id', 'date']).any(), 'Duplicate region-month')
    long = long.merge(meta, on='zillow_region_id', validate='many_to_one').sort_values(['zillow_region_id', 'date'])
    annual = long.groupby(['zillow_region_id', 'year'], as_index=False).agg(**{value: (value, 'mean'), count: (value, 'count')})
    annual.loc[annual[count] < MIN_MONTHS, value] = float('nan')
    missing = long.loc[long[value].isna(), ['zillow_region_id', 'region_name', 'date', 'year']].assign(source=source)
    stats = {'raw_rows': len(raw), 'raw_columns': len(raw.columns), 'metro_regions': len(meta), 'monthly_rows': len(long), 'missing_months': len(missing), 'annual_rows': len(annual), 'annual_values_valid': int(annual[value].notna().sum()), 'annual_values_below_10_months': int((annual[count] < MIN_MONTHS).sum())}
    return meta, long, annual, missing, stats


def main():
    for folder in [RAW, INTERIM, PROCESSED, REPORTS]:
        folder.mkdir(parents=True, exist_ok=True)
    results, provenance = {}, []
    for source, (original, canonical, value, count) in SOURCES.items():
        target = RAW / canonical
        if not target.exists():
            candidate = ROOT / original
            if not candidate.exists():
                candidate = ROOT / canonical
            require(candidate.exists(), f'Missing input: {canonical}')
            shutil.copy2(candidate, target)
        provenance.append({'source': source, 'original_filename': original, 'raw_path': str(target.relative_to(ROOT)), 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'source_url': 'https://www.zillow.com/research/data/', 'acquisition': 'User-provided local snapshot; script copies and imports it, does not download data.', 'download_date': 'Not independently verified'})
        results[source] = clean(source, target, value, count)
    hm, hl, ha, hmissing, hs = results['ZHVI']
    rm, rl, ra, rmissing, rs = results['ZORI']
    regions = hm.merge(rm, on='zillow_region_id', how='outer', suffixes=('_zhvi', '_zori'), validate='one_to_one', indicator='region_source')
    both = regions.region_source.eq('both')
    conflicts = regions.loc[both & ((regions.region_name_zhvi.fillna('') != regions.region_name_zori.fillna('')) | (regions.state_name_zhvi.fillna('') != regions.state_name_zori.fillna('')))].copy()
    regions['region_name'] = regions.region_name_zhvi.combine_first(regions.region_name_zori)
    regions['state_name'] = regions.state_name_zhvi.combine_first(regions.state_name_zori)
    regions['metadata_source'] = regions.region_source.map({'both': 'ZHVI', 'left_only': 'ZHVI', 'right_only': 'ZORI'})
    regions['metadata_review_required'] = regions.zillow_region_id.isin(conflicts.zillow_region_id)
    for col in ['size_rank_zhvi', 'size_rank_zori']:
        regions[col] = regions[col].astype('Int64')
    regions = regions.sort_values('zillow_region_id')
    annual = ha.merge(ra, on=['zillow_region_id', 'year'], how='outer', validate='one_to_one', indicator='housing_source')
    annual = annual.merge(regions[['zillow_region_id', 'region_name', 'state_name', 'metadata_source', 'metadata_review_required']], on='zillow_region_id', validate='many_to_one')
    for col in ['home_months_observed', 'rent_months_observed']:
        annual[col] = annual[col].fillna(0).astype(int)
    annual['complete_housing'] = annual.home_value.notna() & annual.monthly_rent.notna()
    annual = annual.sort_values(['zillow_region_id', 'year'])
    require(not annual.duplicated(['zillow_region_id', 'year']).any(), 'Duplicate annual key')
    require(set(annual.year) == set(range(2019, 2025)), 'Invalid annual years')
    require(len(annual) == len(regions) * 6, 'Unexpected merge row count')
    for value, count in [('home_value', 'home_months_observed'), ('monthly_rent', 'rent_months_observed')]:
        require(annual[count].between(0, 12).all(), 'Invalid coverage')
        require(annual.loc[annual[count] < MIN_MONTHS, value].isna().all(), 'Coverage threshold violated')
        require(annual.loc[annual[count] >= MIN_MONTHS, value].notna().all(), 'Unexpected missing annual mean')
    missing = pd.concat([hmissing, rmissing], ignore_index=True).sort_values(['source', 'zillow_region_id', 'date'])
    coverage = annual.groupby('year', as_index=False).agg(total_region_years=('zillow_region_id', 'size'), valid_home_values=('home_value', 'count'), valid_rents=('monthly_rent', 'count'), complete_housing=('complete_housing', 'sum'))
    sensitivity = []
    for threshold in [10, 12]:
        valid = annual.home_months_observed.ge(threshold) & annual.rent_months_observed.ge(threshold)
        sensitivity.append({'minimum_months': threshold, 'complete_region_years': int(valid.sum()), 'regions_complete_all_six_years': int(valid.groupby(annual.zillow_region_id).all().sum())})
    for frame, path in [(hl, INTERIM/'zillow_home_values_monthly_2019_2024.csv'), (rl, INTERIM/'zillow_rents_monthly_2019_2024.csv'), (regions, INTERIM/'zillow_regions.csv'), (annual, PROCESSED/'zillow_housing_annual_2019_2024.csv'), (missing, REPORTS/'zillow_missing_months_2019_2024.csv'), (conflicts, REPORTS/'zillow_metadata_conflicts.csv'), (coverage, REPORTS/'zillow_annual_coverage.csv'), (pd.DataFrame(sensitivity), REPORTS/'zillow_coverage_sensitivity.csv')]:
        frame.to_csv(path, index=False)
    summary = {'minimum_valid_months': MIN_MONTHS, 'sources': {'ZHVI': hs, 'ZORI': rs}, 'union_regions': len(regions), 'annual_rows': len(annual), 'complete_housing_rows': int(annual.complete_housing.sum()), 'metadata_conflicts': len(conflicts), 'region_source_counts': {str(k): int(v) for k, v in regions.region_source.value_counts().items()}, 'checks_passed': True, 'provenance': provenance}
    (REPORTS/'zillow_cleaning_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
    report = f'''# Cindy - Zillow Cleaning and Handoff Notes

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
| Original rows, including national aggregate | {hs['raw_rows']} | {rs['raw_rows']} |
| Metropolitan regions | {hs['metro_regions']} | {rs['metro_regions']} |
| Monthly records, including missing values | {hs['monthly_rows']} | {rs['monthly_rows']} |
| Missing monthly values | {hs['missing_months']} | {rs['missing_months']} |
| Valid annual values | {hs['annual_values_valid']} | {rs['annual_values_valid']} |
| Annual records with fewer than 10 valid months | {hs['annual_values_below_10_months']} | {rs['annual_values_below_10_months']} |

The merged table contains {len(regions)} regions and {len(annual)} region-year records. Of these, {int(annual.complete_housing.sum())} have valid annual values for both housing measures. These are housing-only records, not the final affordability sample; income has not been matched.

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
There are {len(conflicts)} shared identifiers with conflicting names or state fields. See zillow_metadata_conflicts.csv, which contains only headers if there are no conflicts. Matching names do not establish geographic equivalence with ACS.
- Cindy: Zillow cleaning, housing coverage checks, and housing data documentation.
- Nick: ACS income cleaning and geographic matching; use data/interim/zillow_regions.csv to build and review the crosswalk.
- Sally: mortgage rates, database construction, and pipeline integration after geographic mapping.
- Tina: affordability metrics, analysis, visualization, and final report assembly. Multiply monthly_rent by 12 when calculating annual rent-to-income ratios.

## Validation and coverage sensitivity
All built-in cleaning checks passed. Run python3 src/verify_zillow.py for the independent St. Louis calculation and full-table raw-to-output checks. See zillow_validation.json and zillow_st_louis_verification.csv for that separate validation. December values and annual means must not be confused.
See zillow_coverage_sensitivity.csv for the sample coverage comparison under 10-month and 12-month thresholds. This is a coverage comparison, not an affordability or ranking sensitivity analysis.

## Progress report paragraph
We cleaned the Zillow ZHVI and ZORI datasets by retaining metropolitan-area records from January 2019 through December 2024 and reshaping monthly columns into long-format tables. We validated region-month uniqueness and numeric values, documented missing observations, and calculated annual means requiring at least 10 valid months per measure. Missing values were preserved rather than replaced with zeros. An outer join produced {len(annual):,} region-year records across {len(regions):,} Zillow regions; {int(annual.complete_housing.sum()):,} records have valid annual values for both housing measures. These are housing-only records and have not yet been matched to ACS income. We retained source coverage, monthly observation counts, and geographic metadata for subsequent matching and database integration.

## Remaining group work
ACS matching, selection of the final approximately 100 metros, income and mortgage integration, SQLite storage, affordability metrics, the dashboard, and the final one-page group PDF are outside the completed Cindy module.

## Reproduction
Run python3 src/clean_zillow.py from the project root. Existing raw copies are reused; outputs are regenerated in a fixed order. Python and pandas are required. This run used pandas {pd.__version__}.
'''
    (REPORTS/'zillow_cleaning_summary.md').write_text(report)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
