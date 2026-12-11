"""Bound, in-memory candidate discovery audit for the current printer SearchPlan.

Reuse the prior discount endpoint response bounds and trusted link predicates.
No network transport, no source authorization, no verified SKU/price or purchase
recommendation. The caller must separately prove permission and witness the wire.
Unknown model titles are leads for research, not verified whole printers.
"""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import sys,json,re
from search_binding import is_current
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206'))
from full_response import MAX_BYTES,MAX_RECORDS
from purchase_link import safe_url,detail

ACCESSORY=re.compile(r'墨盒|硒鼓|碳粉|墨粉|色带|粉盒|耗材|配件|维修|租赁|二手|翻新|回收|拆机')
PRINTER=re.compile(r'打印机|一体机|printer',re.I)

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
            if transient:
                leads.append({'title':row['title'],'url':row['direct_link'],
                    'native_detail_route':detail(row['direct_link']),
                    'source':'haina_discount_search_pro','query_id':envelope['query_id'],
                    'revision':envelope['revision'],'captured_at':captured_at,
                    'identity_verified':False,'quote_verified':False,
                    'recommendation_allowed':False,'status':'UNVERIFIED_DISCOVERY_LEAD'})
        reasons[reason]+=1
    report.update(status='COMPLETE_UNATTESTED_SCAN',inspected_count=len(rows),
        reason_counts=dict(reasons),unverified_lead_count=reasons['unverified_printer_lead'],
        native_route_lead_count=native)
    if transient:report['transient_leads']=leads
    return report
