"""Isolated v3 delta, no transport, credentials, persistence or production registration.
Import frozen v2 validators and existing shopping comparison. Host supplies trusted
clock/current/accepted bundle; the host still owns transaction and last-send gate.
"""
import hashlib
from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path
from research_boundary import (CAT, MAX_IN, MAX_OUT, bounded, digest, exact,
    strict_json, validate_request, validate_plan, validate_delivery as old_delivery)
from shopping_decision.product_compare import load_official_catalog, compare_products
from shopping_decision.retail import assess_quote

CAT_SHA='40399dbf44fe5a35e60b7e82fb78823d5f8d1aefb0840cf95114987695e41f67'
UTC=timezone.utc

def trusted_now(clock):
    x=clock()
    if not isinstance(x,datetime) or x.tzinfo is None or x.utcoffset() is None:
        raise ValueError('trusted aware clock required')
    return x.astimezone(UTC)

def check(q,read_current,clock):
    current=read_current()
    now=trusted_now(clock)
    obj,cond=validate_request(q,current,now)
    return now,obj,cond

class PinnedBytes:
    """Minimal path-like adapter for existing catalog loader, no second disk read."""
    def __init__(self,raw):self.raw=raw
    def read_text(self,encoding='utf-8'):return self.raw.decode(encoding)

def catalog_snapshot():
    raw=CAT.read_bytes()
    sha=hashlib.sha256(raw).hexdigest()
    if sha!=CAT_SHA:raise ValueError('catalog hash outside frozen input')
    strict_json(raw,MAX_OUT)
    return load_official_catalog(PinnedBytes(raw)),sha

def deadline(recorded_on):
    return datetime.combine(date.fromisoformat(recorded_on)+timedelta(days=31),time.min,UTC)

def round1_binding(q):
    return {'round':1,'authority_digest':digest(q['authority']),'request_digest':digest(q)}

def round1(q,output,current,now):
    exact(output,{'binding','steps'},'round1 envelope')
    if digest(output['binding'])!=digest(round1_binding(q)):raise ValueError('round1 binding')
    return validate_plan(q,{'request_digest':digest(q),'steps':output['steps']},current,now)

def questions(q,cond):
    # Map original condition-layer questions to known fields, not user free text.
    out=[]
    for text in cond['questions']:
        field=('wechat_workflow' if '微信' in text else 'budget_scope' if '预算' in text
               else 'delivery_region' if '收货地区' in text else None)
        if field is None:raise ValueError('unmapped clarification')
        if field not in q['unknown']:raise ValueError('clarification conflicts with confirmation')
        depends={'wechat_workflow':'wechat_required','budget_scope':'budget_max_cny',
                 'delivery_region':'category'}[field]
        out.append({'field':field,'question':text,'related_field':depends,
                    'source_ref':q['confirmed'].get(depends,{}).get('source_ref'),
                    'reason':'missing_confirmed_condition','target':'intent'})
    if 'budget_max_cny' in q['unknown']:
        out.append({'field':'budget_max_cny','question':'请确认预算上限及币种。',
                    'related_field':'category','source_ref':q['confirmed']['category']['source_ref'],
                    'reason':'missing_confirmed_condition','target':'intent'})
    return out

