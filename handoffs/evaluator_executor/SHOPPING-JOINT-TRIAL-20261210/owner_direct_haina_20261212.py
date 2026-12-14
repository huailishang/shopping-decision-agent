"""Owner-authorized one-shot real Haina functional test; no quota lookup.
Separate synthetic session because model semantic validation did not pass.
No raw product persistence, independent witness claim, checkout or retries.
"""
import json,sys,os
from datetime import datetime,timezone
from pathlib import Path
from urllib.error import HTTPError
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from owner_direct_live import authority
from model_session import ModelUnified
from search_binding import prepare,request_body,is_current
from live_search import _fetch,ENDPOINT
from dynamic_discovery import inspect
from full_response import legacy
def now():return datetime.now(timezone.utc)
def append(row):
    with (HERE/'live-query-counts.jsonl').open('a',encoding='utf8') as f:
        f.write(json.dumps(row,ensure_ascii=True)+'\n');f.flush();os.fsync(f.fileno())
def run():
    proof=authority('business')
    u=ModelUnified();u.query_mode='category_discovery'
    u.submit('想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用')
    u.submit('确认这些需求')
    q=u.suggestion()
    if q['action']!='research':raise PermissionError('research_not_ready')
    u.research(q);e=prepare(u)
    if not e or not is_current(u,e):raise PermissionError('search_binding')
    body=request_body(u,e)
    _,load_key,_=legacy._default_transport()
    key=load_key()
    if not isinstance(key,str) or not key:raise PermissionError('missing_key')
    if authority('business')!=proof or not is_current(u,e):raise PermissionError('authority_or_query_changed')
    reservation={'task':HERE.name,'slot':1,'session_task':e['task_id'],'query_id':e['query_id'],
          'revision':e['revision'],'request_digest':e['request_digest'],'at':now().isoformat(),
          'endpoint':ENDPOINT,'owner_direct_decision_sha256':proof['decision_sha256'],
          'owner_confirmed_quota':True,'quota_rechecked':False,'synthetic_only':True,
          'max_transport_requests':1,'formal_acceptance':False}
    with (HERE/'live-query-reservation-1.json').open('x',encoding='utf8') as f:
        json.dump(reservation,f,ensure_ascii=True);f.flush();os.fsync(f.fileno())
    result={'status':'OUTCOME_UNKNOWN','actual_queries':0,'transport_requests':0,
          'session_task':e['task_id'],'query_id':e['query_id'],'revision':e['revision'],
          'request_digest':e['request_digest'],'independent_witness':False,'source_attested':False,
          'formal_acceptance':False,'recommendation_allowed':False,'raw_retained':False,
          'quota_rechecked':False,'synthetic_only':True,'same_session_as_live_model':False}
    try:
        if authority('business')!=proof or not is_current(u,e):raise PermissionError('authority_or_query_changed')
        result.update(actual_queries=1,transport_requests=1)
        captured=now().isoformat()
        payload=_fetch(body,key)
        result['http_status']=200
        result['provider_error_code']=payload.get('error_code') if isinstance(payload,dict) and type(payload.get('error_code')) is int else None
        scan=inspect(u,e,payload,captured_at=captured,transient=True)
        leads=scan.pop('transient_leads',[])
        result.update(scan)
        result.update(actual_queries=1,transport_requests=1,independent_witness=False,source_attested=False,
          status='REAL_QUERY_SCAN_COMPLETED' if scan['status']=='COMPLETE_UNATTESTED_SCAN' else 'REAL_QUERY_RESPONSE_NOT_ACCEPTED',
          provisional_leads=len(leads),native_detail_leads=sum(x['native_detail_route'] for x in leads))
        return result
    except HTTPError as exc:
        result.update(status='REAL_HTTP_REJECTED',http_status=exc.code)
        return result
    except Exception as exc:
        result.update(error_type=type(exc).__name__)
        return result
    finally:append(result)
if __name__=='__main__':
    try:print(json.dumps(run(),ensure_ascii=True))
    except Exception as exc:
        print(json.dumps({'status':'failed','error_type':type(exc).__name__,'reason':str(exc) if isinstance(exc,PermissionError) else type(exc).__name__}))
        raise SystemExit(2)
