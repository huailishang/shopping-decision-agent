from pathlib import Path
import sys,csv
Z=Path(__file__).resolve().parent
O=Z.parent
U=O/'executor-v3'
B=O/'review-v2'
sys.path.insert(0,str(O))
from check import *
A=N.parent
W=A/'work/n04-20261214'
E=A/'evidence/n04-20261214'
C=U/'CANDIDATE.json'
check(sha(C)=='720c7cfe52e939a16acf4e40cced4357441451a73fc1fe449e92a004cbe178eb','candidate')
verify(U,read(C)['files'],'shopping v3')
check(sha(B/'FREEZE.json')==read(C)['review_freeze_sha256'],'previous lock')
check(hashlib.sha256((A/'REPORT.md').read_bytes()[:119379]).hexdigest()==read(B/'FREEZE.json')['observed_report_sha256'],'report v2 bytes')
subprocess.run([sys.executable,'-B',str(B/'verify.py')],cwd=R,check=True)
for row in list(csv.reader((U/'RESULTS.csv').read_text('utf-8-sig').splitlines()))[1:]:
    check(sha(U/row[16])==row[17],row[0])
def ids(txt):
    return sorted(re.sub(r'test_bad_ticket\[expires_at-[0-9T:.+\-]+\]','test_bad_ticket[expires_at-NOW-1s]',l.split(' PASSED')[0]) for l in txt.splitlines() if ' PASSED [' in l)
for name,num,old in [('suite',30,read(U/'test-run.json')['stdout']),('original-rerun',127,(B/'original.txt').read_text()),('suite-repeat',58,(B/'suite.txt').read_text()),('gate-repeat',6,(B/'gate.txt').read_text())]:
    s=(Z/(name+'.txt')).read_text('utf-8-sig')
    check(len(set(ids(s)))==num and ids(s)==ids(old) and f'{num} passed' in s,name)
    print(name,num)
report=W/'ACK-LOSS-SAFETY-PROGRESS.md'
rows=re.findall(r'^\| ([\w.-]+\.json)(.*?) \| ([a-f0-9]{64}) \|',report.read_text('utf-8-sig'),re.M)
check(len(rows)==11,'N04 manifest')
inputs=[report,C,B/'FREEZE.json']
for name,status,h in rows:
    p=E/name
    x=read(p)
    lock=W/('ACK_READBACK_LOCK.json' if name.startswith('ack-') else ('SAFETY_DELTA_LOCK_' if name.startswith('shared-') else 'ACK_LOSS_LOCK_')+name[-9:])
    inputs.extend([p,lock])
    check(sha(p)==h and x['pass']==('FAIL' not in status) and x['lock_sha256']==sha(lock),name)
    check(x['actual_model_requests']==x['external_calls']==0,name)
    if not x['pass']:continue
    if name.startswith('ack-'):
        print('readback',[(k,len(v['checks'])) for k,v in x['results'].items()])
        check(sum(len(v['checks']) for v in x['results'].values())==81,name)
    elif name.startswith('shared-'):check(len(x['result']['checks'])==7,name)
    else:
        runs=x['runs']
        check([len(r['result'].get('checks',[])) for r in runs if r['exit']!=74]==[7 if name.endswith('n.json') else 6,{'e':16,'f':8}.get(name[-6],13)],name)
        if name.endswith('n.json'):check(runs[0]['result']['workerExits'][0]['exit']==75,name)
print('11 N04 artifacts with locks, 3 preserved failures')
if (Z/'FREEZE.json').exists():verify(R,read(Z/'FREEZE.json')['files'],'review v3')
