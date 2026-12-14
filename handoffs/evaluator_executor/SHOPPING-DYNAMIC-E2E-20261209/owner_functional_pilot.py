"""Owner-adjusted functional pilot, not independent acceptance.
One synthetic printer search, using the existing documented test API.
Preserve the frozen contract and historical evidence. No paid actions, retries,
raw product persistence, account automation, or claim of current billing proof.
"""
import json, os, hashlib
from datetime import datetime,timezone
from pathlib import Path
from urllib.error import HTTPError
from model_session import ModelUnified
from search_binding import prepare,request_body,is_current
from live_search import frozen,_fetch,ENDPOINT
from dynamic_discovery import inspect
from full_response import legacy
HERE=Path(__file__).resolve().parent
OWNER='2026-12-10T03:13:15Z: 调整，尽快完成验证，太笨了，一直没推进到 真是查询'
SOURCE='https://ai.zhidemai.com/haina-platform/discount_search_pro'
HIST=HERE.parent/'PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206/evidence/executor/owner-authorization-preflight-20261206-discount-2153.json'
def now():return datetime.now(timezone.utc)
def append(name,row):
    with (HERE/name).open('a',encoding='utf8') as f:
        f.write(json.dumps(row,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
def run(slot=1):
    if slot not in (1,2):raise ValueError("slot")
    if not frozen():raise PermissionError('original_freeze_changed')
    account=json.loads(HIST.read_text(encoding='utf8'))['account']
    if account['billed']!=0 or account['remaining_calculated']<1000:raise PermissionError('prior_free_evidence_insufficient')
    # Historical free-only evidence, explicitly not today's account balance.
    u=ModelUnified()
    if slot==2:u.query_mode="category_discovery"
    u.submit('想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用')
    u.submit('确认这些需求')
    q=u.suggestion()
    if q['action']!='research':raise ValueError('research_not_ready')
    u.research(q);e=prepare(u)
    if not e or not is_current(u,e):raise ValueError('search_binding')
    body=request_body(u,e)
    receipt={'owner_direction':OWNER,'source':SOURCE,'endpoint':ENDPOINT,
             'at':now().isoformat(),'task_id':e['task_id'],'query_id':e['query_id'],
             'request_digest':e['request_digest'],'query':e['query'],
             'historical_free_remaining':account['remaining_calculated'],
             'current_haina_quota_verified':False,'historical_billed':0,
             'max_business_calls':1,'max_transport_requests':1,'free_only':True,
             'synthetic_only':True,'independent_witness':False,'production_approved':False}
    # Consume an actual printer slot in the existing namespace. No old slot reuse.
    path=HERE/f'live-query-reservation-{slot}.json'
    with path.open('x',encoding='utf8') as f:
        json.dump(receipt,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
    result={'status':'OUTCOME_UNKNOWN','actual_queries':0,'transport_requests':0,
            'query_id':e['query_id'],'query':e['query'],'request_digest':e['request_digest'],
            'independent_witness':False,'recommendation_allowed':False,'raw_retained':False,
            'current_haina_quota_verified':False}
    try:
        _,load_key,_=legacy._default_transport()
        key=load_key()
        if not isinstance(key,str) or not key:raise PermissionError('missing_key')
        if not is_current(u,e):raise PermissionError('stale')
        result.update(actual_queries=1,transport_requests=1)
        captured=now().isoformat()
        payload=_fetch(body,key)
        result['http_status']=200
        result['provider_error_code']=payload.get('error_code') if isinstance(payload,dict) and isinstance(payload.get('error_code'),int) else None
        scan=inspect(u,e,payload,captured_at=captured,transient=True)
        leads=scan.pop('transient_leads',[])
        result.update(scan)
        result.update(actual_queries=1,transport_requests=1,
           status='REAL_QUERY_SCAN_COMPLETED' if scan['status']=='COMPLETE_UNATTESTED_SCAN' else 'REAL_QUERY_RESPONSE_NOT_ACCEPTED',
           independent_witness=False,source_attested=False,
           provisional_leads=len(leads),native_detail_leads=sum(x['native_detail_route'] for x in leads))
        rows=payload.get('data',{}).get('rows',[]) if isinstance(payload,dict) and isinstance(payload.get('data'),dict) else []
        result['rows_with_price_field']=sum(isinstance(x,dict) and any(x.get(k) not in (None,'') for k in ('price','final_price','discount_price','article_price')) for x in rows) if isinstance(rows,list) else 0
        return result
    except HTTPError as e:
        result.update(http_status=e.code,status='REAL_HTTP_REJECTED')
        return result
    except Exception as e:
        result.update(error_type=type(e).__name__)
        return result
    finally:append('owner-functional-query-results.jsonl',result)
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--slot',type=int,choices=(1,2),default=1)
    print(json.dumps(run(a.parse_args().slot),ensure_ascii=False))
