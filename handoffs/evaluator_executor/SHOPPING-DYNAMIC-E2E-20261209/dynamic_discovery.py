"""Bound, in-memory candidate discovery audit for the current printer SearchPlan.

Reuse the prior discount endpoint response bounds and trusted link predicates.
No network transport, no source authorization, no verified SKU/price or purchase
recommendation. The caller must separately prove permission and witness the wire.
Unknown model titles are leads for research, not verified whole printers.
"""
from collections import Counter
from decimal import Decimal, InvalidOperation
from shopping_decision.model_identifiers import extract_model_tokens
from shopping_decision.research_router import plan_research
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import sys,json,re
from search_binding import is_current
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206'))
from full_response import MAX_BYTES,MAX_RECORDS
from purchase_link import safe_url,detail
from shopping_decision.dialogue_flow import new_dialogue,apply_turn,compare_dialogue
from shopping_decision.retail import assess_quote

ACCESSORY=re.compile(r'墨盒|硒鼓|碳粉|墨粉|色带|粉盒|耗材|配件|维修|租赁|二手|翻新|回收|拆机')
PRINTER=re.compile(r'打印机|一体机|printer',re.I)

# Model clues are not listing identity. Reuse the supported-family parser.
_EXTRA_MODEL=re.compile(r'(?<![A-Z0-9])(?:P|M|L|G|LBP|MF|TS|MG|XP|ET|DCP[- ]L|HL[- ]L)[- ]?\d{2,5}[A-Z]{0,5}(?![A-Z0-9])',re.I)
_PRICE_FIELDS=('digital_price','page_price','price')

def model_clues(title):
    if not isinstance(title,str) or len(title)>500:return []
    tokens=set(extract_model_tokens(title))
    tokens.update(re.sub(r'\s+','',m.group().upper()) for m in _EXTRA_MODEL.finditer(title))
    # Unfamiliar families may yield only a candidate token, never a verified identity.
    tokens.update(m.group().upper() for m in re.finditer(r'(?<![A-Z0-9])[A-Z]{2,5}-?\d{2,5}[A-Z]{0,5}(?![A-Z0-9])',title,re.I))
    return sorted(t for t in tokens if not any(t!=x and x.endswith('-'+t) for x in tokens))[:12]

def price_hint(row,budget):
    """Unverified provider numbers; not an actual quote."""
    fields={}
    if type(budget) is not int or budget<=0:return {'status':'budget_unknown','fields':{},'within_budget':None}
    for key in _PRICE_FIELDS:
        raw=row.get(key)
        if type(raw) not in (str,int,float) or not re.fullmatch(r'\s*\d+(?:\.\d{1,2})?\s*',str(raw)):continue
        try:v=Decimal(str(raw))
        except InvalidOperation:continue
        if not 0<v<=1000000:continue
        fields[key]='above_budget_number' if v>budget else 'at_or_below_budget_number'
    status=('all_numbers_above_budget' if fields and set(fields.values())=={'above_budget_number'}
        else 'numeric_fields_present' if fields else 'no_numeric_price_hint')
    return {'status':status,'fields':fields,'within_budget':None,'budget_reference':budget,
            'interpretation':'provider_numbers_only_currency_discount_and_delivered_total_unverified'}

def route_product_research(*,known_model=None,tokens=(),price_status='no_numeric_price_hint',
                           stale=False,required_unknown=(),required_failed=()):
    """Search -> per-product research route. No external request or recommendation."""
    plan=plan_research('printer',stage='checkout',region='CN')
    tokens=sorted({t for t in tokens if isinstance(t,str) and 0<len(t)<=50})
    if not known_model and not tokens:
        action='identify_listing_model';topics=['listing_identity']
    elif not known_model or stale or required_unknown:
        action='research_model_facts';topics=[t for t in plan.missing_topics if t in ('model_specs','independent_comparison')]
    elif required_failed:
        action='check_model_conflict';topics=['listing_identity','model_specs']
    else:
        action='verify_listing_and_quote';topics=['listing_identity','live_price','availability','seller_terms']
    routes={k:list(v) for k,v in plan.source_routes if k in topics}
    if 'listing_identity' in topics:routes['listing_identity']=['authorized_catalogue','manufacturer_document']
    return {'action':action,'model_clues':tokens,'known_model':known_model,
        'research_topics':topics,'source_routes':routes,
        'price_hint_status':price_status,'required_unknown':list(required_unknown),
        'required_failed':list(required_failed),'identity_verified':False,
        'quote_verified':False,'recommendation_allowed':False}

