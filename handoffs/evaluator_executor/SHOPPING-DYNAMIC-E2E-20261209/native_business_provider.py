"""Native DSH business provider using the packet's existing route and budget.
Only independently approved, exact synthetic request snapshots can be sent.
No general live user input, no default enablement, no retries.
"""
from dataclasses import dataclass,field
from datetime import datetime,timezone
from pathlib import Path
import json,hashlib,os,subprocess,sqlite3,sys
from native_route_prepare import prepare
from model_live import (HERE,PROVIDER,MODEL,TASK,CAP,RESERVE,Kernel,Contract,
                        WorkflowBudget,check_authority,record,digest,canonical)
from dsh_route import ENDPOINT
from model_proposal import prompt,validate
from quota_probe import probe

OLD_FLOW=TASK+'-native-business'
DIRECT_FLOW=TASK+'-native-business-direct-pilot'
FLOW=TASK+'-native-business-short-pilot'
HISTORICAL=(TASK,TASK+'-native-repair-01',TASK+'-native-repair-02',OLD_FLOW,DIRECT_FLOW)
DB=HERE/'model-executor-budget.sqlite'
RESULT='native-business-results.jsonl'
APPROVAL=HERE/'native-business-short-approval.json'
STAGES=tuple((f'turn-{i:02d}',1,PROVIDER,MODEL) for i in range(1,3))
JOINT=HERE.parent/'SHOPPING-JOINT-TRIAL-20261210'
JOINT_FLOW=JOINT.name+'-executor-native'
def joint_limits():
    if str(JOINT) not in sys.path:sys.path.insert(0,str(JOINT))
    from joint_authority import require,read_limits
    cap=require('model')
    a,_=read_limits()
    return cap,a['limits']['model_evaluator']

def append_count(packet,name,row):
    if packet==HERE:
        record(name,row)
    else:
        with (packet/name).open('a',encoding='utf8') as f:
            f.write(json.dumps(row,ensure_ascii=True,allow_nan=False)+'\n')
            f.flush();os.fsync(f.fileno())

def sha(s):
    return hashlib.sha256(s.encode('utf8')).hexdigest()

def request_hash(req):
    return digest(canonical(req))

def approval_for(req,*,joint=False):
    """Derive joint approval from the frozen task and verified host facts.
    Legacy requests retain their exact historical file gate."""
    if joint and not tuple(JOINT.glob('native-approval-turn-*.json')):
        if str(JOINT) not in sys.path:sys.path.insert(0,str(JOINT))
        from joint_model_host import derive
        return derive(req,request_hash(req))
    try:
        paths=tuple(JOINT.glob('native-approval-turn-*.json')) if joint else (APPROVAL,HERE/'native-business-short-approval-turn02.json')
        candidates=[json.loads(path.read_text(encoding='utf8')) for path in paths if path.is_file()]
        matching=[x for x in candidates if x.get('request_digest')==request_hash(req)]
        if len(matching)!=1:raise PermissionError('exact_request_approval_missing')
        a=matching[0]
        now=datetime.now(timezone.utc)
        if (a['task']!=(JOINT.name if joint else TASK) or a['provider']!=PROVIDER or a['model']!=MODEL or a['endpoint']!=ENDPOINT
            or a['request_digest']!=request_hash(req) or a['session_task']!=req['task_id'] or a['scope']!='exact_synthetic_request'
            or a['free_only'] is not True or a['paid_allowed'] is not False
            or a['raw_retention'] is not False or a['personal_data'] is not False
            or type(a['max_units_per_request']) is not int or a['max_units_per_request']<2
            or not all(isinstance(a[k],str) and a[k].strip() for k in
                ('authorization_evidence','terms_evidence','metering_evidence','free_route_evidence'))
            or not 0<=(now-datetime.fromisoformat(a['authorized_at'])).total_seconds()<=3600):
            raise PermissionError('native_business_approval_invalid')
        return a
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        raise PermissionError('native_business_approval_missing_or_invalid') from None

@dataclass(frozen=True)
class NativeBusinessReply:
    text:str=field(repr=False)
    receipt:dict=field(repr=False)
    source:str='native_dsh_live'

