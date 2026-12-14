"""Historical derived product replay into actual discovery routing and comparator.
No raw payload, SKU binding, model invocation, search invocation or transactions."""
import json,sys,hashlib
from pathlib import Path
from collections import Counter
from datetime import date
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
sys.path.insert(0,str(HERE.parents[2]))
from dynamic_discovery import route_product_research,research_priority,describe_research_task,model_clues,price_hint
from shopping_decision.dialogue_flow import new_dialogue,apply_turn,compare_dialogue
from shopping_decision.product_compare import load_official_catalog
from shopping_decision.retail import assess_quote
SNAP=HERE/'haina-derived-product-replay-20261212.json'
FACT=HERE/'haina-manufacturer-research-candidate-20261212.json'
def run():
    s=json.loads(SNAP.read_text(encoding='utf8'))
    assert s['source_scope']=='historical_derived_observations_only'
    assert len(s['rows'])==20 and s['confirmed_demand']['budget_max_cny']==1000
    demand=s['confirmed_demand']
    candidate=load_official_catalog(FACT)
    comparison=compare_dialogue(apply_turn(new_dialogue(),demand,raw_text='historical_confirmed_demand'),catalog_override=candidate)
    assert comparison['status']=='model_facts_only_not_purchase'
    c=comparison['comparison']['comparison']['candidates'][0]
    assert c['model_id']=='P2206W' and 'monochrome_print' in c['required_met']
    assert c['live_price_cny'] is None and not comparison['purchase_recommendation_approved']
    tasks=[]
    for r in s['rows']:
        if r['classification']!='unverified_printer_lead':continue
        bands=r['numeric_price_bands']
        price='all_numbers_above_budget' if bands and set(bands.values())=={'over_1000'} else 'numeric_fields_present' if bands else 'no_numeric_price_hint'
        t=route_product_research(known_model=r['known_model_hint'],tokens=r['model_token_hints'],price_status=price,
            required_failed=['historical_model_conflict'] if r.get('known_model_conflict') else [])
        item={'row':r['row'],'route':t,'display':describe_research_task(t),'verified_listing':False,'verified_quote':False,'recommendation_allowed':False}
        if r['row']==12:
            assert r['model_token_hints']==['P2206W']
            item['candidate_comparison']={k:c[k] for k in ('model_id','required_met','required_unknown','required_failed','evidence_by_feature','budget_status','manufacturer_suggested_retail_cny','unknowns')}
            item['candidate_only']=True
            item['next']='核同款SKU/版本、独立耐用性与耗材成本、地区实际报价；候选资料待审核'
        tasks.append(item)
    tasks.sort(key=lambda x:(research_priority(x['route']),x['row']))
    assert len(tasks)==11 and sum(t['route']['action']=='research_model_facts' for t in tasks)==4
    assert sum(t['route']['price_hint_status']=='all_numbers_above_budget' for t in tasks)==4
    assert all(not t['recommendation_allowed'] and not t['verified_quote'] for t in tasks)
    assert 'ZX900' in model_clues('虚构品牌 ZX900 打印机')
    assert 'P2206W' in model_clues('奔图P2206W打印机')
    assert price_hint({'price':1100,'digital_price':800},1000)['within_budget'] is None
    assert price_hint({'price':1100},1000)['status']=='all_numbers_above_budget'
    assert price_hint({'price':'800元'},1000)['status']=='no_numeric_price_hint'
    assert route_product_research(known_model='X',stale=True)['action']=='research_model_facts'
    assert route_product_research(known_model='X',required_unknown=['scan'])['action']=='research_model_facts'
    assert route_product_research(known_model='X',required_failed=['scan'])['action']=='check_model_conflict'
    assert route_product_research(tokens=[])['action']=='identify_listing_model'
    return {'status':'PASS','historical_rows':len(s['rows']),'snapshot_sha256':hashlib.sha256(SNAP.read_bytes()).hexdigest(),
      'counts':dict(Counter(t['route']['action'] for t in tasks)), 'tasks':tasks,
      'manufacturer_candidate_comparison':c['status'],'new_haina_calls':0,'new_model_calls':0,
      'recommendation_allowed':False,'independent_review_pending':True}
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False,indent=2))
