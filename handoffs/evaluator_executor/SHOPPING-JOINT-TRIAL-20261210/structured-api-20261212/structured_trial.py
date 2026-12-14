"""Owner-directed bounded API-only functional candidate. Never a verified quote."""
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
import hashlib,json,sys,os
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(ROOT),str(HERE.parent),str(HERE.parent.parent/'SHOPPING-DYNAMIC-E2E-20261209')]
from reports.haina_mcp_tool_catalog_probe_20261114 import load_key,req,parse_json_or_sse
from reports.haina_mcp_tool_probe_20261114 import parse_content,structure
from shopping_decision.haina_mcp_ingest import (_entity_bucket,_parse_basic_entity,_parse_parameter_entity,_parse_sku_entity)
from shopping_decision.model_identifiers import extract_model_tokens
from shopping_decision.dialogue_flow import new_dialogue,apply_turn,compare_dialogue
from shopping_decision.product_compare import load_official_catalog
from shopping_decision.retail import assess_quote
from dynamic_discovery import route_product_research,research_priority,model_clues
from owner_haina_capture_replay import price_band
QUERY='奔图 P2206W'
TOOLS=('product_basic_search','product_parameter_search','product_sku_search')
def now():return datetime.now(timezone.utc).isoformat()
def digest(b):return hashlib.sha256(b).hexdigest()
def write_new(p,x):
    with p.open('x',encoding='utf8') as f:
        json.dump(x,f,ensure_ascii=True,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno())
def read(p):return json.loads(p.read_text(encoding='utf8'))
def summarize(tool,payload,at):
    if not isinstance(payload,dict) or type(payload.get('error_code')) is not int or payload['error_code']!=0:
        return {'status':'business_error','business_code':payload.get('error_code') if isinstance(payload,dict) and type(payload.get('error_code')) is int else None}
    rows=payload.get('data')
    if not isinstance(rows,list) or len(rows)>5:return {'status':'invalid_shape'}
    out={'status':'candidate_only','business_code':0,'rows':len(rows),'matched_entities':0,'basic_fact_count':0,'parameter_count':0,'sku_axes_count':0,'sale_leads':[],'rejected':0}
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict):out['rejected']+=1;continue
        name=row.get('entity_name') or row.get('entity_name_std') or row.get('name')
        if not isinstance(name,str) or model_clues(name)!=['P2206W'] or not any(x in name.lower() for x in ('奔图','pantum')):
            out['rejected']+=1;out.setdefault('entity_rejection_counts',{});out['entity_rejection_counts']['model_or_brand_unresolved']=out['entity_rejection_counts'].get('model_or_brand_unresolved',0)+1;continue
        if any(x in name.lower() for x in ('青春版','youth','套装','套餐','翻新','二手')):
            out['rejected']+=1;continue
        out['matched_entities']+=1
        b=_entity_bucket({},QUERY,name,at)
        if tool==TOOLS[0]:
            out['rejected']+=_parse_basic_entity(b,row,at)
            out['basic_fact_count']+=len(b['basic_facts'])
        elif tool==TOOLS[1]:
            out['rejected']+=_parse_parameter_entity(b,row,at)
            out['parameter_count']+=len(b['parameters'])
        else:
            out['rejected']+=_parse_sku_entity(b,row,QUERY,1,i,at)
            for lead in b['sale_leads']:
                out['sku_axes_count']+=len(lead['sku_axes_hint'])
                p=lead['supplier_price_hint']
                band=price_band(p.lstrip('¥￥').strip()) if p else None
                out['sale_leads'].append({'model_tokens':lead['title_model_candidates'],'spec_tokens':lead['spec_model_candidates'],
                    'identity_status':lead['identity_status'],'kind':lead['product_kind_status'],
                    'variant_ambiguous':lead['bundle_or_variant_ambiguous_hint'],'used_hint':lead['used_or_refurbished_hint'],
                    'axes_present':bool(lead['sku_axes_hint']),'sale_property_present':bool(lead['sku_prop_hint']),
                    'provider_id_present':bool(lead['supplier_product_id']),'price_band':band,
                    'platform_identity_verified':False,'quote_verified':False})
    return out
