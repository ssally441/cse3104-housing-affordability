"""Execute the delivered notebook using this Python interpreter."""
import os
from pathlib import Path
import sys
import tempfile
os.environ.setdefault('IPYTHONDIR',str(Path(tempfile.gettempdir())/'cse3104-ipython'))
os.environ.setdefault('JUPYTER_RUNTIME_DIR',str(Path(tempfile.gettempdir())/'cse3104-jupyter'))
import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager
from common import ROOT

def execute(root=ROOT):
    root=Path(root);path=root/'notebooks/analysis.ipynb'
    nb=nbformat.read(path,as_version=4)
    manager=KernelManager(kernel_name='python3')
    manager.kernel_spec.argv=[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}']
    client=NotebookClient(nb,km=manager,timeout=180,resources={'metadata':{'path':str(root)}})
    try:
        client.execute()
    finally:
        if manager.has_kernel:
            manager.shutdown_kernel(now=True)
    nbformat.validate(nb)
    nbformat.write(nb,path)
    print(f'Executed {sum(c.cell_type=="code" for c in nb.cells)} notebook code cells without errors.')

if __name__=='__main__':execute()
