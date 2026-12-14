"""Candidate handoff: current search lead -> browser DOM -> existing quote contract.
No navigation, no automatic requests, no source approval, no transaction.
The live host must separately authorize the read-only browser operation.
Only fixture quotes may exercise the complete quote contract in this candidate.
"""
from pathlib import Path
from datetime import datetime,timezone
from decimal import Decimal
from urllib.parse import urlsplit
import json,re,sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'),str(HERE.parents[2])]
from generic_detail_candidate import assess_visible_candidate,anchor
from dynamic_discovery import model_clues
from search_binding import is_current
from shopping_decision.retail import assess_quote,allowed_product_url
from normal_chrome import command,SESSION
# Reuse existing OpenCLI read-only eval transport. Never click, change address,
# open another page, read account/cookies, or parse body-wide personal content.
VISIBLE_JS=r"""(()=>{const p=new URL(location.href);if(p.protocol!=='https:'||p.hostname!=='item.jd.com'||!/^\/[0-9]{6,20}\.html$/.test(p.pathname)||p.search||p.hash)return {url:location.href,detail:false};const a=s=>Array.from(document.querySelectorAll(s)).filter(e=>e.getClientRects().length).map(e=>(e.innerText||'').trim()).filter(t=>t&&t.length<=500).slice(0,12);let names=a('.page-right-skuname .sku-title-name');if(!names.length)names=a('h1,.sku-name,#name');let configs=a('.specification-item-sku--selected,.specification-series-item--selected,#choose-attrs .selected,#choose-version .selected');let price=a('.price.J-p-'+p.pathname.slice(1,-5)+',.page-right-price .price');let challenge=a('.captcha,.verify-wrap,.login-wrap,.login-dialog').length>0;let cta=a('button,a,[role=button]').some(t=>/^(加入购物车|立即购买|立即下单)$/.test(t));return {url:location.href,detail:true,names,configs,doc_title:document.title,price_texts:price,purchase_cta_visible:cta,access_challenge:challenge||!names.length}})()"""
def read_visible_current(*,transport,expected_url):
    """Explicit host seam. The caller, not this parser, grants read permission.
    transport=normal_chrome.command only in an authorized host.
    """
    if not callable(transport):raise ValueError('missing_host_transport')
    if not allowed_product_url(expected_url):raise ValueError('unapproved_item_url')
    js='(()=>{if(location.href!=='+json.dumps(expected_url)+')return {detail:false};return '+VISIBLE_JS+'})()'
    raw=transport('browser',SESSION,'eval',js)
    if not isinstance(raw,str) or len(raw)>400000:raise ValueError('invalid_browser_response')
    d=json.loads(raw)
    if not isinstance(d,dict):raise ValueError('invalid_browser_response')
    return d
def check_binding(u,e,lead):
    if not is_current(u,e) or not isinstance(lead,dict):raise ValueError('stale_or_invalid_search')
    if lead.get('query_id')!=e['query_id'] or lead.get('revision')!=e['revision']:
        raise ValueError('cross_query_lead')
    if lead.get('recommendation_allowed') is not False or lead.get('identity_verified') is not False:
        raise ValueError('invalid_unverified_lead')
    if lead.get('native_detail_route') is not True or not allowed_product_url(lead.get('url')):
        raise ValueError('not_direct_native_item')
def candidate_model(data,lead):
    names=data.get('names',[]);cfg=data.get('configs',[])
    if not isinstance(names,list) or len(names)!=1 or not isinstance(cfg,list) or not cfg:return None
    if not all(isinstance(x,str) and len(x)<=500 for x in names+cfg):return None
    # Only exact complete tokens present both in title and selected option.
    title_tokens={t.upper() for t in model_clues(names[0])}
    config_tokens={t.upper() for t in model_clues(' '.join(cfg))}
    if len(title_tokens)!=1 or title_tokens!=config_tokens:return None
    m=next(iter(title_tokens))
    # Existing model clues constrain, never authorize changing the item.
    review=lead.get('constraint_review',{})
    hint=review.get('model_comparison_hint') or {}
    candidate=review.get('candidate_research') or {}
    for expected in (hint.get('model_id'),candidate.get('model_id')):
        if expected and expected.upper()!=m:return None
    aliases={'brother':('兄弟','brother'),'hp':('惠普','hp'),'pantum':('奔图','pantum'),'deli':('得力','deli')}
    def brands(text):
        return {b for b,aa in aliases.items() if any(a in text.lower() if not a.isascii() else re.search(r'(?<![A-Za-z])'+a+r'(?![A-Za-z])',text,re.I) for a in aa)}
    before=brands(lead.get('title',''));after=brands(names[0])
    if before and after and before!=after:return None
    original={t.upper() for t in model_clues(lead.get('title',''))}
    if original and m not in original:return None
    return m
