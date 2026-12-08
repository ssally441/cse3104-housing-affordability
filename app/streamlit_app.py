"""Explore the fixed, provisional housing affordability sample."""
from pathlib import Path
import sys
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from metrics import METRICS, monthly_payment
from analyze import LABELS, COLORS, DEFAULT_METROS

st.set_page_config(page_title='Housing affordability | CSE 3104',page_icon='🏘️',layout='wide')
st.markdown('''<style>
  .stApp { background: #f8fafc; }
  h1,h2,h3 { color: #153047; }
  [data-testid="stMetric"] { background: white; border: 1px solid #d9e2ec; padding: 1.1rem; border-radius: 12px; }
  [data-testid="stMetricLabel"] { font-size: 1rem; }
  .stMainBlockContainer { max-width: 1440px; padding-top: 2.2rem; }
</style>''',unsafe_allow_html=True)


@st.cache_data
def load_data(path,mtime):
    return pd.read_csv(path,dtype={'zillow_region_id':str,'cbsa_code':str})


file=ROOT/'data/processed/affordability_metrics_provisional100_6years.csv'
if not file.exists():
    st.error('Analysis data is missing. Run python run_pipeline.py from the project folder first.')
    st.stop()
data=load_data(str(file),file.stat().st_mtime_ns)
names=sorted(data.region_name.unique())

st.caption('CSE 3104 DATA PROJECT  /  2019–2024')
st.title('Housing affordability across US metros')
st.write('Compare typical housing costs with median household income in a fixed sample of 100 metropolitan areas.')
st.warning('Preliminary geography: the 100-metro sample is provisional. Rankings describe this sample, not every US metro.')
with st.sidebar:
    st.header('Explore the sample')
    year=st.selectbox('Year',list(range(2019,2025)),index=5,key='year')
    metric=st.selectbox('Ranking indicator',list(METRICS),format_func=lambda x:LABELS[x],index=2,key='metric')
    metro=st.selectbox('Metropolitan area',names,index=names.index('St. Louis, MO'),key='metro')
    comparisons=st.multiselect('Trend comparison',names,default=[n for n in DEFAULT_METROS if n in names],max_selections=8,key='compare')
    st.caption('Higher values mean a larger cost-to-income ratio. Default mortgage: 20% down, 30 years, principal and interest only.')

chosen=data.loc[data.region_name.eq(metro)&data.year.eq(year)].iloc[0]
base=data.loc[data.region_name.eq(metro)&data.year.eq(2019)].iloc[0]
current=data.loc[data.year.eq(year)]
st.subheader(f'{metro} · {year}')
for col,key in zip(st.columns(3),METRICS):
    value=chosen[key]
    if pd.isna(value):formatted,delta='N/A',None
    elif key=='price_to_income_ratio':formatted,delta=f'{value:.2f}x',f'{value-base[key]:+.2f}x vs 2019'
    else:formatted,delta=f'{value:.1%}',f'{(value-base[key])*100:+.1f} pp vs 2019'
    col.metric(LABELS[key],formatted,delta=delta,delta_color='inverse')
st.caption(f"Home value ${chosen.home_value:,.0f} · Monthly rent ${chosen.monthly_rent:,.0f} · "
           + ('Income unavailable in 2020' if pd.isna(chosen.median_household_income) else f"Annual median household income ${chosen.median_household_income:,.0f}")
           + f" · National mortgage rate {chosen.mortgage_rate_pct:.2f}%")
if year==2020:
    st.info('Standard 2020 ACS 1-Year income is absent. All three income-based indicators and 2020 rankings are intentionally blank.')

ranking,trend,growth,rates,method=st.tabs(['Rankings','Trends','Growth comparison','Rate scenarios','Data and methods'])

def chart_format(fig,key):
    fig.update_layout(template='plotly_white',font={'size':14},margin={'l':10,'r':25,'t':45,'b':35})
    if key!='price_to_income_ratio':fig.update_xaxes(tickformat='.0%')
    return fig

with ranking:
    if year!=2020:
        ranked=current.sort_values([metric,'region_name'],ascending=[False,True]).copy()
        ranked['Rank']=ranked[metric].rank(method='min',ascending=False).astype(int)
        count=st.slider('Number of metros in chart',5,30,10,key='ranking_count')
        top=ranked.head(count).sort_values(metric)
        fig=px.bar(top,x=metric,y='region_name',orientation='h',color_discrete_sequence=[COLORS[metric]],
                   labels={metric:LABELS[metric],'region_name':''},hover_data={'home_months_observed':True,'rent_months_observed':True})
        fig.update_layout(height=max(420,count*29),title=f'{year} · highest {LABELS[metric].lower()}')
        st.plotly_chart(chart_format(fig,metric),width='stretch',key='ranking_chart')
        med=ranked[metric].median()
        st.caption(f'Coverage: {len(ranked)} metros. Unweighted sample median: '+(f'{med:.2f}x' if metric==METRICS[0] else f'{med:.1%}')+'.')
        st.dataframe(ranked[['Rank','region_name',*METRICS]].style.format(
            {'price_to_income_ratio':'{:.2f}x','rent_to_income_ratio':'{:.1%}','mortgage_payment_burden':'{:.1%}'}),
            hide_index=True,width='stretch')
        st.download_button('Download selected-year rankings',ranked.to_csv(index=False).encode(),f'provisional_rankings_{year}.csv','text/csv')

