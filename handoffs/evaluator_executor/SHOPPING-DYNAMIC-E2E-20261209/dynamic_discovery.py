"""Bound, in-memory candidate discovery audit for the current printer SearchPlan.

Reuse the prior discount endpoint response bounds and trusted link predicates.
No network transport, no source authorization, no verified SKU/price or purchase
recommendation. The caller must separately prove permission and witness the wire.
Unknown model titles are leads for research, not verified whole printers.
"""
from collections import Counter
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
