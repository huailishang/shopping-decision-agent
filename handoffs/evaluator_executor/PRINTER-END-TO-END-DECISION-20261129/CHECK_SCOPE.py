import hashlib,json,subprocess,sys,datetime,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
H=Path(__file__).resolve().parent;R=H.parents[2];P=H.relative_to(R).as_posix()+'/'
sha=lambda b:hashlib.sha256(b).hexdigest()
def git(*a):return subprocess.check_output(['git',*a],cwd=R)
def collect():
    names=set(x.decode('utf8') for x in git('ls-files','-z','--cached','--others','--exclude-standard').split(b'\0') if x)
    for p in (R/'handoffs').rglob('local_runs'):
        if p.is_dir():names.update(q.relative_to(R).as_posix() for q in p.rglob('*') if q.is_file())
    names=sorted(n for n in names if not n.startswith(P))
    def one(n):
        f=R/n
        if not f.is_file():return n,'MISSING'
        if n=='CURRENT.md':
            s=f.read_text(encoding='utf8')
            for key in ('state','current_role','next_role','mandatory_gate_status','next_artifact_path'):
                s=re.sub(r'^'+key+r': [^\r\n]+$',key+': ROUTING_TRANSITION',s,flags=re.M)
            return n,sha(s.encode('utf8'))
        return n,sha(f.read_bytes())
    with ThreadPoolExecutor(max_workers=8) as e:files=dict(e.map(one,names))
    return {'head':git('rev-parse','HEAD').decode().strip(),'index':sha(git('ls-files','--stage','-z')),'files':files}
def jread(p):return json.loads(p.read_text(encoding='utf8'))
def write_new(p,o):
    with p.open('x',encoding='utf8') as f:json.dump(o,f,ensure_ascii=False,indent=2)
def clock():return datetime.datetime.now(datetime.timezone.utc)
if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else 'verify'
    current=collect()
    if mode=='capture':
        write_new(H/'BASELINE.json',current);print('CAPTURED',len(current['files']));sys.exit(0)
    base=jread(H/'BASELINE.json')
    changed=[n for n,h in base['files'].items() if current['files'].get(n)!=h]; extra=sorted(set(current['files'])-set(base['files']))
    assert base['head']==current['head'] and base['index']==current['index'] and not changed and not extra,(changed,extra)
    f=jread(H/'FREEZE.json')
    for n,h in f['files'].items():assert sha((H/n).read_bytes())==h,n
    if mode=='start':
        assert not (H/'e2e_session.py').exists()
        write_new(H/'EXECUTION_START.json',{'start':clock().isoformat(),'freeze_sha':sha((H/'FREEZE.json').read_bytes())})
    elif mode in ('close','audit'):
        s=jread(H/'EXECUTION_START.json');assert s['freeze_sha']==sha((H/'FREEZE.json').read_bytes())
        st=datetime.datetime.fromisoformat(s['start']);assert datetime.datetime.fromisoformat(f['frozen_at'])<=st
        p=H/'EXECUTION_END.jsonl'
        if mode=='close':
            end=clock()
            with p.open('a',encoding='utf8') as out:out.write(json.dumps({'end':end.isoformat(),'start_sha':sha((H/'EXECUTION_START.json').read_bytes())})+'\n')
        else:
            e=json.loads(p.read_text(encoding='utf8').splitlines()[-1]);assert e['start_sha']==sha((H/'EXECUTION_START.json').read_bytes());end=datetime.datetime.fromisoformat(e['end'])
        assert 0<=(end-st).total_seconds()<=43200
        print('ELAPSED',(end-st).total_seconds())
    print('PROTECTED',len(base['files']))
