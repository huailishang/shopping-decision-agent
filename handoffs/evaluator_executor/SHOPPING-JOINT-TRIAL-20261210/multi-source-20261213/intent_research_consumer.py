"""Shopping research contract: local synthetic bridge only; authority stays in host."""
import json,sys,re,hashlib
from datetime import date
from pathlib import Path
from multi_source_candidate import route
from shopping_decision.product_compare import load_official_catalog,compare_products
from shopping_decision.research_router import plan_research
from shopping_decision.contracts import PurchaseRequest
from shopping_decision.printer_conditions import printer_conditions
from shopping_decision.retail import assess_quote
HERE=Path(__file__).resolve().parent
CAT=HERE/'manufacturer_candidate_20261214.json'
TOPICS=('printer_discovery','model_specs','independent_comparison','consumables_cost','item_detail','price_hint')
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def request(binding,confirmed,budget):
    if not isinstance(binding,list) or len(binding)!=5 or not isinstance(binding[0],str) or not binding[0] or type(binding[1]) is not int or type(binding[2]) is not int or not isinstance(binding[3],str) or not binding[3] or type(binding[4]) is not int or min(binding[1],binding[2],binding[4])<1:raise ValueError('bad binding')
    if confirmed.get('category')!='printer':raise ValueError('category not confirmed')
    if type(budget) is not int or not 1<=budget<=100000:raise ValueError('budget unconfirmed')
    if 'budget_max_cny' in confirmed and confirmed['budget_max_cny']!=budget:raise ValueError('budget conflict')
    keys=('needs_color','wechat_required','requires_scan','requires_auto_duplex','requires_wireless')
    fields={k:confirmed[k] for k in keys if k in confirmed}
    if any(type(v) is not bool for v in fields.values()):raise ValueError('bad confirmed feature')
    workflow=confirmed.get('wechat_workflow','unknown')
    if workflow not in ('unknown','miniprogram','transfer_to_app'):raise ValueError('bad confirmed workflow')
    conditions=printer_conditions(PurchaseRequest(category='printer',budget_max_cny=budget,wechat_workflow=workflow,**fields))
    if conditions['conflicts']:raise ValueError('confirmed condition conflict')
    return {'schema':'shopping-research-candidate/1','mode':'synthetic_local_only','binding':binding,'category':'printer','budget_max_cny':budget,'required':conditions['required'],'scope':'read_only_product_research'}
def proposal(req,topics):
    """Model may suggest ordering only; no transport, invented facts or authority."""
    if not isinstance(topics,list) or not topics or len(topics)>len(TOPICS) or any(type(t) is not str or t not in TOPICS for t in topics) or len(set(topics))!=len(topics):raise ValueError('invalid topic proposal')
    mandatory={'printer_discovery','model_specs','independent_comparison','consumables_cost'}
    if not mandatory<=set(topics):raise ValueError('mandatory research missing')
    return {'request_digest':digest(req),'topics':topics,'routes':{t:route('printer',t)['eligible'] for t in topics},
            'execution_allowed':False,'model_calls':0}
def validate_model_plan(req,output):
    # Pure response validator, not a new sender or authorization mechanism.
    if not isinstance(output,dict) or set(output)!={'request_digest','steps'} or output['request_digest']!=digest(req):raise ValueError('unbound plan')
    steps=output['steps']
    if not isinstance(steps,list) or any(not isinstance(x,dict) or set(x)!={'topic','sources'} for x in steps):raise ValueError('bad steps')
    result=proposal(req,[x['topic'] for x in steps])
    for step in steps:
        choices=step['sources']; allowed=result['routes'][step['topic']]
        if not isinstance(choices,list) or any(type(x) is not str or x not in allowed for x in choices) or len(set(choices))!=len(choices) or (allowed and not choices):raise ValueError('source outside capability or missing')
    return {**result,'selected_sources':{x['topic']:x['sources'] for x in steps},'execution_allowed':False}

def research(req,topics):
    if req.get('schema')!='shopping-research-candidate/1' or req.get('mode')!='synthetic_local_only' or req.get('scope')!='read_only_product_research':raise ValueError('unsupported request')
    if req.get('category')!='printer':raise ValueError('unsupported category')
    plan=proposal(req,topics)
    cat=load_official_catalog(CAT)
    res=compare_products(cat,category='printer',required=req['required'],budget_max_cny=req['budget_max_cny'],target_region='CN',today=date(2026,12,14))
    out=[]
    catalog_by_model={x['model_id']:x for x in cat['products']}
    for c in res['candidates']:
        out.append({'model_id':c['model_id'],'required_met':c['required_met'],'required_failed':c['required_failed'],'required_unknown':c['required_unknown'],'sources':c['evidence_by_feature'],'quote':assess_quote(None,model_id=c['model_id'],delivery_region=None,budget_scope='unknown',budget_max_cny=req['budget_max_cny']),'purchase_allowed':False,'consumables_reference':catalog_by_model[c['model_id']].get('consumables',[]),'cost_status':'unknown_no_verified_consumables_price_and_included_yield','independent_review_status':'not_verified','catalog_recorded_on':cat['recorded_on']})
    return {'binding':req['binding'],'request_digest':digest(req),'plan':plan,'research_candidates':out,'catalog_sha256':hashlib.sha256(CAT.read_bytes()).hexdigest(),'verified_quotes':0,'purchase_allowed':False,'payment_handoff_allowed':False,'formal_acceptance':False,'new_api_calls':0,'new_model_calls':0}
if __name__=='__main__':
    q=json.load(sys.stdin)
    print(json.dumps(research(request(q['binding'],q['confirmed'],q['budget']),q['topics']),ensure_ascii=True))
