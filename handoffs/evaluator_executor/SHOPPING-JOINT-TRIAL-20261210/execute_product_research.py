"""Bounded manufacturer research worker for the saved discovery queue.
No Haina/model invocation. Exact registered public pages only; source observations
remain candidates, not reviewed knowledge or verified listings. Explicit --fetch
runs at most three read-only HTTP requests; replay uses captured observations.
"""
from pathlib import Path
from datetime import date,datetime,timezone
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,HTTPRedirectHandler,build_opener
from urllib.parse import urlsplit
import hashlib,json,re,sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'),str(HERE.parents[2])]
from dynamic_discovery import route_product_research,research_priority
from shopping_decision.official_detail_text import VisibleText
from shopping_decision.official_source_check import MAX_BYTES
from shopping_decision.dialogue_flow import new_dialogue,apply_turn,compare_dialogue
from shopping_decision.product_compare import load_official_catalog
SNAP=HERE/'haina-derived-product-replay-20261212.json'
OBS=HERE/'manufacturer_source_observations_20261212.json'
REG={
 'P2206W':('pantum','P2206W','https://www.pantum.cn/product-center/1487013992685445121.html'),
 'M126nw':('hp','M126NW','https://support.hp.com/cn-zh/product/product-specs/hp-laserjet-pro-100-multifunction-printer-series/model/5303411'),
 'DCP-L2648DW':('brother','L2648DW','https://www.brother.cn/printer/fb/dcp-l2648dw')}
FEATURES={'monochrome_print','color_print','wireless','scan','auto_duplex','wechat_miniprogram'}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):raise ValueError('redirect_blocked')
def fetch(model):
    url=REG[model][2]
    out={'model':model,'url':url,'attempted_at':datetime.now(timezone.utc).isoformat()}
    try:
        req=Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html'})
        with build_opener(NoRedirect()).open(req,timeout=7) as resp:
            if resp.url!=url or resp.status!=200 or 'text/html' not in resp.headers.get('Content-Type','').lower():raise ValueError('invalid_response')
            body=resp.read(MAX_BYTES+1)
        if len(body)>MAX_BYTES:raise ValueError('size')
        out.update(response_sha256=hashlib.sha256(body).hexdigest(),response_bytes=len(body))
        facts=extract(model,body)
        out.update(status='parsed_candidate' if facts else 'no_scoped_facts',facts=facts)
    except Exception as e:out.update(status='source_unavailable',error_type=type(e).__name__,facts={})
    return out
def extract(model,body):
    """Conservative exact headings/parameter rows only. No cross-model fallback."""
    src=body.decode('utf8','replace');p=VisibleText(src);p.feed(src)
    if p.visibility_uncertain:return {}
    text=p.text()
    patterns={'P2206W':r'P2206W\s*黑白激光单功能打印机',
        'DCP-L2648DW':r'DCP-L2648DW\s+黑白激光多功能一体机',
        'M126nw':r'HP LaserJet Pro M126nw MFP\s+产品规格'}
    m=re.search(patterns[model],text,re.I)
    if not m:return {}
    main=text[m.start():m.start()+14000]
    # A different heading ends the model's scope. Avoid broad keyword matching
    # in navigation, user reviews, related models, hidden text and footer.
    end=re.search(r'\n\s*(?:服务支持|相关产品|推荐产品|版权所有|线上商城)\s*(?:\n|$)',main)
    if end:main=main[:end.start()]
    facts={}
    def add(k,v,pattern):
        if re.search(pattern,main,re.I):facts[k]=v
    if model=='P2206W':
        facts.update(monochrome_print=True,color_print=False,scan=False)
        add('wireless',True,r'连接方式\s*[:：]?\s*USB\s*\+\s*WIFI')
        add('auto_duplex',False,r'双面打印\s*[:：]?\s*手动双面')
    elif model=='DCP-L2648DW':
        facts.update(monochrome_print=True,color_print=False)
        add('scan',True,r'打印\s*/\s*复印\s*/\s*扫描')
        add('wireless',True,r'无线\s*/\s*有线网络')
        add('auto_duplex',True,r'标配\s*A4\s*自动双面打印')
        add('wechat_miniprogram',True,r'支持兄弟畅享印小程序')
    else:
        add('monochrome_print',True,r'打印硒鼓/瓶数目\s*1\s*[（(]黑色[）)]')
        if facts.get('monochrome_print'):facts['color_print']=False
        add('wireless',True,r'无线功能\s*支持')
        add('scan',True,r'功能\s*打印、复印、扫描')
    return facts
