"""Owner-directed synthetic functional pilot. Not independent R2 acceptance.
Existing DSH provider/ledger/one-request gate; no real user input or search.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,sys,time,os
from joint_authority import require,read_limits
from joint_first_request_preflight import build,FIRST
from native_business_provider import native_call,request_hash,PROVIDER,MODEL,ENDPOINT
from model_session import ModelUnified
from turn_dispatch import TurnDispatch
HERE=Path(__file__).resolve().parent
DECISION=HERE/'OWNER_DIRECT_MODEL_PILOT_20261211.md'
PENDING=HERE/'first-live-request-pending.json'
def issue(req,session,allowed,index):
    require('model')
    if req.get('task_id')!=session or req.get('text')!=allowed or index not in (1,2):
        raise PermissionError('synthetic_pilot_scope')
    if not DECISION.is_file():raise PermissionError('owner_direct_decision_missing')
    a,_=read_limits()
    if a['personal_data_transfer'] is not False:raise PermissionError('scope_changed')
    row={'task':HERE.name,'provider':PROVIDER,'model':MODEL,'endpoint':ENDPOINT,
         'request_digest':request_hash(req),'session_task':session,
         'scope':'exact_synthetic_request','free_only':True,'paid_allowed':False,
         'raw_retention':False,'personal_data':False,'max_units_per_request':2,
         'authorized_at':datetime.now(timezone.utc).isoformat(),
         'authorization_evidence':DECISION.name+'; explicit owner direct instruction 2026-12-11 22:13+08:00; within R2 cap',
         'terms_evidence':'Official ModelScope developer demo/agent free API-Inference https://www.modelscope.cn/posts/440104; synthetic only; full retention terms not verified; no raw local persistence',
         'metering_evidence':'Official https://modelscope.cn/posts/435591; two magicubes conservative estimate, exact worst-case not independently verified; existing fresh balance check and durable call reservation',
         'free_route_evidence':'Exact existing ModelScope native API-Inference route, no paid fallback, no recharge; owner confirmed sufficient; fresh provider balance guard',
         'previous_settlement_verified':False,'independent_acceptance':False,
         'owner_direct_functional_pilot':True,'r2_formal_acceptance_eligible':False}
    path=HERE/f'native-approval-turn-{index:02d}-owner-pilot.json'
    with path.open('x',encoding='utf8') as f:
        json.dump(row,f,ensure_ascii=True,indent=2);f.flush();os.fsync(f.fileno())
def run():
    pending=json.loads(PENDING.read_text(encoding='utf8'))
    session=pending['session_task']
    req=build(session)
    if request_hash(req)!=pending['request_digest']:raise PermissionError('first_request_changed')
    u=ModelUnified();u.task=session;u.query_mode='category_discovery'
    calls=[];target=FIRST
    def provider(r):
        i=len(calls)+1
        issue(r,session,target,i)
        calls.append({'index':i,'digest':request_hash(r),'revision':r['revision'],'turn':r['turn'],'outcome':'unknown'})
        try:
            reply=native_call(r,joint=True)
            calls[-1].update(outcome='success',receipt=reply.receipt)
            return reply
        except Exception as e:
            calls[-1].update(outcome='blocked_or_failed',error_type=type(e).__name__,reason=str(e) if isinstance(e,PermissionError) else type(e).__name__)
            raise
    d=TurnDispatch(u,provider)
    def drive(text):
        if not d.start(text):return 'dispatch_rejected'
        deadline=time.monotonic()+150
        while time.monotonic()<deadline:
            status=d.poll()
            if status is not None:return status
            time.sleep(.05)
        return 'timeout'
    first=drive(FIRST)
    result={'session_task':session,'first_status':first,'first_source':u.route_status,
            'first_proposed_fields':sorted(u.s.view()['proposed']),'calls':calls,
            'functional_only':True,'real_user':False,'search_calls':0,'formal_acceptance':False}
    if first=='pending_confirmation' and u.route_status=='native_dsh_live':
        u.submit('确认这些需求')
        q=u.suggestion()
        values={'needs_color':'黑白即可，不需要彩色','device_deployment_region':'江苏','monthly_pages_range':'每月打印20页',
                'requires_scan':'不需要扫描','requires_auto_duplex':'不需要自动双面','wechat_required':'不需要微信打印',
                'usage':'家用文档打印','budget_scope':'整机含运费','idle_weeks_pattern':'经常闲置几周',
                'accepts_initial_setup':'可以进行首次设置','wechat_workflow':'可以转发到打印机应用'}
        if q.get('action')=='ask' and q.get('dimension') in values:
            target=values[q['dimension']]
            result['second_dimension']=q['dimension']
            result['second_status']=drive(target)
            result['second_source']=u.route_status
        else:result['second_status']='no_safe_bound_question'
    result['confirmed_fields']=sorted(u.s.view()['confirmed'])
    result['pending_fields']=sorted(u.s.view()['proposed'])
    return result
if __name__=='__main__':
    try:print(json.dumps(run(),ensure_ascii=True,default=str))
    except Exception as e:
        print(json.dumps({'status':'BLOCKED','error_type':type(e).__name__,'reason':str(e) if isinstance(e,PermissionError) else type(e).__name__}))
        raise SystemExit(2)
