from pathlib import Path
import sys,json,hashlib,subprocess,os
L=Path(__file__).resolve().parent
O=L.parent
sys.path.insert(0,str(O))
from check import *
J=O/'executor-v4'
K=O/'executor-v4-closeout'
A=N.parent
G=A/'review-n04-20261214'
W=A/'work/n05-20261214'
inputs=[]
def pinned(p,h):
    check(sha(p)==h,p)
    inputs.append(p)
    return read(p)
j=pinned(J/'CANDIDATE.json','81d8f9a595d343468ebefd0659e6697f0600c220b369bee854c333ac34c1f2d0')
k=pinned(K/'CANDIDATE.json','e0d85a12cf6d5920aced97e6d9e25180e0c4445a8d18d0cd39ff39b80988a54c')
g=pinned(G/'FREEZE.json','d82d10c31a33735f4e0a56a117ad3a4cbf45d81a4c12572cca2d3e030d94ae1b')
w=pinned(W/'PREP-MANIFEST.json','71a1ece189a42b7da215d85a3b324e79c6c368f40c11cdf69f7d933590c044c9')
for root,d,name in [(J,j,'v4'),(K,k,'closeout'),(H,w,'N05 prep')]:verify(root,d['files'],name)
for group in ['files','shopping_observation_only']:verify(H,{x['path']:x['sha256'] for x in g[group]},group)
check(not g['shopping_load'] and not g['formal_runs_authorized'],'hub gate')
prior=pinned(O/'review-v3/FREEZE.json',j['review_freeze_sha256'])
for root in [R,H,I]:
    check(subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==prior['heads'][root.name],root.name)
def ids(s):return sorted(l.split(' PASSED')[0] for l in s.splitlines() if ' PASSED [' in l)
new=ids((L/'suite.txt').read_text('utf-8-sig'))
check(len(set(new))==35 and new==ids(read(J/'test-final.json')['stdout']),'35 IDs')
a=json.loads(read(K/'replay-run.json')['stdout'])
b=read(L/'replay.json')
for x in a,b:
    del x['pid']
    check(len(x['synthetic_quote_negative_checks'])==6 and x['verified_live_quote_count']==0,'quotes')
check(a==b,'replay')
print('35 IDs + replay equal except PID')
if (L/'FREEZE.json').exists():verify(R,read(L/'FREEZE.json')['files'],'v4 observation')
verify(R,read(L/'HANDOFF.json')['observed_shopping_imports_only'],'observed local imports')
