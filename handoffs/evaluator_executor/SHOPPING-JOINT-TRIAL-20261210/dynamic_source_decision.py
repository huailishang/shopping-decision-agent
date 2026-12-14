"""Resolve model-specific source candidates without a per-model URL registry.
Search transport is supplied by the host; the default replay makes no calls.
All outputs remain research hypotheses, never listing/quote evidence.
"""
from pathlib import Path
from datetime import date
from collections import Counter
from urllib.parse import urlsplit
import hashlib,json,re,sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'),str(HERE.parents[2])]
from shopping_decision.evidence_policy import valid_https_url
from shopping_decision.official_model_discovery import discover
from dynamic_discovery import research_comparison
from shopping_decision.retail import assess_quote
SNAP=HERE/'haina-derived-product-replay-20261212.json'
HITS=HERE/'source_discovery_results_20261212.json'
RESEARCH=HERE/'executor-product-research-run-20261212.json'
HOSTS={'brother':{'www.brother.cn'},'pantum':{'www.pantum.cn'},'hp':{'support.hp.com'},
       'deli':{'www.nbdeli.com','www.deliworld.com','v2-help.delicloud.com'}}
BRAND_NAMES={'brother':'兄弟','pantum':'奔图','hp':'惠普','deli':'得力'}
OTHER={'www.cqc.com.cn':'certification_record','mall.icw.buaa.edu.cn':'procurement_catalogue',
       'www.jd.com':'retail_catalogue'}
TOKEN=re.compile(r'[A-Z0-9][A-Z0-9-]{2,39}',re.I)
def query_for(brand,token):
    if brand not in HOSTS or not isinstance(token,str) or not TOKEN.fullmatch(token):
        raise ValueError('unrecognized_brand_or_model_token')
    return f'{BRAND_NAMES[brand]} "{token.upper()}" 打印机 官方 规格'
def relation(brand,token,heading):
    if not isinstance(heading,str) or len(heading)>100:return None
    t=token.upper();h=heading.strip().upper()
    if t==h:return 'exact_model'
    if brand=='brother' and any(h==p+t for p in ('HL-','DCP-','MFC-')):
        return 'prefix_completion_candidate'
    if re.fullmatch(re.escape(t)+r'\s*(?:[（(]青春版[）)]|PLUS|青春版|家用版|学习版)',h):
        return 'variant_candidate'
    return None
def select_sources(brand,token,hits):
    q=query_for(brand,token)
    if not isinstance(hits,list) or len(hits)>30:raise ValueError('invalid_search_results')
    out=[];seen=set();reject=Counter()
    for hit in hits:
        if not isinstance(hit,dict):reject['invalid_row']+=1;continue
        url=hit.get('url')
        if not valid_https_url(url):reject['invalid_url']+=1;continue
        u=urlsplit(url)
        if u.query or u.fragment:reject['unapproved_url_parameters']+=1;continue
        kind=hit.get('kind')
        expected='manufacturer_product' if u.hostname in HOSTS[brand] else OTHER.get(u.hostname)
        if expected!=kind or expected is None:reject['unapproved_host_or_source_type']+=1;continue
        rel=relation(brand,token,hit.get('heading'))
        if not rel:reject['wrong_model']+=1;continue
        if url in seen:continue
        seen.add(url)
        out.append({'url':url,'heading':hit['heading'],'kind':kind,'relation':rel,
          'ref':hit.get('ref'),'note':hit.get('note'),'reviewed':False})
    official=[x for x in out if x['kind']=='manufacturer_product']
    variants=[x for x in official if x['relation']=='variant_candidate']
    exact=[x for x in official if x['relation']=='exact_model']
    prefix=[x for x in official if x['relation']=='prefix_completion_candidate']
    if variants or len(exact)+len(prefix)>1:status='multiple_model_or_variant_candidates'
    elif exact:status='official_exact_source_candidate'
    elif prefix:status='official_prefix_completion_candidate'
    elif out:status='nonmanufacturer_evidence_only'
    else:status='no_usable_source'
    return {'query':q,'brand':brand,'token':token,'status':status,'candidates':out,
        'rejected':dict(reject),'identity_verified':False,'quote_verified':False,'recommendation_allowed':False}
