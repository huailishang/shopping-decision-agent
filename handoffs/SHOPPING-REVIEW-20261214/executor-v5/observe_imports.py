"""Observe candidate imports, not the actual production runtime. No network or process starts."""
from pathlib import Path
import sys,json,hashlib,platform
from unittest.mock import patch
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path[:0]=[str(root),str(here),str(here.parent/'executor-v3'),str(here.parent/'executor-v2'),str(root/'handoffs/evaluator_executor/SHOPPING-JOINT-TRIAL-20261210/multi-source-20261213')]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
with patch('socket.socket',side_effect=AssertionError('network')),patch('subprocess.Popen',side_effect=AssertionError('process')):
    import research_v5 as r
    reg=r.registration()
    observed={}
    for m in list(sys.modules.values()):
        p=getattr(m,'__file__',None)
        if not p:continue
        p=Path(p).resolve()
        if p.is_file() and p.is_relative_to(root):observed[p.relative_to(root).as_posix()]=sha(p)
print(json.dumps({'status':'STATIC_ONLY_NOT_ADMITTED','registration':reg,'python':platform.python_version(),'observed_shopping_imports_only':dict(sorted(observed.items())),'limits':{'input_bytes':r.v2.MAX_IN,'output_bytes':r.v2.MAX_OUT,'topics':6,'models':2,'offline_timeout_seconds_required_not_proven':30,'external_calls':0,'payment':0},'approved_runtime':False,'delayed_imports_and_native_runtime_not_proven':True},ensure_ascii=False,indent=2))
