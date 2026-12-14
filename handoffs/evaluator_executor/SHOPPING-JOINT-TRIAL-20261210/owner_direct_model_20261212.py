"""Owner-authorized live functional pilot; no quota lookup or formal acceptance."""
import json,sys,os,time
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from owner_direct_live import authority
from native_business_provider import native_call,request_hash,PROVIDER,MODEL,ENDPOINT
from model_session import ModelUnified
from turn_dispatch import TurnDispatch
from joint_first_request_preflight import FIRST

def append(row):
    with (HERE/'owner-direct-model-20261212.jsonl').open('a',encoding='utf8') as f:
        f.write(json.dumps(row,ensure_ascii=True)+'\n');f.flush();os.fsync(f.fileno())

def run():
    proof=authority('model')
    u=ModelUnified();u.task=uuid4().hex;u.query_mode='category_discovery'
    calls=[];target=FIRST
    def provider(req):
        if req.get('task_id')!=u.task or req.get('text')!=target or len(calls)>=2:
            raise PermissionError('synthetic_scope')
        if authority('model')!=proof:raise PermissionError('owner_authority_changed')
        digest=request_hash(req)
        row={'task':HERE.name,'provider':PROVIDER,'model':MODEL,'endpoint':ENDPOINT,
             'request_digest':digest,'session_task':u.task,'scope':'exact_synthetic_request',
             'free_only':True,'paid_allowed':False,'raw_retention':False,'personal_data':False,
             'max_units_per_request':2,'authorized_at':datetime.now(timezone.utc).isoformat(),
             'authorization_evidence':'OWNER_DIRECT_LIVE_20261212.md',
             'terms_evidence':'Existing developer-test API route; complete supplier terms not independently verified',
             'metering_evidence':'Owner confirms sufficient free allowance; exact supplier charging not independently verified',
             'free_route_evidence':'Existing native ModelScope route; no paid fallback or recharge',
             'owner_direct_decision_sha256':proof['decision_sha256'],
             'owner_direct_functional_pilot':True,'previous_settlement_verified':False,
             'independent_acceptance':False,'r2_formal_acceptance_eligible':False}
        path=HERE/f'native-approval-turn-{len(calls)+1:02d}-direct-{u.task}.json'
        with path.open('x',encoding='utf8') as f:
            json.dump(row,f,ensure_ascii=True,indent=2);f.flush();os.fsync(f.fileno())
        result={'session_task':u.task,'turn':req['turn'],'request_digest':digest,'status':'unknown','quota_rechecked':False}
        calls.append(result)
        try:
            reply=native_call(req,joint=True,owner_direct=True)
            result.update(status='success',receipt=reply.receipt)
            return reply
        except Exception as exc:
            result.update(status='failed',error_type=type(exc).__name__,reason=str(exc) if isinstance(exc,PermissionError) else type(exc).__name__)
            raise
        finally:append(result)
    d=TurnDispatch(u,provider)
    def drive(raw):
        if not d.start(raw):return 'dispatch_rejected'
        deadline=time.monotonic()+135
        while time.monotonic()<deadline:
            status=d.poll()
            if status is not None:return status
            time.sleep(.05)
        return 'timeout'
    first=drive(FIRST)
    result={'session_task':u.task,'first_status':first,'first_source':u.route_status,
            'formal_acceptance':False,'quota_rechecked':False,'synthetic_only':True,'calls':calls}
    if first=='pending_confirmation' and u.route_status=='native_dsh_live':
        u.submit('确认这些需求')
        q=u.suggestion()
        values={'needs_color':'黑白即可，不需要彩色','device_deployment_region':'江苏',
                'monthly_pages_range':'每月打印20页','requires_scan':'不需要扫描',
                'requires_auto_duplex':'不需要自动双面','wechat_required':'不需要微信打印',
                'usage':'家用文档打印','budget_scope':'整机含运费','idle_weeks_pattern':'经常闲置几周',
                'accepts_initial_setup':'可以进行首次设置','wechat_workflow':'可以转发到打印机应用'}
        if q.get('action')=='ask' and q.get('dimension') in values:
            target=values[q['dimension']]
            result.update(second_dimension=q['dimension'],second_status=drive(target),second_source=u.route_status)
    result['confirmed_fields']=sorted(u.s.view()['confirmed'])
    result['pending_fields']=sorted(u.s.view()['proposed'])
    return result
if __name__=='__main__':
    try:print(json.dumps(run(),ensure_ascii=True))
    except Exception as e:
        print(json.dumps({'status':'failed','error_type':type(e).__name__,'reason':str(e) if isinstance(e,PermissionError) else type(e).__name__}))
        raise SystemExit(2)
