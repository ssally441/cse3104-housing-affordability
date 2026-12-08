"""Independent raw-to-output validation, separate from production cleaning."""
from pathlib import Path
import json
import math
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]


def main():
    a=pd.read_csv(ROOT/'data/processed/zillow_housing_annual_2019_2024.csv',dtype={'zillow_region_id':str})
    if a.duplicated(['zillow_region_id','year']).any():
        raise ValueError('Duplicate output key')
    indexed=a.set_index(['zillow_region_id','year'])
    checks=[]
    checked=0
    for source,file,value,count in [('ZHVI','zillow_metro_home_values_monthly.csv','home_value','home_months_observed'),('ZORI','zillow_metro_rents_monthly.csv','monthly_rent','rent_months_observed')]:
        raw=pd.read_csv(ROOT/'data/raw'/file,dtype={'RegionID':str})
        for _,row in raw[raw.RegionType.eq('msa')].iterrows():
            for year in range(2019,2025):
                cols=[c for c in raw if c.startswith(str(year)+'-')]
                nums=[float(row[c]) for c in cols if pd.notna(row[c])]
                actual=indexed.loc[(row.RegionID,year)]
                if actual[count]!=len(nums):
                    raise ValueError('Observed-month count mismatch')
                expected=sum(nums)/len(nums) if len(nums)>=10 else float('nan')
                if not ((math.isnan(expected) and pd.isna(actual[value])) or math.isclose(expected,actual[value],rel_tol=1e-12,abs_tol=1e-8)):
                    raise ValueError(f'Annual mean mismatch: {source} {row.RegionID} {year}')
                checked+=1
                if row.RegionName.startswith('St. Louis,') and year==2024:
                    checks.append(dict(source=source,region=row.RegionName,year=year,observed_months=len(nums),direct_mean=expected,pipeline_mean=actual[value],december_value=row['2024-12-31']))
    pd.DataFrame(checks,columns=['source','region','year','observed_months','direct_mean','pipeline_mean','december_value']).to_csv(ROOT/'reports/zillow_st_louis_verification.csv',index=False)
    result=dict(status='passed',source_region_year_measures_checked=checked,st_louis_checks=len(checks),st_louis_status='checked' if checks else 'not_in_input; example skipped',method='Independent direct sum/count from original wide rows; all source region-years checked')
    (ROOT/'reports/zillow_validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))

if __name__=='__main__':
    main()
