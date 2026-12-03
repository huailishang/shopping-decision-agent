"""Capture/verify scope before implementation; no raw owner records copied."""
import hashlib,json,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PREFIX=HERE.relative_to(ROOT).as_posix()+'/'
BASE=HERE/'BASELINE.json'
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
def digest(data):return hashlib.sha256(data).hexdigest()
def collect():
 names=set(x.decode('utf8') for x in git('ls-files','-z','--cached','--others','--exclude-standard').split(b'\0') if x)
 for parent in ('handoffs/PRINTER-OWNER-WALKTHROUGH-20261129/local_runs','handoffs/evaluator_executor/PRINTER-SIMPLE-UX-20261129/local_runs'):
  names.update(p.relative_to(ROOT).as_posix() for p in (ROOT/parent).rglob('*') if p.is_file())
 names=sorted(n for n in names if not n.startswith(PREFIX))
 def one(n):
  p=ROOT/n
  return n,digest(p.read_bytes()) if p.is_file() else 'MISSING'
 with ThreadPoolExecutor(max_workers=8) as ex: files=dict(ex.map(one,names))
 return {'head':git('rev-parse','HEAD').decode().strip(),'index':digest(git('ls-files','--stage','-z')),'files':files}
if __name__=='__main__':
 current=collect()
 if sys.argv[1:]==['capture']:
  with BASE.open('x',encoding='utf8') as f:json.dump(current,f,ensure_ascii=False,indent=2)
  print('CAPTURED',len(current['files']))
 else:
  old=json.loads(BASE.read_text(encoding='utf8'))
  changed=[n for n,h in old['files'].items() if current['files'].get(n)!=h]
  extra=sorted(set(current['files'])-set(old['files']))
  # CURRENT is included; no changes during implementation. Evaluator may update it after checking evidence.
  ok=old['head']==current['head'] and old['index']==current['index'] and not changed and not extra
  print(json.dumps({'ok':ok,'protected':len(old['files']),'changed':changed,'extra':extra},ensure_ascii=False))
  sys.exit(0 if ok else 1)
