"""Independently reconcile raw inputs, module outputs, joins, and SQLite."""
from __future__ import annotations
import argparse
from collections import defaultdict
from datetime import date
import json
import math
from pathlib import Path
import sqlite3
from common import ROOT, YEARS, INCOME_YEARS, read_csv, require, sha256, write_json


def same_number(actual, expected):
    if expected is None or expected == '':
        return actual is None
    return actual is not None and math.isclose(float(actual), float(expected), rel_tol=1e-12, abs_tol=1e-8)


def validate(root=ROOT):
    root = Path(root)
    path = root/'data/processed/housing_affordability.sqlite'
    checks = []
    def check(ok, message):
        require(ok, message)
        checks.append(message)
    db = sqlite3.connect(f'{path.resolve().as_uri()}?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    try:
        check(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'SQLite integrity check')
        check(not db.execute('PRAGMA foreign_key_check').fetchall(), 'SQLite foreign key check')
        source_housing = read_csv(root/'modules/cindy_zillow/data/processed/zillow_housing_annual_2019_2024.csv')
        housing = {(r['zillow_region_id'], r['year']): dict(r) for r in db.execute('SELECT * FROM housing_annual')}
        fact = {(r['zillow_region_id'], r['year']): dict(r) for r in db.execute('SELECT * FROM affordability')}
        expected_keys = {(r['zillow_region_id'], int(r['year'])) for r in source_housing}
        check(len(source_housing) == len(expected_keys), 'Unique source housing keys')
        check(set(housing) == set(fact) == expected_keys, 'All housing keys preserved through left joins')
        for r in source_housing:
            key = r['zillow_region_id'], int(r['year'])
            for field in ['home_value', 'monthly_rent']:
                require(same_number(housing[key][field], r[field]) and same_number(fact[key][field], r[field]), f'Housing value changed: {key} {field}')
            for field in ['home_months_observed', 'rent_months_observed']:
                require(housing[key][field] == fact[key][field] == int(r[field]), f'Coverage changed: {key}')
        checks.append('Every housing value, missing value, and monthly count preserved')
        source_income = read_csv(root/'modules/nick_acs/data/processed/income_annual_2019_2024.csv')
        income = {(r['cbsa_code'], int(r['year'])): r for r in source_income}
        stored_income = {(r['cbsa_code'], r['year']): dict(r) for r in db.execute('SELECT * FROM income_annual')}
        check(len(income) == len(source_income) and set(income) == set(stored_income), 'Income source and stored keys agree and are unique')
        for key, r in income.items():
            for field in ['median_household_income', 'income_moe']:
                require(same_number(stored_income[key][field], r[field]), f'Stored income changed: {key}')
        checks.append('All income estimates and margins of error preserved')
        crosswalk = read_csv(root/'modules/nick_acs/data/interim/geography_crosswalk.csv')
        for key, r in fact.items():
            matches = [m for m in crosswalk if m['zillow_region_id'] == key[0] and int(m['valid_from_year']) <= key[1] <= int(m['valid_to_year'])]
            require(len(matches) <= 1, 'Crosswalk temporal overlap')
            code = matches[0]['cbsa_code'] if matches else None
            require(r['cbsa_code'] == code, f'Wrong temporal CBSA mapping: {key}')
            src = income.get((code, key[1]))
            for field in ['median_household_income', 'income_moe']:
                require(same_number(r[field], src[field] if src else None), f'Income join mismatch: {key}')
        checks.append('Every CBSA and income join checked against source validity windows')
        check(db.execute('SELECT COUNT(*) FROM income_annual WHERE year=2020').fetchone()[0] == 0, 'No fabricated 2020 income')
        check(db.execute('SELECT COUNT(*) FROM affordability WHERE year=2020 AND (median_household_income IS NOT NULL OR income_moe IS NOT NULL OR analysis_eligible<>0)').fetchone()[0] == 0, '2020 income stays missing and income-analysis eligibility disabled')
        check({r['year'] for r in fact.values()} == set(YEARS), 'Study years restricted to 2019 through 2024')
        grouped, missing = defaultdict(list), defaultdict(int)
        for r in read_csv(root/'data/raw/MORTGAGE30US.csv'):
            year = date.fromisoformat(r['observation_date']).year
            if year in YEARS:
                if r['MORTGAGE30US'].strip() in ('', '.'):
                    missing[year] += 1
                else:
                    grouped[year].append(float(r['MORTGAGE30US']))
        rates = {r['year']: dict(r) for r in db.execute('SELECT * FROM mortgage_annual')}
        check(set(rates) == set(YEARS), 'All six annual mortgage rates present')
        for year in YEARS:
            expected = math.fsum(grouped[year]) / len(grouped[year])
            r = rates[year]
            for field, value in [('mortgage_rate_pct', expected), ('mortgage_rate_decimal', expected/100), ('monthly_rate_decimal', expected/1200)]:
                require(same_number(r[field], value), f'Annual mortgage rate or units mismatch: {year}')
            require(r['weeks_observed'] == len(grouped[year]) and r['weeks_missing'] == missing[year], 'Mortgage counts disagree')
        checks.append('Mortgage means, weekly counts, missingness, and percent-to-decimal units independently checked')
        for r in fact.values():
            for field in ['mortgage_rate_pct', 'mortgage_rate_decimal', 'monthly_rate_decimal', 'weeks_observed']:
                require(same_number(r[field], rates[r['year']][field]), 'Mortgage join mismatch')
        checks.append('Every integrated row uses its national annual rate')
        check(db.execute('SELECT COUNT(*) FROM (SELECT cbsa_code,year,COUNT(*) n FROM housing_cbsa_annual GROUP BY cbsa_code,year HAVING n>1)').fetchone()[0] == 0, 'Screened CBSA-year housing keys unique')
        check(db.execute("SELECT COUNT(*) FROM affordability WHERE analysis_eligible=1 AND (geography_screen_pass<>1 OR screened_candidates_for_cbsa_year<>1 OR complete_inputs<>1 OR exclusion_reasons<>'')").fetchone()[0] == 0, 'Unsafe matches and incomplete rows excluded from eligibility')
        selected = {r['zillow_region_id'] for r in db.execute('SELECT zillow_region_id FROM provisional_sample')}
        sample = [dict(r) for r in db.execute('SELECT * FROM analysis_sample')]
        check(len(sample) == len(selected)*len(INCOME_YEARS), 'Fixed sample covers every income-analysis year')
        check(len({(r['cbsa_code'], r['year']) for r in sample}) == len(sample), 'Analysis sample CBSA-year keys unique')
        for rid in selected:
            require({r['year'] for r in sample if r['zillow_region_id'] == rid} == set(INCOME_YEARS), 'Candidate missing an analysis year')
        checks.append('Five-year coverage checked for every selected region')
        check(all(r['geography_finalized'] == 0 and r['sample_status'] == 'provisional' for r in fact.values()), 'Provisional geographic status retained')
        for rel, expected in [('data/processed/integrated_all_regions_2019_2024.csv', list(fact.values())), ('data/processed/analysis_inputs_provisional100_5years.csv', sample)]:
            exported = read_csv(root/rel)
            actual = {(r['zillow_region_id'], int(r['year'])): r for r in exported}
            require(len(actual) == len(exported) == len(expected), 'Export row count mismatch')
            for r in expected:
                record = actual[r['zillow_region_id'], r['year']]
                for field, value in r.items():
                    require(record[field] == ('' if value is None else str(value)), f'CSV and SQLite disagree: {field}')
        checks.append('Integrated and analysis CSVs match SQLite in every field')
        hashes = json.loads(db.execute("SELECT value FROM pipeline_metadata WHERE key='raw_sha256'").fetchone()[0])
        check(all(sha256(root/rel) == digest for rel, digest in hashes.items()), 'Raw hashes match database provenance')
        report = {'status': 'passed', 'checks_passed': len(checks), 'checks': checks,
                  'counts': {'all_housing_rows': len(fact), 'regions': len({key[0] for key in fact}), 'income_rows': len(stored_income), 'annual_rate_rows': len(rates), 'candidate_regions': len(selected), 'candidate_analysis_rows': len(sample)},
                  'geography_status': 'provisional; 2019-to-2020 comparability and Zillow boundary vintage remain unverified',
                  'indicator_status': 'Integrated inputs validated here; see metrics_validation_results.json for indicator validation.'}
    finally:
        db.close()
    write_json(root/'reports/validation_results.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    print(json.dumps(validate(parser.parse_args().root), indent=2))
