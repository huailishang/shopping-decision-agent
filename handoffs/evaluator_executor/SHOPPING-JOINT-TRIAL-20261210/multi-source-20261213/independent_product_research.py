"""Optional relationships, independent product research; never merge or approve a sale."""
from __future__ import annotations
from datetime import date,datetime,timezone
from collections import Counter
import hashlib,json,re
from multi_source_candidate import HERE,ROOT,route,normalized,assess_quote
from shopping_decision.product_compare import load_official_catalog,compare_products
from shopping_decision.research_router import plan_research

VERSION='independent-research-v1'
RELATIONS={'exact_trade_item','same_base_product_different_offer','functional_equivalent','related_variant','unknown_or_conflict'}
DIMENSIONS=('color','market','package','condition','included_consumables','warranty')
FUNCTIONS=('monochrome_print','color_print','wireless','wechat_miniprogram','scan','auto_duplex')
def gtin(value):
    if not isinstance(value,str) or len(value) not in (8,12,13,14) or not re.fullmatch(r'[0-9]+',value):return None
    if not any(c!='0' for c in value):return None
    total=sum(int(c)*(3 if i%2==0 else 1) for i,c in enumerate(reversed(value[:-1])))
    return value.zfill(14) if (10-total%10)%10==int(value[-1]) else None
def token(v):
    return v.strip().casefold() if isinstance(v,str) and v.strip() else None
def dimensions_equal(a,b,fields):
    return all(token(a.get(k)) is not None and token(a.get(k))==token(b.get(k)) for k in fields)
def relation(a,b,*,required_features=(),mode='candidate_only'):
    """Synthetic contract exercises proposed relationships; real data never self-certifies.
    Caller flags, numeric IDs, title likeness and checksums alone cannot authorize identity.
    """
    if mode not in ('candidate_only','synthetic_test'):raise ValueError('unsupported_relation_mode')
    if not isinstance(a,dict) or not isinstance(b,dict):raise ValueError('invalid_pair')
    base={'rule_version':VERSION,'relation':'unknown_or_conflict','evidence_mode':mode,
          'reasons':[],'matched_features':[],'missing_features':[],'different_features':[],
          'merge_allowed':False,'same_sale_sku_verified':False,'price_comparable':False,
          'purchase_allowed':False}
    if a.get('kind')=='accessory' or b.get('kind')=='accessory':
        return {**base,'reasons':['accessory_not_device']}
    if not token(a.get('brand')) or token(a.get('brand'))!=token(b.get('brand')):
        return {**base,'reasons':['brand_missing_or_different']}
    if a.get('variant_ambiguous') or b.get('variant_ambiguous'):
        return {**base,'reasons':['unresolved_variant']}
    ga,gb=gtin(a.get('gtin')),gtin(b.get('gtin'))
    if (a.get('gtin') and not ga) or (b.get('gtin') and not gb):
        return {**base,'reasons':['invalid_gtin']}
    dims=[k for k in DIMENSIONS if token(a.get(k)) and token(b.get(k)) and token(a.get(k))!=token(b.get(k))]
    conflicts=[k for k in ('market','condition','color') if k in dims]
    same_base=bool(token(a.get('base_mpn')) and token(a.get('base_mpn'))==token(b.get('base_mpn')))
    same_mpn=bool(token(a.get('mpn')) and token(a.get('mpn'))==token(b.get('mpn')))
    same_model=bool(token(a.get('model')) and token(a.get('model'))==token(b.get('model')))
    same_family=bool(token(a.get('family')) and token(a.get('family'))==token(b.get('family')))
    if ga and gb and ga==gb and (dims or (token(a.get('mpn')) and token(b.get('mpn')) and not same_mpn)):
        return {**base,'reasons':['same_gtin_conflicting_attributes']}
    if conflicts:
        return {**base,'relation':'related_variant' if same_model or same_family or same_base else 'unknown_or_conflict','reasons':['variant_difference',*conflicts]}
    # No real exact relation promotion: no externally reviewed sale-item binding yet.
    if mode=='synthetic_test' and (ga and ga==gb or same_mpn and not (ga and gb and ga!=gb)) and dimensions_equal(a,b,DIMENSIONS):
        return {**base,'relation':'exact_trade_item','reasons':['synthetic_identifier_and_sale_dimensions_agree']}
    if ga and gb and ga!=gb and same_mpn:
        return {**base,'reasons':['mpn_matches_but_gtin_conflicts']}
    if same_base and dims and set(dims)<=set(('package','included_consumables','warranty')):
        return {**base,'relation':'same_base_product_different_offer' if mode=='synthetic_test' else 'related_variant','reasons':['base_mpn_claim_and_offer_difference',*dims]}
    if not isinstance(required_features,(list,tuple)) or len(required_features)>40 or any(not isinstance(k,str) or not k for k in required_features):raise ValueError('invalid_features')
    fa,fb=a.get('facts',{}),b.get('facts',{})
    if not isinstance(fa,dict) or not isinstance(fb,dict):raise ValueError('invalid_facts')
    keys=tuple(dict.fromkeys(required_features))
    for k in keys:
        x,y=fa.get(k),fb.get(k)
        if type(x) is not bool or type(y) is not bool:base['missing_features'].append(k)
        elif x==y:base['matched_features'].append(k)
        else:base['different_features'].append(k)
    if base['different_features']:
        return {**base,'relation':'related_variant' if same_family or same_model or same_base else 'unknown_or_conflict','reasons':['required_feature_difference']}
    if mode=='synthetic_test' and keys and not base['missing_features'] and not dims and a.get('kind')==b.get('kind')=='printer_candidate':
        return {**base,'relation':'functional_equivalent','reasons':['synthetic_required_features_only_not_hardware_identity']}
    if same_family or same_model or same_base or same_mpn or (ga and ga==gb):
        return {**base,'relation':'related_variant','reasons':['candidate_relation_needs_authoritative_evidence']}
    return {**base,'reasons':['insufficient_identity_evidence']}

