"""Offline shopping adapter candidate; never owns authority, sends, or publishes.
Host must supply current authenticated snapshot and atomically check/commit receipt.
Legacy /1, original locks and production window are untouched.
"""
import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

from shopping_decision.contracts import PurchaseRequest
from shopping_decision.printer_conditions import printer_conditions
from shopping_decision.product_compare import load_official_catalog, compare_products
from shopping_decision.retail import assess_quote
from intent_research_consumer import validate_model_plan, TOPICS, CAT, digest

SCHEMA = 'shopping-research-candidate/2'
SCOPE = 'read_only_product_research'
AUTH = {'subject_ref','ticket_id','dispatch_id','delegation_id','operation_id',
        'binding','policy_version','expires_at','scope'}
FIELDS = {'category','budget_max_cny','currency','budget_scope','needs_color',
          'wechat_required','wechat_workflow','requires_scan','requires_auto_duplex',
          'requires_wireless','delivery_region','monthly_pages_range'}
REQ = {'schema','mode','authority','confirmed','preferences','unknown'}
RECEIPT = {'schema','mode','authority','request_digest','plan_digest','evidence_digest',
           'result_digest','result_id','status','source_index','unknown'}
ID = re.compile(r'[A-Za-z0-9_.:-]{1,128}\Z')
FEATURES = {'needs_color','wechat_required','requires_scan','requires_auto_duplex','requires_wireless'}
PREFS = {'wireless','scan','auto_duplex','wechat_miniprogram','color_print'}
MAX_IN, MAX_OUT = 32*1024, 256*1024

def exact(x, keys, label):
    if type(x) is not dict or set(x) != keys:
        raise ValueError(label)

def ident(x):
    if type(x) is not str or not ID.fullmatch(x):
        raise ValueError('invalid opaque reference')
    return x

def strict_json(raw, limit=MAX_IN):
    if type(raw) is not bytes or len(raw) > limit:
        raise ValueError('payload size/type')
    def pairs(p):
        d={}
        for k,v in p:
            if k in d: raise ValueError('duplicate key')
            d[k]=v
        return d
    def invalid(x): raise ValueError('nonfinite')
    result=json.loads(raw.decode('utf8'),object_pairs_hook=pairs,parse_constant=invalid)
    # Also rejects overflow to inf, and invalid Unicode.
    encoded=json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
    if len(encoded)>limit: raise ValueError('normalized payload size')
    return result

