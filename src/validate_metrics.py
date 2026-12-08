"""Independent ratio, amortization, sample, ranking, and scenario checks."""
import argparse
from pathlib import Path
import math
import sqlite3
from common import ROOT, require, read_csv, write_json


def close(a,b):return math.isclose(float(a),float(b),rel_tol=1e-11,abs_tol=1e-8)


def validate_metrics(root=ROOT):
    root=Path(root);checks=[]
    db=sqlite3.connect(root/'data/processed/housing_affordability.sqlite');db.row_factory=sqlite3.Row
    try:
        source={(r['zillow_region_id'],r['year']):dict(r) for r in db.execute('SELECT * FROM selected_sample_all_years')}
        metrics={(r['zillow_region_id'],r['year']):dict(r) for r in db.execute('SELECT * FROM affordability_metrics')}
        require(set(source)==set(metrics) and len(metrics)==600,'Metric sample keys differ from input sample')
        checks.append('All 600 selected source keys retained')
        for key,r in source.items():
            m=metrics[key];home=r['home_value'];income=r['median_household_income'];rate=r['monthly_rate_decimal']
            require(close(m['annual_rent'],r['monthly_rent']*12),'Annual rent unit error')
            require(close(m['loan_principal'],home*.8),'Down payment error')
            require(m['down_payment_fraction']==.2 and m['loan_term_years']==30,'Assumptions drifted')
            # Simulate all 360 monthly payments, independently of the annuity implementation.
            balance=home*.8
            for _ in range(360):balance=balance*(1+rate)-m['monthly_principal_interest']
            require(abs(balance)<1e-4,'Mortgage does not amortize to zero')
            if key[1]==2020:
                require(income is None and all(m[x] is None for x in ['price_to_income_ratio','rent_to_income_ratio','mortgage_payment_burden']),'2020 values were filled')
            else:
                require(close(m['price_to_income_ratio'],home/income),'Price ratio mismatch')
                require(close(m['rent_to_income_ratio'],r['monthly_rent']*12/income),'Rent ratio mismatch')
                require(close(m['mortgage_payment_burden'],m['monthly_principal_interest']*12/income),'Mortgage burden mismatch')
        checks+=['Annual-rent and down-payment units checked for every row','Every mortgage independently amortized over 360 payments',
                 'All three ratios checked against source inputs','All 2020 income-based indicators remain null']
        require(db.execute('SELECT COUNT(*) FROM analysis_metrics').fetchone()[0]==500,'Analysis metrics view count mismatch')
        require(not db.execute('PRAGMA foreign_key_check').fetchall(),'Foreign key violation')
        checks.append('500-row analysis view and SQLite foreign keys checked')
        exported=read_csv(root/'data/processed/affordability_metrics_provisional100_6years.csv')
        require(len(exported)==600,'Metric CSV count mismatch')
        for r in exported:
            m=metrics[r['zillow_region_id'],int(r['year'])]
            for field,value in m.items():
                require(r[field]==('' if value is None else str(value)),f'Metric CSV differs from SQL: {field}')
        checks.append('Every metric export field agrees with SQLite')
        for metric in ['price_to_income_ratio','rent_to_income_ratio','mortgage_payment_burden']:
            rows=read_csv(root/f'reports/tables/2024_{metric}_ranking.csv')
            require(len(rows)==100 and len({r['zillow_region_id'] for r in rows})==100,'Ranking sample mismatch')
            values=[float(r[metric]) for r in rows]
            require(values==sorted(values,reverse=True),'Ranking order incorrect')
            for r in rows:require(close(r[metric],metrics[r['zillow_region_id'],2024][metric]),'Ranked value differs from metric')
        checks.append('All three 2024 rankings use correct values and descending order')
        rates={r['year']:r['mortgage_rate_decimal'] for r in db.execute('SELECT * FROM mortgage_annual')}
        scenarios=read_csv(root/'reports/tables/rate_scenario_2024_fixed_inputs.csv')
        require(len(scenarios)==100,'Scenario sample mismatch')
        for r in scenarios:
            source24=source[r['zillow_region_id'],2024]
            require(close(r['home_value'],source24['home_value']) and close(r['median_household_income'],source24['median_household_income']),'Scenario did not hold 2024 inputs fixed')
            expected=[]
            for year,field in [(2019,'burden_with_2019_rate'),(2024,'burden_with_2024_rate')]:
                rate=rates[year]/12;power=(1+rate)**360
                payment=source24['home_value']*.8*rate*power/(power-1)
                burden=payment*12/source24['median_household_income'];expected.append(burden)
                require(close(r[field],burden),'Fixed-input rate scenario mismatch')
            require(close(r['rate_scenario_difference_pp'],(expected[1]-expected[0])*100),'Scenario percentage-point unit mismatch')
        checks.append('Every fixed-2024-input rate scenario independently reconciled')
    finally:db.close()
    report={'status':'passed','checks_passed':len(checks),'checks':checks,'metric_rows':500,'null_2020_rows':100,'sample_status':'provisional'}
    write_json(root/'reports/metrics_validation_results.json',report)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=ROOT)
    print(validate_metrics(p.parse_args().root))
