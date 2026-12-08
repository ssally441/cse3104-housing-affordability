"""Generate fixed-sample rankings, endpoint changes, scenarios, and figures."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import tempfile

# Keep font/config caches writable without changing user-level configuration.
os.environ.setdefault('MPLCONFIGDIR',str(Path(tempfile.gettempdir())/'cse3104-matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd
import plotly.express as px
from common import ROOT, require, write_json
from metrics import METRICS, monthly_payment

LABELS={'price_to_income_ratio':'Price to income','rent_to_income_ratio':'Rent to income',
        'mortgage_payment_burden':'Mortgage principal and interest burden'}
COLORS={'price_to_income_ratio':'#2e5eaa','rent_to_income_ratio':'#147d74','mortgage_payment_burden':'#c65a35'}
DEFAULT_METROS=['Los Angeles, CA','San Jose, CA','Seattle, WA','Houston, TX','St. Louis, MO','Detroit, MI']


def read_metrics(root=ROOT):
    return pd.read_csv(Path(root)/'data/processed/affordability_metrics_provisional100_6years.csv',dtype={'zillow_region_id':str,'cbsa_code':str})


def endpoint_changes(frame):
    columns=['zillow_region_id','region_name','home_value','monthly_rent','median_household_income',*METRICS]
    a,b=frame.loc[frame.year.eq(2019),columns],frame.loc[frame.year.eq(2024),columns]
    out=a.merge(b,on='zillow_region_id',suffixes=('_2019','_2024'),validate='one_to_one')
    out['region_name']=out.region_name_2024
    for field,name in [('home_value','home_value_growth'),('monthly_rent','rent_growth'),('median_household_income','income_growth')]:
        out[name]=out[field+'_2024']/out[field+'_2019']-1
    for metric in METRICS:
        out[metric+'_change']=out[metric+'_2024']-out[metric+'_2019']
    return out.sort_values('zillow_region_id')


def rate_scenarios(frame):
    latest=frame.loc[frame.year.eq(2024)].copy()
    rate19=float(frame.loc[frame.year.eq(2019),'mortgage_rate_decimal'].iloc[0])
    rate24=float(latest.mortgage_rate_decimal.iloc[0])
    out=latest[['zillow_region_id','region_name','home_value','median_household_income']].copy()
    out['rate_2019_decimal']=rate19;out['rate_2024_decimal']=rate24
    out['burden_with_2019_rate']=[monthly_payment(h,rate19)*12/y for h,y in zip(out.home_value,out.median_household_income)]
    out['burden_with_2024_rate']=[monthly_payment(h,rate24)*12/y for h,y in zip(out.home_value,out.median_household_income)]
    out['rate_scenario_difference_pp']=(out.burden_with_2024_rate-out.burden_with_2019_rate)*100
    return out.sort_values('zillow_region_id')


def save_static(fig,path):
    fig.savefig(path,dpi=180,facecolor='white',bbox_inches='tight',metadata={'Software':'CSE 3104 analysis pipeline'})
    plt.close(fig)


def analyze(root=ROOT):
    root=Path(root);frame=read_metrics(root)
    latest=frame.loc[frame.year.eq(2024)].copy()
    require(len(latest)==100,'Expected fixed candidate sample of 100 metros')
    tables=root/'reports/tables';figures=root/'reports/figures'
    tables.mkdir(parents=True,exist_ok=True);figures.mkdir(parents=True,exist_ok=True)
    changes=endpoint_changes(frame);scenarios=rate_scenarios(frame)
    changes.to_csv(tables/'endpoint_changes_2019_2024.csv',index=False)
    scenarios.to_csv(tables/'rate_scenario_2024_fixed_inputs.csv',index=False)
    yearly=frame.groupby('year',as_index=False).agg(
        metros=('zillow_region_id','nunique'),metric_observations=('mortgage_payment_burden','count'),
        median_price_to_income=('price_to_income_ratio','median'),median_rent_to_income=('rent_to_income_ratio','median'),
        median_mortgage_burden=('mortgage_payment_burden','median'))
    yearly.to_csv(tables/'yearly_sample_medians.csv',index=False)
    tops={}
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.titleweight':'bold','axes.labelcolor':'#334155','text.color':'#152b40','axes.edgecolor':'#94a3b8'})
    for metric in METRICS:
        ranked=latest.sort_values([metric,'region_name'],ascending=[False,True]).copy()
        ranked['rank']=ranked[metric].rank(method='min',ascending=False).astype(int)
        ranked[['rank','region_name',metric,'zillow_region_id','cbsa_code']].to_csv(tables/f'2024_{metric}_ranking.csv',index=False)
        top=ranked.head(10);tops[metric]=top[['region_name',metric]].to_dict('records')
        view=top.sort_values(metric)
        fig,ax=plt.subplots(figsize=(10,5.6),layout='constrained')
        scale=1 if metric=='price_to_income_ratio' else 100
        ax.barh(view.region_name,view[metric]*scale,color=COLORS[metric],height=.68)
        for i,value in enumerate(view[metric]*scale):ax.text(value+max(view[metric]*scale)*.012,i,f'{value:.1f}'+('x' if scale==1 else '%'),va='center',fontsize=10)
        ax.set_xlim(0,max(view[metric]*scale)*1.18)
        ax.set_xlabel('Years of median household income' if scale==1 else 'Share of annual median household income (%)')
        ax.set_title(f'2024 highest {LABELS[metric].lower()}\nWithin the provisional 100-metro sample',loc='left',pad=15)
        ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
        save_static(fig,figures/f'2024_top10_{metric}.png')
        interactive=px.bar(top.sort_values(metric),x=metric,y='region_name',orientation='h',
                           title=f'2024 {LABELS[metric]} | provisional 100-metro sample',color_discrete_sequence=[COLORS[metric]])
        interactive.update_layout(yaxis_title='',xaxis_tickformat='.1f' if scale==1 else '.0%')
        interactive.write_html(figures/f'2024_top10_{metric}.html',include_plotlyjs='directory',div_id=f'ranking_2024_{metric}')
        worsening=changes.sort_values(metric+'_change',ascending=False)
        worsening[['region_name',metric+'_2019',metric+'_2024',metric+'_change']].to_csv(tables/f'worsening_{metric}.csv',index=False)

    # Include the explicit 2020 rows and never connect lines across missing income.
    fig,axes=plt.subplots(3,1,figsize=(10,10),layout='constrained')
    selected=[name for name in DEFAULT_METROS if name in set(frame.region_name)]
    for ax,metric in zip(axes,METRICS):
        for name in selected:
            part=frame.loc[frame.region_name.eq(name)].sort_values('year')
            ax.plot(part.year,part[metric],marker='o',linewidth=1.8,label=name)
        ax.set_title(LABELS[metric],loc='left');ax.set_xticks(range(2019,2025));ax.grid(alpha=.15)
        if metric!='price_to_income_ratio':ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.axvspan(2019.85,2020.15,color='#94a3b8',alpha=.12)
    axes[0].legend(ncol=3,fontsize=9,loc='upper left',bbox_to_anchor=(0,1.42))
    axes[2].set_xlabel('2020 is missing for income-based measures; selected metros are illustrative')
    save_static(fig,figures/'selected_metro_trends.png')

    fig,ax=plt.subplots(figsize=(9,6),layout='constrained')
    scatter=ax.scatter(changes.income_growth*100,changes.home_value_growth*100,
                       c=changes.mortgage_payment_burden_2024*100,cmap='viridis',s=40,alpha=.8)
    low=min(changes.income_growth.min(),changes.home_value_growth.min())*100
    high=max(changes.income_growth.max(),changes.home_value_growth.max())*100
    ax.plot([low,high],[low,high],color='#64748b',linestyle='--',label='Equal nominal growth')
    ax.set_xlabel('Median household income growth (%)');ax.set_ylabel('Home value growth (%)')
    ax.set_title('2019 to 2024 home values and income\nFixed provisional sample, 100 metros',loc='left')
    ax.grid(alpha=.12);ax.legend(loc='upper left');fig.colorbar(scatter,ax=ax,label='2024 mortgage P&I burden (%)')
    save_static(fig,figures/'home_value_vs_income_growth.png')
    interactive=px.scatter(changes,x='income_growth',y='home_value_growth',hover_name='region_name',
                            color='mortgage_payment_burden_2024',title='2019 to 2024 nominal growth | fixed provisional sample')
    interactive.update_layout(xaxis_tickformat='.0%',yaxis_tickformat='.0%')
    interactive.write_html(figures/'home_value_vs_income_growth.html',include_plotlyjs='directory',div_id='endpoint_growth')

    top=scenarios.nlargest(10,'rate_scenario_difference_pp').sort_values('rate_scenario_difference_pp')
    fig,ax=plt.subplots(figsize=(10,5.6),layout='constrained')
    ax.barh(top.region_name,top.rate_scenario_difference_pp,color='#7851a9')
    ax.set_xlabel('Increase in estimated P&I burden (percentage points)')
    ax.set_title('2019 versus 2024 mortgage rates\n2024 home values and incomes held fixed',loc='left',pad=14)
    ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
    save_static(fig,figures/'rate_scenario_top10.png')

    med19=yearly.loc[yearly.year.eq(2019)].iloc[0];med24=yearly.loc[yearly.year.eq(2024)].iloc[0]
    summary={'sample_regions':100,'metric_rows':500,'sample_status':'provisional',
             'top_2024':tops,'yearly_medians':json.loads(yearly.to_json(orient='records')),
             'median_home_value_growth':float(changes.home_value_growth.median()),
             'median_rent_growth':float(changes.rent_growth.median()),
             'median_income_growth':float(changes.income_growth.median()),
             'metros_home_growth_exceeds_income_growth':int((changes.home_value_growth>changes.income_growth).sum()),
             'metros_rent_growth_exceeds_income_growth':int((changes.rent_growth>changes.income_growth).sum()),
             'growth_correlation':float(changes[['income_growth','home_value_growth']].corr().iloc[0,1]),
             'median_rate_scenario_difference_pp':float(scenarios.rate_scenario_difference_pp.median()),
             'rate_2019_pct':float(scenarios.rate_2019_decimal.iloc[0]*100),
             'rate_2024_pct':float(scenarios.rate_2024_decimal.iloc[0]*100),
             'largest_mortgage_burden_increase':changes.nlargest(1,'mortgage_payment_burden_change')[['region_name','mortgage_payment_burden_change']].to_dict('records')[0],
             'medians_interpretation':'Unweighted medians of metro-level ratios; not national household statistics.',
             'scenario_interpretation':'Rate substitution with 2024 prices/incomes fixed; not a causal estimate.',
             'geography_limit':'2019-to-2020 boundary comparability and Zillow vintage remain unverified.'}
    write_json(root/'reports/analysis_summary.json',summary)
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=ROOT)
    print(json.dumps(analyze(p.parse_args().root),indent=2))