def research_priority(task):
    # Research priority only; unknown or expensive is not rejection.
    return (task.get('price_hint_status')=='all_numbers_above_budget',
            {'verify_listing_and_quote':0,'research_model_facts':1,'check_model_conflict':2,
             'identify_listing_model':3}.get(task.get('action'),4))

_RESEARCH_LABELS={'identify_listing_model':'先识别具体型号',
    'research_model_facts':'补充型号专业资料','check_model_conflict':'复核型号及条件冲突',
    'verify_listing_and_quote':'核验商品详情及地区报价'}
_PRICE_LABELS={'all_numbers_above_budget':'来源数值均高于预算，优先级降低（非实际报价）',
    'numeric_fields_present':'已有价格数值，实际到手价待核',
    'no_numeric_price_hint':'没有可用价格线索','budget_unknown':'预算待确认'}

def describe_research_task(task):
    return _RESEARCH_LABELS.get(task.get('action'),'待研究')+'；'+_PRICE_LABELS.get(task.get('price_hint_status'),'价格待核')

def research_comparison(confirmed):
    """Reuse the existing fact comparator once per response, at the actual date.
    Unsupported confirmed fields stay unresolved; this is not a second Session.
    """
    try:
        state=apply_turn(new_dialogue(),deepcopy(confirmed),raw_text='confirmed_session_projection')
        result=compare_dialogue(state)
        if result.get('status')!='model_facts_only_not_purchase':
            return {},result.get('status','unknown')
        comparison=result['comparison']['comparison']
        return {r['model_id']:r for r in comparison['candidates']},result['source_mode']
    except (ValueError,TypeError,KeyError,OSError):
        return {},'comparison_unavailable'

def review_lead(u,envelope,title,comparison=None):
    """Reuse the current research comparison as an advisory model hint.
    A title never proves identity, a configuration, a hard match or a price.
    """
    confirmed=envelope['confirmed']
    fields={k:v for k,v in confirmed.items() if k not in
            ('category','usage','monthly_pages_range','device_deployment_region','budget_scope','delivery_region')}
    hard={k:'unknown' for k in fields}
    research=u.s.view()['decision']['research']
    hints=[r for r in research if re.search(r'(?<![A-Za-z0-9])'+re.escape(r['model_id'])+r'(?![A-Za-z0-9])',title,re.I)]
    hint=None
    if len(hints)==1:
        r=hints[0]
        hint={'model_id':r['model_id'],'research_only':True,
              'hard':{k:v for k,v in r.get('hard',{}).items() if k in fields},
              'fact_ids':list(r.get('fact_ids',[]))}
    models,mode=comparison if comparison is not None else research_comparison(confirmed)
    # Exact boundary prevents e.g. HL-10W matching HL-10WX. Multiple
    # title model matches remain ambiguous, never choose one automatically.
    hits=[model for model in models if re.search(r'(?<![A-Za-z0-9])'+re.escape(model)+r'(?![A-Za-z0-9])',title,re.I)]
    model_hint=None
    if len(hits)==1:
        r=models[hits[0]]
        stale=r.get('manufacturer_detail_is_stale',False)
        model_hint={'model_id':hits[0],'source_mode':mode,'research_only':True,
                    'detail_stale':stale,'required_met':list(r.get('required_met',[])),
                    'required_failed':list(r.get('required_failed',[])),
                    'required_unknown':list(r.get('required_unknown',[])),
                    'evidence_by_feature':dict(r.get('evidence_by_feature',{}))}
    quote=assess_quote(None,model_id=hits[0] if len(hits)==1 else '',
                      delivery_region=confirmed.get('delivery_region'),
                      budget_scope=confirmed.get('budget_scope','unknown'),
                      budget_max_cny=confirmed.get('budget_max_cny'))
    return {'hard_conditions':hard,'model_research_hint':hint,
            'model_comparison_hint':model_hint,'quote_assessment':quote,
            'comparison_source':mode,
            'needs_verification':['native_sku','configuration','new_whole_device','seller',
                                  'delivery_region','stock','shipping','eligible_discount','total_price'],
            'status':'pending_identity_and_hard_evidence'}