def verified_reply(req,reply,receipt):
    """Local provenance check against completed durable reservation.
    Trust boundary is the local executor host, not model output.
    """
    try:
        joint=receipt.get('flow')==JOINT_FLOW
        packet=JOINT if joint else HERE
        if (receipt['flow'] not in (OLD_FLOW,DIRECT_FLOW,FLOW,JOINT_FLOW) or receipt['provider']!=PROVIDER or receipt['model']!=MODEL
                or receipt['outcome']!='success' or receipt['request_digest']!=request_hash(req)
                or receipt['response_sha256']!=sha(reply) or receipt['hook_count']!=1
                or receipt['tool_calls']!=0 or not receipt['gate_claimed']
                or receipt['synthetic_only'] is not True or receipt['cleanup_verified'] is not True):
            return False
        rows=[json.loads(line) for line in (packet/RESULT).read_text(encoding='utf8').splitlines() if line.strip()]
        if sum(r==receipt for r in rows)!=1:return False
        with sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True) as c:
            stage=c.execute('SELECT phase,evidence FROM dh_workflow_stages WHERE task=? AND name=?',
                            (receipt['flow'],receipt['stage'])).fetchone()
        return stage==('COMPLETE',digest(canonical(receipt)))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,AttributeError):return False

def short_prompt(req):
    # Same business schema; remove irrelevant evidence text and use concise instructions.
    obj={k:req[k] for k in ('task_id','revision','turn','text','confirmed','pending','conflicts')}
    obj['basis']={k:v['basis_id'] for k,v in req['basis'].items()}
    if 'question_binding' in req:obj['question_binding']=req['question_binding']
    return ('/no_think\n只输出一个JSON对象，禁止解释。回显task_id,revision,turn，units覆盖完整原话连续片段；'
        '每个unit含quote,status(understood/uncertain/unresolved/non_decision),candidates数组；'
        '候选含field,value,strength(hard/preference/unknown)。'
        '字段category取printer,phone,kettle; usage原话; budget_max_cny整数元，明确以内为hard;'
        'needs_color、requires_scan、requires_auto_duplex、wechat_required、accepts_initial_setup为JSON布尔;'
        'monthly_pages_range为两个整数; device_deployment_region为省份; wechat_workflow为miniprogram或transfer_to_app;'
        'idle_weeks_pattern为often_long或usually_short。未明确不猜。'
        'next=null或{dimension,question,why,options:[{label,value}],basis_id}，只用已给basis，勿重复已确认项。'
        '直接输出短JSON。\n'+json.dumps(obj,ensure_ascii=False,separators=(',',':')))

