"""Native DSH headless route preflight; no secret extraction or inference.
Reuse installed Harness and existing managed credential reference. No global config mutation.
The current package has no fresh quota/terms observation; dispatch remains blocked."""
from pathlib import Path
import os, subprocess, json, hashlib
import yaml

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
DSH=Path(r'D:\SoftWare\DSH\install')
CLI=DSH/'resources/app.asar/dsh/node_modules/@deepseek-ai/dsh-desktop-host/lib/cli.js'
MINIMAL=ROOT.parent/'organization-os/config/dh-headless-minimal.patch.yml'
REFERENCE=ROOT.parent/'dsh-superagent-prototype/docs/local/modelscope-native-reference.patch.yml'
PROVIDER='modelscope'
MODEL='Qwen/Qwen3.8-Flash-Next'
ENDPOINT='https://api-inference.modelscope.cn/v1'
def command(*args):
    return [str(DSH/'DeepSeek Harness.exe'),'--expose-internals',str(CLI),'headless',*map(str,args)]
def env():
    return {**os.environ,'ELECTRON_RUN_AS_NODE':'1'}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def preflight():
    receipt=dict(provider=PROVIDER,model=MODEL,endpoint=ENDPOINT,real_model_calls=0,
                 current_free_quota_verified=False,terms_verified=False,
                 live_status='BLOCKED_CURRENT_FREE_QUOTA_AND_TERMS',
                 no_secret_export=True)
    receipt['existing_credential_store_present']=(Path.home()/'.dsh/.credentials.yaml').is_file()
    credential_patch=HERE/'credentials-reference.patch.yml'
    receipt['overlay_hashes']={p.name:sha(p) for p in (MINIMAL,REFERENCE,credential_patch)}
    # Composition only. Captured raw config is not echoed or saved.
    try:
        proc=subprocess.run(command('--patch',MINIMAL,'--patch',REFERENCE,'--patch',credential_patch,'--dump-config'),
            cwd=HERE,env=env(),capture_output=True,timeout=25)
        receipt['compose_exit']=proc.returncode
        if proc.returncode:return receipt
        rows=yaml.load(proc.stdout.decode('utf8'),Loader=yaml.BaseLoader)
        if not isinstance(rows,list):
            receipt['compose_schema']='unrecognized';return receipt
        idx={row['id']:row for row in rows if isinstance(row,dict) and isinstance(row.get('id'),str)}
        default=idx.get('agent-default-model',{}).get('config',{})
        providers=idx.get('llm-pi-ai',{}).get('config',{}).get('providers',{})
        desired=providers.get(PROVIDER,{}) if isinstance(providers,dict) else {}
        forbidden=('deepseek-account','authorization','llm-deepseek','llm-deepseek-account','deepseek-llm-api-extensions','session-title-llm','llm-retry','tool-bash','tool-pwsh','tool-fs','tool-web')
        receipt['default_route_exact']=default.get('provider')==PROVIDER and default.get('model')==MODEL
        receipt['only_allowed_provider']=set(providers)=={PROVIDER} if isinstance(providers,dict) else False
        receipt['endpoint_exact']=desired.get('baseURL')==ENDPOINT
        receipt['only_allowed_model']=[m.get('id') for m in desired.get('models',[]) if isinstance(m,dict)]==[MODEL]
        receipt['retry_disabled']=str(desired.get('retryPolicy',{}).get('maxRetries'))=='0'
        receipt['forbidden_plugins_disabled']=all(str(idx.get(k,{}).get('disabled')).lower()=='true' for k in forbidden)
        receipt['credentials_mounted']=str(idx.get('credentials',{}).get('disabled')).lower()!='true' and 'credentials' in idx
        receipt['compose_preflight_pass']=all(receipt[k] for k in ('default_route_exact','only_allowed_provider','endpoint_exact','only_allowed_model','retry_disabled','forbidden_plugins_disabled','credentials_mounted'))
    except (OSError,subprocess.SubprocessError,ValueError,TypeError,yaml.YAMLError) as exc:
        receipt['error_type']=type(exc).__name__
    return receipt
if __name__=='__main__':
    print(json.dumps(preflight(),ensure_ascii=True))
