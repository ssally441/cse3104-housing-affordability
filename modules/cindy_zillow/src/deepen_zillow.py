"""Produce housing-only sample and quality evidence; no ACS matching is inferred."""
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
YEARS = [2019, 2021, 2022, 2023, 2024]
CHANGE_THRESHOLD = 0.05  # Review heuristic, not an error classification.


def eligible(annual, years, threshold):
    subset = annual[annual.year.isin(years)].copy()
    subset['valid'] = subset.home_months_observed.ge(threshold) & subset.rent_months_observed.ge(threshold)
    group = subset.groupby('zillow_region_id')
    return group.valid.all() & group.year.nunique().eq(len(years))


def missing_pattern(group, value):
    g = group.sort_values('date')
    valid = g[value].notna().tolist()
    n = len(valid)
    if not any(valid):
        return dict(first_valid_month='', last_valid_month='', observed_months=0, missing_months=n, leading_missing_months=n, internal_missing_months=0, trailing_missing_months=0, pattern='no_observations_in_study_period')
    first = valid.index(True)
    last = n - 1 - valid[::-1].index(True)
    internal = sum(not x for x in valid[first:last + 1])
    tags = []
    if first:
        tags.append('late_start')
    if internal:
        tags.append('internal_gaps')
    if last < n - 1:
        tags.append('early_end')
    return dict(first_valid_month=g.iloc[first].date.strftime('%Y-%m'), last_valid_month=g.iloc[last].date.strftime('%Y-%m'), observed_months=sum(valid), missing_months=n-sum(valid), leading_missing_months=first, internal_missing_months=internal, trailing_missing_months=n-last-1, pattern='+'.join(tags) or 'complete')


def anomaly_candidates(monthly, value, source, threshold=CHANGE_THRESHOLD):
    g = monthly.sort_values(['zillow_region_id', 'date']).copy()
    by = g.groupby('zillow_region_id')
    g['previous_value'] = by[value].shift(1)
    g['previous_date'] = by.date.shift(1)
    index = g.date.dt.year * 12 + g.date.dt.month
    prev = g.previous_date.dt.year * 12 + g.previous_date.dt.month
    g['change_pct'] = (g[value] / g.previous_value - 1) * 100
    mask = (index-prev).eq(1) & g[value].notna() & g.previous_value.notna() & g.change_pct.abs().ge(threshold*100)
    out = g.loc[mask, ['zillow_region_id', 'region_name', 'date', 'previous_date', 'previous_value', value, 'change_pct']].rename(columns={value:'current_value'})
    return out.assign(source=source, review_status='pending', rule=f'absolute consecutive-month change >= {threshold:.0%}', action_taken='none; original values retained')


