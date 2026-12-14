"""One owner-approved synthetic real inference through the ordinary business consumer."""
from datetime import datetime,timezone
import os,json
from model_session import ModelUnified
from model_proposal import request
from native_business_provider import native_call,APPROVAL,request_hash,PROVIDER,MODEL,ENDPOINT,TASK
from model_live import record,check_authority

OWNER='2026-12-10T03:22:44Z: 好的，继续。争取完整完成本次验证'
CASE='想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用'
def run():
    check_authority()
    u=ModelUnified();u.query_mode='category_discovery'
    req=request(u,CASE)
    a={'task':TASK,'provider':PROVIDER,'model':MODEL,'endpoint':ENDPOINT,
       'request_digest':request_hash(req),'session_task':u.task,'scope':'exact_synthetic_request',
       'free_only':True,'paid_allowed':False,'raw_retention':False,'personal_data':False,
       'max_units_per_request':2,'authorized_at':datetime.now(timezone.utc).isoformat(),
       'authorization_evidence':OWNER+'; earlier assistant proposed limited synthetic functional validation; owner accepted adjustment',
       'terms_evidence':'Official developer test API; full provider retention terms not verified. Owner deferred production data governance; synthetic input only, no real user data, no raw local retention.',
       'metering_evidence':'API-Inference magicubes model; conservative 2 points per call; fresh read-only quota probe required inside native_call; actual token usage in receipt.',
       'free_route_evidence':'Existing managed ModelScope API-Inference route, no external API-Provider; https://modelscope.cn/posts/435591; free points only, no payment configuration.',
       'independent_acceptance':False}
    # This is an actual owner-adjustment record, not a claim of independent approval.
    with APPROVAL.with_name('native-business-short-approval-turn02.json').open('x',encoding='utf8') as f:
        json.dump(a,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
    result={'task_id':u.task,'request_digest':request_hash(req),'synthetic_only':True,
            'status':'OUTCOME_UNKNOWN','independent_acceptance':False}
    try:
        reply=native_call(req)
        result['receipt_outcome']=reply.receipt['outcome']
        result['usage']=reply.receipt.get('usage')
        result['aggregate_reserved']=reply.receipt.get('aggregate_reserved')
        result['status']=u.offer(req,reply.text,source=reply.source,receipt=reply.receipt)
        v=u.s.view()
        result['proposal_fields']=sorted(v['proposed'])
        result['route_status']=u.route_status
        result['confirmed_before']=v['confirmed']
        result['conflicts_before']=v['conflict_fields']
        result['candidate_values']={k:x['value'] for k,x in v['proposed'].items() if k!='usage'}
        if result['status']=='pending_confirmation':
            u.submit('确认这些需求')
            result['confirmed_after']={k:v for k,v in u.s.view()['confirmed'].items() if k!='usage'}
            q=u.suggestion()
            result['next_question_dimension']=q.get('dimension')
            result['next_question_action']=q.get('action')
            result['conflicts_after']=u.s.view()['conflict_fields']
            if q['action']=='research':
                u.research(q)
                from search_binding import prepare
                e=prepare(u)
                result['search_plan']={'query':e['query'],'confirmed_budget':e['confirmed'].get('budget_max_cny'),'current':True} if e else None
            result['functional_pass']=bool(result.get('confirmed_after',{}).get('category')=='printer' and result.get('confirmed_after',{}).get('budget_max_cny')==1000 and result.get('search_plan'))

        return result
    except Exception as e:
        result.update(status='BLOCKED_OR_FAILED',error_type=type(e).__name__,reason=str(e) if isinstance(e,PermissionError) else 'see count-only receipt')
        return result
    finally:record('owner-native-functional-result.jsonl',result)
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False))
