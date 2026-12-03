import hashlib,json,sys,time,concurrent.futures
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path.cwd()
P=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
paths=sorted(set(x.decode('utf8') for x in sys.stdin.buffer.read().split(b'\0') if x))
# Ignored real owner records separately included; never copy their contents.
paths=sorted(set(paths)|{str(p.relative_to(ROOT)).replace('\\','/') for p in (ROOT/'handoffs/PRINTER-OWNER-WALKTHROUGH-20261129/local_runs').rglob('*') if p.is_file()})
def one(n):return n,sha(ROOT/n)
start=now()
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex: files=dict(ex.map(one,paths))
data={'started':start,'ended':now(),'index':sha(ROOT/'.git/index'),'files':files}
if sys.argv[1]=='capture':
 with (P/'BASELINE.json').open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
 print('BASELINE',len(files),data['index'])
else:
 old=json.loads((P/'BASELINE.json').read_text(encoding='utf8'))
 bad=[n for n,d in old['files'].items() if files.get(n)!=d]
 # CURRENT may only receive the explicitly authorized append, checked bytewise elsewhere
 bad=[n for n in bad if n!='CURRENT.md']
 extra=[n for n in files if n not in old['files'] and not n.startswith('handoffs/evaluator_executor/PRINTER-SIMPLE-UX-20261129/')]
 print(json.dumps({'protected':len(old['files']),'changed':bad,'extra_outside':extra,'index_equal':old['index']==data['index']},ensure_ascii=False))
 sys.exit(bool(bad or extra or old['index']!=data['index']))