def research(q,model_output,read_current,clock):
    q=bounded(q,MAX_IN)
    started,obj,cond=check(q,read_current,clock)
    current=read_current()
    plan=round1(q,model_output,current,trusted_now(clock))
    check(q,read_current,clock)
    catalog,sha=catalog_snapshot()
    evaluated,_,_=check(q,read_current,clock)
    if evaluated<started:raise ValueError('clock moved backwards')
    until=deadline(catalog['recorded_on'])
    stale=evaluated>=until
    res=compare_products(catalog,category='printer',required=cond['required'],
        preferred=q['preferences'],budget_max_cny=obj.budget_max_cny,target_region='CN',
        today=evaluated.date())
    if len(res['candidates'])>2:raise ValueError('model limit')
    records={p['model_id']:p for p in catalog['products']}
    clarify=questions(q,cond)
    candidates=[]
    for c in res['candidates']:
        met=[] if stale else c['required_met']; failed=[] if stale else c['required_failed']
        unknown=list(cond['required']) if stale else c['required_unknown']
        pm=[] if stale else c['preferred_met']; pf=[] if stale else c['preferred_failed']
        pu=list(q['preferences']) if stale else c['preferred_unknown']
        facts={}
        for k in sorted(set(met+failed+pm+pf)):
            f=records[c['model_id']]['facts'][k]
            facts[k]={'value':f['value'],'source_url':f['source_url'],
                'source_kind':'manufacturer','recorded_on':catalog['recorded_on'],
                'valid_until_exclusive':until.isoformat(),'source_sha256':sha}
        ids={k:'fact:'+digest({'model':c['model_id'],'feature':k,'fact':f}) for k,f in facts.items()}
        quote=assess_quote(None,model_id=c['model_id'],delivery_region=obj.delivery_region,
            budget_scope=obj.budget_scope,budget_max_cny=obj.budget_max_cny)
        candidates.append({'model_id':c['model_id'],'required_met':met,'required_failed':failed,
            'required_unknown':unknown,'preferred_met':pm,'preferred_failed':pf,'preferred_unknown':pu,
            'facts':facts,'evidence_ids':ids,'quote':quote,'source_stale':stale,
            'manufacturer_consumables_reference':[] if stale else c['consumables'],
            'independent_review':'unknown','consumables_cost':'unknown',
            'next_action':'exclude' if failed else 'clarify_intent' if clarify else 'verify_configuration_and_quote',
            'purchase_allowed':False})
    evidence={'kind':'local_manufacturer_catalog','sha256':sha,'recorded_on':catalog['recorded_on'],
        'valid_until_exclusive':until.isoformat(),'timezone':'UTC','evaluated_at':evaluated.isoformat(),
        'source_stale':stale,'candidates':candidates,'independent_review':'not_verified','live_search':'not_run'}
    answer={'candidates':candidates,'decision':'clarify_intent' if clarify else 'defer_purchase',
        'clarifications':clarify,'ranking':None,'verified_quotes':0,'purchase_allowed':False,
        'payment_dispatches':0,'new_api_calls':0,'new_model_calls':0,'unknown':sorted(q['unknown']),
        'unexecuted_routes':plan['selected_sources']}
    receipt={'schema':'shopping-research-receipt/2','mode':'synthetic_local_only',
        'authority':q['authority'],'request_digest':digest(q),'plan_digest':digest(plan),
        'evidence_digest':digest(evidence),'result_digest':digest(answer),
        'result_id':'result:'+digest({'authority':q['authority'],'request':digest(q)}),
        'status':'offline_candidate_only','source_index':[sha],'unknown':answer['unknown']}
    bundle=bounded({'receipt':receipt,'plan':plan,'evidence':evidence,'result':answer},MAX_OUT)
    validate_delivery(q,bundle,bundle,read_current,clock)
    return bundle

def validate_delivery(q,bundle,trusted_bundle,read_current,clock,prior=None):
    current=read_current();now=trusted_now(clock)
    r=old_delivery(q,bundle,trusted_bundle,current,now,prior)
    e=bundle['evidence']
    if e['sha256']!=CAT_SHA or e['timezone']!='UTC':raise ValueError('source identity')
    until=deadline(e['recorded_on'])
    evaluated=datetime.fromisoformat(e['evaluated_at'])
    if evaluated.tzinfo is None or now<evaluated or e['valid_until_exclusive']!=until.isoformat():
        raise ValueError('source time binding')
    if e['source_stale']!=(evaluated>=until):raise ValueError('source stale mismatch')
    if not e['source_stale'] and now>=until:raise ValueError('fresh evidence expired; recompute')
    if e['candidates']!=bundle['result']['candidates']:raise ValueError('evidence result mismatch')
    return r

def round2_binding(q,bundle):
    r=bundle['receipt']
    return {'round':2,'authority_digest':digest(q['authority']),
        'request_digest':r['request_digest'],'plan_digest':r['plan_digest'],
        'evidence_digest':r['evidence_digest'],'result_digest':r['result_digest'],'result_id':r['result_id']}

def validate_summary(q,bundle,trusted_bundle,proposal,read_current,clock):
    validate_delivery(q,bundle,trusted_bundle,read_current,clock)
    p=bounded(proposal,MAX_IN)
    exact(p,{'binding','items'},'round2 envelope')
    if digest(p['binding'])!=digest(round2_binding(q,bundle)):raise ValueError('round2 binding')
    candidates={x['model_id']:x for x in bundle['result']['candidates']}
    if type(p['items']) is not list or len(p['items'])!=len(candidates):raise ValueError('summary coverage')
    seen=set()
    for item in p['items']:
        exact(item,{'model_id','supports','counterevidence','preference_supports','preference_counterevidence','unknown','next_action'},'summary fields')
        model=item['model_id']
        if type(model) is not str or model in seen or model not in candidates:raise ValueError('summary model')
        seen.add(model);c=candidates[model]
        groups={'supports':c['required_met'],'counterevidence':c['required_failed'],
                'preference_supports':c['preferred_met'],'preference_counterevidence':c['preferred_failed']}
        expected={k:[c['evidence_ids'][f] for f in fs] for k,fs in groups.items()}
        expected['unknown']=sorted(set(c['required_unknown']+c['preferred_unknown']+['independent_review','consumables_cost','live_quote']))
        for k,values in expected.items():
            v=item[k]
            if type(v) is not list or any(type(x) is not str for x in v) or sorted(v)!=sorted(values):
                raise ValueError('summary evidence coverage')
        if item['next_action']!=c['next_action']:raise ValueError('unsafe action')
    validate_delivery(q,bundle,trusted_bundle,read_current,clock)
    return {'status':'validated_offline_proposal_only','binding':p['binding'],
            'summary_digest':digest(p),'model_calls':0,'purchase_allowed':False}
