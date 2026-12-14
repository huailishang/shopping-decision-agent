from pathlib import Path
import hashlib,json
L=Path(__file__).resolve().parent
O=L.parent
R=O.parents[1]
V=O/'executor-v5'
H=R.parent/'personal-agent-hub'
I=R.parent/'intent-demand-lab'
W=H/'handoffs/evaluator_executor/P0-PERSONAL-JOINT-01/work/n05-20261214'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify(root,table):
    bad=[s for s,h in table.items() if not (root/s).is_file() or sha(root/s)!=h]
    if bad:raise SystemExit('drift '+str(bad))
    print(len(table),'matched')
def manifest(root,p,h):
    if sha(p)!=h:raise SystemExit('manifest drift '+p.name)
    data=read(p)
    verify(root,data['files'])
    return data
v=manifest(V,V/'CANDIDATE.json','7056f3e870e0471bd62dd4a879747ff0842d3969671e2bccb4859b54e9b12a82')
verify(R,read(V/'HANDOFF.json')['observed_shopping_imports_only'])
manifest(H,W/'fix02/CONTINUATION-MANIFEST.json','5c460a0530ed3eaf43a66c4c55afd1fd417875a4812a0eb4a44f7595c5a85c39')
manifest(H,W/'PREP-MANIFEST.json','71a1ece189a42b7da215d85a3b324e79c6c368f40c11cdf69f7d933590c044c9')
base=I/'handoffs/INTENT-R9-USER-VALUE-20261208/BASELINE.sha256'
verify(I,{k:v for v,k in (s.split(None,1) for s in base.read_text('utf-8-sig').splitlines() if s.strip())})
def ids(x):
    if x['exitCode']!=0 or not x['plugin_autoload_disabled']:raise SystemExit('suite failed')
    return sorted(l.split(' PASSED')[0] for l in x['stdout'].splitlines() if ' PASSED [' in l)
a=ids(read(L/'suite.json'))
b=ids(json.loads(read(V/'test-final.json')['stdout']))
if len(set(a))!=61 or a!=b:raise SystemExit('case mismatch')
print('61 IDs matched')
