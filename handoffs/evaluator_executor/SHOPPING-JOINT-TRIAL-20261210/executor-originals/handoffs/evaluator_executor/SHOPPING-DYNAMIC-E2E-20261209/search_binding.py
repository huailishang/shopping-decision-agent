"""Current-session search preparation, with no transport or external authorization.

The old discount adapter is exact-model only. Reuse its source identifier and
existing research plan; do not change its frozen contract or fabricate a receipt.
This module prepares a bounded query and rejects a stale handoff. No product row
can be promoted or shown by this module.
"""
from copy import deepcopy
from uuid import uuid4
from unified import digest

SOURCE='haina_discount_search_pro'

def prepare(u):
    plan=u.plan()
    if not plan or u.withdrawn or plan.get('source')!=SOURCE:
        return None
    if plan.get('stage')!='search_plan_only' or plan.get('actual_queries')!=0:
        return None
    if not isinstance(plan.get('query'),str) or not 0<len(plan['query'])<=240:
        return None
    if not plan.get('basis_ids'):
        return None
    p=deepcopy(plan)
    claimed=p.pop('digest',None)
    if claimed!=digest(p):
        return None
    # A research plan may be useful despite missing facts, but not a purchase
    # recommendation. Keep the exact demand version and pending fields.
    envelope={'task_id':u.task,'query_id':uuid4().hex,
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

def is_current(u,envelope):
    if not isinstance(envelope,dict) or u.withdrawn:
        return False
    try:
        copy=deepcopy(envelope)
        claimed=copy.pop('request_digest')
        plan=u.plan()
        return bool(plan and claimed==digest(copy)
            and envelope['task_id']==u.task
            and envelope['revision']==u.s.version==plan['version']
            and envelope['plan_digest']==plan['digest']
            and envelope['query']==plan['query']
            and envelope['source']==SOURCE
            and envelope['actual_queries']==0
            and envelope['recommendation_allowed'] is False
            and envelope['status']=='BLOCKED_LIVE_SOURCE_PRECONDITIONS')
    except (TypeError,ValueError,KeyError,AttributeError):
        return False

def request_body(u,envelope):
    """Offline payload preparation only, never an API authorization token."""
    if not is_current(u,envelope):
        raise ValueError('stale_or_invalid_search_plan')
    # Only the generated query leaves the body. No transcript or user identity.
    return {'request_from':'haina','question_id':envelope['query_id'],
            'product_query':envelope['query']}