def visible_price(data):
    # Only one unambiguous currency-marked number; never infer total/eligibility.
    rows=data.get('price_texts',[])
    if not isinstance(rows,list) or len(rows)>12:return None
    vals=set()
    for v in rows:
        if not isinstance(v,str) or len(v)>50:return None
        m=re.fullmatch(r'\s*[￥¥]\s*(\d{1,7}(?:\.\d{1,2})?)\s*',v)
        if not m:return None
        amount=int(Decimal(m.group(1))*100)
        if amount<=0:return None
        vals.add(amount)
    return next(iter(vals)) if len(vals)==1 else None
def assess_bound(u,e,lead,data,*,fixture_quote=None,synthetic=False,now=None):
    check_binding(u,e,lead)
    out={'status':'detail_unverified','model_candidate':None,'identity_verified':False,
         'quote_verified':False,'recommendation_allowed':False,'transactions_enabled':False,
         'source_mode':'synthetic_fixture' if synthetic else 'unwitnessed_visible_page',
         'visible_price_minor':None,'delivered_total_minor':None,'within_budget':None,
         'reasons':[]}
    # Same native item, not merely same host/model. Do not rebind redirected SKU.
    if not isinstance(data,dict) or data.get('url')!=lead['url']:
        out['reasons']=['different_or_missing_native_item'];return out
    model=candidate_model(data,lead)
    if not model:
        out['reasons']=['model_identity_unresolved'];return out
    obs=assess_visible_candidate(data,model,demand=e['confirmed'])
    out.update(model_candidate=model,reasons=obs['reasons'])
    if obs['status']!='visible_exact_model_candidate':return out
    out['status']='visible_model_candidate'
    out['visible_price_minor']=visible_price(data)
    out['next_action']='核同款新机、销售配置、商家、地区库存、运费、优惠资格及完整到手价'
    # Current ordinary Chrome extractor does NOT provide authoritative complete
    # quote. Do not fabricate missing fields or accept a raw model/user quote.
    demand=e['confirmed']
    quote=assess_quote(None,model_id=model,delivery_region=demand.get('delivery_region'),
        budget_scope=demand.get('budget_scope','unknown'),budget_max_cny=demand.get('budget_max_cny'),now=now)
    out['quote_status']=quote['status']
    out['missing_demand_fields']=[k for k in ('delivery_region','budget_scope') if not demand.get(k) or demand.get(k)=='unknown']
    if fixture_quote is not None:
        if not synthetic:raise ValueError('real_quote_source_not_enabled')
        # Contract positive/negative control only. Preserve actual decision unknown.
        if fixture_quote.get('source_url')!=lead['url'] or fixture_quote.get('model_id','').upper()!=model:
            out['fixture_quote_status']='wrong_item_or_model'
        else:
            q=assess_quote(fixture_quote,model_id=fixture_quote['model_id'],
                delivery_region=demand.get('delivery_region'),budget_scope=demand.get('budget_scope','unknown'),
                budget_max_cny=demand.get('budget_max_cny'),now=now)
            out['fixture_quote_status']=q['status']
            out['fixture_quote_total_minor']=q['delivered_total_minor']
            out['fixture_quote_within_budget']=q['within_budget']
    if not is_current(u,e):raise ValueError('stale_after_observation')
    return out
def describe(result):
    m=result.get('model_candidate') or '型号待核'
    parts=['销售详情候选：'+m,'实际商品身份、完整到手价均待核，暂不推荐购买。']
    if result.get('visible_price_minor') is not None:
        parts.insert(1,'页面价格线索：%.2f元（非到手价）'%(result['visible_price_minor']/100))
    if result.get('missing_demand_fields'):
        labels={'delivery_region':'收货地区','budget_scope':'预算费用范围'}
        parts.append('待补：'+'、'.join(labels[k] for k in result['missing_demand_fields']))
    return '\n'.join(parts)
