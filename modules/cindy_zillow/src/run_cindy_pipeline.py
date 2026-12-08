"""Rebuild all Cindy deliverables and run the independent validation."""
from pathlib import Path
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
for script in ['clean_zillow.py','deepen_zillow.py','verify_zillow.py','verify_extensions.py']:
    subprocess.run([sys.executable,str(root/'src'/script)],check=True)
result = subprocess.run([sys.executable,'-m','unittest','discover','-s',str(root/'tests'),'-v'],cwd=root,capture_output=True,text=True)
(root/'reports/zillow_test_results.txt').write_text(result.stdout + result.stderr)
print(result.stdout + result.stderr)
result.check_returncode()