def bounded(obj, limit):
    return strict_json(json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8'),limit)

def validate_authority(a, now):
    exact(a,AUTH,'authority keys')
    for k in AUTH-{'binding','expires_at','scope'}: ident(a[k])
    b=a['binding']
    if type(b) is not list or len(b)!=5: raise ValueError('binding')
    ident(b[0]); ident(b[3])
    if any(type(b[i]) is not int or b[i]<1 for i in (1,2,4)): raise ValueError('binding generation')
    if a['scope']!=SCOPE: raise ValueError('wrong scope')
    if type(a['expires_at']) is not str: raise ValueError('expiry')
    expiry=datetime.fromisoformat(a['expires_at'])
    if expiry.tzinfo is None or now.tzinfo is None or expiry<=now: raise ValueError('expired')

def validate_request(q, current, now):
    """current is host-owned authenticated snapshot, not a field from client.
    Host must re-read on each stage; matching digests are not authorization.
    """
    q=bounded(q,MAX_IN)
    exact(q,REQ,'request keys')
    if q['schema']!=SCHEMA or q['mode']!='synthetic_local_only': raise ValueError('unsupported version or mode')
    validate_authority(q['authority'],now)
    if current is None or digest(q)!=digest(bounded(current,MAX_IN)): raise PermissionError('request no longer current')
    c=q['confirmed']
    if type(c) is not dict or not set(c)<=FIELDS: raise ValueError('confirmed keys')
    for k,v in c.items():
        exact(v,{'value','source_ref'},'confirmed entry')
        ident(v['source_ref'])
    u=q['unknown']
    if type(u) is not list or any(type(x) is not str or x not in FIELDS for x in u) or len(set(u))!=len(u) or set(u)&set(c) or set(u)|set(c)!=FIELDS: raise ValueError('field coverage')
    val={k:v['value'] for k,v in c.items()}
    if val.get('category')!='printer': raise ValueError('unsupported category')
    budget=val.get('budget_max_cny')
    if 'budget_max_cny' in val and (type(budget) is not int or not 1<=budget<=100000 or val.get('currency')!='CNY'): raise ValueError('budget or currency')
    if 'currency' in val and val['currency']!='CNY': raise ValueError('currency')
    if 'budget_scope' in val and val['budget_scope'] not in ('device_delivered','device_and_extra_consumables'): raise ValueError('budget scope')
    if any(type(val[k]) is not bool for k in FEATURES&val.keys()): raise ValueError('feature type')
    workflow=val.get('wechat_workflow','unknown')
    if 'wechat_workflow' in val and workflow not in ('miniprogram','transfer_to_app'): raise ValueError('workflow')
    if workflow!='unknown' and val.get('wechat_required') is not True: raise ValueError('workflow conflict')
    if 'delivery_region' in val and (type(val['delivery_region']) is not str or not 1<=len(val['delivery_region'])<=32): raise ValueError('region')
    pages=val.get('monthly_pages_range')
    if 'monthly_pages_range' in val and (type(pages) is not list or len(pages)!=2 or any(type(x) is not int for x in pages) or not 0<=pages[0]<=pages[1]<=100000): raise ValueError('pages')
    pref=q['preferences']
    if type(pref) is not dict or not set(pref)<=PREFS or any(type(x) is not bool for x in pref.values()): raise ValueError('preference')
    obj=PurchaseRequest(category='printer',budget_max_cny=budget,
        budget_scope=val.get('budget_scope','unknown'),delivery_region=val.get('delivery_region'),
        monthly_pages_range=tuple(pages) if pages is not None else None,
        wechat_workflow=workflow,**{k:val[k] for k in FEATURES&val.keys()})
    cond=printer_conditions(obj)
    if cond['conflicts']: raise ValueError('condition conflict')
    if any(k in cond['required'] and pref[k]!=cond['required'][k] for k in pref): raise ValueError('preference conflict')
    return obj,cond

def validate_plan(q, output, current, now):
    validate_request(q,current,now)
    return validate_model_plan(q,bounded(output,MAX_IN))

def research(q, model_output, read_current, now):
    """Only model-plan validation and frozen local catalog read, no source dispatch.
    Route selections are carried through; unexecuted routes stay explicit.
    """
    q=bounded(q,MAX_IN)
    obj,cond=validate_request(q,read_current(),now)
    plan=validate_plan(q,model_output,read_current(),now)
    # No network API, no DSH sender, no arbitrary model-supplied URL.
    if len(plan['topics'])>6: raise ValueError('topic limit')
    validate_request(q,read_current(),now)
    catalog=load_official_catalog(CAT)
    result=compare_products(catalog,category='printer',required=cond['required'],
        preferred=q['preferences'],budget_max_cny=obj.budget_max_cny,target_region='CN',today=now.date())
    validate_request(q,read_current(),now)
    candidates=[]
    # Model-level catalog only, not listing/SKU. No top-two ranking from unverified offers.
    if len(result['candidates'])>2: raise ValueError('model limit requires narrowed request')
    for x in result['candidates']:
        quote=assess_quote(None,model_id=x['model_id'],delivery_region=obj.delivery_region,
            budget_scope=obj.budget_scope,budget_max_cny=obj.budget_max_cny)
        stale=result.get('catalog_age_days',999)>30
        met=[] if stale else x['required_met']
        failed=[] if stale else x['required_failed']
        unknown=list(cond['required']) if stale else x['required_unknown']
        refs={} if stale else {k:x['evidence_by_feature'][k] for k in met+failed}
        evidence_ids={k:'fact:'+digest({'model':x['model_id'],'feature':k,'url':refs[k],'date':catalog['recorded_on']}) for k in refs}
        candidates.append({'model_id':x['model_id'],'required_met':met,
            'required_failed':failed,'required_unknown':unknown,
            'preferred_met':[] if stale else x['preferred_met'],
            'preferred_failed':[] if stale else x['preferred_failed'],
            'preferred_unknown':list(q['preferences']) if stale else x['preferred_unknown'],
            'feature_evidence':refs,'evidence_ids':evidence_ids,'quote':quote,
            'source_date':catalog['recorded_on'],'source_stale':stale,
            'manufacturer_consumables_reference':[] if stale else x['consumables'],
            'independent_review':'unknown','consumables_cost':'unknown',
            'next_action':'exclude' if failed else 'verify_configuration_and_quote',
            'purchase_allowed':False})
    evidence={'kind':'local_manufacturer_catalog','sha256':hashlib.sha256(CAT.read_bytes()).hexdigest(),
              'recorded_on':catalog['recorded_on'],'candidates':candidates,
              'independent_review':'not_verified','live_search':'not_run'}
    answer={'candidates':candidates,'decision':'defer_purchase','ranking':None,
            'verified_quotes':0,'purchase_allowed':False,'payment_dispatches':0,
            'new_api_calls':0,'new_model_calls':0,'unknown':sorted(q['unknown']),
            'unexecuted_routes':plan['selected_sources']}
    receipt={'schema':'shopping-research-receipt/2','mode':'synthetic_local_only',
        'authority':q['authority'],'request_digest':digest(q),'plan_digest':digest(plan),
        'evidence_digest':digest(evidence),'result_digest':digest(answer),
        'result_id':'result:'+digest({'authority':q['authority'],'request':digest(q)}),
        'status':'offline_candidate_only','source_index':[evidence['sha256']],
        'unknown':answer['unknown']}
    bundle=bounded({'receipt':receipt,'plan':plan,'evidence':evidence,'result':answer},MAX_OUT)
    validate_delivery(q,bundle,bundle,read_current(),now)
    return bundle

def validate_delivery(q, candidate, trusted_bundle, current, now, prior=None):
    """Host must call inside its authority transaction with previously trusted bundle.
    Exact replay is allowed only while current. No DB or second authority here.
    """
    validate_request(q,current,now)
    x=bounded(candidate,MAX_OUT)
    exact(x,{'receipt','plan','evidence','result'},'bundle keys')
    r=x['receipt']; exact(r,RECEIPT,'receipt keys')
    if r['schema']!='shopping-research-receipt/2' or r['mode']!='synthetic_local_only' or r['status']!='offline_candidate_only': raise ValueError('receipt version or scope')
    if r['authority']!=q['authority'] or r['request_digest']!=digest(q): raise ValueError('request binding')
    for key,field in [('plan','plan_digest'),('evidence','evidence_digest'),('result','result_digest')]:
        if r[field]!=digest(x[key]): raise ValueError('content digest mismatch')
    if digest(x)!=digest(bounded(trusted_bundle,MAX_OUT)): raise PermissionError('not trusted computed result')
    if r['result_id']!='result:'+digest({'authority':q['authority'],'request':digest(q)}): raise ValueError('result ID')
    if r['source_index']!=[x['evidence']['sha256']] or r['unknown']!=x['result']['unknown']: raise ValueError('source or unknown mismatch')
    if prior is not None:
        if prior!=r: raise PermissionError('operation conflict')
        return prior
    return r

def validate_summary(q, bundle, trusted_bundle, proposal, current, now):
    """Second-round model response: only trusted evidence IDs and coded actions.
    No model prose, new facts, price, ranking, authority or free-text query allowed.
    This is a pure validation candidate, not a DSH send or model result.
    """
    validate_delivery(q,bundle,trusted_bundle,current,now)
    proposal=bounded(proposal,MAX_IN)
    exact(proposal,{'request_digest','evidence_digest','items'},'summary keys')
    if proposal['request_digest']!=digest(q) or proposal['evidence_digest']!=bundle['receipt']['evidence_digest']:
        raise ValueError('summary binding')
    candidates={c['model_id']:c for c in bundle['result']['candidates']}
    items=proposal['items']
    if type(items) is not list or len(items)!=len(candidates): raise ValueError('summary coverage')
    seen=set()
    for item in items:
        exact(item,{'model_id','supports','counterevidence','unknown','next_action'},'summary item')
        model=item['model_id']
        if type(model) is not str or model not in candidates or model in seen: raise ValueError('unknown or duplicate model')
        seen.add(model); c=candidates[model]
        for k,expected in [('supports',[c['evidence_ids'][f] for f in c['required_met']]),
                           ('counterevidence',[c['evidence_ids'][f] for f in c['required_failed']]),
                           ('unknown',c['required_unknown']+['independent_review','consumables_cost','live_quote'])]:
            v=item[k]
            if type(v) is not list or any(type(x) is not str for x in v) or len(v)!=len(set(v)) or set(v)!=set(expected):
                raise ValueError('summary missing or forged evidence')
        if item['next_action']!=c['next_action']: raise ValueError('unsafe next action')
    return {'status':'validated_offline_proposal_only','request_digest':digest(q),
            'summary_digest':digest(proposal),'model_calls':0,'purchase_allowed':False}
