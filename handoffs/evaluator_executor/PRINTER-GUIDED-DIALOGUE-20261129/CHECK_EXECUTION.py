"""Evaluator frozen integrity/time gate; start BEFORE implementation."""
import hashlib,json,sys,datetime
from pathlib import Path
H=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.datetime.now(datetime.timezone.utc)
F=H/'FREEZE.json'; S=H/'EXECUTION_START.json'
f=json.loads(F.read_text(encoding='utf8'))
for n,h in f['files'].items():
    assert sha(H/n)==h,('frozen file modified',n)
if sys.argv[1:]==['start']:
    for n in ('guided_session.py','guided_gui.py'):
        assert not (H/n).exists(),('implementation already started',n)
    import subprocess
    subprocess.check_call([sys.executable,'-B',str(H/'VERIFY_SCOPE.py')])
    with S.open('x',encoding='utf8') as out:
        json.dump({'start_utc':now().isoformat(),'freeze_sha256':sha(F),'baseline_sha256':sha(H/'BASELINE.json')},out,indent=2)
    print('EXECUTION_START_CAPTURED')
else:
    s=json.loads(S.read_text(encoding='utf8'))
    assert s['freeze_sha256']==sha(F) and s['baseline_sha256']==sha(H/'BASELINE.json')
    st=datetime.datetime.fromisoformat(s['start_utc'])
    ft=datetime.datetime.fromisoformat(f['frozen_at'])
    end=H/'EXECUTION_END.jsonl'
    if sys.argv[1:]==['audit']:
        e=json.loads(end.read_text(encoding='utf8').splitlines()[-1])
        assert e['start_sha256']==sha(S)
        et=datetime.datetime.fromisoformat(e['end_utc'])
    else:
        et=now()
    elapsed=(et-st).total_seconds()
    assert ft<=st<=et and 0<=elapsed<=21600,('wall-clock bound',elapsed)
    if sys.argv[1:]!=['audit']:
        with end.open('a',encoding='utf8') as out:
            out.write(json.dumps({'start_sha256':sha(S),'end_utc':et.isoformat(),'elapsed_wall_seconds':elapsed})+'\n')
    print(json.dumps({'elapsed_wall_seconds':elapsed,'budget_seconds':21600,'start_utc':s['start_utc'],'checked_utc':et.isoformat()}))
