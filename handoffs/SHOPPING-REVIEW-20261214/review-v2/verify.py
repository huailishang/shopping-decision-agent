from pathlib import Path
import sys
B=Path(__file__).resolve().parent
sys.path.insert(0,str(B.parent))
from check import *
V=O/'executor-v2'
A=N.parent
W=A/'work/n04-20261214'
E=A/'evidence/n04-20261214'
c=V/'CANDIDATE.json'
check(sha(c)=='ec520e3feb4a6320d186b297616d9f89ebdbab20faaa4ef9b52a242059d75e2e','v2')
verify(V,read(c)['files'],'v2')
f=O/'FREEZE.json'
check(sha(f)==read(c)['freeze_sha256'],'old freeze')
d=read(f)
for r in (R,I,H):
    check(subprocess.check_output(['git','rev-parse','HEAD'],cwd=r,text=True).strip()==d['heads'][r.name],r)
key=Path(os.path.relpath(A/'REPORT.md',R)).as_posix()
expected=d['files'].pop(key)
verify(R,d['files'],'old immutable')
data=(A/'REPORT.md').read_bytes()
check(hashlib.sha256(data[:118532]).hexdigest()==expected,'old report prefix')
print('original report prefix OK; extra bytes',len(data)-118532)
audit()
def ids(s):
    s=re.sub(r"test_bad_ticket\[expires_at-\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?\+00:00\]","test_bad_ticket[expires_at-NOW_minus_1s]",s)
    return sorted(l.split(' PASSED')[0].replace(chr(92),'/') for l in s.splitlines() if ' PASSED [' in l)
for name,expected,n in [('suite',read(V/'test-run-02.json')['stdout'],58),('original',(O/'tests.txt').read_text('utf-8-sig'),127),('gate',None,6)]:
    actual=ids((B/(name+'.txt')).read_text('utf-8-sig'))
    check(len(set(actual))==len(actual)==n and (not expected or ids(expected)==actual),name)
    print(name,n)
for tag,lock,exits,counts in [('cold-initial-restart','COLD_INITIAL_LOCK',[0,0],[7,11]),('cold-partial-restart','COLD_PARTIAL_LOCK',[0],[11]),('partial-ack-loss-n04b','ACK_LOSS_LOCK_n04b',[0,0],[6,13]),('partial-ack-loss-n04c','ACK_LOSS_LOCK_n04c',[73,0],[6,13])]:
    x=read(E/(tag+'.json'))
    check(x['pass'] and x['actual_model_requests']==x['external_calls']==0 and not x['tripwire'] and x['lock_sha256']==sha(W/(lock+'.json')),tag)
    runs=x.get('runs',[x])
    check([r['exit'] for r in runs]==exits and [len(r['result']['checks']) for r in runs]==counts and len(set(r['pid'] for r in runs))==len(runs),tag)
    print(tag,exits,counts)
x=read(E/'cold-independent-readback.json')
check(x['pass'] and len(x['checks'])==18 and len(x['negative_cases'])==7 and x['external_calls']==x['model_requests']==0,'N04')
print('N04 readback metadata 18 + 7')
if (B/'FREEZE.json').is_file():verify(R,read(B/'FREEZE.json')['files'],'delta')

