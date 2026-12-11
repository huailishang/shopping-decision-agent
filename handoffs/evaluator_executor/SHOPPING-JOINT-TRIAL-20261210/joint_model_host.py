"""Derive request authorization from frozen task policy and verified provider facts.
No additional owner approval per request. No transport, credentials, or self-attestation.
The existing native provider still performs its fresh balance check and durable reservation.
"""
import hashlib,json,re
from pathlib import Path
from datetime import datetime,timezone
from joint_authority import require,read_limits,TASK,HERE
PROVIDER='modelscope'
MODEL='Qwen/Qwen3.8-Flash-Next'
ENDPOINT='https://api-inference.modelscope.cn/v1'
FACTS=HERE/'model-provider-facts.json'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load(p):
    return json.loads(p.read_text(encoding='utf8'))

def derive(req,request_digest):
    cap=require('model')
    a,_=read_limits()
    # Only this pre-generated synthetic session; not an authorization for
    # arbitrary interactive inputs. New turns must be projected by the host.
    pending=load(HERE/'first-live-request-pending.json')
    if (req.get('task_id')!=pending['session_task'] or req.get('turn')!=1
            or req.get('revision')!=0 or request_digest!=pending['request_digest']):
        raise PermissionError('joint_synthetic_snapshot_not_bound')
    from joint_first_request_preflight import build
    if req!=build(pending['session_task']):
        raise PermissionError('joint_synthetic_projection_changed')
    if a['personal_data_transfer'] is not False:
        raise PermissionError('joint_scope_changed')
    if not FACTS.is_file():
        raise PermissionError('joint_provider_facts_missing:terms,metering,settlement')
    f=load(FACTS)
    if (f.get('task')!=TASK or f.get('provider')!=PROVIDER or f.get('model')!=MODEL
        or f.get('endpoint')!=ENDPOINT or f.get('scope')!='synthetic_developer_test'
        or f.get('free_only') is not True or f.get('paid_fallback') is not False
        or f.get('raw_retention') is not False
        or f.get('previous_settlement_verified') is not True
        or type(f.get('max_units_per_request')) is not int
        or f['max_units_per_request']<2):
        raise PermissionError('joint_provider_facts_invalid')
    # Check actual local evidence references, not just a Boolean approval field.
    now=datetime.now(timezone.utc)
    age=(now-datetime.fromisoformat(f['observed_at'])).total_seconds()
    if not 0<=age<=3600:raise PermissionError('joint_provider_facts_expired')
    refs=f.get('evidence',{})
    if set(refs)!={'terms','metering','settlement','free_route'}:
        raise PermissionError('joint_provider_evidence_incomplete')
    for k,r in refs.items():
        path=(HERE/r['path']).resolve()
        if (not path.is_relative_to(HERE.resolve()) or not path.is_file()
            or path==FACTS.resolve() or sha(path)!=r['sha256']):
            raise PermissionError('joint_provider_evidence_invalid:'+k)
    # Deterministic during repeat verification; no expiry refresh on each check.
    return {'task':TASK,'provider':PROVIDER,'model':MODEL,'endpoint':ENDPOINT,
        'request_digest':request_digest,'session_task':req['task_id'],
        'scope':'exact_synthetic_request','free_only':True,'paid_allowed':False,
        'raw_retention':False,'personal_data':False,
        'max_units_per_request':f['max_units_per_request'],
        'authorized_at':f['observed_at'],'authorization_evidence':'R2:'+sha(HERE/'OWNER_AUTHORIZATION.json'),
        'terms_evidence':refs['terms']['sha256'],'metering_evidence':refs['metering']['sha256'],
        'free_route_evidence':refs['free_route']['sha256'],'settlement_evidence':refs['settlement']['sha256'],
        'provider_facts_sha256':sha(FACTS),'executor_cap':cap,'automatic_host_binding':True}