def decision(calls):
    snap=read(HERE.parent/'continuous-live-derived-20261212.json')
    assert snap['source_scope']=='historical_derived_observations_only'
    demand=snap['confirmed_demand']
    cat=load_official_catalog(HERE.parent/'haina-manufacturer-research-candidate-20261212.json')
    comparison=compare_dialogue(apply_turn(new_dialogue(),demand,raw_text='fixed_synthetic_demand'),catalog_override=cat)
    candidate=next(c for c in comparison['comparison']['comparison']['candidates'] if c['model_id']=='P2206W')
    sku=[l for c in calls for l in c.get('summary',{}).get('sale_leads',[])]
    hints=Counter(x['price_band'] for x in sku if x['price_band'])
    historical_bands=Counter(v for row in snap['rows'] if row.get('classification')=='unverified_printer_lead' and row.get('brand_hints')==['pantum'] and row.get('model_token_hints')==['P2206W'] for v in row.get('numeric_price_bands',{}).values())
    # Historical provider amounts are separate, not a current SKU quote.
    if not hints: hints=historical_bands.copy()
    price_status='all_numbers_above_budget' if hints and set(hints)=={'over_1000'} else 'numeric_fields_present' if hints else 'no_numeric_price_hint'
    route=route_product_research(known_model='P2206W',tokens=['P2206W'],price_status=price_status)
    quote=assess_quote(None,model_id='P2206W',delivery_region=demand.get('delivery_region'),budget_scope=demand.get('budget_scope','unknown'),budget_max_cny=demand['budget_max_cny'])
    return {'historical_search_sha256':digest((HERE.parent/'continuous-live-derived-20261212.json').read_bytes()),
       'historical_search_rows':len(snap['rows']),'historical_matching_model_rows':sum('P2206W' in r.get('model_token_hints',[]) for r in snap['rows']),
       'model_fact_comparison':{k:candidate[k] for k in ('model_id','required_met','required_unknown','required_failed','budget_status','live_price_cny')},
       'sku_candidate_count':len(sku),'price_hint_bands':dict(hints),'price_hint_source':'current_mcp_candidate' if sku else 'historical_discount_model_clue_only','historical_discount_bands':dict(historical_bands),'research_route':route,'quote_assessment':quote,
       'same_platform_sku_bound':False,'recommendation_allowed':False,'browser_calls':0,'transactions':0,
       'missing':['verified_platform_sku','selected_configuration','delivery_region','stock','shipping','promotion_eligibility','budget_scope'],
       'decision':'暂不推荐购买：型号研究有依据，销售SKU和完整到手价未核'}
def historical():
    names=('hp_basic','hp_param','hp_sku_detail','brother_basic','brother_param','brother_sku_detail')
    return [{'case':n,'tool':p['tool'],'http':p['rpc_http'],'business_code':p['business_code'],
             'observed_at':p['observed_at'],'response_sha256':p['response_sha256'],
             'receipt_sha256':digest(f.read_bytes()),'field_paths':[x['path'] for x in p['structure']]} for n in names
             for f in [ROOT/'reports'/('haina_mcp_probe_20261114_'+n+'.json')] for p in [read(f)]]
def run_live():
    scope=HERE/'OWNER_SCOPE.md'
    if digest(scope.read_bytes())!='b79dba64cdd0b14a58f958175885ab5bbb8dce90f5be33c60afc2b910f65fde2':raise PermissionError('scope_changed')
    reservation=HERE/'reservation.json'
    if reservation.exists():raise PermissionError('one_shot_reservation_already_used')
    key=load_key()
    write_new(reservation,{'at':now(),'scope_sha256':digest(scope.read_bytes()),'tools':TOOLS,'max_business_requests':3,'max_transport_requests':5,'automatic_retries':0,'quota_basis':'owner_confirmed_20261211_not_current_meter','formal_acceptance':False})
    result={'at':now(),'calls':[],'business_attempts':0,'transport_attempts':0,'raw_retained':False,'historical':historical(),'browser_calls':0,'transactions':0,'quota_independently_rechecked':False}
    try:
        result['transport_attempts']+=1
        init=req(key,{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'shopping-structured-candidate','version':'0.1'}}})
        result['init_http']=init['http']
        if init['http']!=200 or not isinstance(parse_json_or_sse(init['raw']).get('result'),dict):return result
        result['transport_attempts']+=1
        note=req(key,{'jsonrpc':'2.0','method':'notifications/initialized'},init['session'])
        result['notification_http']=note['http']
        if note['http'] not in (200,202,204):return result
        for i,tool in enumerate(TOOLS,3):
            result['business_attempts']+=1;result['transport_attempts']+=1
            at=now()
            r=req(key,{'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':tool,'arguments':{'query':QUERY}}},init['session'])
            entry={'tool':tool,'at':at,'http':r['http'],'response_bytes':len(r['raw']),'response_sha256':digest(r['raw'])}
            result['calls'].append(entry)
            if r['http']!=200 or len(r['raw'])>400000:break
            rpc=parse_json_or_sse(r['raw'])
            if 'error' in rpc or (rpc.get('result') or {}).get('isError'):break
            p=parse_content(rpc)
            entry['field_paths']=[x['path'] for x in structure(p)]
            entry['summary']=summarize(tool,p,at)
            if entry['summary']['status']!='candidate_only':break
        result['decision']=decision(result['calls'])
        return result
    except Exception as e:
        result['error_type']=type(e).__name__;return result
    finally:write_new(HERE/'live-result.json',result)
if __name__=='__main__':
    if sys.argv[1:]==['--live']:
        result=run_live()
    else:
        result={'historical':historical(),'decision':decision(read(HERE/'live-result.json')['calls'] if (HERE/'live-result.json').exists() else []),'new_business_calls':0}
    print(json.dumps({k:v for k,v in result.items() if k!='historical'},ensure_ascii=True,allow_nan=False))
