"""Exercise actual Streamlit widgets with Streamlit's official AppTest API."""
from pathlib import Path
import pandas as pd
from streamlit.testing.v1 import AppTest
from common import ROOT,require,write_json

def validate_dashboard(root=ROOT):
    root=Path(root);checks=[]
    data=pd.read_csv(root/'data/processed/affordability_metrics_provisional100_6years.csv')
    at=AppTest.from_file(str(root/'app/streamlit_app.py'),default_timeout=60).run()
    require(not at.exception,'Dashboard initial run failed')
    checks.append('Initial page renders without exceptions')
    defaults={x.label:x.value for x in at.metric}
    selected=data.loc[data.region_name.eq('St. Louis, MO')&data.year.eq(2024)].iloc[0]
    require(defaults['Price to income']==f'{selected.price_to_income_ratio:.2f}x','Price card differs from data')
    require(defaults['Rent to income']==f'{selected.rent_to_income_ratio:.1%}','Rent card differs from data')
    require(defaults['Mortgage principal and interest burden']==f'{selected.mortgage_payment_burden:.1%}','Mortgage card differs from data')
    checks.append('All three default metric cards match the underlying data')
    at.selectbox(key='year').select(2020).run()
    require(not at.exception,'2020 selection failed')
    require(all(x.value=='N/A' for x in list(at.metric)[:3]),'2020 metric cards must be blank')
    require(any('intentionally blank' in x.value for x in at.info),'Missing-income explanation absent')
    checks.append('2020 selection displays three N/A values and a missing-income explanation')
    at.selectbox(key='year').select(2024).run()
    at.selectbox(key='metro').select('Los Angeles, CA').run()
    require(not at.exception,'Metro selection failed')
    row=data.loc[data.region_name.eq('Los Angeles, CA')&data.year.eq(2024)].iloc[0]
    require(list(at.metric)[0].value==f'{row.price_to_income_ratio:.2f}x','Metro selection did not update cards')
    checks.append('Metropolitan-area selector updates the cards')
    for metric in ['price_to_income_ratio','rent_to_income_ratio','mortgage_payment_burden']:
        at.selectbox(key='metric').select(metric).run()
        require(not at.exception,'Indicator selection failed')
    checks.append('All three indicator selections work')
    at.multiselect(key='compare').set_value(['Los Angeles, CA','St. Louis, MO']).run()
    require(not at.exception,'Trend comparison failed')
    checks.append('Trend comparison selector works')
    at.slider(key='scenario_rate').set_value(0.0).run()
    at.slider(key='scenario_down').set_value(30).run()
    at.selectbox(key='scenario_term').select(15).run()
    require(not at.exception,'Zero-rate scenario failed')
    expected=row.home_value*.7/(15*12)
    values={x.label:x.value for x in at.metric}
    require(values['Estimated monthly principal and interest']==f'${expected:,.0f}','Scenario payment mismatch')
    require(values['Price to income']==f'{row.price_to_income_ratio:.2f}x','Scenario changed official indicator cards')
    checks.append('Zero-rate, down-payment, and loan-term controls update only the scenario')
    at.selectbox(key='year').select(2019).run()
    require(not at.exception,'2019 selection failed')
    checks.append('2019 selection works')
    report={'status':'passed','checks_passed':len(checks),'checks':checks,
            'verification':'Streamlit AppTest widget execution; local HTTP also tested separately.',
            'browser_visual_verification':'Unavailable: browser preview connector returned an expired continuation error.'}
    write_json(root/'reports/dashboard_validation_results.json',report)
    print(report)
    return report

if __name__=='__main__':validate_dashboard()
