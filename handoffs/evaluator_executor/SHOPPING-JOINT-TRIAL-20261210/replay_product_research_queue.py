"""Replay actual derived observations into existing research router.
No source access, quote verification, or recommendation. Sources are research
candidates from public search, not independently reviewed facts.
"""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
from dataclasses import asdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]))
from shopping_decision.research_router import plan_research
from shopping_decision.retail import assess_quote
SNAP=HERE/'haina-derived-product-replay-20261212.json'
FACTS=HERE/'haina-model-research-candidates-20261212.json'
def run():
    d=json.loads(SNAP.read_text(encoding='utf8'))
    f=json.loads(FACTS.read_text(encoding='utf8'))
    lookup={x['row']:x for x in f['candidates']}
    assert d['source_scope']=='historical_derived_observations_only'
    assert d['recommendation_allowed'] is False
    queue=[]
    for r in d['rows']:
        if r['classification']!='unverified_printer_lead':continue
        candidate=lookup.get(r['row'])
        if candidate:
            assert candidate['brand'] in r['brand_hints'] and candidate['token'] in r['model_token_hints']
        bands=r['numeric_price_bands']
        price_priority='over_budget_hint_only' if bands and set(bands.values())=={'over_1000'} else 'price_needs_verification'
        if r['known_model_hint']:next_action='verify_listing_and_quote'
        elif candidate and candidate['source_kind']=='manufacturer_document':next_action='review_manufacturer_candidate_and_verify_listing'
        elif r['model_token_hints']:next_action='research_model_identity_and_manufacturer'
        else:next_action='extract_exact_model_from_listing'
        model=r['known_model_hint'] or (candidate or {}).get('candidate_model','')
        quote=assess_quote(None,model_id=model,delivery_region=None,
            budget_scope='unknown',budget_max_cny=d['confirmed_demand']['budget_max_cny'])
        assert quote['within_budget'] is None and quote['delivered_total_minor'] is None
        queue.append({'row':r['row'],'brand_hints':r['brand_hints'],
            'known_model_hint':r['known_model_hint'],'model_token_hints':r['model_token_hints'],
            'research_candidate':candidate,'next_action':next_action,'price_priority':price_priority,
            'quote_status':quote['status'],'within_budget':None,'identity_verified':False,
            'recommendation_allowed':False})
    queue.sort(key=lambda r:(r['price_priority']=='over_budget_hint_only',
        {'verify_listing_and_quote':0,'review_manufacturer_candidate_and_verify_listing':1,
         'research_model_identity_and_manufacturer':2,'extract_exact_model_from_listing':3}[r['next_action']],r['row']))
    assert len(queue)==d['diagnosis']['lead_count']
    assert all(not r['recommendation_allowed'] and not r['identity_verified'] for r in queue)
    plan=asdict(plan_research('printer',stage='checkout',region='CN'))
    return {'status':'PASS','snapshot_sha256':hashlib.sha256(SNAP.read_bytes()).hexdigest(),
        'new_haina_calls':0,'new_model_calls':0,'queue_size':len(queue),
        'action_counts':dict(Counter(r['next_action'] for r in queue)),
        'price_priority_counts':dict(Counter(r['price_priority'] for r in queue)),
        'manufacturer_candidates':sum(bool(r['research_candidate'] and r['research_candidate']['source_kind']=='manufacturer_document') for r in queue),
        'existing_router_plan':plan,'queue':queue,'recommendation_allowed':False}
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=True,indent=2))