def main():
    interim, processed, reports = ROOT/'data/interim', ROOT/'data/processed', ROOT/'reports'
    a = pd.read_csv(processed/'zillow_housing_annual_2019_2024.csv', dtype={'zillow_region_id':str})
    m = pd.read_csv(interim/'zillow_regions.csv', dtype={'zillow_region_id':str})
    h = pd.read_csv(interim/'zillow_home_values_monthly_2019_2024.csv', dtype={'zillow_region_id':str}, parse_dates=['date'])
    r = pd.read_csv(interim/'zillow_rents_monthly_2019_2024.csv', dtype={'zillow_region_id':str}, parse_dates=['date'])
    c = m[['zillow_region_id','region_name','size_rank_zhvi','metadata_review_required']].copy()
    sub = a[a.year.isin(YEARS)]
    counts = sub.groupby('zillow_region_id').complete_housing.sum()
    c['complete_housing_years_5'] = c.zillow_region_id.map(counts).fillna(0).astype(int)
    for label, years, threshold in [('eligible_housing_5_years',YEARS,10),('eligible_housing_6_years',list(range(2019,2025)),10),('eligible_housing_5_years_strict12',YEARS,12)]:
        c[label] = c.zillow_region_id.map(eligible(a,years,threshold)).fillna(False)
    missing = sub[~sub.complete_housing].groupby('zillow_region_id').year.agg(lambda x: ';'.join(map(str,sorted(x))))
    c['missing_analysis_years'] = c.zillow_region_id.map(missing).fillna('')
    c['housing_eligibility_reason'] = c.missing_analysis_years.map(lambda s: 'passes housing coverage; ACS review pending' if not s else 'insufficient housing coverage in '+s)
    c = c.sort_values(['size_rank_zhvi','zillow_region_id'],na_position='last')
    top_ids = set(c[c.size_rank_zhvi.notna()].head(100).zillow_region_id)
    c['in_zhvi_top100'] = c.zillow_region_id.isin(top_ids)
    c['acs_review_status'] = 'not_assessed'
    c.to_csv(interim/'zillow_sample_candidates.csv',index=False)
    c[c.in_zhvi_top100].to_csv(interim/'zillow_top100_candidates_for_nick.csv',index=False)
    fixed_ids = set(c.loc[c.in_zhvi_top100 & c.eligible_housing_5_years & ~c.metadata_review_required,'zillow_region_id'])
    fixed = sub[sub.zillow_region_id.isin(fixed_ids)].copy().assign(sample_status='housing_only_candidate; ACS matching pending')
    fixed.to_csv(processed/'zillow_fixed_top100_housing_5years.csv',index=False)
    a[a.zillow_region_id.isin(fixed_ids)].assign(sample_status='same housing candidate regions; 2020 retained separately').to_csv(processed/'zillow_fixed_top100_housing_6years.csv',index=False)
    sensitivity=[]
    for label, years in [('income_analysis_5_years',YEARS),('housing_6_years',list(range(2019,2025)))]:
        for scope, ids in [('all_regions',set(c.zillow_region_id)),('zhvi_top100',top_ids)]:
            view=a[a.year.isin(years)&a.zillow_region_id.isin(ids)]
            for threshold in [10,12]:
                valid=view.home_months_observed.ge(threshold)&view.rent_months_observed.ge(threshold)
                sensitivity.append(dict(period=label,scope=scope,minimum_months=threshold,complete_region_years=int(valid.sum()),regions_complete_all_years=int(eligible(view,years,threshold).sum())))
    pd.DataFrame(sensitivity).to_csv(reports/'zillow_threshold_comparison.csv',index=False)
    affected=a[a.complete_housing & ((a.home_months_observed<12)|(a.rent_months_observed<12))].copy()
    affected['in_analysis_years']=affected.year.isin(YEARS)
    affected['in_zhvi_top100']=affected.zillow_region_id.isin(top_ids)
    affected.to_csv(reports/'zillow_threshold_affected_regions.csv',index=False)
    patterns=[]
    for rid,g in r.groupby('zillow_region_id'):
        patterns.append(dict(zillow_region_id=rid,region_name=g.iloc[0].region_name,in_zhvi_top100=rid in top_ids,**missing_pattern(g,'monthly_rent')))
    patterns=pd.DataFrame(patterns)
    patterns.to_csv(reports/'zillow_rent_missing_patterns.csv',index=False)
    patterns.groupby('pattern',as_index=False).agg(regions=('zillow_region_id','size'),missing_months=('missing_months','sum')).to_csv(reports/'zillow_rent_missing_pattern_summary.csv',index=False)
    anomalies=pd.concat([anomaly_candidates(h,'home_value','ZHVI'),anomaly_candidates(r,'monthly_rent','ZORI')],ignore_index=True)
    anomalies['in_zhvi_top100']=anomalies.zillow_region_id.isin(top_ids)
    anomalies.to_csv(reports/'zillow_monthly_change_review.csv',index=False)
    trend=[]
    for label, ids in [('available_each_year',None),('fixed_housing_candidate_regions',fixed_ids)]:
        view=a[a.complete_housing].copy()
        if ids is not None:
            view=view[view.zillow_region_id.isin(ids)]
        t=view.groupby('year',as_index=False).agg(regions=('zillow_region_id','size'),mean_home_value=('home_value','mean'),mean_monthly_rent=('monthly_rent','mean'))
        t['sample']=label
        trend.append(t)
    pd.concat(trend,ignore_index=True).to_csv(reports/'zillow_sample_composition_comparison.csv',index=False)
    sj=h[h.region_name.eq('San Jose, CA') & h.year.eq(2022)].copy()
    sj['month']=sj.date.dt.month
    sj.to_csv(reports/'zillow_san_jose_2022_monthly.csv',index=False)
    observed=sj.home_value.dropna()
    mean11=observed.mean()
    # Illustrative only: fill the single missing September using its two neighbors.
    trial=sj.set_index('month').home_value.copy()
    if pd.isna(trial.get(9)) and pd.notna(trial.get(8)) and pd.notna(trial.get(10)):
        trial.loc[9]=(trial.loc[8]+trial.loc[10])/2
    hypothetical=trial.mean()
    summary={'five_year_candidates_10_months':int(c.eligible_housing_5_years.sum()),'five_year_candidates_12_months':int(c.eligible_housing_5_years_strict12.sum()),'fixed_candidate_regions':len(fixed_ids),'fixed_five_year_rows':len(fixed),'rent_missing_months':int(patterns.missing_months.sum()),'rent_regions_without_observations':int(patterns.pattern.eq('no_observations_in_study_period').sum()),'review_flags':len(anomalies),'top100_review_flags':int(anomalies.in_zhvi_top100.sum()),'san_jose_2022':{'observed_months':len(observed),'observed_mean':mean11,'illustrative_interpolated_mean':hypothetical,'illustrative_difference_pct':(hypothetical/mean11-1)*100,'production_values_modified':False}}
    (reports/'zillow_deepening_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    report=f'''# Zillow Housing Coverage and Sample Review

## Completed extensions
The housing-only candidate list contains {len(c)} regions. There are {summary['five_year_candidates_10_months']} regions meeting the 10-month rule in all five income-analysis years (2019, 2021, 2022, 2023, 2024), compared with {summary['five_year_candidates_12_months']} under a 12-month rule. The supplied ZHVI top 100 contain {len(fixed_ids)} five-year housing candidates under the current rule. Nick must still confirm ACS availability and geographic comparability. SizeRank is from the supplied snapshot, not a verified 2019 population ranking.

## Coverage threshold
Ten months is a transparent completeness convention, not an externally validated optimum. It retains near-complete years while rejecting years with substantial gaps. See zillow_threshold_comparison.csv for five-year and six-year results, both overall and within the top 100. The affected-region file lists all accepted region-years removed by a strict 12-month rule. For records accepted under both rules, annual values do not change; the sample changes.

## San Jose example
San Jose lacks September 2022 ZHVI. Its {len(observed)} observed months yield an annual mean of ${mean11:,.2f}. An illustrative September value equal to the mean of August and October would yield ${hypothetical:,.2f}, a difference of {(hypothetical/mean11-1)*100:.3f}%. This calculation does not establish the true missing value or prove negligible bias. It is a local sensitivity example only; no production values were filled. The original 12 monthly records are in zillow_san_jose_2022_monthly.csv.

## Rent missingness
The rent-pattern report covers the 740 regions supplied in ZORI, not all 907 regions in the housing union. It records first and last observed months and partitions missing months into leading, internal, and trailing gaps. Entirely empty histories assign all 72 missing months to the leading bucket solely for additive accounting; their separate pattern label prevents interpreting them as measured late starts. There are {summary['rent_regions_without_observations']} regions without any rent observations in the study period. Late starts describe observed coverage, not a proven explanation for why data is missing. Regions absent from ZORI entirely are identifiable in the region table as left_only.

## Fixed sample and changing coverage
The fixed five-year housing table contains {len(fixed)} rows for {len(fixed_ids)} candidate regions. A separate six-year table retains 2020 for housing-only trends. Neither table includes income or confirms consistent historical geographic boundaries. Once Nick finalizes the ACS crosswalk, the group must freeze its final common sample and regenerate analysis tables.
The sample-composition comparison reports unweighted means across metros, not national housing indexes or household-weighted estimates. The available-each-year sample changes membership; comparisons with the fixed sample mix composition and selection effects and are not causal estimates. Check the region-count column before drawing trend conclusions.

## Monthly change review
An absolute change of at least 5% between adjacent, nonmissing calendar months triggers review. The threshold is a screening heuristic and does not establish an error. Missing months are never bridged or forward filled. There are {len(anomalies)} flags, including {summary['top100_review_flags']} in the supplied ZHVI top 100. All remain pending, and all original values are retained. For each flag, check the original input and neighboring months; then record evidence and a decision in a separate review-decisions file so regeneration does not erase human notes. Flag absence does not establish error-free data.

## Team handoff
- Nick: use zillow_sample_candidates.csv and zillow_top100_candidates_for_nick.csv to prioritize ACS matching, with the full candidate list available for replacements.
- Sally: use the existing annual master table for integration; preserve unique keys and source units.
- Tina: use fixed candidate tables for preliminary housing exploration, and finalize income-based figures only after ACS review. Use the threshold and sample-composition reports to explain methods.

## Progress report addition
We extended the housing pipeline with a five-year candidate coverage assessment, a comparison of 10- and 12-month completeness thresholds, and a classification of rental-data missingness. We prepared a fixed housing-only candidate sample and flagged unusually large consecutive-month changes for review without modifying the source values. The candidate sample remains subject to ACS income coverage and geographic matching.
'''
    (reports/'zillow_deepening_report.md').write_text(report)
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    main()