def load_observations():
    d=json.loads(OBS.read_text(encoding='utf8'))
    assert d['as_of']=='2026-12-12'
    result={}
    for x in d['observations']:
        m=x['model'];assert m in REG and x['url']==REG[m][2]
        assert x['mode'] in ('web_page_text','web_search_index')
        assert x['facts'] and set(x['facts'])<=FEATURES and all(type(v) is bool for v in x['facts'].values())
        result[m]=x
    return result
def catalog_item(model,obs):
    return {'model_id':model,'brand':obs['brand'],'name':model,'category':'printer',
        'official_url':REG[model][2],'facts':{k:{'value':v,'source_url':REG[model][2],
        'note':'厂商资料候选，非销售SKU或独立测评'} for k,v in obs['facts'].items()},
        'independent_durability_test':False}
def consume_current_leads(u,envelope,leads):
    """Current-session local research projection. No external calls.
    Historical manufacturer observations may support model hypotheses, never
    listing identity or a current offer. Recheck source age and binding.
    """
    from search_binding import is_current
    if not is_current(u,envelope):raise ValueError('stale_research_binding')
    if not isinstance(leads,list) or len(leads)>100:raise ValueError('invalid_leads')
    # Only explicit model tokens and brand clues trigger a match.
    aliases={'pantum':('奔图','pantum'),'hp':('惠普','hp'),'brother':('兄弟','brother')}
    obs=load_observations()
    today=date.today()
    if not 0<=(today-date.fromisoformat('2026-12-12')).days<=30:
        return leads
    matches=[]
    from dynamic_discovery import model_clues
    for lead in leads:
        if lead.get('query_id')!=envelope['query_id'] or lead.get('revision')!=envelope['revision']:
            raise ValueError('cross_session_lead')
        title=lead.get('title','')
        if not isinstance(title,str) or len(title)>500:raise ValueError('invalid_title')
        tokens={t.upper() for t in model_clues(title)}
        models=[m for m,(brand,token,url) in REG.items() if
            (m.upper() in tokens or token in tokens) and
            any(a in title.lower() if not a.isascii() else re.search(r'(?<![A-Za-z])'+a+r'(?![A-Za-z])',title,re.I) for a in aliases[brand])]
        matches.append(models[0] if len(models)==1 else None)
    targets=sorted({m for m in matches if m})
    if not targets:return leads
    cat={'schema_version':1,'recorded_on':'2026-12-12','source_kind':'manufacturer_research_candidates_unreviewed',
         'market_region':'CN','products':[catalog_item(m,obs[m]) for m in targets]}
    comp=compare_dialogue(apply_turn(new_dialogue(),envelope['confirmed'],raw_text='confirmed_session_projection'),catalog_override=cat)
    if comp.get('status')!='model_facts_only_not_purchase':return leads
    results={c['model_id']:c for c in comp['comparison']['comparison']['candidates']}
    if not is_current(u,envelope):raise ValueError('stale_research_binding')
    for lead,m in zip(leads,matches):
        c=results.get(m)
        if c:
            lead['constraint_review']['candidate_research']={
                'model_id':m,'source_url':obs[m]['url'],'source_mode':obs[m]['mode'],
                'required_met':c['required_met'],'required_unknown':c['required_unknown'],
                'required_failed':c['required_failed'],'evidence_by_feature':c['evidence_by_feature'],
                'research_only':True,'identity_verified':False,'quote_verified':False,
                'recommendation_allowed':False,'independent_review_pending':True}
    return leads

