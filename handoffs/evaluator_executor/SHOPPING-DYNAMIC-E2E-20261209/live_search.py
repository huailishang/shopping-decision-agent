"""Demand-bound Haina transport. Default denied; no automatic retries.
Reuse the existing endpoint, response size limit, redirect policy and scanner.
An externally prepared approval and an actual independent witness are mandatory.
"""
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import Request,build_opener
from copy import deepcopy
import json,os,hashlib,sys
from search_binding import request_body,is_current
from dynamic_discovery import inspect
from discount_source import ENDPOINT,NoRedirect
from full_response import MAX_BYTES
HERE=Path(__file__).resolve().parent
TASK='SHOPPING-DYNAMIC-E2E-20261209'
SOURCE='haina_discount_search_pro'
FREEZE='129ccb90e85eef350189b1525ab62dc3647be89609e321062435eda99edc53a2'
JOINT=HERE.parent/'SHOPPING-JOINT-TRIAL-20261210'
JOINT_TASK=JOINT.name
def joint_allowed():
    try:
        if str(JOINT) not in sys.path:sys.path.insert(0,str(JOINT))
        from joint_authority import require
        return require('business')==1
    except (PermissionError,ValueError,OSError,KeyError,ImportError,TypeError):
        return False

def frozen():
    try:
        raw=(HERE/'FREEZE.json').read_bytes()
        if hashlib.sha256(raw).hexdigest()!=FREEZE:return False
        return all(hashlib.sha256((HERE/k).read_bytes()).hexdigest()==v
                   for k,v in json.loads(raw)['contract_sha256'].items())
    except (OSError,ValueError,KeyError,TypeError):return False

def eligible(envelope,receipt,now,*,joint=False):
    try:
        return (receipt['task']==(JOINT_TASK if joint else TASK) and receipt['source']==SOURCE and receipt['endpoint']==ENDPOINT
            and (not joint or (receipt['session_task']==envelope['task_id']
                 and receipt['query_id']==envelope['query_id'] and receipt['revision']==envelope['revision']))
            and receipt['request_digest']==envelope['request_digest']
            and receipt['slot'] in ((1,) if joint else (1,2)) and type(receipt['slot']) is int
            and all(receipt[k] is True for k in ('explicit_query_authorization','free_only','usage_permission_verified','display_terms_verified','independent_witness_ready'))
            and all(isinstance(receipt[k],str) and bool(receipt[k].strip())
                    for k in ('authorization_evidence','terms_evidence','quota_evidence','witness_reference'))
            and receipt['raw_retention'] is False and receipt['transactions'] is False
            and receipt['transport_limit']==1 and receipt['role']=='executor'
            and type(receipt['remaining_free']) is int and type(receipt['worst_units']) is int
            and receipt['worst_units']>0 and receipt['remaining_free']>=receipt['worst_units']+1
            and 0<=(now-datetime.fromisoformat(receipt['quota_observed_at'])).total_seconds()<=300
            and 0<=(now-datetime.fromisoformat(receipt['authorized_at'])).total_seconds()<=4*3600)
    except (KeyError,TypeError,ValueError,OverflowError):return False

def _fetch(body,key):
    req=Request(ENDPOINT,data=json.dumps(body,ensure_ascii=False).encode('utf8'),
        headers={'x-api-key':key,'Content-Type':'application/json','Accept':'application/json'},method='POST')
    with build_opener(NoRedirect()).open(req,timeout=30) as resp:
        if resp.url!=ENDPOINT or resp.status!=200:raise ValueError('source_http')
        raw=resp.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError('response_limit')
        return json.loads(raw.decode('utf8'))

def execute(u,envelope,*,receipt_path=None,witness=None,key_loader=None,cancelled=None,joint=False):
    report={'status':'BLOCKED_LIVE_SOURCE_PRECONDITIONS','actual_queries':0,
            'transport_requests':0,'recommendation_allowed':False,'raw_retained':False}
    authority=joint_allowed if joint else frozen
    packet=JOINT if joint else HERE
    task=JOINT_TASK if joint else TASK
    if (cancelled and cancelled()) or not authority() or not is_current(u,envelope) or envelope.get('pending_confirmation_count')!=0 or receipt_path is None or not callable(witness) or not callable(key_loader):
        return report
    path=Path(receipt_path).resolve()
    if path.parent!=packet or path.name not in (('live-query-approval-1.json',) if joint else ('live-query-approval-1.json','live-query-approval-2.json')):
        return report
    try:receipt=json.loads(path.read_text(encoding='utf8'))
    except (OSError,ValueError):return report
    now=datetime.now(timezone.utc)
    if not eligible(envelope,receipt,now,joint=joint) or path.name!=f"live-query-approval-{receipt['slot']}.json":return report
    body=request_body(u,envelope)
    if (cancelled and cancelled()) or not authority() or not is_current(u,envelope) or not eligible(envelope,receipt,datetime.now(timezone.utc),joint=joint):return report
    reserve=packet/f"live-query-reservation-{receipt['slot']}.json"
    try:
        with reserve.open('x',encoding='utf8') as f:
            json.dump({'task':task,'slot':receipt['slot'],'session_task':envelope['task_id'],'query_id':envelope['query_id'],'revision':envelope['revision'],'request_digest':envelope['request_digest'],'at':now.isoformat()},f)
            f.flush();os.fsync(f.fileno())
    except OSError:return report
    try:
        key=key_loader()
        if not isinstance(key,str) or not key:raise PermissionError('missing_key')
        if (cancelled and cancelled()) or not authority() or not is_current(u,envelope) or not eligible(envelope,receipt,datetime.now(timezone.utc),joint=joint):return report
        report.update(actual_queries=1,transport_requests=1,status='LIVE_OUTCOME_UNKNOWN',session_task=envelope['task_id'],query_id=envelope['query_id'],revision=envelope['revision'],request_digest=envelope['request_digest'])
        stamp=datetime.now(timezone.utc).isoformat()
        payload=_fetch(body,key)
        if (cancelled and cancelled()) or not is_current(u,envelope):report['status']='DISCARDED_STALE';return report
        # Inspect first so witness cannot alter the payload used by the scanner.
        scanned=inspect(u,envelope,payload,captured_at=stamp,transient=True)
        leads=scanned.pop('transient_leads',[])
        attested=witness(deepcopy(body),deepcopy(payload)) is True
        if (cancelled and cancelled()) or not is_current(u,envelope):report['status']='DISCARDED_STALE';return report
        report.update(scanned)
        report.update(actual_queries=1,transport_requests=1,source_attested=attested,
                      status='LIVE_SCAN_WITNESSED' if attested and scanned['status']=='COMPLETE_UNATTESTED_SCAN' else 'LIVE_SCAN_NOT_ACCEPTED')
        if report['status']=='LIVE_SCAN_WITNESSED':report['transient_leads']=leads
        return report
    except Exception as exc:
        report['error_type']=type(exc).__name__
        return report
    finally:
        # Count-only audit, including consumed reservations; no raw content.
        with (packet/'live-query-counts.jsonl').open('a',encoding='utf8') as f:
            f.write(json.dumps({k:v for k,v in report.items() if k!='transient_leads'},ensure_ascii=True)+'\n')
