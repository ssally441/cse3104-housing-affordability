"""Build the analysis report and updated one-page progress report from actual outputs."""
from pathlib import Path
import json
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Image,Table,TableStyle,PageBreak
from common import ROOT


def build_reports(root=ROOT):
    root=Path(root);s=json.loads((root/'reports/analysis_summary.json').read_text())
    a,b=s['yearly_medians'][0],s['yearly_medians'][-1]
    styles={
        'title':ParagraphStyle('Title',fontName='Helvetica-Bold',fontSize=20,leading=24,spaceAfter=8,textColor=colors.HexColor('#153047')),
        'h':ParagraphStyle('Heading',fontName='Helvetica-Bold',fontSize=14,leading=18,spaceBefore=10,spaceAfter=7,keepWithNext=True,textColor=colors.HexColor('#153047')),
        'body':ParagraphStyle('Body',fontName='Helvetica',fontSize=10.5,leading=14,spaceAfter=8),
        'small':ParagraphStyle('Small',fontName='Helvetica',fontSize=9,leading=12,spaceAfter=7,textColor=colors.HexColor('#475569'))}
    P=lambda text,style='body':Paragraph(text.replace('&','&amp;'),styles[style])
    def image(name,width=480,maxheight=430):
        im=Image(str(root/'reports/figures'/name));factor=min(width/im.imageWidth,maxheight/im.imageHeight)
        im.drawWidth=im.imageWidth*factor;im.drawHeight=im.imageHeight*factor
        return im
    def table(rows,widths):
        t=Table([[P(str(c),'small') for c in row] for row in rows],colWidths=widths,repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8eff5')),
                              ('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7),
                              ('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#94a3b8'))]))
        return t
    story=[P('Housing Affordability Across US Metropolitan Areas','title'),P('CSE 3104 analysis report','h'),
           P('Group members: Cindy Zhang, Tina Liang, Sally Sun, Nick Wu','small'),
           P('We find that typical housing costs grew faster than household income in most metros in our fixed candidate sample between 2019 and 2024. Estimated mortgage principal-and-interest burdens increased especially after 2021. These are preliminary sample findings under a provisional geographic screen.'),
           table([['Unweighted sample median','2019','2024'],
                  ['Price to annual income',f"{a['median_price_to_income']:.2f}x",f"{b['median_price_to_income']:.2f}x"],
                  ['Annual rent to income',f"{a['median_rent_to_income']:.1%}",f"{b['median_rent_to_income']:.1%}"],
                  ['Estimated annual mortgage P&I to income',f"{a['median_mortgage_burden']:.1%}",f"{b['median_mortgage_burden']:.1%}"]],[280,90,90]),
           Spacer(1,12),P('Main findings','h'),
           P(f"Across the 100 candidate metros, median nominal home-value growth was {s['median_home_value_growth']:.1%}, compared with {s['median_income_growth']:.1%} for income and {s['median_rent_growth']:.1%} for rent. Home values grew faster than income in {s['metros_home_growth_exceeds_income_growth']} metros, and rents grew faster in {s['metros_rent_growth_exceeds_income_growth']}. These are medians of individual metro growth rates."),
           P(f"Holding 2024 prices and incomes fixed, substituting the 2019 mortgage rate for the 2024 rate lowers the median estimated burden by {s['median_rate_scenario_difference_pp']:.2f} percentage points. This is a formula-based scenario, not a causal estimate."),
           P('Data and scope','h'),
           P('We integrate Zillow monthly home values and rents, ACS 1-Year B19013 income estimates, and FRED national 30-year mortgage rates. The pipeline retains 5,442 housing region-year rows for audit. The fixed candidate sample contains 100 metros with 500 complete income-year observations for 2019 and 2021-2024. An additional 100 selected 2020 rows retain housing and rates with income-based indicators left null.'),
           P('Housing annual averages require at least 10 observed months. We preserve missing values and raw snapshots, use time-specific CBSA mappings, and retain margins of error and coverage flags. Rankings apply only to the fixed candidate sample. The 99% land-area overlap screen does not fully establish historical geographic comparability.','small'),PageBreak(),
           P('2024 rankings within the sample','title'),
           P(f"Santa Maria has the highest price-to-income ratio ({s['top_2024']['price_to_income_ratio'][0]['price_to_income_ratio']:.2f}x) and estimated mortgage P&I burden ({s['top_2024']['mortgage_payment_burden'][0]['mortgage_payment_burden']:.1%}) among the selected metros. It also has the highest rent-to-income ratio ({s['top_2024']['rent_to_income_ratio'][0]['rent_to_income_ratio']:.1%}), followed closely by Miami. Names use the supplied Zillow labels."),
           image('2024_top10_mortgage_payment_burden.png',maxheight=235),Spacer(1,9),image('2024_top10_rent_to_income_ratio.png',maxheight=235),
           P('Within a year, the home-price and mortgage-burden rankings coincide because all metros use the same national rate, down payment, and loan term. The mortgage indicator adds the effect of changing financing assumptions across years. Neither ratio measures actual individual household spending.','small'),PageBreak(),
           P('Trends and changes since 2019','title'),
           P('Illustrative metros show different starting levels but broadly higher mortgage burdens by 2024. The 2020 gap is explicit because standard ACS 1-Year income is absent; it is not interpolated. These selected curves illustrate variation and are not a representative subsample.'),
           image('selected_metro_trends.png',width=475,maxheight=460),
           P(f"The sample median mortgage burden rose from {a['median_mortgage_burden']:.1%} in 2019 to {b['median_mortgage_burden']:.1%} in 2024. The largest individual increase is for {escape(s['largest_mortgage_burden_increase']['region_name'])}: {s['largest_mortgage_burden_increase']['mortgage_payment_burden_change']*100:.1f} percentage points. This is a descriptive comparison under the current geographic screen.",'small'),PageBreak(),
           P('Housing growth and income growth','title'),
           P('The same 100 candidate regions are compared at both endpoints. Values are nominal: each income snapshot is in its own survey-year dollars. The dashed line marks equal percentage growth in home values and income.'),
           image('home_value_vs_income_growth.png',maxheight=340),
           P(f"Home values outpaced income in {s['metros_home_growth_exceeds_income_growth']} of 100 metros. The correlation between metro income growth and home-value growth is {s['growth_correlation']:.2f}, a descriptive association within this selected sample. It does not identify why costs changed or establish causation."),
           P('We retain separate tables of all endpoint growth rates and changes in each affordability indicator. Rent and mortgage changes should be read in percentage points; a change of 0.05 in a stored ratio equals five percentage points. Price-to-income changes are measured in multiples of annual income.'),
           P('Cross-year interpretation remains conditional on unresolved 2019-to-2020 delineation comparability and Zillow boundary vintage. These results should not be presented as a final national estimate.','small'),PageBreak(),
           P('Mortgage rate scenario and limits','title'),
           P(f"The annual average rate is {s['rate_2019_pct']:.2f}% in 2019 and {s['rate_2024_pct']:.2f}% in 2024. We hold every metro's 2024 home value and income fixed, assume 20% down and a 30-year fixed loan, and substitute only the rate."),
           image('rate_scenario_top10.png',maxheight=250),
           P(f"Across the fixed sample, the median difference is {s['median_rate_scenario_difference_pp']:.2f} percentage points. This does not decompose the actual observed change: prices and incomes also changed, and behavioral responses are not modeled."),
           P('Assumptions and limits','h'),
           P('The mortgage formula includes principal and interest only, omitting taxes, insurance, maintenance, HOA, and transaction costs. National rates omit local lending differences. Typical housing costs and median incomes are not paired household records. Metro medians are unweighted. The sample depends on coverage and the supplied snapshot SizeRank, rather than a verified 2019 population ranking. Geographic vintage and upstream monthly-change flags still require group review.'),
           P('Reproducible outputs and sources','h'),
           P('The package includes metrics.py, the executed analysis notebook, full rankings and change tables, PNG and interactive HTML charts, a Streamlit dashboard, SQLite, raw snapshots, tests, and a unified pipeline. The dashboard offers year, metro, indicator, and scenario controls. All charts and numbers are regenerated from the included data.'),
           P('Sources: <link href="https://www.zillow.com/research/data/">Zillow Research</link>; <link href="https://data.census.gov/">US Census ACS B19013</link>; <link href="https://fred.stlouisfed.org/series/MORTGAGE30US">FRED MORTGAGE30US</link>. Exact snapshot paths, hashes, and geographic mapping sources are recorded in the bundled module documentation.','small')]
    def footer(canvas,doc):
        canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#64748b'))
        canvas.drawString(48,27,'CSE 3104 | Provisional fixed-sample analysis')
        canvas.drawRightString(564,27,str(doc.page))
    path=root/'reports/analysis_report.pdf'
    SimpleDocTemplate(str(path),pagesize=letter,leftMargin=48,rightMargin=48,topMargin=40,bottomMargin=44,
                      title='Housing Affordability Analysis',author='Cindy Zhang, Tina Liang, Sally Sun, Nick Wu',invariant=1).build(story,onFirstPage=footer,onLaterPages=footer)

    progress=[P('Housing Affordability Across US Metropolitan Areas','h'),P('CSE 3104 Project Progress Report','h'),P('Group members: Cindy Zhang, Tina Liang, Sally Sun, Nick Wu','small'),
              P('We have completed a reproducible pipeline from saved raw housing, income, and mortgage-rate snapshots through integrated SQLite storage, affordability metrics, exploratory analysis, and an interactive dashboard. The data pipeline and analytical outputs are working; final geographic review and interpretation remain open.'),
              P('Data cleaning and organization','h'),
              P('We filter Zillow home values and rents to 2019-2024, reshape monthly columns, retain missing values, and require at least 10 observed months for annual means. We clean five ACS income years, exclude micropolitan records, retain margins of error, and use time-specific Zillow-to-CBSA mappings. We average 313 valid weekly FRED observations into six annual rates. Left joins preserve all 5,442 housing region-year records. The income table contains 1,962 observations; a fixed provisional sample provides 500 complete records for 100 regions in 2019 and 2021-2024. We retain 2020 housing and rates with null income-based measures.'),
              P('Metrics and analysis','h'),
              P(f"We calculate price-to-income, annual-rent-to-income, and estimated mortgage principal-and-interest burden, using 20% down and a 30-year loan. We produce rankings, historical comparisons, nominal growth charts, and a rate-substitution scenario. The unweighted median mortgage burden increases from {a['median_mortgage_burden']:.1%} in 2019 to {b['median_mortgage_burden']:.1%} in 2024, while home values outpace income in {s['metros_home_growth_exceeds_income_growth']} of the 100 candidate metros. These are preliminary sample findings, not national household estimates. The dashboard supports year, region, indicator, and scenario controls."),
              P('Changes and challenges','h'),
              P('Our research question and indicators are unchanged. Geographic review replaced 28 of the original 100 candidates under a provisional 99% bidirectional land-area overlap rule. CBSA changes, including Cleveland\'s 2023 code change, require temporal joins; shared successor codes remain in the audit data rather than being arbitrarily deduplicated. Screened analysis keys are unique. The 2019-to-2020 comparison, Zillow boundary vintage, and flagged monthly changes still need review. The mortgage measure excludes taxes, insurance, maintenance, HOA, and transaction costs; rate scenarios are not causal estimates.'),
              P('Reproducibility and next steps','h'),P('The unified runner rebuilds the database, metrics, figures, report, and notebook from the raw snapshots and runs validation and tests. Source acquisition remains snapshot-based. We will review geographic comparability and flagged values, verify the presentation of preliminary conclusions, and finalize the paper and presentation. Code, inputs, documentation, and generated outputs accompany this report.')]
    SimpleDocTemplate(str(root/'reports/progress_report.pdf'),pagesize=letter,leftMargin=46,rightMargin=46,topMargin=32,bottomMargin=32,
                      title='CSE 3104 Progress Report',author='Cindy Zhang, Tina Liang, Sally Sun, Nick Wu',invariant=1).build(progress)
    print('Built analysis and progress reports.')

if __name__=='__main__':build_reports()