def inspect(u,envelope,payload,*,captured_at,now=None,transient=False):
    """Session-local classification of an injected response, not live evidence.
    Default count-only output. Explicit transient mode keeps unverified leads in memory; only counts may be retained.
    The request envelope is not a transport receipt.
    """
    report=dict(status='BLOCKED_BINDING',returned_count=0,inspected_count=0,
        not_inspected_count=0,reason_counts={},unverified_lead_count=0,
        native_route_lead_count=0,verified_sales_pages=0,quote_verified=False,
        recommendation_allowed=False,actual_queries=0,source_attested=False,
        raw_retained=False)
    if not is_current(u,envelope):return report
    if envelope['confirmed'].get('category')!='printer':return report
    report['status']='BLOCKED_PAYLOAD'
    try:
        if not isinstance(payload,dict) or type(payload.get('error_code')) is not int or payload['error_code']!=0:
            return report
        if len(json.dumps(payload,ensure_ascii=False,allow_nan=False).encode('utf8'))>MAX_BYTES:return report
        stamp=datetime.fromisoformat(captured_at)
        clock=now or datetime.now(timezone.utc)
        if stamp.tzinfo is None or not 0<=(clock-stamp).total_seconds()<=600:
            report['status']='BLOCKED_STALE';return report
        data=payload.get('data')
        rows=data.get('rows') if isinstance(data,dict) else None
        if not isinstance(rows,list):return report
    except (TypeError,ValueError,OverflowError,RecursionError):return report
    report['returned_count']=len(rows)
    if len(rows)>MAX_RECORDS:
        report.update(status='BLOCKED_LIMIT',not_inspected_count=len(rows))
        return report
    reasons=Counter();seen=set();native=0;leads=[]
    comparison=research_comparison(envelope['confirmed'])
    research_counts=Counter()
    for row in rows:
        if not isinstance(row,dict):reason='invalid_row'
        elif not isinstance(row.get('title'),str) or not 0<len(row['title'])<=500:reason='invalid_title'
        elif ACCESSORY.search(row['title']):reason='accessory_or_condition_ambiguous'
        elif not PRINTER.search(row['title']):reason='category_unresolved'
        elif row.get('mall_name')!='京东' or str(row.get('mall_id'))!='183':reason='outside_approved_platform'
        elif not safe_url(row.get('direct_link')):reason='unapproved_link'
        elif row['direct_link'] in seen:reason='duplicate_link'
        else:
            # A title and a trusted domain are discovery leads only.
            seen.add(row['direct_link'])
            reason='unverified_printer_lead'
            native+=int(detail(row['direct_link']))
            review=review_lead(u,envelope,row['title'],comparison)
            hint=review['model_comparison_hint']
            # A specification conflict is a research clue until SKU/config
            # identity is witnessed; never reject an unknown SKU on title alone.
            research_counts['model_hint_conflict' if hint and hint['required_failed'] else
                            'model_hint_other' if hint else 'model_unknown']+=1
            if transient:
                price=price_hint(row,envelope['confirmed'].get('budget_max_cny'))
                research_task=route_product_research(known_model=hint['model_id'] if hint else None,
                    tokens=model_clues(row['title']),price_status=price['status'],
                    stale=bool(hint and hint['detail_stale']),
                    required_unknown=hint['required_unknown'] if hint else (),
                    required_failed=hint['required_failed'] if hint else ())
                review['price_hint']=price
                review['research_task']=research_task
                leads.append({'title':row['title'],'url':row['direct_link'],
                    'native_detail_route':detail(row['direct_link']),
                    'source':'haina_discount_search_pro','query_id':envelope['query_id'],
                    'revision':envelope['revision'],'captured_at':captured_at,
                    'identity_verified':False,'quote_verified':False,
                    'recommendation_allowed':False,'status':'UNVERIFIED_DISCOVERY_LEAD',
                    'constraint_review':review})
        reasons[reason]+=1
    report.update(status='COMPLETE_UNATTESTED_SCAN',inspected_count=len(rows),
        reason_counts=dict(reasons),unverified_lead_count=reasons['unverified_printer_lead'],
        native_route_lead_count=native,model_research_counts=dict(research_counts))
    if transient:report['transient_leads']=leads
    return report
