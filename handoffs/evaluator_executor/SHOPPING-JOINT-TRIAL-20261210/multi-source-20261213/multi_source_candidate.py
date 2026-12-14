"""Candidate-only provider adapter. No network, no secrets, no checkout authorization."""
from __future__ import annotations
import json, re, sys, hashlib
from pathlib import Path
from datetime import datetime, timezone, date, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(ROOT),str(HERE.parent/'structured-api-20261212')]
from shopping_decision.research_router import plan_research
from shopping_decision.retail import assess_quote
from structured_consumer import model_clues, compose
REG=HERE/'capability_registry.json'
PLATFORMS={'tb':'TAOBAO','taobao':'TAOBAO','tmall':'TMALL','jd':'JD','pdd':'PDD'}
ID=re.compile(r'[0-9]{5,20}')
ACCESSORY=re.compile(r'硒鼓|墨粉|粉盒|鼓架|碳粉|芯片|配件|纸盒|定影|维修|适用|兼容')
AMBIGUOUS=re.compile(r'套装|套餐|翻新|二手|官翻|拆机|多型号|多规格|青春版')
TASKS={'model_specs','printer_discovery','daily_goods_discovery','item_detail','item_identity','price_hint','promotion_hint','sale_spec_hint'}
def registry():
    d=json.loads(REG.read_text(encoding='utf8'))
    assert d['schema']==1 and d['production_enabled'] is False
    assert set(d['sources'])=={'haina','haojingke','yuantoutao','tky','shopme','onebound'}
    for p in d['sources'].values():
        assert set(p['capabilities'])<=TASKS
        assert (HERE/p['evidence']).is_file()
    return d['sources']
def route(category,task,platform=None):
    r=registry()
    if task not in TASKS:
        return {'eligible':[],'status':'unsupported_or_authoritative_source_required','execution_allowed':False}
    order=['haina','haojingke','yuantoutao','tky','shopme','onebound']
    eligible=[k for k in order if r[k]['enabled'] and task in r[k]['capabilities']
              and (not platform or platform in r[k]['platforms'])
              and not (category=='printer' and k=='tky')
              and not (category!='printer' and task=='printer_discovery')]
    # Provider hint capabilities are not proven for untested categories.
    if category not in ('printer','daily_goods'):eligible=[]
    if category=='daily_goods':eligible=[k for k in eligible if k=='tky']
    return {'eligible':eligible,'status':'candidate_plan' if eligible else 'no_verified_capability_for_scope','execution_allowed':False}
def ident(x):
    return x if isinstance(x,str) and ID.fullmatch(x) else str(x) if type(x) is int and ID.fullmatch(str(x)) else None
def amount(x):
    if isinstance(x,bool) or not isinstance(x,(str,int,float)):return None
    try:
        v=Decimal(str(x))
        return format(v,'f') if v.is_finite() and 0<v<=10000000 and v.as_tuple().exponent>=-2 else None
    except (InvalidOperation,ValueError):return None
def normalized(source,row,at,ref,now=None,*,endpoint=None):
    """Row contract is provider claim only; no caller-supplied approval flags consumed."""
    now=now or datetime.now(timezone.utc)
    if source not in ('haojingke','yuantoutao','tky') or not isinstance(row,dict):raise ValueError('unsupported_raw_adapter')
    allowed={'haojingke':{'pdd/goodslist','pdd/goodsdetail'},'yuantoutao':{'cps_smart_search'},'tky':{'goods','goods/{id}'}}
    if endpoint not in allowed[source]:raise ValueError('unverified_endpoint_scope')
    if not isinstance(ref,str) or not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,180}',ref):raise ValueError('invalid_reference')
    t=datetime.fromisoformat(at)
    if t.tzinfo is None or t>now:raise ValueError('invalid_observation_time')
    title=row.get('goods_name' if source=='haojingke' else 'title')
    if not isinstance(title,str) or not title.strip() or len(title)>500:raise ValueError('invalid_title')
    platform=None; item=None; local=None; sku=None; prices={}
    if source=='haojingke':
        # This verified adapter is limited to PDD response contract, never JD.
        platform='PDD'; item=ident(row.get('goods_id'))
        prices={'original_hint':amount(row.get('price')),'coupon_hint':amount(row.get('price_after'))}
    elif source=='yuantoutao':
        platform=PLATFORMS.get(row.get('platform')) if isinstance(row.get('platform'),str) else None
        item=ident(row.get('item_id'))
        prices={'reported_final_hint':amount(row.get('price_final'))}
    else:
        local=ident(row.get('goodsid'))
        # itemid is a two-part identifier; not a verified native numeric ID or SKU.
        try:
            u=urlsplit(row.get('itemlink','')); h=u.hostname or ''
            if u.scheme=='https' and not u.username and not u.password:
                if h=='item.taobao.com':platform='TAOBAO'
                elif h=='detail.tmall.com':platform='TMALL'
        except (TypeError,ValueError):pass
        prices={'original_hint':amount(row.get('originalprice')),'coupon_hint':amount(row.get('price'))}
    expiry=None
    if source=='tky' and isinstance(row.get('validuntil'),str):
        try:
            expiry=datetime.fromisoformat(row['validuntil'])
            if expiry.tzinfo is None:expiry=expiry.replace(tzinfo=timezone(timedelta(hours=8)))
        except (ValueError,OverflowError):pass
    models=model_clues(title)
    kind='accessory' if ACCESSORY.search(title) else 'printer_candidate' if '打印机' in title and models else 'unknown'
    return {'source':source,'source_ref':ref,'observed_at':t.isoformat(),'platform':platform,
            'provider_local_id':local,'platform_item_id_claim':item,'sale_sku_id':sku,'selected_configuration':None,
            'model_tokens':models,'kind':kind,'variant_ambiguous':bool(AMBIGUOUS.search(title)),
            'price_hints':{k:v for k,v in prices.items() if v is not None},
            'currency':'CNY' if source=='tky' else None,'price_unit_verified':source=='tky',
            'valid_until_claim':expiry.isoformat() if expiry else None,
            'price_hint_status':'expired' if expiry and expiry<=now else 'supplier_hint_unverified',
            'delivery_region':None,'stock':None,'promotion_eligibility':None,
            'identity_verified':False,'quote_verified':False,'purchasable':False}
