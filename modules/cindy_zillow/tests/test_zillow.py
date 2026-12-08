"""Small synthetic cases that exercise cleaning and coverage failure modes."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import clean_zillow as clean
from deepen_zillow import eligible, missing_pattern, anomaly_candidates


def row(rid='1',observed=72):
    data={'RegionID':rid,'RegionName':'Test Metro','StateName':'XX','SizeRank':int(rid),'RegionType':'msa'}
    for i,d in enumerate(pd.date_range('2019-01-31','2024-12-31',freq='ME')):
        data[str(d.date())]=100.0 if i<observed else None
    return data


class ZillowTests(unittest.TestCase):
    def clean_rows(self,rows):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'data.csv';pd.DataFrame(rows).to_csv(p,index=False)
            return clean.clean('test',p,'home_value','home_months_observed')

    def test_nine_excluded_ten_accepted_and_empty_year(self):
        _,_,a,_,_=self.clean_rows([row('1',9),row('2',10)])
        a=a.set_index(['zillow_region_id','year'])
        self.assertTrue(pd.isna(a.loc[('1',2019),'home_value']))
        self.assertEqual(a.loc[('2',2019),'home_value'],100)
        self.assertTrue(pd.isna(a.loc[('2',2020),'home_value']))
        self.assertEqual(a.loc[('2',2020),'home_months_observed'],0)

    def test_duplicate_ids_rejected(self):
        with self.assertRaisesRegex(ValueError,'Invalid region IDs'):
            self.clean_rows([row(),row()])

    def test_bad_numeric_and_nonfinite_rejected(self):
        for bad in ['unexpected',float('inf'),-1,0]:
            with self.subTest(bad=bad):
                x=row();x['2019-01-31']=bad
                with self.assertRaises(ValueError):
                    self.clean_rows([x])

    def test_country_removed_2020_retained(self):
        country=row('2');country['RegionType']='country'
        meta,long,annual,_,_=self.clean_rows([row(),country])
        self.assertEqual(len(meta),1)
        self.assertEqual(len(long),72)
        self.assertEqual(set(annual.year),set(range(2019,2025)))

    def test_full_pipeline_outer_join_without_st_louis(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw=root/'data/raw';raw.mkdir(parents=True)
            pd.DataFrame([row('1'),row('2')]).to_csv(raw/'zillow_metro_home_values_monthly.csv',index=False)
            pd.DataFrame([row('2'),row('3')]).to_csv(raw/'zillow_metro_rents_monthly.csv',index=False)
            with patch.multiple(clean,ROOT=root,RAW=raw,INTERIM=root/'data/interim',PROCESSED=root/'data/processed',REPORTS=root/'reports'),contextlib.redirect_stdout(io.StringIO()):
                clean.main()
            a=pd.read_csv(root/'data/processed/zillow_housing_annual_2019_2024.csv',dtype={'zillow_region_id':str})
            self.assertEqual(len(a),18)
            self.assertFalse(a.duplicated(['zillow_region_id','year']).any())
            self.assertEqual(set(a.loc[a.zillow_region_id.eq('1'),'housing_source']),{'left_only'})
            self.assertTrue(a.loc[a.zillow_region_id.eq('1'),'monthly_rent'].isna().all())
            self.assertEqual(set(a.loc[a.zillow_region_id.eq('3'),'housing_source']),{'right_only'})

    def test_five_year_eligibility_does_not_require_2020(self):
        a=pd.DataFrame({'zillow_region_id':['1']*6,'year':range(2019,2025),'home_months_observed':[12,0,12,12,12,12],'rent_months_observed':[12]*6})
        self.assertTrue(eligible(a,[2019,2021,2022,2023,2024],10).iloc[0])
        self.assertFalse(eligible(a,list(range(2019,2025)),10).iloc[0])
        self.assertFalse(eligible(a[a.year!=2024],[2019,2021,2022,2023,2024],10).iloc[0])

    def test_missing_patterns_and_accounting(self):
        g=pd.DataFrame({'date':pd.date_range('2019-01-31',periods=6,freq='ME'),'value':[None,1,None,2,None,None]})
        p=missing_pattern(g,'value')
        self.assertEqual((p['leading_missing_months'],p['internal_missing_months'],p['trailing_missing_months']),(1,1,2))
        self.assertEqual(p['missing_months'],4)
        g['value']=float('nan')
        self.assertEqual(missing_pattern(g,'value')['pattern'],'no_observations_in_study_period')

    def test_changes_do_not_bridge_missing_months_or_regions(self):
        g=pd.DataFrame({'zillow_region_id':['1']*4+['2'],'region_name':['A']*4+['B'],'date':pd.to_datetime(['2019-01-31','2019-02-28','2019-03-31','2019-04-30','2019-01-31']),'v':[100,None,200,240,500]})
        flags=anomaly_candidates(g,'v','test')
        self.assertEqual(len(flags),1)
        self.assertAlmostEqual(flags.iloc[0].change_pct,20)

if __name__=='__main__':
    unittest.main()
