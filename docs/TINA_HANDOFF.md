# Indicators analysis and visualization handoff

The three indicators, analysis notebook, figures, report draft, and local Streamlit dashboard are complete and connected to the full pipeline. The source data and geographic sample are unchanged from the prior integration release.

## Results from the provisional fixed sample

- The analysis covers 100 metros and 500 complete observations for 2019 and 2021-2024. There are 100 additional 2020 rows with null income-based indicators.
- The unweighted metro median price-to-income ratio increases from 3.54x to 4.36x. Median annual-rent-to-income increases from 21.4% to 23.3%. Median estimated mortgage principal-and-interest burden increases from 16.1% to 27.1%.
- Median nominal growth is 51.8% for home values, 38.3% for rents, and 25.7% for income. Home values outpace income in 97 metros; rents outpace income in 90.
- Santa Maria has the highest 2024 price-to-income, rent-to-income, and estimated mortgage burden in this selected sample. The mortgage estimate is 61.8% of median annual income. This is not an observed household-level burden.
- Holding 2024 prices and incomes fixed, substituting the 2019 annual rate for the 2024 rate reduces the median estimated burden by 7.25 percentage points. This is a scenario, not a causal estimate.

## Files and commands

- `src/metrics.py`: definitions, mortgage formula, null handling, SQLite metric table, and metric CSVs.
- `src/analyze.py`: 2024 rankings, 2019-to-2024 changes, growth comparisons, rate scenarios, PNG and interactive HTML figures.
- `notebooks/analysis.ipynb`: executed notebook with displayed data tables and figures.
- `reports/analysis_report.pdf`: five-page report draft, written in the group's voice.
- `reports/progress_report.pdf`: updated one-page progress report.
- `reports/tables/`: complete ranking, worsening, yearly-median, growth, and scenario tables.
- `reports/figures/`: six PNG figures, four interactive HTML figures, and the local Plotly JavaScript asset.
- `app/streamlit_app.py`: local dashboard with year, metro, indicator, comparison, and scenario controls.

Install dependencies with `python -m pip install -r requirements.txt`, run `python run_pipeline.py`, then launch `python -m streamlit run app/streamlit_app.py`.

## Methods

Price-to-income is typical home value divided by annual median household income. Rent-to-income is 12 times typical monthly rent divided by annual income. Estimated mortgage burden is 12 times monthly principal and interest divided by annual income. A 30-year fixed loan and 20% down payment are assumed for official results. Rates are annual decimals in formulas; zero rates use principal divided by 360.

The mortgage formula excludes taxes, insurance, maintenance, HOA, and transaction costs. Same-year mortgage rankings match price-to-income rankings because national rates and loan assumptions are constant across metros. The mortgage indicator adds information about rate changes across years.

The Streamlit rate panel can change interest rate, down payment, and loan term for an illustrative 2024 purchase. Those controls do not change the official rankings. The standard 2020 ACS income gap remains visible as N/A cards and disconnected trend lines.

## Validation and limitations

Metric tests cover hand-calculated examples, nonzero-rate amortization, missing inputs, zero rates, rate units, assumption bounds, and monotonicity. Independent reconciliation simulates 360 payments for every selected mortgage, checks all ratios against source inputs, reconciles rankings and scenarios, and verifies CSV/SQLite agreement. Streamlit's official AppTest exercises the actual controls. The local server returned HTTP 200; visual browser preview was unavailable because the browser connector failed. PDF pages and standalone PNG figures were visually inspected.

No geographic approval is implied. The 99% land-area screen is provisional; 2019-to-2020 comparability, Zillow boundary vintage, and previously flagged monthly changes remain open. Amounts are nominal. The sample is selected by coverage and snapshot rank rather than a verified historical population ranking. These are unweighted metro summaries, not national or household-weighted estimates. The report and dashboard keep these qualifications visible.
