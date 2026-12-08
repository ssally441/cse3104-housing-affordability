# Presentation and final report preparation

The current code, raw snapshots, database, metrics, executed notebook, figures, report drafts, and local dashboard are included in this repository.

## Start here

- Read `reports/analysis_report.pdf` for the five-page analytical draft and actual findings.
- Use `notebooks/analysis.ipynb` to inspect the executed calculations and source tables.
- Use `reports/figures/` for presentation-ready PNG charts and interactive HTML versions.
- Launch the dashboard with `python -m streamlit run app/streamlit_app.py` after installing requirements.
- Rebuild all results with `python run_pipeline.py`.
- Read `docs/TINA_HANDOFF.md` and `docs/DATA_DICTIONARY.md` before interpreting metrics.

## Remaining group review

The geographic sample is provisional. Review 2019-to-2020 comparability, Zillow boundary vintage, and flagged monthly observations before presenting comparisons as final. Explain that the mortgage measure includes principal and interest only and that the rate substitution is a scenario rather than a causal estimate. Rankings apply to the selected sample, not every US metro.

The current analysis report is a draft. The final paper should cover the full project motivation, data acquisition, cleaning, modeling, code design, results, limitations, and visualization decisions. The presentation should give each group member a speaking role and fit the assigned presentation and question periods.
