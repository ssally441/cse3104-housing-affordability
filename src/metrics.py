"""Calculate the three agreed indicators for the fixed provisional sample."""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
import sqlite3
from common import ROOT, require, write_csv, write_json

METRICS = ('price_to_income_ratio', 'rent_to_income_ratio', 'mortgage_payment_burden')
DOWN_PAYMENT = .20
TERM_YEARS = 30


def positive_or_missing(value, name, zero=False):
    if value is None:
        return None
    result = float(value)
    require(math.isfinite(result), f'{name} must be finite')
    require(result >= 0 if zero else result > 0, f'{name} has invalid sign')
    return result


def monthly_payment(home_value, annual_rate_decimal, down_payment=DOWN_PAYMENT, term_years=TERM_YEARS):
    home = positive_or_missing(home_value, 'Home value')
    rate = positive_or_missing(annual_rate_decimal, 'Rate', zero=True)
    require(0 <= down_payment <= 1, 'Down payment must be a fraction from zero to one')
    require(isinstance(term_years, int) and term_years > 0, 'Loan term must be a positive whole year')
    require(rate is None or rate <= 1, 'Rate must be an annual decimal, not percentage points')
    if home is None or rate is None:
        return None
    principal, n = home * (1-down_payment), 12*term_years
    if rate == 0:
        return principal/n
    r = rate/12
    return principal*r/(-math.expm1(-n*math.log1p(r)))


def calculate_metrics(home_value, monthly_rent, annual_income, annual_rate_decimal,
                      down_payment=DOWN_PAYMENT, term_years=TERM_YEARS):
    home = positive_or_missing(home_value, 'Home value')
    rent = positive_or_missing(monthly_rent, 'Rent')
    income = positive_or_missing(annual_income, 'Income')
    payment = monthly_payment(home, annual_rate_decimal, down_payment, term_years)
    return {'annual_rent': rent*12 if rent is not None else None,
            'loan_principal': home*(1-down_payment) if home is not None else None,
            'monthly_principal_interest': payment,
            'price_to_income_ratio': home/income if home is not None and income is not None else None,
            'rent_to_income_ratio': rent*12/income if rent is not None and income is not None else None,
            'mortgage_payment_burden': payment*12/income if payment is not None and income is not None else None,
            'down_payment_fraction': down_payment, 'loan_term_years': term_years}


def build_metrics(root=ROOT):
    root=Path(root)
    db=sqlite3.connect(root/'data/processed/housing_affordability.sqlite')
    db.row_factory=sqlite3.Row
    try:
        source=[dict(r) for r in db.execute('SELECT * FROM selected_sample_all_years ORDER BY zillow_region_id,year')]
        require(source, 'No selected sample inputs')
        rows=[]
        for r in source:
            require(r['year'] != 2020 or r['median_household_income'] is None, '2020 income must remain missing')
            values=calculate_metrics(r['home_value'],r['monthly_rent'],r['median_household_income'],r['mortgage_rate_decimal'])
            require(r['year']==2020 or r['analysis_eligible']==1, 'Selected income-year row is not eligible')
            rows.append({**r,**values})
        with db:
            db.execute('DROP VIEW IF EXISTS analysis_metrics')
            db.execute('DROP TABLE IF EXISTS affordability_metrics')
            db.execute('''CREATE TABLE affordability_metrics (
                zillow_region_id TEXT NOT NULL, year INTEGER NOT NULL,
                annual_rent REAL CHECK(annual_rent>0), loan_principal REAL CHECK(loan_principal>=0),
                monthly_principal_interest REAL CHECK(monthly_principal_interest>=0),
                price_to_income_ratio REAL CHECK(price_to_income_ratio>0),
                rent_to_income_ratio REAL CHECK(rent_to_income_ratio>0),
                mortgage_payment_burden REAL CHECK(mortgage_payment_burden>=0),
                down_payment_fraction REAL NOT NULL, loan_term_years INTEGER NOT NULL,
                PRIMARY KEY(zillow_region_id,year),
                FOREIGN KEY(zillow_region_id,year) REFERENCES affordability,
                CHECK(year<>2020 OR (price_to_income_ratio IS NULL AND rent_to_income_ratio IS NULL AND mortgage_payment_burden IS NULL))
            )''')
            fields=['zillow_region_id','year','annual_rent','loan_principal','monthly_principal_interest',*METRICS,'down_payment_fraction','loan_term_years']
            db.executemany(f"INSERT INTO affordability_metrics VALUES ({','.join('?' for _ in fields)})",[tuple(r[k] for k in fields) for r in rows])
            db.execute('''CREATE VIEW analysis_metrics AS SELECT a.*, m.annual_rent,m.loan_principal,
                       m.monthly_principal_interest,m.price_to_income_ratio,m.rent_to_income_ratio,
                       m.mortgage_payment_burden,m.down_payment_fraction,m.loan_term_years
                       FROM analysis_sample a JOIN affordability_metrics m
                       ON a.zillow_region_id=m.zillow_region_id AND a.year=m.year''')
            db.execute("INSERT OR REPLACE INTO pipeline_metadata VALUES ('metrics_assumptions',?)",
                       (json.dumps({'down_payment_fraction':DOWN_PAYMENT,'loan_term_years':TERM_YEARS,
                                    'ownership_costs':'principal and interest only','higher_value':'greater burden'}),))
            db.execute("INSERT OR REPLACE INTO pipeline_metadata VALUES ('affordability_table',?)",
                       (json.dumps('affordability contains integrated inputs; affordability_metrics and analysis_metrics contain the three calculated indicators.'),))
            require(not db.execute('PRAGMA foreign_key_check').fetchall(),'Metric foreign-key failure')
        valid=[r for r in rows if r['year']!=2020]
        for filename,data in [('affordability_metrics_provisional100_6years.csv',rows),('affordability_metrics_provisional100_5years.csv',valid)]:
            write_csv(root/'data/processed'/filename,data,list(rows[0]))
        report={'status':'passed','selected_regions':len({r['zillow_region_id'] for r in rows}),
                'six_year_rows':len(rows),'complete_metric_rows':len(valid),
                'null_2020_metric_rows':sum(r['year']==2020 for r in rows),
                'down_payment_fraction':DOWN_PAYMENT,'loan_term_years':TERM_YEARS,
                'formulas':{'price_to_income_ratio':'home_value / annual household income',
                            'rent_to_income_ratio':'12 * monthly_rent / annual household income',
                            'mortgage_payment_burden':'12 * monthly principal-and-interest payment / annual household income'},
                'exclusions':'Mortgage estimate omits taxes, insurance, maintenance, HOA and transaction costs.',
                'interpretation':'Ratios of typical costs to metro median income, not measured household-level burdens.',
                'sample_status':'provisional geographic screen; not a national probability sample'}
        write_json(root/'reports/metrics_summary.json',report)
        return report
    finally:
        db.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=ROOT)
    print(json.dumps(build_metrics(p.parse_args().root),indent=2))
