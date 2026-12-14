"""Single owner-directed functional search and at most two same-session observations.
No new model requests, raw payload/title/links/cookies retained, transaction, or
formal acceptance. All browser visits are direct numeric JD pages, no redirects
followed intentionally, challenge bypass or interaction with page controls.
"""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
from urllib.error import HTTPError
import hashlib,json,sys,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from owner_haina_capture_replay import permit,write_new,append,derive,diagnose,now
from model_session import ModelUnified
from search_binding import prepare,request_body,is_current
from live_search import _fetch
from full_response import legacy
from dynamic_discovery import inspect,research_priority
from execute_product_research import consume_current_leads
from bound_sale_flow import check_binding,read_visible_current,assess_bound
from normal_chrome import command,SESSION
from shopping_decision.retail import allowed_product_url
DECISION=HERE/'OWNER_CONTINUOUS_TRIAL_20261212.md'
SHA='7b3df9587fca265e281fa892fbf3a814dd6a08ec790a4f8a5faf976771969cac'
SLOT=HERE/'live-query-reservation-3-owner-continuous.json'
SNAP=HERE/'continuous-live-derived-20261212.json'
OUT=HERE/'continuous-live-result-20261212.json'
def authority():
    proof=permit()
    if hashlib.sha256(DECISION.read_bytes()).hexdigest()!=SHA:raise PermissionError('owner_decision_changed')
    if not (HERE/'live-query-reservation-2-owner.json').is_file():raise PermissionError('prior_slot_missing')
    return proof
def available_detail_slots():
    # Preserve prior detail reservations. Count all distinct previous records,
    # regardless of outcome; each observation may have spent its allowance.
    old=list(HERE.glob('detail-reservation*.json'))
    return max(0,2-len(old))
def choose(leads,limit):
    options=[(i,l) for i,l in enumerate(leads,1) if l.get('native_detail_route') and allowed_product_url(l.get('url'))]
    def priority(pair):
        _,l=pair;review=l['constraint_review'];task=review.get('research_task',{})
        return (*research_priority(task),not bool(review.get('candidate_research') or review.get('model_comparison_hint')),pair[0])
    return sorted(options,key=priority)[:limit]