def match(a,b):
    """Candidate grouping only; a common numeric ID across platforms is not evidence."""
    status='unresolved_item_identity'
    if a.get('kind')=='accessory' or b.get('kind')=='accessory':status='non_whole_item'
    elif a.get('variant_ambiguous') or b.get('variant_ambiguous'):status='configuration_ambiguous'
    elif not a.get('platform') or not b.get('platform'):status='unknown_platform'
    elif a['platform']!=b['platform']:status='different_platform'
    elif a.get('model_tokens') and b.get('model_tokens') and a['model_tokens']!=b['model_tokens']:status='model_conflict'
    elif a.get('platform_item_id_claim') and b.get('platform_item_id_claim'):
        if a['platform_item_id_claim']!=b['platform_item_id_claim']:status='different_item'
        else:status='same_item_candidate_only'
    return {'status':status,'same_sale_sku_verified':False,'price_comparable':False,'purchase_allowed':False}
def replay():
    p=HERE.parent/'structured-api-20261212'/'live-continuation.json'
    d=json.loads(p.read_text(encoding='utf8'))
    assert d['business_attempts']==2 and all(x['http']==200 and x['summary']['business_code']==0 for x in d['calls'])
    decision=compose(d['calls'])
    assert decision['provider_agrees_with_manufacturer']==d['decision']['provider_agrees_with_manufacturer']
    assert decision['eligible_research_sale_candidates']==d['decision']['eligible_research_sale_candidates']
    r=registry()
    research=plan_research('printer',stage='checkout',region='CN',today=date(2026,12,14))
    quote=assess_quote(None,model_id='P2206W',delivery_region=None,budget_scope='unknown',budget_max_cny=1000)
    return {'mode':'historical_live_aggregate_replay','sources':list(r),'evidence_sha256':{k:hashlib.sha256((HERE/v['evidence']).read_bytes()).hexdigest() for k,v in r.items()},
            'haina_receipt_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
            'research_routes':dict(research.source_routes),'required_live_topics':research.live_check_topics,
            'candidate_routes':{k:route('printer',k) for k in ['model_specs','printer_discovery','item_detail','item_identity','sale_spec_hint','price_hint','live_price','availability']},
            'daily_goods_route':route('daily_goods','daily_goods_discovery'),
            'haina_parameter_agreements':decision['provider_agrees_with_manufacturer'],
            'haina_sale_candidate_count':decision['eligible_research_sale_candidates'],
            'haina_native_sku_candidate_count':decision['native_sku_candidate_count'],
            'other_provider_aggregate_only':True,'cross_provider_item_pairs_verified':0,'verified_sale_sku_count':0,
            'quote':quote,'decision':'暂不推荐购买：缺少平台选中SKU、地区库存及完整实时报价。','purchase_allowed':False,
            'new_api_calls':0,'new_model_calls':0,'transactions':0,'formal_acceptance':False}
if __name__=='__main__':
    print(json.dumps(replay(),ensure_ascii=False,indent=2))
