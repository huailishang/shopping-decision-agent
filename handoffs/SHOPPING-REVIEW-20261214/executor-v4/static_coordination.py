from pathlib import Path
import hashlib,json,subprocess
root=Path.cwd()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
out={}
for name in ('shopping-decision-agent','personal-agent-hub','intent-demand-lab','organization-os'):
    p=root.parent/name
    def git(*args):
        a=subprocess.run(['git','-C',str(p),*args],capture_output=True,text=True,encoding='utf8',errors='replace')
        return {'exit':a.returncode,'stdout':a.stdout.strip()}
    current=p/'CURRENT.md'
    out[name]={'head':git('rev-parse','HEAD'),'tracked_diff_names':git('diff','--name-only'),'staged_diff_names':git('diff','--cached','--name-only'),'untracked_count':len(git('ls-files','--others','--exclude-standard')['stdout'].splitlines()),'current_sha256':sha(current) if current.exists() else None}
    if name in ('personal-agent-hub','intent-demand-lab') and current.exists():
        # Only project coordination status, not runtime data or credentials.
        out[name]['current_tail']=current.read_text('utf-8-sig').splitlines()[-30:]
print(json.dumps(out,ensure_ascii=False,indent=2))
