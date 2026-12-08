# CSE 3104 housing affordability analysis

Group members: Cindy Zhang, Tina Liang, Sally Sun, Nick Wu

This is the complete working project through the analysis and visualization stage. It includes the original housing and income modules, mortgage-rate cleaning, SQLite integration, three affordability indicators, charts, an executed notebook, reports, and a local Streamlit dashboard. Geographic review and the interpretation of the preliminary findings remain open.

## Open the results

- `reports/analysis_report.pdf`: five-page report draft with methods, actual findings, and charts.
- `reports/progress_report.pdf`: updated one-page progress report in the group's voice.
- `notebooks/analysis.ipynb`: executed notebook with tables and plots.
- `reports/figures/`: six PNG charts and four interactive HTML charts. Keep `plotly.min.js` next to the HTML files; they work without a CDN.
- `reports/tables/`: full 2024 rankings, endpoint changes, worsening rankings, yearly medians, and rate scenarios.
- `data/processed/affordability_metrics_provisional100_5years.csv`: 500 complete metric observations.
- `data/processed/affordability_metrics_provisional100_6years.csv`: 600 selected rows; all three 2020 indicators are null.
- `data/processed/housing_affordability.sqlite`: source, input, and metric tables and views.

## Install and run

Use Python 3.12 or newer with the pinned requirements. From the project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run_pipeline.py
```

On Windows, activate with `.venv\Scripts\activate`. Once dependencies are installed, the pipeline reads the included raw snapshots and can run offline. Do not use Python's `-O` option: the supplied ACS module uses assertions for some checks. The notebook and local dashboard tests use loopback connections, which restrictive execution environments may need to allow.

The runner regenerates housing and income outputs, hands the Zillow tables to the income module, cleans mortgage rates, rebuilds SQLite and CSVs, validates inputs, runs tests, computes metrics, builds analysis tables and figures, validates the metrics, builds the two PDFs, executes the notebook, and exercises dashboard controls with Streamlit AppTest. It stops on a failed step; logs are in `reports/run_logs/`. It replaces generated outputs rather than appending rows. Keep human review decisions separately.

## Launch the dashboard

```bash
python -m streamlit run app/streamlit_app.py
```

Open the local URL printed by Streamlit. The dashboard provides year, metro, indicator, trend-comparison, and mortgage-scenario controls, plus CSV downloads and methodology. Selecting 2020 intentionally displays N/A for the three income-based measures. Scenario controls affect only the scenario panel; official rankings retain 20% down and a 30-year loan. This is a local coursework app; no hosted website or public sharing has been configured.

## Results and scope

The fixed provisional sample contains 100 metros and 500 complete observations for 2019 and 2021-2024. The six-year version retains 2020 housing and rates. In the sample, the unweighted median price-to-income ratio increases from 3.54x in 2019 to 4.36x in 2024; median rent-to-income rises from 21.4% to 23.3%; and estimated mortgage principal-and-interest burden rises from 16.1% to 27.1%. Home values grow faster than income in 97 of the 100 metros.

Holding 2024 prices and incomes fixed, substituting the 2019 rate for the 2024 rate lowers the median estimated burden by 7.25 percentage points. This is a formula-based scenario, not a causal estimate or a decomposition of the actual historical change. The sample is not a national probability sample and is not household weighted.

## Metric definitions

- Price-to-income: typical home value divided by annual median household income.
- Rent-to-income: typical monthly rent times 12 divided by annual income.
- Mortgage burden: estimated monthly principal and interest times 12 divided by annual income, assuming 20% down and a 30-year fixed loan.

The mortgage calculation uses annual decimal rates and handles a zero rate explicitly. It excludes taxes, insurance, maintenance, HOA, and transaction costs. These are ratios of metro-level housing measures to median income, not observed individual household burdens. Within one year, home-price and mortgage-burden ranks coincide because the national rate and loan assumptions are shared by every metro. The mortgage indicator adds information about rate changes over time.

## Code organization

| Path | Purpose |
| --- | --- |
| `modules/cindy_zillow/` | Original housing scripts, tests, snapshots, and outputs |
| `modules/nick_acs/` | Original income and geography scripts, snapshots, and outputs |
| `src/clean_fred.py` | Weekly mortgage cleaning and annual averages |
| `src/build_database.py`, `src/schema.sql` | Temporal joins, SQLite storage, audit flags, and exports |
| `src/validate.py` | Independent input and join reconciliation |
| `src/metrics.py` | Three indicators, mortgage formula, metric tables and CSVs |
| `src/analyze.py` | Rankings, endpoint growth, rate scenarios, figures, and summary statistics |
| `src/validate_metrics.py` | Independent amortization, ratio, export, ranking, and scenario checks |
| `src/build_report.py` | Analysis and progress PDFs generated from actual output data |
| `src/execute_notebook.py` | Execute the notebook with the current Python interpreter |
| `src/validate_dashboard.py` | Streamlit AppTest coverage for real widgets |
| `app/streamlit_app.py` | Interactive local dashboard |
| `tests/` | Integration failure-mode and metric calculation tests |
| `docs/DATA_DICTIONARY.md` | Keys, units, flags, joins, and SQL usage |
| `docs/TINA_HANDOFF.md` | Analysis methods, findings, and remaining review |

`docs/SALLY_HANDOFF.md` describes the earlier integration milestone; its next-step notes are historical. The original module drafts and handoffs are retained as source history. Use the newly generated PDFs for the current reports.

## Geographic policy and unresolved review

The full pipeline preserves all 5,442 housing rows for audit. Raw mapping collisions are flagged rather than arbitrarily deduplicated. The provisional fixed 100-region sample uses the existing 99% bidirectional land-area overlap screen for 2020-to-2023 CBSA delineations and unique screened CBSA-year mappings. The 2019-to-2020 comparison and Zillow boundary vintage remain unverified. The screen does not establish stable populations or identical source boundaries. Previously flagged monthly housing changes remain pending review.

The full audit tables therefore should not be used as an unfiltered analysis sample. Use `analysis_metrics` or the 500-row metric export. Data are nominal, not uniformly converted to a single year's dollars. Snapshot SizeRank is not a verified 2019 population ranking. Final geographic approval, review of flagged values, and the final paper/presentation remain group decisions.

## Validation and provenance

The full runner executes eight original housing tests and 20 root integration/metric tests. Input and metric validation reports reconcile stored data to their sources, independently amortize all selected mortgages, preserve missing 2020 indicators, and verify rankings and scenarios. Streamlit AppTest exercises year, region, indicator, comparison, and scenario widgets. The local dashboard returned HTTP 200; a visual browser check was unavailable because the browser preview connector failed. Report PDF pages and standalone charts were visually inspected.

See `reports/validation_results.json`, `reports/metrics_validation_results.json`, `reports/dashboard_validation_results.json`, and `reports/reproducibility_check.json` for actual results. The original contributor Python files remain unchanged. Package and raw-source hashes are recorded under `provenance/` and in SQLite metadata.

Data acquisition is snapshot based, not automated redownloading. Sources: Zillow Research, ACS 1-Year B19013, and FRED MORTGAGE30US. Exact URLs, original filenames, geographic relationships, and raw hashes remain in the module documentation. The FRED snapshot was retrieved from the existing Drive project on December 1, 2026; its original provider-download date is unverified.