def run():
    proof=authority()
    if SLOT.exists() or OUT.exists() or SNAP.exists():raise PermissionError('continuous_slot_already_consumed')
    u=ModelUnified();u.query_mode='category_discovery'
    u.submit('想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用')
    u.submit('确认这些需求')
    q=u.suggestion()
    if q.get('action')!='research':raise PermissionError('research_not_ready')
    u.research(q);e=prepare(u)
    if not is_current(u,e):raise PermissionError('search_binding')
    body=request_body(u,e)
    _,load_key,_=legacy._default_transport();key=load_key()
    if not isinstance(key,str) or not key:raise PermissionError('missing_key')
    if authority()!=proof or not is_current(u,e):raise PermissionError('authority_changed')
    binding={'task':HERE.name,'slot':3,'session_task':e['task_id'],'query_id':e['query_id'],
        'revision':e['revision'],'request_digest':e['request_digest'],'at':now(),
        'source':'haina_discount_search_pro','owner_decision_sha256':SHA,'max_transport_requests':1,
        'formal_acceptance':False,'synthetic_only':True}
    write_new(SLOT,binding)
    result={**binding,'status':'OUTCOME_UNKNOWN','actual_queries':0,'transport_requests':0,
        'model_calls':0,'detail_attempts':0,'raw_retained':False,'quota_rechecked':False,
        'recommendation_allowed':False,'independent_witness':False,'details':[],
        'trace':['confirmed_synthetic_demand','research_plan_bound']}
    try:
        if authority()!=proof or not is_current(u,e):raise PermissionError('authority_changed')
        result.update(actual_queries=1,transport_requests=1)
        payload=_fetch(body,key);captured=now()
        result.update(http_status=200,provider_error_code=payload.get('error_code') if isinstance(payload,dict) else None)
        scan=inspect(u,e,payload,captured_at=captured,transient=True)
        leads=scan.pop('transient_leads',[])
        result['scan']=scan
        if scan['status']!='COMPLETE_UNATTESTED_SCAN':
            result['status']='SEARCH_RESPONSE_NOT_ACCEPTED';return result
        result['trace'].append('real_search_scanned')
        rows=derive(payload,scan,leads)
        write_new(SNAP,{**binding,'captured_at':captured,'source_scope':'historical_derived_observations_only',
            'confirmed_demand':e['confirmed'],'rows':rows,'scan_counts':scan['reason_counts'],
            'diagnosis':diagnose(rows),'source_attested':False,'recommendation_allowed':False,
            'retention':'no_raw_payload_title_link_content_image_coupon_text'})
        result['trace'].append('minimal_derived_snapshot_saved')
        del payload
        leads=consume_current_leads(u,e,leads)
        result['research_candidates']=sum(bool(l['constraint_review'].get('candidate_research') or l['constraint_review'].get('model_comparison_hint')) for l in leads)
        result['trace'].append('same_session_research_compared')
        result['native_numeric_candidates']=sum(allowed_product_url(l.get('url')) for l in leads)
        limit=available_detail_slots()
        result['detail_slots_before']=limit
        for index,lead in choose(leads,limit):
            if authority()!=proof or not is_current(u,e):raise PermissionError('authority_changed')
            check_binding(u,e,lead)
            n=result['detail_attempts']+1
            write_new(HERE/f'detail-reservation-continuous-{n}.json',{
                'query_id':e['query_id'],'revision':e['revision'],'lead_index':index,
                'at':now(),'formal_acceptance':False,'read_only':True})
            result['detail_attempts']+=1
            record={'lead_index':index,'status':'observation_unavailable','identity_verified':False,
                'quote_verified':False,'recommendation_allowed':False}
            try:
                command('browser',SESSION,'open',lead['url'],timeout=30)
                time.sleep(4)
                data=read_visible_current(transport=command,expected_url=lead['url'])
                record['native_page_observed']=bool(data.get('url')==lead['url'] and data.get('detail') is True)
                record['access_challenge']=data.get('access_challenge') is True
                record['title_count']=len(data.get('names',[])) if isinstance(data.get('names'),list) else 0
                record['selected_config_count']=len(data.get('configs',[])) if isinstance(data.get('configs'),list) else 0
                record['price_field_count']=len(data.get('price_texts',[])) if isinstance(data.get('price_texts'),list) else 0
                observed=assess_bound(u,e,lead,data)
                record.update({k:observed[k] for k in ('status','model_candidate','reasons','quote_status','missing_demand_fields') if k in observed})
                # Store price availability, not raw price, URL, or title.
                record['visible_price_available']=observed.get('visible_price_minor') is not None
                record['complete_quote_available']=False
                del data
            except Exception as exc:record['error_type']=type(exc).__name__
            result['details'].append(record)
        result['trace'].append('same_session_detail_observation_finished')
        result['status']='REAL_SEARCH_TO_DETAIL_COMPLETED_UNVERIFIED' if result['detail_attempts'] else 'REAL_SEARCH_NO_ELIGIBLE_DETAIL'
        result['decision']='暂不推荐购买：同款销售身份和实际到手价未获完整证据'
        result['missing_demand_fields']=[k for k in ('delivery_region','budget_scope') if not e['confirmed'].get(k) or e['confirmed'].get(k)=='unknown']
        result['trace'].append('decision_generated')
        return result
    except HTTPError as exc:
        result.update(status='REAL_HTTP_REJECTED',http_status=exc.code);return result
    except Exception as exc:
        result.update(status='REAL_FLOW_ERROR',error_type=type(exc).__name__);return result
    finally:
        write_new(OUT,result);append(result)
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=True,allow_nan=False))
