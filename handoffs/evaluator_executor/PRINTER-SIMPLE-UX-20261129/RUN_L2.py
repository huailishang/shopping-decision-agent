import os,sys,subprocess,json,time
from pathlib import Path
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def utc():return datetime.now(timezone.utc).isoformat()
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(ROOT)+os.pathsep+str(ROOT/'tests'))
def run(name,args,timeout=120):
 start=utc();t=time.monotonic()
 try:
  p=subprocess.run(args,cwd=ROOT,env=env,capture_output=True,timeout=timeout)
  code=p.returncode;out=p.stdout;err=p.stderr
 except subprocess.TimeoutExpired as e:
  code=124;out=e.stdout or b'';err=e.stderr or b''
 d=HERE/'evidence'/'executor';d.mkdir(parents=True,exist_ok=True)
 (d/(name+'.stdout')).write_bytes(out);(d/(name+'.stderr')).write_bytes(err)
 record={'name':name,'args':args,'start':start,'end':utc(),'seconds':time.monotonic()-t,'exit':code}
 (d/(name+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
 print(json.dumps(record,ensure_ascii=False),flush=True)
 return code
if __name__=='__main__':
 modes=['entry','dialogue','negative','render','safety','readiness','scope']
 if sys.argv[1]=='preflight':
  sys.exit(run('preflight-old',[sys.executable,'-B',str(HERE/'VERIFY_UX.py'),'baseline']))
 if sys.argv[1]=='checks':
  codes=[run('VP-%02d'%(i+1),[sys.executable,'-B',str(HERE/'VERIFY_UX.py'),m]) for i,m in enumerate(modes)]
 elif sys.argv[1]=='regression':
  codes=[run('VP-08',[sys.executable,'-B','-m','unittest','discover','-s','tests','-q'],600)]
 elif sys.argv[1]=='window':
  codes=[run('WINDOW',[sys.executable,'-B',str(HERE/'simple_ux.py'),'--smoke'],60)]
 else:raise ValueError(sys.argv[1])
 sys.exit(int(any(codes)))
