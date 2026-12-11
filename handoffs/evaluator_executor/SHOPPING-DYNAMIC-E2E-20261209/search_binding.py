"""Search handoff issued and checked against the authoritative Session.
No transport, no sales evidence, no permission grant.
"""
from copy import deepcopy
from uuid import uuid4
from unified import digest

SOURCE='haina_discount_search_pro'

def _expected(u, query_id):
    plan=u.plan()
    if not plan or u.withdrawn or getattr(u,'_model_inflight',False) or plan.get('source')!=SOURCE:
        return None
    if plan.get('stage')!='search_plan_only' or plan.get('actual_queries')!=0:
        return None
    if not isinstance(plan.get('query'),str) or not 0<len(plan['query'])<=240:
        return None
    if not plan.get('basis_ids') or plan.get('pending_confirmation_count')!=0:
        return None
    p=deepcopy(plan)
    claimed=p.pop('digest',None)
    if claimed!=digest(p):
        return None
    envelope={'task_id':u.task,'query_id':query_id,
        'revision':u.s.version,'plan_digest':claimed,
        'source':SOURCE,'query':plan['query'],
        'confirmed':deepcopy(plan['confirmed']),
        'missing_sale_fields':list(plan['missing_sale_fields']),
        'pending_confirmation_count':plan['pending_confirmation_count'],
        'basis_ids':list(plan['basis_ids']),
        'status':'BLOCKED_LIVE_SOURCE_PRECONDITIONS',
        'actual_queries':0,'recommendation_allowed':False}
    envelope['request_digest']=digest(envelope)
    return envelope

def prepare(u):
    # Only the host/session issues IDs. Never trust an ID supplied by a model
    # or caller. A new issue retires the previous envelope.
    old=getattr(u,'_issued_search',None)
    if old is not None and is_current(u,old):
        return deepcopy(old)
    envelope=_expected(u,uuid4().hex)
    u._issued_search=deepcopy(envelope)
    return envelope

def retire(u):
    u._issued_search=None

def is_current(u,envelope):
    if not isinstance(envelope,dict) or u.withdrawn:
        return False
    try:
        issued=getattr(u,'_issued_search',None)
        supplied=deepcopy(envelope)
        claimed=supplied.pop('request_digest')
        return bool(issued and claimed==digest(supplied) and envelope==issued
            and envelope==_expected(u,issued['query_id']))
    except (TypeError,ValueError,KeyError,AttributeError):
        return False

def request_body(u,envelope):
    """Offline payload preparation only, never an API authorization token."""
    if not is_current(u,envelope):
        raise ValueError('stale_or_invalid_search_plan')
    return {'request_from':'haina','question_id':envelope['query_id'],
            'product_query':envelope['query']}
