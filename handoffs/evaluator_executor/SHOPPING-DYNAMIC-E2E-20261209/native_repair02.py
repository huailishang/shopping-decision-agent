"""One owner-directed transport repair after the old unknown attempt.
Preserve the old BLOCKED ledger; reserve only one additional attempt within
the same packet and same DB. No automatic retry, no real user data, no tools."""
from pathlib import Path
from datetime import datetime,timezone
from tempfile import TemporaryDirectory
import sys,os,subprocess,json,yaml,hashlib,uuid
from dsh_route import HERE,MINIMAL,REFERENCE,PROVIDER,MODEL,ENDPOINT,command
from model_live import check_authority,record,Kernel,Contract,WorkflowBudget,TASK,CAP,RESERVE,digest,canonical
from quota_probe import probe
from unified import Unified
from model_proposal import request,prompt,validate,current

PRIOR=TASK+'-native-repair-01'
REPAIR=TASK+'-native-repair-02'
OWNER_DIRECTION='2026-12-09T09:02:16Z: 直接改下 DSH中的配置，再测一次'
CASE='想买打印机，预算一千块以内。'

def run():
    check_authority()
    k=Kernel(HERE/'model-executor-budget.sqlite')
    try:
        b=WorkflowBudget(k);old=b.status(TASK)
        if old['phase']!='BLOCKED' or old['used']!=1:raise PermissionError('unexpected_prior_budget')
        if k.db.execute('SELECT 1 FROM dh_workflow_budget WHERE task=?',(REPAIR,)).fetchone():raise PermissionError('repair_already_reserved_or_created')
        prior=b.status(PRIOR)
        if prior['phase']!='BLOCKED' or prior['used']!=1:raise PermissionError('unexpected_prior_native_budget')
        consumed=old['used']+prior['used']
        if consumed+1>CAP:raise PermissionError('aggregate_cap')
        with TemporaryDirectory(prefix='shopping-native-repair-',dir=HERE,ignore_cleanup_errors=True) as temp:
            root=Path(temp);home=root/'home';home.mkdir();work=root/'work';work.mkdir()
            permit=root/'permit.json';claim=root/'claim.json';rid=uuid.uuid4().hex
            base=yaml.safe_load(MINIMAL.read_text(encoding='utf8'))
            # Reuse prior successfully composed managed-reference configuration.
            base=[x for x in base if x.get('id') not in ('agent-default-model','credentials')]
            ref=yaml.safe_load(REFERENCE.read_text(encoding='utf8'))
            chosen=[x for x in ref if x.get('id') in ('agent-default-model','credentials','llm-pi-ai')]
            for x in chosen:
                if x['id']=='credentials':x['disabled']=False
            base+=chosen
            # Apply the persistent packet-local DSH override, not global desktop settings.
            overlay=yaml.safe_load((HERE/'native-output-limit.patch.yml').read_text(encoding='utf8'))
            selected=next(x for x in chosen if x['id']=='llm-pi-ai')['config']['providers'][PROVIDER]
            setting=overlay[0]['config']['providers'][PROVIDER]
            selected['models'][0]['maxTokens']=setting['models'][0]['maxTokens']
            selected['timeoutMs']=setting['timeoutMs']
            base.append({'id':'tool-working-directory','disabled':True})
            base.append({'insert':[{'id':'shopping-native-request-gate','name':(HERE/'native-request-gate.mjs').as_uri(),
                       'config':{'permit':str(permit),'claim':str(claim),'id':rid}}]})
            patch=root/'route.yml';patch.write_text(yaml.safe_dump(base,sort_keys=False),encoding='utf8')
            env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','SYSTEMDRIVE','WINDIR','COMSPEC','PATH','PATHEXT','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','PROGRAMDATA','PROGRAMFILES')}
            env.update(ELECTRON_RUN_AS_NODE='1',DSH_HOME=str(home))
            args=command('--patch',patch)
            p=subprocess.run(args+['--dump-config'],cwd=work,env=env,capture_output=True,timeout=15)
            if p.returncode:raise PermissionError('compose_failed')
            rows=yaml.load(p.stdout.decode('utf8'),Loader=yaml.BaseLoader)
            idx={x['id']:x for x in rows if isinstance(x,dict) and 'id' in x}
            providers=idx.get('llm-pi-ai',{}).get('config',{}).get('providers',{})
            provider=providers.get(PROVIDER,{})
            disabled={x['id'] for x in base if x.get('disabled') is True}
            if (set(providers)!={PROVIDER} or provider.get('baseURL')!=ENDPOINT or
                [m.get('id') for m in provider.get('models',[])]!=[MODEL] or
                provider.get('retryPolicy',{}).get('maxRetries')!='0' or
                provider['models'][0].get('maxTokens')!='4096' or provider.get('timeoutMs')!='90000' or
                not all(idx.get(i,{}).get('disabled')=='true' for i in disabled) or
                idx.get('credentials',{}).get('disabled')=='true' or
                idx.get('shopping-native-request-gate',{}).get('name')!=(HERE/'native-request-gate.mjs').as_uri()):
                raise PermissionError('native_composition_mismatch')
            balance=probe();record('quota-ledger.jsonl',balance)
            # Conservative upper bound of 2 earned points per request (no paid provider).
            if not balance.get('balance_verified') or balance.get('estimated_calls',0)<2*(RESERVE+1):
                raise PermissionError('free_quota_unverified')
            u=Unified();req=request(u,CASE)
            text=prompt(req)
            # Old reservation is still consumed. One fixed, non-replayable repair slot.
            k.register(Contract(REPAIR,'shopping-native-manual-transport-repair',1))
            b.bind(REPAIR,(('native-repair',1,PROVIDER,MODEL),))
            b.reserve(REPAIR,'native-repair',1,PROVIDER,MODEL)
            reservation={'id':rid,'provider':PROVIDER,'model':MODEL,'maxRequests':1,'paidAllowed':False,'syntheticOnly':True,
                         'at':datetime.now(timezone.utc).isoformat(),'owner_direction':OWNER_DIRECTION,
                          'prior_consumed':consumed,'aggregate_reserved':consumed+1,'request_digest':digest(canonical(req))}
            record( 'native-repair02-reservation.jsonl',reservation)
            with permit.open('x',encoding='utf8') as f:
                json.dump(reservation,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
            row={'at':datetime.now(timezone.utc).isoformat(),'route':'dsh_native_headless','synthetic_only':True,
                  'aggregate_reserved':consumed+1,'model':MODEL,'configured_max_tokens':4096,'request_digest':reservation['request_digest'],
                 'outcome':'unknown','proposal_status':'not_validated','raw_saved':False,'personal_data_sent':False}
            try:
                p=subprocess.run(args+['--json','--permission-mode','read-only','--approval-policy','never','-'],
                                 cwd=work,env=env,input=text.encode('utf8'),capture_output=True,timeout=110)
                row['exit']=p.returncode
                row['gate_mounted']=b'SHOPPING_NATIVE_GATE_MOUNTED' in p.stderr
                row['gate_claimed']=claim.exists()
                row['hook_count']=p.stderr.count(b'SHOPPING_NATIVE_ONE_REQUEST')
                events=[json.loads(line) for line in p.stdout.decode('utf8').splitlines() if line.strip()]
                finals=[e for e in events if e.get('type')=='final']
                row['tool_calls']=sum(e.get('type')=='tool_call' for e in events)
                row['end_reasons']=[e.get('reason',{}).get('kind') if isinstance(e.get('reason'),dict) else e.get('reason') for e in events if e.get('type')=='status' and e.get('phase')=='turn_end']
                row['usage']=[e['usage'] for e in events if e.get('type')=='status' and 'usage' in e]
                if p.returncode==0 and row['gate_mounted'] and row['gate_claimed'] and row['hook_count']==1 and not row['tool_calls'] and len(finals)==1:
                    row['outcome']='success'
                    response=finals[0].get('text')
                    row['response_sha256']=hashlib.sha256(response.encode('utf8')).hexdigest() if isinstance(response,str) else None
                    try:
                        proposal=validate(req,response)
                        if not current(u,req,proposal):raise ValueError('stale')
                        row['proposal_status']='accepted_pending_user_confirmation'
                        row['proposal']=proposal
                        row['confirmed_after_model']=u.s.view()['confirmed']
                    except (ValueError,KeyError,TypeError) as exc:
                        row['proposal_status']='rejected_schema_or_binding'
                        row['error_type']=type(exc).__name__
                else:
                    row['diagnostics']=[x for x in ('MISSING_CREDENTIAL','MODEL_NOT_FOUND','RATE_LIMIT','TIMEOUT','QUOTA','SHOPPING_NATIVE_PERMIT_DENIED') if x.encode() in p.stderr+p.stdout]
            except (OSError,ValueError,TypeError,subprocess.SubprocessError) as exc:
                row['error_type']=type(exc).__name__;row['gate_claimed']=claim.exists()
            record( 'native-repair02-result.jsonl',row)
            b.finish(REPAIR,'native-repair',digest(canonical(row)),success=row['outcome']=='success' and row['proposal_status']=='accepted_pending_user_confirmation')
            return row
    finally:k.close()
if __name__=='__main__':
    if sys.argv[1:]!=['--owner-directed-repair']:sys.exit('Explicit one-time owner-directed repair required; no dispatch')
    try:print(json.dumps(run(),ensure_ascii=False))
    except (ValueError,PermissionError,OSError,KeyError,subprocess.SubprocessError) as e:
        print(json.dumps({'status':'BLOCKED','error_type':type(e).__name__,'reason':str(e) if isinstance(e,PermissionError) else 'preflight failed'},ensure_ascii=True));sys.exit(2)
