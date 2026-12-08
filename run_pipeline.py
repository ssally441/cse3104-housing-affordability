"""Rebuild the complete housing data, metrics, analysis, reports, and notebook."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
CINDY = ROOT / 'modules/cindy_zillow'
NICK = ROOT / 'modules/nick_acs'
HANDOFF = ('zillow_regions.csv', 'zillow_sample_candidates.csv',
           'zillow_top100_candidates_for_nick.csv')


def run(label, command, cwd=ROOT):
    logs = ROOT / 'reports/run_logs'
    logs.mkdir(parents=True, exist_ok=True)
    print(label, flush=True)
    result = subprocess.run(command, cwd=cwd,
                            capture_output=True, text=True)
    log = logs / f'{label}.txt'
    log.write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        print(result.stdout + result.stderr, file=sys.stderr)
        print(f'Failed. See {log}', file=sys.stderr)
        raise SystemExit(result.returncode)
    print(f'  Passed. Log: {log.relative_to(ROOT)}', flush=True)


def main():
    run('01_zillow', [sys.executable, str(CINDY/'src/run_cindy_pipeline.py')], CINDY)
    target = NICK / 'data/interim'
    target.mkdir(parents=True, exist_ok=True)
    for filename in HANDOFF:
        shutil.copy2(CINDY/'data/interim'/filename, target/filename)
    print('Copied the three Zillow handoff tables to Nick\'s module.', flush=True)
    run('02_acs', [sys.executable, str(NICK/'src/clean_acs.py')], NICK)
    for label, filename in [('03_fred', 'clean_fred.py'), ('04_database', 'build_database.py'), ('05_validation', 'validate.py')]:
        run(label, [sys.executable, str(ROOT/'src'/filename)])
    run('06_integration_tests', [sys.executable, '-m', 'unittest', 'discover', '-s', str(ROOT/'tests'), '-v'])
    for label, filename in [('07_metrics','metrics.py'),('08_analysis','analyze.py'),
                            ('09_metric_validation','validate_metrics.py'),('10_reports','build_report.py'),
                            ('11_notebook','execute_notebook.py'),('12_dashboard_validation','validate_dashboard.py')]:
        run(label,[sys.executable,str(ROOT/'src'/filename)])
    print('Completed database, 500 metric observations, figures, reports, executed notebook, and dashboard checks.')
    print('Launch the local dashboard: python -m streamlit run app/streamlit_app.py')
    print('The geographic sample and analytical findings remain provisional.')


if __name__ == '__main__':
    main()
