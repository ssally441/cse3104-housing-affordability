"""Failure modes in rate units, missingness, dates, and geographic joins."""
from pathlib import Path
import sqlite3
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from clean_fred import aggregate_rates
from build_database import crosswalk_index, parse_income

def rate_rows():
    return [{'observation_date': f'{year}-01-03', 'MORTGAGE30US': '6.5'} for year in range(2019,2025)]

def mapping():
    return {'zillow_region_id':'1','cbsa_code':'12345','valid_from_year':'2019','valid_to_year':'2022','cross_year_comparable_2020_2023':'True','old_area_retained_fraction':'1','new_area_from_old_fraction':'1'}

class RateTests(unittest.TestCase):
    def test_missing_weeks_not_zero_filled(self):
        rows=rate_rows()+[{'observation_date':'2019-01-10','MORTGAGE30US':'.'},{'observation_date':'2019-01-17','MORTGAGE30US':'3.5'}]
        _,annual,_=aggregate_rates(rows)
        self.assertEqual((annual[0]['mortgage_rate_pct'],annual[0]['weeks_observed'],annual[0]['weeks_missing']),(5,2,1))
    def test_percent_decimal_and_zero_rate_units(self):
        rows=rate_rows();rows[1]['MORTGAGE30US']='0'
        _,annual,_=aggregate_rates(rows)
        self.assertAlmostEqual(annual[0]['mortgage_rate_decimal'],.065)
        self.assertAlmostEqual(annual[0]['monthly_rate_decimal'],.065/12)
        self.assertEqual(annual[1]['mortgage_rate_decimal'],0)
    def test_duplicate_dates_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicate observation'):aggregate_rates(rate_rows()+[rate_rows()[0]])
    def test_nonfinite_negative_and_invalid_rates_rejected(self):
        for bad in ['inf','nan','-1','invalid','101']:
            with self.subTest(value=bad):
                rows=rate_rows();rows[0]['MORTGAGE30US']=bad
                with self.assertRaises(ValueError):aggregate_rates(rows)
    def test_bad_dates_and_empty_year_rejected(self):
        rows=rate_rows();rows[0]['observation_date']='2019-02-30'
        with self.assertRaisesRegex(ValueError,'invalid observation_date'):aggregate_rates(rows)
        rows=rate_rows();rows[0]['MORTGAGE30US']='.'
        with self.assertRaisesRegex(ValueError,'No valid mortgage'):aggregate_rates(rows)
    def test_out_of_period_rates_excluded(self):
        weekly,annual,excluded=aggregate_rates(rate_rows()+[{'observation_date':'2025-01-03','MORTGAGE30US':'20'}])
        self.assertEqual((len(weekly),len(annual),excluded),(6,6,1))
        self.assertEqual(annual[-1]['mortgage_rate_pct'],6.5)

class GeographyTests(unittest.TestCase):
    def test_temporal_code_change(self):
        old=mapping();new={**old,'cbsa_code':'54321','valid_from_year':'2023','valid_to_year':'2024'}
        index=crosswalk_index([old,new])
        self.assertEqual(index['1',2022]['cbsa_code'],'12345')
        self.assertEqual(index['1',2023]['cbsa_code'],'54321')
        self.assertEqual(len(index),6)
    def test_temporal_overlap_rejected(self):
        old=mapping()
        with self.assertRaisesRegex(ValueError,'Overlapping crosswalk'):crosswalk_index([old,{**old,'valid_from_year':'2022','valid_to_year':'2024'}])
    def test_shared_cbsa_preserved_for_audit(self):
        first=mapping();second={**first,'zillow_region_id':'2','cross_year_comparable_2020_2023':'False','new_area_from_old_fraction':'.01'}
        index=crosswalk_index([first,second]);self.assertEqual(len(index),8)
        self.assertEqual(index['1',2019]['cbsa_code'],index['2',2019]['cbsa_code'])
    def test_false_stability_claim_rejected(self):
        with self.assertRaisesRegex(ValueError,'Geography screen disagrees'):crosswalk_index([{**mapping(),'new_area_from_old_fraction':'.3'}])
    def test_duplicate_and_2020_income_rejected(self):
        row={'cbsa_code':'12345','year':'2019','acs_name':'Example Metro Area','median_household_income':'50000','income_moe':'1000','acs_geo_id':'GEO12345','income_status':'valid'}
        with self.assertRaisesRegex(ValueError,'duplicate key'):parse_income([row,dict(row)])
        with self.assertRaisesRegex(ValueError,'2020 must stay missing'):parse_income([{**row,'year':'2020'}])

class SchemaTests(unittest.TestCase):
    def test_2020_income_blocked_by_database(self):
        db=sqlite3.connect(':memory:')
        try:
            db.executescript((Path(__file__).resolve().parents[1]/'src/schema.sql').read_text())
            db.execute("INSERT INTO metro VALUES ('12345','Example')")
            with self.assertRaises(sqlite3.IntegrityError):db.execute("INSERT INTO income_annual VALUES ('12345',2020,'Example',50000,1000,'GEO','valid')")
        finally:db.close()

if __name__=='__main__':unittest.main()