def native_call(req,*,joint=False):
    if joint:
        cap,reserve=joint_limits()
        packet=JOINT
        flow=JOINT_FLOW
        stages=tuple((f'turn-{i:02d}',1,PROVIDER,MODEL) for i in range(1,cap+1))
        authority=lambda: joint_limits()==(cap,reserve)
    else:
        check_authority()
        cap,reserve=CAP,RESERVE
        packet=HERE;flow=FLOW;stages=STAGES
        def authority():
            check_authority()
            return True
    a=approval_for(req,joint=joint)
    # No new DB or separate allowance: retain all prior reservations.
    if not DB.is_file():raise PermissionError('budget_ledger_missing')
    k=Kernel(DB)
    try:
        b=WorkflowBudget(k)
        if any(b.status(t)['used']!=1 or b.status(t)['phase']!='BLOCKED' for t in HISTORICAL):
            raise PermissionError('historical_budget_changed')
        tasks=k.db.execute('SELECT task,used FROM dh_workflow_budget WHERE task LIKE ?',(TASK+'%',)).fetchall()
        if any(row[0] not in (*HISTORICAL,FLOW) for row in tasks):
            raise PermissionError('unexpected_budget_flow')
        used=sum(row[1] for row in tasks)
        if not joint and used>=CAP:raise PermissionError('aggregate_cap')
        if joint and b.status(FLOW)['phase']!='COMPLETE':
            raise PermissionError('historical_short_flow_changed')
        if joint and used!=7:
            raise PermissionError('historical_reservation_count_changed')
        k.register(Contract(flow,'shopping-native-business-joint' if joint else 'shopping-native-business-short-pilot',cap if joint else 2))
        b.bind(flow,stages)
        state=b.status(flow)
        if state['phase']!='READY':raise PermissionError('native_business_budget_not_ready')
        stage=stages[state['next_stage']][0]
        row={'flow':flow,'stage':stage,'provider':PROVIDER,'model':MODEL,
             'request_digest':request_hash(req),'at':datetime.now(timezone.utc).isoformat(),
             'session_task':req['task_id'],'revision':req['revision'],'turn':req['turn'],
             'outcome':'unknown','synthetic_only':True,'tool_calls':None,
             'hook_count':0,'gate_claimed':False,'cleanup_verified':False}
        response=None;reserved=False;temp=None
        try:
            with prepare(output_limit=8192,system_temp=True) as route:
                temp=route.work.parent
                # Verify conditions immediately before the one-way reservation.
                if not authority() or approval_for(req,joint=joint)!=a:raise PermissionError('approval_changed')
                balance=probe()
                if not balance.get('balance_verified') or balance.get('estimated_calls',0)<a['max_units_per_request']*(reserve+1):
                    raise PermissionError('free_quota_insufficient')
                if not authority() or approval_for(req,joint=joint)!=a:raise PermissionError('approval_expired')
                history=packet/'native-business-reservations.jsonl'
                if history.exists() and any(json.loads(line).get('request_digest')==row['request_digest']
                        for line in history.read_text(encoding='utf8').splitlines() if line.strip()):
                    raise PermissionError('request_already_reserved')
                seq=b.reserve(flow,stage,1,PROVIDER,MODEL);reserved=True
                row['aggregate_reserved']=seq+(7 if joint else 5)
                permit={'id':route.rid,'provider':PROVIDER,'model':MODEL,'maxRequests':1,
                        'paidAllowed':False,'syntheticOnly':True,'request_digest':row['request_digest']}
                append_count(packet,'native-business-reservations.jsonl',{'flow':flow,'stage':stage,'at':row['at'],
                    'session_task':req['task_id'],'revision':req['revision'],'turn':req['turn'],
                    'request_digest':row['request_digest'],'aggregate_reserved':row['aggregate_reserved']})
                if not authority() or approval_for(req,joint=joint)!=a:raise PermissionError('approval_changed_after_reservation')
                with route.permit.open('x',encoding='utf8') as f:
                    json.dump(permit,f);f.flush();os.fsync(f.fileno())
                p=subprocess.run(list(route.args)+['--json','--permission-mode','read-only','--approval-policy','never','-'],
                    cwd=route.work,env=route.env,input=short_prompt(req).encode('utf8'),capture_output=True,timeout=110)
                row['exit']=p.returncode
                row['hook_count']=p.stderr.count(b'SHOPPING_NATIVE_ONE_REQUEST')
                claim=json.loads(route.claim.read_text(encoding='utf8')) if route.claim.is_file() else {}
                row['gate_claimed']=claim.get('id')==route.rid and claim.get('model')==MODEL and claim.get('provider')==PROVIDER
                events=[json.loads(line) for line in p.stdout.decode('utf8').splitlines() if line.strip()]
                finals=[e.get('text') for e in events if e.get('type')=='final']
                row['tool_calls']=sum(e.get('type')=='tool_call' for e in events)
                reasons=[e.get('reason',{}).get('kind') if isinstance(e.get('reason'),dict) else e.get('reason') for e in events if e.get('type')=='status' and e.get('phase')=='turn_end']
                row['usage']=[e['usage'] for e in events if e.get('type')=='status' and 'usage' in e]
                row['end_reasons']=reasons
                if (p.returncode==0 and b'SHOPPING_NATIVE_GATE_MOUNTED' in p.stderr and row['gate_claimed']
                    and row['hook_count']==1 and row['tool_calls']==0 and len(finals)==1
                    and reasons==['completed'] and isinstance(finals[0],str)):
                    validate(req,finals[0])
                    response=finals[0];row['response_sha256']=sha(response)
                    row['outcome']='success'
                else:row['outcome']='incomplete_or_unknown'
        except Exception as e:
            row['error_type']=type(e).__name__
            row['outcome']='blocked_or_failed'
        finally:
            if temp is not None:row['cleanup_verified']=not temp.exists()
            if not row['cleanup_verified'] and row['outcome']=='success':row['outcome']='cleanup_unverified'
            if reserved:
                append_count(packet,RESULT,row)
                b.finish(flow,stage,digest(canonical(row)),success=row['outcome']=='success')
        if row['outcome']!='success' or not verified_reply(req,response,row):
            raise PermissionError('native_business_result_not_accepted')
        return NativeBusinessReply(response,row)
    finally:k.close()