def run(fetch_enabled=False):
    d=json.loads(SNAP.read_text(encoding='utf8'))
    assert d['source_scope']=='historical_derived_observations_only' and d['recommendation_allowed'] is False
    demand=d['confirmed_demand'];obs=load_observations()
    pending=[]
    for r in d['rows']:
        if r['classification']!='unverified_printer_lead':continue
        matches=[m for m,(brand,token,url) in REG.items() if brand in r['brand_hints'] and token in r['model_token_hints']]
        pending.append((r,matches[0] if len(matches)==1 else None))
    targets=sorted({m for _,m in pending if m})
    receipts={}
    if fetch_enabled:
        with ThreadPoolExecutor(max_workers=3) as pool:
            receipts={r['model']:r for r in pool.map(fetch,targets)}
    items=[];selected={}
    for m in targets:
        o=dict(obs[m]);receipt=receipts.get(m,{})
        if receipt.get('status')=='parsed_candidate':
            # A conflict is a review task, not a silent overwrite.
            disagreement=[k for k,v in receipt['facts'].items() if k in o['facts'] and o['facts'][k]!=v]
            if disagreement:
                selected[m]={'mode':'conflict','fields':disagreement};continue
            o['facts']=receipt['facts'];o['mode']='direct_http_parsed_candidate'
        selected[m]={'mode':o['mode'],'url':o['url'],'limitations':o['limitations']}
        items.append(catalog_item(m,o))
    cat={'schema_version':1,'recorded_on':'2026-12-12','source_kind':'manufacturer_research_candidates_unreviewed',
        'market_region':'CN','products':items}
    comparison=compare_dialogue(apply_turn(new_dialogue(),demand,raw_text='confirmed_historical_demand'),catalog_override=cat)
    assert comparison['status']=='model_facts_only_not_purchase' and not comparison['purchase_recommendation_approved']
    results={c['model_id']:c for c in comparison['comparison']['comparison']['candidates']}
    tasks=[]
    for r,m in pending:
        bands=r['numeric_price_bands']
        price='all_numbers_above_budget' if bands and set(bands.values())=={'over_1000'} else 'numeric_fields_present' if bands else 'no_numeric_price_hint'
        route=route_product_research(known_model=r['known_model_hint'],tokens=r['model_token_hints'],price_status=price)
        c=results.get(m)
        if c:
            state='candidate_facts_compared'
            detail={k:c[k] for k in ('model_id','required_met','required_unknown','required_failed','evidence_by_feature','budget_status','unknowns')}
        elif m:state='source_conflict_review';detail=None
        elif r['known_model_hint']:state='reuse_existing_model';detail=None
        elif r['model_token_hints']:state='official_source_missing';detail=None
        else:state='listing_identity_needed';detail=None
        tasks.append({'row':r['row'],'model_candidate':m,'state':state,'route':route,'comparison':detail,
            'source':selected.get(m),'identity_verified':False,'quote_verified':False,'recommendation_allowed':False})
    tasks.sort(key=lambda t:(research_priority(t['route']),t['row']))
    assert len(tasks)==11
    return {'status':'PASS','source_snapshot_sha256':hashlib.sha256(SNAP.read_bytes()).hexdigest(),
        'source_observation_sha256':hashlib.sha256(OBS.read_bytes()).hexdigest(),'source_fetch_attempts':len(receipts),
        'source_receipts':receipts,'states':dict(Counter(t['state'] for t in tasks)),
        'model_calls':0,'haina_calls':0,'recommendation_allowed':False,'independent_review_pending':True,'tasks':tasks}
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--fetch'])
    print(json.dumps(run(bool(sys.argv[1:])),ensure_ascii=False,indent=2))