with trend:
    st.write('Compare selected metros; the gap at 2020 is intentional.')
    fig=go.Figure()
    for name in comparisons:
        part=data.loc[data.region_name.eq(name)].sort_values('year')
        fig.add_trace(go.Scatter(x=part.year,y=[None if pd.isna(v) else float(v) for v in part[metric]],name=name,
                                mode='lines+markers',connectgaps=False))
    med=data.groupby('year')[metric].median()
    fig.add_trace(go.Scatter(x=med.index,y=[None if pd.isna(v) else float(v) for v in med],name='Sample median',
                            mode='lines+markers',line={'color':'#162f46','width':4,'dash':'dash'},connectgaps=False))
    fig.update_layout(template='plotly_white',height=510,font={'size':14},xaxis={'dtick':1},yaxis_title=LABELS[metric],
                      legend={'orientation':'h','y':-0.2})
    if metric!=METRICS[0]:fig.update_yaxes(tickformat='.0%')
    st.plotly_chart(fig,width='stretch',key='trend_chart')
    st.caption('The dashed line is the unweighted median across the same 100 metros each year. These are not national or household-weighted estimates.')

with growth:
    changes=pd.read_csv(ROOT/'reports/tables/endpoint_changes_2019_2024.csv')
    fig=px.scatter(changes,x='income_growth',y='home_value_growth',hover_name='region_name',
                   color='mortgage_payment_burden_2024',labels={'income_growth':'Nominal income growth',
                   'home_value_growth':'Nominal home-value growth','mortgage_payment_burden_2024':'2024 P&I burden'},
                   hover_data={'income_growth':':.1%','home_value_growth':':.1%','mortgage_payment_burden_2024':':.1%'})
    lo=min(changes.income_growth.min(),changes.home_value_growth.min());hi=max(changes.income_growth.max(),changes.home_value_growth.max())
    fig.add_shape(type='line',x0=lo,x1=hi,y0=lo,y1=hi,line={'dash':'dash','color':'#64748b'})
    fig.update_layout(template='plotly_white',height=540,font={'size':14},xaxis_tickformat='.0%',yaxis_tickformat='.0%')
    fig.update_coloraxes(colorbar_tickformat='.0%')
    st.plotly_chart(fig,width='stretch',key='growth_chart')
    st.caption('2019–2024 endpoints, 100 provisional metros. Dashed line: equal nominal growth. Geography remains provisional; associations are not causal estimates.')
    table=changes[['region_name','home_value_growth','rent_growth','income_growth']]
    st.dataframe(table.style.format({'home_value_growth':'{:.1%}','rent_growth':'{:.1%}','income_growth':'{:.1%}'}),hide_index=True,width='stretch')

with rates:
    scenario=pd.read_csv(ROOT/'reports/tables/rate_scenario_2024_fixed_inputs.csv')
    r19=scenario.rate_2019_decimal.iloc[0]*100;r24=scenario.rate_2024_decimal.iloc[0]*100
    st.write(f'Fixed-input comparison: use 2024 home values and incomes with the {r19:.2f}% 2019 rate or {r24:.2f}% 2024 rate.')
    top=scenario.nlargest(10,'rate_scenario_difference_pp').sort_values('rate_scenario_difference_pp')
    fig=px.bar(top,x='rate_scenario_difference_pp',y='region_name',orientation='h',color_discrete_sequence=['#7851a9'],
               labels={'rate_scenario_difference_pp':'Difference in P&I burden (percentage points)','region_name':''})
    fig.update_layout(template='plotly_white',height=440,font={'size':14})
    st.plotly_chart(fig,width='stretch',key='fixed_rate_chart')
    st.caption('Only the rate changes in this comparison. This is a scenario, not an estimate of the causal effect of rates.')
    st.subheader(f'Explore a mortgage scenario · {metro}')
    c1,c2,c3=st.columns(3)
    rate=c1.slider('Assumed annual rate (%)',0.0,12.0,float(round(r24,2)),.05,key='scenario_rate')
    down=c2.slider('Down payment (%)',0,50,20,5,key='scenario_down')
    term=c3.selectbox('Loan term (years)',[15,20,30],index=2,key='scenario_term')
    home24=data.loc[data.region_name.eq(metro)&data.year.eq(2024)].iloc[0]
    payment=monthly_payment(home24.home_value,rate/100,down/100,int(term))
    s1,s2=st.columns(2)
    s1.metric('Estimated monthly principal and interest',f'${payment:,.0f}')
    s2.metric('Estimated annual P&I / 2024 income',f'{payment*12/home24.median_household_income:.1%}')
    st.caption('Scenario settings affect this panel only. Official rankings keep the 20% down, 30-year assumptions. Taxes, insurance, maintenance, HOA, and transaction costs are excluded.')

with method:
    st.markdown('''**Sample and coverage.** The fixed candidate set has 100 metros and 500 usable income-year observations for 2019 and 2021–2024. The six-year data include 2020 with null income-based indicators. Housing averages require at least 10 monthly observations.

**Formulas.** Price to income = home value / annual income. Rent to income = 12 × monthly rent / annual income. Mortgage burden = 12 × estimated monthly principal and interest / annual income, using a 20% down payment and 30-year fixed loan.

**Interpretation.** These ratios compare typical metro housing costs with median household income. They do not measure individual households' observed burdens. Amounts and growth are nominal; metro summaries are unweighted.

**Geography.** The 99% bidirectional land-area screen covers 2020-to-2023 CBSA delineations. It does not verify population stability, 2019-to-2020 comparability, or Zillow boundary vintage. Upstream flagged monthly changes still need review.

**Sources.** [Zillow Research](https://www.zillow.com/research/data/), [ACS B19013](https://data.census.gov/), and [FRED MORTGAGE30US](https://fred.stlouisfed.org/series/MORTGAGE30US). Source snapshots, mappings, and raw hashes are included in the project package.''')
    st.download_button('Download all six years of metric data',data.to_csv(index=False).encode(),'provisional_affordability_metrics_2019_2024.csv','text/csv')
