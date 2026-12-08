"""Validate the generated sample, threshold, and missingness reports."""
from pathlib import Path
import json
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]

def main():
    reports=ROOT/'reports'
    c=pd.read_csv(ROOT/'data/interim/zillow_sample_candidates.csv',dtype={'zillow_region_id':str})
    f=pd.read_csv(ROOT/'data/processed/zillow_fixed_top100_housing_5years.csv',dtype={'zillow_region_id':str})
    p=pd.read_csv(reports/'zillow_rent_missing_patterns.csv')
    t=pd.read_csv(reports/'zillow_threshold_comparison.csv')
    e=pd.read_csv(reports/'zillow_threshold_affected_regions.csv')
    def check(ok,message):
        if not ok:raise ValueError(message)
    check(not c.zillow_region_id.duplicated().any(),'Duplicate candidate IDs')
    expected=set(c.loc[c.in_zhvi_top100 & c.eligible_housing_5_years & ~c.metadata_review_required,'zillow_region_id'])
    check(set(f.zillow_region_id)==expected,'Fixed sample membership mismatch')
    check(len(f)==5*len(expected),'Fixed sample row count mismatch')
    check(not f.duplicated(['zillow_region_id','year']).any(),'Duplicate fixed sample keys')
    check(set(f.year)=={2019,2021,2022,2023,2024},'Incorrect analysis years')
    check(f.groupby('zillow_region_id').year.nunique().eq(5).all() and f.complete_housing.all(),'Incomplete fixed sample')
    check((p.leading_missing_months+p.internal_missing_months+p.trailing_missing_months).eq(p.missing_months).all(),'Missingness partitions disagree')
    check(p.observed_months.add(p.missing_months).eq(72).all(),'Missingness period mismatch')
    raw_missing=pd.read_csv(reports/'zillow_missing_months_2019_2024.csv')
    check(int(p.missing_months.sum())==int(raw_missing.source.eq('ZORI').sum()),'Rent missingness total mismatch')
    for period in t.period.unique():
        for scope in t.scope.unique():
            z=t[(t.period==period)&(t.scope==scope)].set_index('minimum_months')
            view=e.copy()
            if period=='income_analysis_5_years':view=view[view.in_analysis_years]
            if scope=='zhvi_top100':view=view[view.in_zhvi_top100]
            check(len(view)==z.loc[10,'complete_region_years']-z.loc[12,'complete_region_years'],'Threshold counts disagree')
    result={'status':'passed','candidate_rows':len(c),'fixed_five_year_rows':len(f),'fixed_regions':len(expected),'checks':['candidate uniqueness','fixed membership and five-year coverage','missingness accounting','threshold row-count reconciliation']}
    (reports/'zillow_extension_validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))

if __name__=='__main__':main()