def run(catalogue=False):
    snap=json.loads(SNAP.read_text(encoding='utf8'))
    saved=json.loads(HITS.read_text(encoding='utf8'))
    report=json.loads(RESEARCH.read_text(encoding='utf8'))
    assert hashlib.sha256(SNAP.read_bytes()).hexdigest()==report['source_snapshot_sha256']
    assert saved['source_mode']=='actual_host_public_search_normalized_candidates'
    batches={(b['brand'],b['token']):b['hits'] for b in saved['batches']}
    catalogue_receipt=None
    if catalogue:
        # Existing manufacturer catalogue adapter: one read-only public request.
        # URLs are derived from the official catalogue, not a model registry.
        try:
            d=discover(timeout=8)
            catalogue_receipt={k:d[k] for k in ('source_url','response_sha256','discovered_at','found_count','new_model_count')}
            catalogue_receipt['matched_models']=[]
            for m in d['models']:
                for key in batches:
                    if key[0]=='brother' and relation(*key,m['model_id']):
                        batches[key].append({'url':m['official_url'],'heading':m['model_id'],'kind':'manufacturer_product','ref':'local_official_catalogue'})
                        catalogue_receipt['matched_models'].append(m['model_id'])
        except Exception as e:catalogue_receipt={'status':'unavailable','error_type':type(e).__name__}
    old={r['row']:r for r in report['tasks']}
    current_models,mode=research_comparison(snap['confirmed_demand'])
    output=[]
    for r in snap['rows']:
        if r['classification']!='unverified_printer_lead':continue
        # Do not infer model from brand alone or merge unrelated sale items.
        sources=[select_sources(b,t,batches.get((b,t),[])) for b in r['brand_hints']
                 if b in HOSTS for t in r['model_token_hints'] if TOKEN.fullmatch(t)]
        o=old[r['row']]
        compare=o['comparison']
        if not compare and r['known_model_hint'] in current_models:
            c=current_models[r['known_model_hint']]
            compare={k:c[k] for k in ('model_id','required_met','required_unknown','required_failed','budget_status')}
        bands=r['numeric_price_bands']
        price='all_observed_numbers_over_budget' if bands and set(bands.values())=={'over_1000'} else 'historical_price_hint_only'
        model=r['known_model_hint'] or o['model_candidate']
        quote=assess_quote(None,model_id=model or '',delivery_region=snap['confirmed_demand'].get('delivery_region'),
            budget_scope=snap['confirmed_demand'].get('budget_scope','unknown'),budget_max_cny=snap['confirmed_demand']['budget_max_cny'])
        assert quote['within_budget'] is None
        state='model_facts_available' if compare else ('source_candidate_only' if any(s['candidates'] for s in sources) else 'listing_model_needed')
        if any(s['status']=='multiple_model_or_variant_candidates' for s in sources):state='variant_needs_resolution'
        if compare and compare.get('required_failed'):state='specification_conflict_needs_confirmation'
        # Ranking allocates verification work, not a purchase order or quality score.
        priority=(price=='all_observed_numbers_over_budget',
                  {'model_facts_available':0,'variant_needs_resolution':1,'source_candidate_only':2,
                   'listing_model_needed':3,'specification_conflict_needs_confirmation':4}[state],r['row'])
        output.append({'row':r['row'],'brand_hints':r['brand_hints'],'model_tokens':r['model_token_hints'],
          'model_candidate':model,'source_candidates':sources,'comparison':compare,'state':state,
          'price_hint':price,'identity_verified':False,'quote_verified':False,'recommendation_allowed':False,
          'quote_status':quote['status'],'priority':priority,
          'next_action':('核对具体销售版本及SKU' if state=='variant_needs_resolution' else
                         '取得同商品SKU及地区报价' if state=='model_facts_available' else
                         '补厂商技术规格并核销售身份' if state=='source_candidate_only' else
                         '取得商品详情确定型号' if state=='listing_model_needed' else '复核需求与型号冲突')})
    output.sort(key=lambda r:r['priority'])
    assert len(output)==11 and all(not r['recommendation_allowed'] for r in output)
    return {'status':'PASS','snapshot_sha256':hashlib.sha256(SNAP.read_bytes()).hexdigest(),
      'search_source_sha256':hashlib.sha256(HITS.read_bytes()).hexdigest(),
      'historical_search_replay':True,'local_catalogue_receipt':catalogue_receipt,
      'states':dict(Counter(r['state'] for r in output)),
      'decision':'没有完成同款身份和实际报价核验，暂不推荐；以下仅为核验优先级',
      'missing_demand_fields':[k for k in ('delivery_region','budget_scope') if not snap['confirmed_demand'].get(k)],
      'candidate_rows':output,'recommendation_allowed':False,'new_haina_calls':0,'new_model_calls':0}
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--catalogue'])
    print(json.dumps(run(bool(sys.argv[1:])),ensure_ascii=False,indent=2))
