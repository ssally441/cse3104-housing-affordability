"""Build an auditable SQLite database without dropping unmatched housing rows."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
import os
from pathlib import Path
import sqlite3

from common import (ROOT, YEARS, INCOME_YEARS, boolean, cbsa, integer, number,
                    read_csv, require, sha256, unique, write_csv, write_json)


def crosswalk_index(rows):
    """Expand validity windows; fail on overlapping mappings rather than duplicating a join."""
    result = {}
    for row in rows:
        start, end = integer(row['valid_from_year'], 'from year'), integer(row['valid_to_year'], 'to year')
        require(start <= end, 'Crosswalk has reversed validity window')
        require(start in YEARS and end in YEARS, 'Crosswalk year outside study period')
        cbsa(row['cbsa_code'])
        stable = boolean(row['cross_year_comparable_2020_2023'], 'geography screen')
        old_share = number(row['old_area_retained_fraction'], 'old land fraction', allow_zero=True)
        new_share = number(row['new_area_from_old_fraction'], 'new land fraction', allow_zero=True)
        require(max(old_share, new_share) <= 1.000001, 'Land fraction greater than one')
        require(not stable or min(old_share, new_share) >= .99 - 1e-6, 'Geography screen disagrees with overlap')
        for year in range(start, end + 1):
            key = row['zillow_region_id'], year
            require(key not in result, f'Overlapping crosswalk validity windows for {key}')
            result[key] = row
    return result


def insert_dicts(db, table, rows):
    if not rows:
        return
    fields = list(rows[0])
    # Only fixed, program-authored table and column names are passed here.
    sql = f"INSERT INTO {table} ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})"
    db.executemany(sql, [tuple(row[field] for field in fields) for row in rows])


def parse_housing(rows):
    unique(rows, ['zillow_region_id', 'year'], 'Housing')
    parsed = []
    for row in rows:
        year = integer(row['year'], 'housing year')
        require(year in YEARS, 'Housing year outside study period')
        hmonths = integer(row['home_months_observed'], 'home months')
        rmonths = integer(row['rent_months_observed'], 'rent months')
        require(0 <= hmonths <= 12 and 0 <= rmonths <= 12, 'Housing observation count out of range')
        home = number(row['home_value'], 'home value', nullable=True)
        rent = number(row['monthly_rent'], 'monthly rent', nullable=True)
        require((home is not None) == (hmonths >= 10), 'Home value and coverage disagree')
        require((rent is not None) == (rmonths >= 10), 'Rent and coverage disagree')
        complete = boolean(row['complete_housing'], 'complete housing')
        require(complete == int(home is not None and rent is not None), 'Incorrect complete_housing flag')
        parsed.append({'zillow_region_id': row['zillow_region_id'], 'year': year,
                       'region_name': row['region_name'], 'state_name': row['state_name'] or None,
                       'home_value': home, 'monthly_rent': rent,
                       'home_months_observed': hmonths, 'rent_months_observed': rmonths,
                       'housing_source': row['housing_source'], 'complete_housing': complete,
                       'metadata_review_required': boolean(row['metadata_review_required'], 'metadata review')})
    return parsed


def parse_income(rows):
    unique(rows, ['cbsa_code', 'year'], 'Income')
    parsed = []
    for row in rows:
        year = integer(row['year'], 'income year')
        require(year in INCOME_YEARS, 'Unexpected income year; 2020 must stay missing')
        estimate = number(row['median_household_income'], 'income', nullable=True)
        require((estimate is not None) == (row['income_status'] == 'valid'), 'Income status disagrees with value')
        parsed.append({'cbsa_code': cbsa(row['cbsa_code']), 'year': year, 'acs_name': row['acs_name'],
                       'median_household_income': estimate,
                       'income_moe': number(row['income_moe'], 'income margin of error', nullable=True, allow_zero=True),
                       'acs_geo_id': row['acs_geo_id'], 'income_status': row['income_status']})
    return parsed


def build_database(root=ROOT):
    root = Path(root)
    cindy, nick = root/'modules/cindy_zillow', root/'modules/nick_acs'
    housing = parse_housing(read_csv(cindy/'data/processed/zillow_housing_annual_2019_2024.csv'))
    income = parse_income(read_csv(nick/'data/processed/income_annual_2019_2024.csv'))
    crosswalk = read_csv(nick/'data/interim/geography_crosswalk.csv')
    index = crosswalk_index(crosswalk)
    region_rows = read_csv(cindy/'data/interim/zillow_regions.csv')
    unique(region_rows, ['zillow_region_id'], 'Region')
    regions = [{'zillow_region_id': row['zillow_region_id'], 'region_name': row['region_name'],
                'state_name': row['state_name'] or None,
                'source_metadata_json': json.dumps(row, sort_keys=True)} for row in region_rows]
    samples = read_csv(nick/'data/interim/provisional_fixed100_stable_candidates.csv')
    unique(samples, ['zillow_region_id'], 'Candidate sample')
    selected = {row['zillow_region_id'] for row in samples}
    require(selected <= {row['zillow_region_id'] for row in regions}, 'Unknown candidate region')
    require(selected, 'Candidate sample is empty')
    raw_counts = Counter((row['cbsa_code'], year) for (_, year), row in index.items())
    stable_counts = Counter((row['cbsa_code'], year) for (_, year), row in index.items()
                            if boolean(row['cross_year_comparable_2020_2023'], 'geography screen'))
    require(all(n == 1 for n in stable_counts.values()), 'CBSA-year collision remains after geography screen')
    for year in YEARS:
        matched = [index.get((rid, year)) for rid in selected]
        require(all(matched), f'Candidate sample lacks a mapping in {year}')
        require(len({row['cbsa_code'] for row in matched}) == len(selected), 'Candidate CBSA-year keys not unique')
        require(all(row['cross_year_comparable_2020_2023'] == 'True' for row in matched), 'Candidate fails geography screen')

    mapped_housing = []
    for row in housing:
        match = index.get((row['zillow_region_id'], row['year']))
        code = match['cbsa_code'] if match else None
        stable = boolean(match['cross_year_comparable_2020_2023'], 'geography screen') if match else 0
        mapped_housing.append({**row, 'cbsa_code': code,
                               'mapping_status': match['review_status'] if match else 'unmatched',
                               'mapping_candidates_for_cbsa_year': raw_counts[code, row['year']] if code else 0,
                               'geography_screen_pass': stable,
                               'screened_candidates_for_cbsa_year': stable_counts[code, row['year']] if code else 0,
                               'in_provisional_sample': int(row['zillow_region_id'] in selected)})
    require(len(mapped_housing) == len(housing), 'Mapping changed housing row count')

    annual_rows = read_csv(root/'data/processed/mortgage_annual_2019_2024.csv')
    unique(annual_rows, ['year'], 'Mortgage')
    rates = []
    for row in annual_rows:
        record = dict(row)
        for key in ['year', 'weeks_observed', 'weeks_missing', 'source_rows']:
            record[key] = integer(row[key], key)
        for key in ['mortgage_rate_pct', 'mortgage_rate_decimal', 'monthly_rate_decimal']:
            record[key] = number(row[key], key, allow_zero=True)
        require(record['mortgage_rate_pct'] <= 100, 'Annual mortgage rate exceeds 100 percent')
        require(math.isclose(record['mortgage_rate_decimal'], record['mortgage_rate_pct']/100, abs_tol=1e-14), 'Annual rate units disagree')
        require(math.isclose(record['monthly_rate_decimal'], record['mortgage_rate_pct']/1200, abs_tol=1e-14), 'Monthly rate units disagree')
        require(record['weeks_observed'] > 0 and record['weeks_missing'] >= 0 and record['source_rows'] == record['weeks_observed'] + record['weeks_missing'], 'Mortgage observation counts disagree')
        rates.append(record)
    require({row['year'] for row in rates} == set(YEARS), 'Missing annual mortgage year')

    # Keep latest names for display; per-year source labels remain in income and crosswalk.
    names = {}
    for row in sorted(income, key=lambda row: (row['year'], row['cbsa_code'])):
        names[row['cbsa_code']] = row['acs_name']
    for row in crosswalk:
        names.setdefault(row['cbsa_code'], row['acs_name'])
    metros = [{'cbsa_code': code, 'latest_acs_name': name} for code, name in sorted(names.items())]
    normalized_crosswalk = [
        {'zillow_region_id': row['zillow_region_id'], 'cbsa_code': row['cbsa_code'],
         'valid_from_year': int(row['valid_from_year']), 'valid_to_year': int(row['valid_to_year']),
         'review_status': row['review_status'],
         'geography_screen_pass': boolean(row['cross_year_comparable_2020_2023'], 'geography screen'),
         'old_area_retained_fraction': float(row['old_area_retained_fraction']),
         'new_area_from_old_fraction': float(row['new_area_from_old_fraction']),
         'source_metadata_json': json.dumps(row, sort_keys=True)} for row in crosswalk]

    processed = root/'data/processed'
    processed.mkdir(parents=True, exist_ok=True)
    database = processed/'housing_affordability.sqlite'
    temporary = processed/'housing_affordability.sqlite.tmp'
    if temporary.exists():
        temporary.unlink()
    db = sqlite3.connect(temporary)
    db.row_factory = sqlite3.Row
    try:
        db.executescript((root/'src/schema.sql').read_text())
        with db:
            insert_dicts(db, 'metro', metros)
            insert_dicts(db, 'zillow_region', regions)
            insert_dicts(db, 'geography_crosswalk', normalized_crosswalk)
            insert_dicts(db, 'income_annual', income)
            insert_dicts(db, 'mortgage_annual', rates)
            insert_dicts(db, 'provisional_sample', [{'zillow_region_id': row['zillow_region_id'],
                          'source_metadata_json': json.dumps(row, sort_keys=True)} for row in samples])
            unmatched = read_csv(nick/'reports/unmatched_zillow_regions.csv')
            insert_dicts(db, 'unmatched_geography', [{'zillow_region_id': row['zillow_region_id'], 'reason': row['reason']} for row in unmatched])
            insert_dicts(db, 'housing_annual', mapped_housing)
            # LEFT joins preserve every source housing row. Boundary-review rows remain audit-only.
            joined = [dict(row) for row in db.execute('''
                SELECT h.*, i.median_household_income, i.income_moe,
                       COALESCE(i.income_status, CASE WHEN h.year=2020 THEN 'not_available_2020'
                           WHEN h.cbsa_code IS NULL THEN 'unmatched_geography' ELSE 'missing_income' END) AS income_status,
                       m.mortgage_rate_pct, m.mortgage_rate_decimal, m.monthly_rate_decimal, m.weeks_observed
                FROM housing_annual h
                LEFT JOIN income_annual i ON h.cbsa_code=i.cbsa_code AND h.year=i.year
                LEFT JOIN mortgage_annual m ON h.year=m.year
                ORDER BY h.zillow_region_id,h.year''')]
            require(len(joined) == len(housing), 'Income/rate join changed housing row count')
            fact = []
            keep = ['zillow_region_id', 'year', 'region_name', 'state_name', 'cbsa_code', 'home_value',
                    'monthly_rent', 'home_months_observed', 'rent_months_observed', 'median_household_income',
                    'income_moe', 'mortgage_rate_pct', 'mortgage_rate_decimal', 'monthly_rate_decimal',
                    'weeks_observed', 'housing_source', 'mapping_status', 'income_status',
                    'mapping_candidates_for_cbsa_year', 'geography_screen_pass', 'screened_candidates_for_cbsa_year',
                    'in_provisional_sample']
            for row in joined:
                complete = all(row[key] is not None for key in ['home_value', 'monthly_rent', 'median_household_income', 'mortgage_rate_pct'])
                reasons = []
                if row['cbsa_code'] is None: reasons.append('unmatched_geography')
                if row['cbsa_code'] is not None and not row['geography_screen_pass']: reasons.append('boundary_change_review')
                if row['geography_screen_pass'] and row['screened_candidates_for_cbsa_year'] != 1: reasons.append('screened_cbsa_collision')
                if row['metadata_review_required']: reasons.append('housing_metadata_review')
                if row['home_value'] is None: reasons.append('insufficient_home_coverage')
                if row['monthly_rent'] is None: reasons.append('insufficient_rent_coverage')
                if row['median_household_income'] is None: reasons.append(row['income_status'])
                fact.append({**{key: row[key] for key in keep}, 'complete_inputs': int(complete),
                             'analysis_eligible': int(complete and not reasons), 'sample_status': 'provisional',
                             'geography_finalized': 0, 'exclusion_reasons': ';'.join(reasons)})
            insert_dicts(db, 'affordability', fact)
            require(not db.execute('PRAGMA foreign_key_check').fetchall(), 'Foreign key check failed')
            source_hashes = {}
            for folder in [root/'data/raw', cindy/'data/raw', nick/'data/raw']:
                for path in sorted(folder.iterdir()):
                    if path.is_file() and not path.name.startswith('.'):
                        source_hashes[str(path.relative_to(root))] = sha256(path)
            metadata = {'schema_version': '1', 'study_years': list(YEARS), 'income_years': list(INCOME_YEARS),
                        'sample_status': 'provisional', 'geography_finalized': False,
                        'affordability_table': 'Integrated inputs only; Tina owns indicator calculations.',
                        'housing_primary_key': 'zillow_region_id, year; preserves unmatched and colliding audit mappings.',
                        'geographic_policy': 'Keep all raw mappings for audit; analysis requires Nick\'s 99 percent bidirectional land-area screen and unique screened CBSA-year keys.',
                        'raw_sha256': source_hashes}
            insert_dicts(db, 'pipeline_metadata', [{'key': key, 'value': json.dumps(value, sort_keys=True)} for key, value in metadata.items()])
        require(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'SQLite integrity check failed')
        rows = [dict(row) for row in db.execute('SELECT * FROM affordability ORDER BY zillow_region_id,year')]
        sample = [dict(row) for row in db.execute('SELECT * FROM analysis_sample ORDER BY zillow_region_id,year')]
        sample_all = [dict(row) for row in db.execute('SELECT * FROM selected_sample_all_years ORDER BY zillow_region_id,year')]
        counts = {name: db.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0]
                  for name in ['metro', 'zillow_region', 'geography_crosswalk', 'income_annual', 'mortgage_annual',
                               'provisional_sample', 'unmatched_geography', 'housing_annual', 'affordability', 'analysis_sample']}
        collisions = [dict(row) for row in db.execute('''
            SELECT year,cbsa_code,COUNT(*) AS mapped_zillow_regions,
                   SUM(geography_screen_pass) AS geographically_screened_regions,
                   GROUP_CONCAT(region_name,'; ') AS zillow_names
            FROM housing_annual WHERE cbsa_code IS NOT NULL
            GROUP BY year,cbsa_code HAVING COUNT(*)>1 ORDER BY year,cbsa_code''')]
        coverage = [dict(row) for row in db.execute('''
            SELECT year,COUNT(*) AS housing_rows,SUM(cbsa_code IS NOT NULL) AS mapped_rows,
                   SUM(home_value IS NOT NULL AND monthly_rent IS NOT NULL) AS complete_housing_rows,
                   SUM(median_household_income IS NOT NULL) AS income_present_rows,
                   SUM(complete_inputs) AS complete_input_rows,SUM(analysis_eligible) AS screened_complete_rows,
                   SUM(in_provisional_sample) AS selected_sample_rows,
                   SUM(in_provisional_sample * analysis_eligible) AS selected_complete_rows
            FROM affordability GROUP BY year ORDER BY year''')]
    except Exception:
        db.close()
        temporary.unlink(missing_ok=True)
        raise
    else:
        db.close()
        os.replace(temporary, database)

    for filename, data in [('integrated_all_regions_2019_2024.csv', rows),
                           ('analysis_inputs_provisional100_5years.csv', sample),
                           ('selected_provisional100_6years.csv', sample_all)]:
        write_csv(processed/filename, data, list(rows[0]))
    write_csv(root/'reports/cbsa_mapping_collisions.csv', collisions,
              ['year', 'cbsa_code', 'mapped_zillow_regions', 'geographically_screened_regions', 'zillow_names'])
    write_csv(root/'reports/data_quality_summary.csv', coverage, list(coverage[0]))
    result = {'status': 'passed', 'row_counts': counts, 'housing_rows_before_mapping': len(housing),
              'housing_rows_after_mapping': len(mapped_housing), 'housing_rows_after_income_and_rate_joins': len(rows),
              'mapping_collision_cbsa_year_groups': len(collisions),
              'mapping_collision_housing_rows': sum(row['mapped_zillow_regions'] for row in collisions),
              'analysis_sample_status': 'provisional; geographic vintage review remains open',
              'geography_finalized': False, 'database': 'data/processed/housing_affordability.sqlite'}
    write_json(root/'reports/database_build_summary.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    result = build_database(parser.parse_args().root)
    print(json.dumps(result, indent=2))
