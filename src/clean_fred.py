"""Clean the supplied FRED snapshot and average valid weekly rates by year."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
from math import fsum
from pathlib import Path

from common import ROOT, YEARS, number, read_csv, require, sha256, write_csv, write_json

FIELDS = ['year', 'mortgage_rate_pct', 'mortgage_rate_decimal', 'monthly_rate_decimal',
          'weeks_observed', 'weeks_missing', 'source_rows', 'first_observation_date',
          'last_observation_date']


def aggregate_rates(rows):
    dates, weekly, excluded = set(), [], 0
    for row in rows:
        require('observation_date' in row and 'MORTGAGE30US' in row, 'FRED required columns missing')
        try:
            observed = date.fromisoformat(row['observation_date'])
        except (TypeError, ValueError) as exc:
            raise ValueError('FRED invalid observation_date') from exc
        require(observed not in dates, f'FRED duplicate observation date: {observed}')
        dates.add(observed)
        if observed.year not in YEARS:
            excluded += 1
            continue
        value = number(row['MORTGAGE30US'], 'mortgage rate', nullable=True, allow_zero=True)
        require(value is None or value <= 100, 'Mortgage rate exceeds 100 percent')
        weekly.append({'observation_date': observed.isoformat(), 'year': observed.year,
                       'mortgage_rate_pct': value, 'missing_rate': int(value is None)})
    weekly.sort(key=lambda row: row['observation_date'])
    grouped = defaultdict(list)
    for row in weekly:
        grouped[row['year']].append(row)
    annual = []
    for year in YEARS:
        source = grouped[year]
        valid = [row for row in source if row['mortgage_rate_pct'] is not None]
        require(valid, f'No valid mortgage observations for {year}')
        average = fsum(row['mortgage_rate_pct'] for row in valid) / len(valid)
        annual.append({'year': year, 'mortgage_rate_pct': average,
                       'mortgage_rate_decimal': average / 100,
                       'monthly_rate_decimal': average / 100 / 12,
                       'weeks_observed': len(valid), 'weeks_missing': len(source) - len(valid),
                       'source_rows': len(source),
                       'first_observation_date': valid[0]['observation_date'],
                       'last_observation_date': valid[-1]['observation_date']})
    return weekly, annual, excluded


def clean_fred(root=ROOT):
    root = Path(root)
    path = root / 'data/raw/MORTGAGE30US.csv'
    rows = read_csv(path)
    weekly, annual, excluded = aggregate_rates(rows)
    write_csv(root/'data/interim/mortgage_weekly_2019_2024.csv', weekly,
              ['observation_date', 'year', 'mortgage_rate_pct', 'missing_rate'])
    write_csv(root/'data/processed/mortgage_annual_2019_2024.csv', annual, FIELDS)
    report = {'status': 'passed', 'source_file': 'data/raw/MORTGAGE30US.csv',
              'source_sha256': sha256(path),
              'source_url': 'https://fred.stlouisfed.org/series/MORTGAGE30US',
              'project_drive_url': 'https://drive.google.com/file/d/1GmY5sIJqRXvVRvf7sp5aHX5HoKjpwiI4/view',
              'acquisition': 'Project snapshot retrieved from Drive; pipeline reads local snapshot without redownloading.',
              'original_download_date': 'Not independently verified',
              'source_rows': len(rows), 'study_rows': len(weekly), 'outside_study_rows': excluded,
              'annual_rows': len(annual), 'missing_study_rates': sum(row['missing_rate'] for row in weekly),
              'aggregation': 'Unweighted arithmetic mean of valid weekly observations within each calendar year; no interpolation.',
              'units': 'Percent points: 6.5 means 6.5 percent. Decimal annual rate is percent / 100; monthly rate is percent / 1200.',
              'annual_rates': annual}
    write_json(root/'reports/fred_cleaning_summary.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    result = clean_fred(args.root)
    print(f"Cleaned {result['study_rows']} study observations into six annual mortgage rates.")
