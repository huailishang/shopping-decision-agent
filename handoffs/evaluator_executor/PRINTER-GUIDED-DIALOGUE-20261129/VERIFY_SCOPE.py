"""Protect every tracked and unignored worktree file plus earlier local owner records; hash only."""
import hashlib,json,subprocess,sys,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];PREFIX=HERE.relative_to(ROOT).as_posix()+'/'
BASE=HERE/'BASELINE.json'
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
def digest(data):return hashlib.sha256(data).hexdigest()
def collect():
    names=set(x.decode('utf8') for x in git('ls-files','-z','--cached','--others','--exclude-standard').split(b'\0') if x)
    for rel in ('handoffs/PRINTER-OWNER-WALKTHROUGH-20261129/local_runs','handoffs/evaluator_executor/PRINTER-SIMPLE-UX-20261129/local_runs','handoffs/evaluator_executor/PRINTER-RESEARCH-CLOSURE-20261129/local_runs'):
        names.update(p.relative_to(ROOT).as_posix() for p in (ROOT/rel).rglob('*') if p.is_file())
    names=sorted(n for n in names if not n.startswith(PREFIX))
    def one(n):
        p=ROOT/n
        # Router is protected by separate freeze-time SHA; no edits during execution.
        if n=='CURRENT.md' and p.is_file():
            raw=p.read_text(encoding='utf8')
            # Only routing transitions are excluded from the hash, not task/scope/authorizations/history.
            for key,allowed in {'state':('CONTRACT_FROZEN','EXECUTING','READY_FOR_REVIEW'),'current_role':('Executor','Evaluator'),'next_role':('Executor','Evaluator'),'mandatory_gate_status':('NOT_RUN','PASS'),'next_artifact_path':(PREFIX+'REPORT.md',PREFIX+'REVIEW.md')}.items():
                pattern=r'^'+key+r': ([^\r\n]+)$'
                m=re.search(pattern,raw,re.M)
                if m:
                    assert m.group(1).strip() in allowed,(key,m.group(1))
                    raw=re.sub(pattern,key+': ROUTING_TRANSITION',raw,flags=re.M)
            return n,digest(raw.encode('utf8'))
        return n,digest(p.read_bytes()) if p.is_file() else 'MISSING'
    with ThreadPoolExecutor(max_workers=8) as ex:files=dict(ex.map(one,names))
    return {'head':git('rev-parse','HEAD').decode().strip(),'index':digest(git('ls-files','--stage','-z')),'files':files}
if __name__=='__main__':
    cur=collect()
    if sys.argv[1:]==['capture']:
        with BASE.open('x',encoding='utf8') as f:json.dump(cur,f,ensure_ascii=False,indent=2)
        print('CAPTURED',len(cur['files']))
    else:
        old=json.loads(BASE.read_text(encoding='utf8'))
        changed=[n for n,h in old['files'].items() if cur['files'].get(n)!=h]
        extra=sorted(set(cur['files'])-set(old['files']))
        ok=old['head']==cur['head'] and old['index']==cur['index'] and not changed and not extra
        print(json.dumps({'ok':ok,'protected':len(old['files']),'changed':changed,'extra':extra},ensure_ascii=False));sys.exit(0 if ok else 1)
