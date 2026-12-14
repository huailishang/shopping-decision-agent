from pathlib import Path
import subprocess,sys,os,json
here=Path(__file__).resolve().parent
env=dict(os.environ,PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(Path.cwd()))
cmd=[sys.executable,'-B','-m','pytest','-p','no:cacheprovider','-vv',str(here/'test_research_v5.py')]
r=subprocess.run(cmd,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60)
print(json.dumps({'command':cmd,'plugin_autoload_disabled':True,'exitCode':r.returncode,'stdout':r.stdout,'stderr':r.stderr},ensure_ascii=False))
sys.exit(r.returncode)