def research_input(source,row,at,ref,*,endpoint,now=None):
    n=normalized(source,row,at,ref,now,endpoint=endpoint)
    title=row.get('goods_name' if source=='haojingke' else 'title','')
    brands=[brand for brand,pattern in (('Brother',r'兄弟|(?<![a-z])brother(?![a-z])'),('HP',r'惠普|(?<![a-z])hp(?![a-z])'),('Pantum',r'奔图|(?<![a-z])pantum(?![a-z])')) if re.search(pattern,title,re.I)]
    n['brand_claim']=brands[0] if len(brands)==1 else None
    return n

def independent_research(rows,*,required,preferred=None,budget=1000,today=None,catalog_path=None):
    """Keep each listing independently; model facts shared only by exact catalogue key."""
    today=today or date.today()
    catalog=load_official_catalog(catalog_path) if catalog_path is not None else load_official_catalog()
    comparison=compare_products(catalog,category='printer',required=required,preferred=preferred or {},budget_max_cny=budget,target_region='CN',today=today)
    facts={x['model_id'].upper():x for x in comparison['candidates']}
    plan=plan_research('printer',stage='checkout',region='CN',today=today)
    out=[]
    seen=set()
    for r in rows:
        if not isinstance(r,dict):raise ValueError('invalid_row')
        ref=r.get('source_ref')
        if not isinstance(ref,str) or not ref or ref in seen:raise ValueError('invalid_or_duplicate_reference')
        seen.add(ref)
        tokens=r.get('model_tokens',[])
        if not isinstance(tokens,list) or any(not isinstance(t,str) for t in tokens):raise ValueError('invalid_model_tokens')
        model=tokens[0].upper() if len(tokens)==1 else None
        record=facts.get(model)
        # Do not bind catalog facts by model string if brand/actual type not established.
        brand=r.get('brand_claim')
        bind=bool(record and token(brand)==token(record['brand']) and r.get('kind')=='printer_candidate' and not r.get('variant_ambiguous'))
        stale=comparison['catalog_age_days']>30 or bool(record and record.get('manufacturer_detail_is_stale'))
        met=record['required_met'] if bind and not stale else []
        failed=record['required_failed'] if bind and not stale else []
        unknown=record['required_unknown'] if bind and not stale else list(required)
        state='excluded_accessory' if r.get('kind')=='accessory' else 'excluded_by_verified_spec' if failed else 'research_candidate'
        quote=assess_quote(None,model_id=model or '',delivery_region=None,budget_scope='unknown',budget_max_cny=budget)
        out.append({'source_ref':ref,'source':r.get('source'),'platform':r.get('platform'),
                    'model_candidate':model,'catalog_match_candidate':bind,'catalog_stale':stale,
                    'historical_catalog_required_met':record['required_met'] if bind else [],
                    'required_met':met,'required_failed':failed,'required_unknown':unknown,
                    'state':state,'dedup_required':False,'relation_required':False,
                    'quote':quote,'purchase_allowed':False,
                    'next_tasks':list(plan.live_check_topics)+(['model_specs'] if unknown else [])})
    return {'mode':'independent_candidate_research','input_count':len(rows),'output_count':len(out),
            'dedup_required':False,'relations_optional':True,'catalog_recorded_on':catalog['recorded_on'],
            'research_routes':dict(plan.source_routes),'discovery_sources':route('printer','printer_discovery')['eligible'],
            'candidates':out,'purchase_allowed':False,'production_enabled':False}
def replay():
    p=HERE/'joint-live-receipt-20261214.json'
    d=json.loads(p.read_text(encoding='utf8'))
    catalog=load_official_catalog()
    comparison=compare_products(catalog,category='printer',required={'monochrome_print':True,'wechat_miniprogram':True},budget_max_cny=1000,target_region='CN',today=date(2026,12,14))
    target_models={'HL-L1238W','M232DW'}
    found=[{'model':x['model_id'],'historical_required_met':x['required_met'],'current_required_unknown':['monochrome_print','wechat_miniprogram'],'budget_status':x['budget_status']} for x in comparison['candidates'] if x['model_id'].upper() in target_models]
    # Only counts retained previously; don't fabricate rows from an aggregate.
    counts=Counter()
    for r in d['summaries']:counts[r['sample']]+=r['exact_whole_candidate']
    return {'mode':'historical_live_aggregate_replay','receipt_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
            'real_search_rows':sum(x['normalized'] for x in d['summaries']),
            'catalog_recorded_on':catalog['recorded_on'],'catalog_age_days':comparison['catalog_age_days'],'historical_model_research':found,'missing_catalog_models':sorted(target_models-{x['model'].upper() for x in found}),
            'research_candidate_counts_by_sample':dict(counts),'candidate_rows_kept':sum(counts.values()),
            'optional_same_platform_pair_count':d['pair_counts'].get('same_item_candidate_only',0),
            'relation_not_required':True,'dedup_performed':False,'real_row_research_replay_available':False,
            'real_cross_platform_exact_trade_items':0,'real_functional_equivalent_pairs':0,
            'verified_quote_count':0,'purchase_allowed':False,'new_api_calls':0,'new_model_calls':0}
if __name__=='__main__':print(json.dumps(replay(),ensure_ascii=True,indent=2))
