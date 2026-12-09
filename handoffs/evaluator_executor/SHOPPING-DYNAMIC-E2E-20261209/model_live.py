"""Bound synthetic-only inference using the existing DSH-managed ModelScope key.
Reuse the Organization OS broker and durable per-role workflow budget.
No model-generated authorization, provider fallback, user transcript, raw key or raw response log."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,os,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT.parent/'organization-os'/'src'))
from organization_os.kernel import Kernel,Contract,canonical
from organization_os.adapter import digest
from organization_os.dh_model_route import Route,ModelRouteLedger
from organization_os.dh_workflow_budget import WorkflowBudget
from organization_os.dh_profile import KEY_REFS
from organization_os.bound_text_broker import BoundTextBroker
from dsh_route import preflight,PROVIDER,MODEL
from quota_probe import credential,probe
from unified import Unified
from model_proposal import request,prompt,validate,current

TASK='SHOPPING-DYNAMIC-E2E-20261209-executor'
CAP=24
RESERVE=12
FROZEN='129ccb90e85eef350189b1525ab62dc3647be89609e321062435eda99edc53a2'
CASES={
 'S01':'想买家用打印机，预算一千块以内，黑白为主，每月20页。',
 'S02':'这次不买设备，先看看能否用现有打印机。'
}
def check_authority():
    raw=(HERE/'FREEZE.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FROZEN:raise PermissionError('freeze_changed')
    f=json.loads(raw)
    for name,sha in f['contract_sha256'].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=sha:raise PermissionError('contract_changed')
    a=json.loads((HERE/'OWNER_AUTHORIZATION.json').read_text(encoding='utf8'))
    if a['limits']['model_inference']!={'executor':CAP,'evaluator':RESERVE,'total':CAP+RESERVE,'includes_retries':True} or a['limits']['new_cost_cny']!=0:
        raise PermissionError('budget_mismatch')
def record(name,row):
    with (HERE/name).open('a',encoding='utf8') as f:
        f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
def run(case):
    if case not in CASES:raise PermissionError('synthetic_allowlist_only')
    check_authority()
    native=preflight()
    if not native.get('compose_preflight_pass'):raise PermissionError('dsh_route_preflight_failed')
    balance=probe()
    record('quota-ledger.jsonl',balance)
    if not balance.get('balance_verified') or balance.get('estimated_calls',0)<=RESERVE:
        raise PermissionError('current_free_quota_unverified_or_insufficient')
    k=Kernel(HERE/'model-executor-budget.sqlite')
    ref=KEY_REFS[PROVIDER]
    try:
        k.register(Contract(TASK,'shopping-synthetic-clarification',CAP))
        budget=WorkflowBudget(k)
        budget.bind(TASK,tuple((f'call-{i:02d}',1,PROVIDER,MODEL) for i in range(1,CAP+1)))
        state=budget.status(TASK)
        if state['phase']!='READY' or state['used']>=CAP:raise PermissionError('budget_not_ready')
        seq=state['used']+1;name=f'call-{seq:02d}'
        u=Unified();req=request(u,CASES[case])
        # Only the fixed synthetic input above is transmitted; no user transcript.
        messages=[{'role':'user','content':prompt(req)}]
        old=os.environ.get(ref)
        os.environ[ref]=credential()
        try:
            budget.reserve(TASK,name,1,PROVIDER,MODEL)
            child=TASK+'-'+name
            k.register(Contract(child,'shopping-synthetic-clarification',1))
            ledger=ModelRouteLedger(k)
            ledger.bind(child,Route(models=((PROVIDER,MODEL),),max_calls=1))
            grant=ledger.reserve(child,{(PROVIDER,MODEL):'eligible'})
            broker=BoundTextBroker(k,child,grant,session=TASK,role='executor',messages=messages,max_tokens=1024)
            receipt,text=broker.request(messages,session=TASK,role='executor',live_authorized=True)
            row={'at':datetime.now(timezone.utc).isoformat(),'case':case,'route':'organization_os_bound_broker_dsh_managed_reference',
                 'synthetic_only':True,'seq':seq,'request_digest':digest(canonical(req)),
                 'provider_receipt':receipt,'proposal_status':'not_validated','personal_data_sent':False}
            good=receipt.get('outcome')=='success' and receipt.get('http_status')==200
            if good:
                try:
                    proposal=validate(req,text)
                    if not current(u,req,proposal):raise ValueError('stale')
                    row['proposal_status']='accepted_pending_user_confirmation'
                    row['proposal']=proposal
                    row['confirmed_after_model']=u.s.view()['confirmed']
                except (ValueError,KeyError,TypeError) as e:
                    row['proposal_status']='rejected_schema_or_binding'
                    # Keep a bounded error type, never raw provider content.
                    row['error_type']=type(e).__name__
            record('model-ledger.jsonl',row)
            # Stop after an uncertain or invalid result; no implicit retry.
            budget.finish(TASK,name,digest(canonical(row)),success=good and row['proposal_status']=='accepted_pending_user_confirmation')
            return {'case':case,'seq':seq,'model':MODEL,'http_status':receipt.get('http_status'),'outcome':receipt.get('outcome'),
                    'usage':receipt.get('usage'),'proposal_status':row['proposal_status'],
                    'candidates':row.get('proposal',{}).get('candidates',[]),
                    'next':row.get('proposal',{}).get('next'),'budget_used':budget.status(TASK)['used'],
                    'confirmed_after_model':row.get('confirmed_after_model',{}),'raw_response_saved':False,'real_user':False}
        finally:
            if old is None:os.environ.pop(ref,None)
            else:os.environ[ref]=old
    finally:k.close()
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--case',required=True,choices=sorted(CASES))
    arg=a.parse_args()
    try:print(json.dumps(run(arg.case),ensure_ascii=False))
    except (PermissionError,ValueError,OSError,KeyError) as e:
        print(json.dumps({'status':'BLOCKED_OR_FAILED','error_type':type(e).__name__},ensure_ascii=True));sys.exit(2)
