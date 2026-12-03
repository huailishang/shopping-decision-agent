import os,sys,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[3]
env=dict(os.environ,PYTHONPATH=os.pathsep.join((str(root),str(root/'tests'))))
raise SystemExit(subprocess.call([sys.executable,'-B','-X','utf8','-m','unittest','discover','-s','tests','-q'],cwd=root,env=env))
