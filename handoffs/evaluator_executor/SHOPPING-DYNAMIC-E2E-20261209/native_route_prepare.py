"""Reusable native DSH transport preparation, extracted from native_repair02.

Composition only: no permit is issued, no inference is started, no raw
configuration is returned to the caller. Retain the historical one-shot
repair script as evidence. Future permitted transport can reuse this scope.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
import os, subprocess, yaml, uuid, json
from dsh_route import HERE, MINIMAL, REFERENCE, PROVIDER, MODEL, ENDPOINT, command

@dataclass(frozen=True)
class PreparedNative:
    args: tuple = field(repr=False)
    work: Path = field(repr=False)
    env: dict = field(repr=False)
    permit: Path = field(repr=False)
    claim: Path = field(repr=False)
    rid: str = field(repr=False)
    disabled_count: int

def validate_composition(rows, disabled, gate_uri, permit, claim, rid, *, direct=False, output_limit=4096):
    if not isinstance(rows,list):
        raise PermissionError('native_composition_schema')
    idx={x['id']:x for x in rows if isinstance(x,dict) and isinstance(x.get('id'),str)}
    providers=idx.get('llm-pi-ai',{}).get('config',{}).get('providers',{})
    provider=providers.get(PROVIDER,{})
    default=idx.get('agent-default-model',{}).get('config',{})
    gate=idx.get('shopping-native-request-gate',{})
    gc=gate.get('config',{})
    models=provider.get('models',[])
    if (set(providers)!={PROVIDER} or provider.get('baseURL')!=ENDPOINT or
        default.get('provider')!=PROVIDER or default.get('model')!=MODEL or
        [m.get('id') for m in models]!=[MODEL] or
        str(provider.get('retryPolicy',{}).get('maxRetries'))!='0' or
        str(models[0].get('maxTokens'))!=str(output_limit) or str(provider.get('timeoutMs'))!='90000' or
        not all(str(idx.get(i,{}).get('disabled')).lower()=='true' for i in disabled) or
        'credentials' not in idx or str(idx['credentials'].get('disabled')).lower()=='true' or
        gate.get('name')!=gate_uri or str(gate.get('disabled')).lower()=='true' or
        gc.get('id')!=rid or gc.get('permit')!=str(permit) or gc.get('claim')!=str(claim)):
        raise PermissionError('native_composition_mismatch')
    if direct and (provider.get('reasoning')!='off'
            or models[0].get('compat',{}).get('thinkingFormat')!='qwen-chat-template'):
        raise PermissionError('native_direct_answer_config_mismatch')

@contextmanager
def prepare(*,direct=False,output_limit=4096,system_temp=False):
    """Actual native config composition, with no permit or request."""
    with TemporaryDirectory(prefix='shopping-native-preflight-',dir=None if direct or system_temp else HERE,ignore_cleanup_errors=True) as temp:
        root=Path(temp);home=root/'home';home.mkdir();work=root/'work';work.mkdir()
        permit=root/'permit.json';claim=root/'claim.json';rid=uuid.uuid4().hex
        base=yaml.safe_load(MINIMAL.read_text(encoding='utf8'))
        base=[x for x in base if x.get('id') not in ('agent-default-model','credentials')]
        ref=yaml.safe_load(REFERENCE.read_text(encoding='utf8'))
        chosen=[x for x in ref if x.get('id') in ('agent-default-model','credentials','llm-pi-ai')]
        for x in chosen:
            if x['id']=='credentials':x['disabled']=False
        base+=chosen
        overlay=yaml.safe_load((HERE/'native-output-limit.patch.yml').read_text(encoding='utf8'))
        selected=next(x for x in chosen if x['id']=='llm-pi-ai')['config']['providers'][PROVIDER]
        setting=overlay[0]['config']['providers'][PROVIDER]
        selected['models'][0]['maxTokens']=output_limit
        selected['timeoutMs']=setting['timeoutMs']
        if direct:
            # DSH documented vendor-specific off wire control. Only packet-local.
            selected['reasoning']='off'
            selected['models'][0]['compat']={**selected['models'][0].get('compat',{}),'thinkingFormat':'qwen-chat-template'}
            selected['models'][0]['reasoningEfforts']={'off':None,'low':'low'}
        base.append({'id':'tool-working-directory','disabled':True})
        gate_uri=(HERE/'native-request-gate.mjs').as_uri()
        base.append({'insert':[{'id':'shopping-native-request-gate','name':gate_uri,
                     'config':{'permit':str(permit),'claim':str(claim),'id':rid}}]})
        patch=root/'route.yml';patch.write_text(yaml.safe_dump(base,sort_keys=False),encoding='utf8')
        env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','SYSTEMDRIVE','WINDIR','COMSPEC','PATH','PATHEXT','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','PROGRAMDATA','PROGRAMFILES')}
        env.update(ELECTRON_RUN_AS_NODE='1',DSH_HOME=str(home))
        args=command('--patch',patch)
        p=subprocess.run(args+['--dump-config'],cwd=work,env=env,capture_output=True,timeout=15)
        if p.returncode:raise PermissionError('compose_failed')
        rows=yaml.load(p.stdout.decode('utf8'),Loader=yaml.BaseLoader)
        disabled={x['id'] for x in base if x.get('disabled') is True}
        validate_composition(rows,disabled,gate_uri,permit,claim,rid,direct=direct,output_limit=output_limit)
        if permit.exists() or claim.exists():raise PermissionError('unexpected_permit_or_claim')
        yield PreparedNative(tuple(args),work,env,permit,claim,rid,len(disabled))

def preflight():
    try:
        with prepare() as route:
            return {'compose_pass':True,'provider':PROVIDER,'model':MODEL,
                    'max_tokens':4096,'timeout_ms':90000,'disabled_count':route.disabled_count,
                    'permit_issued':False,'request_claimed':False,'external_inference':0,
                    'live_status':'BLOCKED_PENDING_CALL_PRECONDITIONS'}
    except (PermissionError,OSError,ValueError,TypeError,KeyError,StopIteration,IndexError,yaml.YAMLError,subprocess.SubprocessError) as exc:
        return {'compose_pass':False,'error_type':type(exc).__name__,
                'reason':str(exc) if isinstance(exc,PermissionError) else 'compose_failed',
                'external_inference':0,'live_status':'BLOCKED'}

if __name__=='__main__':
    result=preflight()
    print(json.dumps(result,ensure_ascii=True))
    raise SystemExit(0 if result['compose_pass'] else 2)
