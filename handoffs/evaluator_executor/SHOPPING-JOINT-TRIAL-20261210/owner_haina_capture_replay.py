"""One owner-authorized extra Haina request. Raw payload stays in memory.
Persist only bounded derived product observations, not source title/URL/content,
images, coupons or credentials. Replay is historical diagnostics, not sales evidence.
"""
import json,sys,os,re,hashlib
from datetime import datetime,timezone
from pathlib import Path
from collections import Counter
from decimal import Decimal,InvalidOperation
from urllib.error import HTTPError
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from owner_direct_live import authority
from model_session import ModelUnified
from search_binding import prepare,request_body,is_current
from live_search import _fetch,ENDPOINT
from dynamic_discovery import inspect,ACCESSORY,PRINTER
from full_response import legacy
from purchase_link import safe_url,detail
DECISION=HERE/'OWNER_HAINA_REPLAY_20261212.md'
SHA='19190405471e3b424f66820cb395ed09ec66b814b52153945355f5e2c1879aaf'
SNAP=HERE/'haina-derived-product-replay-20261212.json'
SLOT=HERE/'live-query-reservation-2-owner.json'
PRICE_FIELDS=('digital_price','page_price','price')
BRANDS={'brother':('兄弟','brother'),'hp':('惠普','hewlett packard','hp'),
        'canon':('佳能','canon'),'epson':('爱普生','epson'),'pantum':('奔图','pantum'),
        'lenovo':('联想','lenovo'),'xiaomi':('小米','米家','xiaomi'),
        'fujifilm':('富士胶片','富士施乐','fujifilm','xerox'),'deli':('得力','deli'),
        'huawei':('华为','huawei'),'ricoh':('理光','ricoh'),'kyocera':('京瓷','kyocera')}
# Only record normalized alphanumeric model-like clues, not source titles.
MODEL=re.compile(r'(?<![A-Z0-9])(?:HL|DCP|MFC|M|P|L|XP|ET|G|TS|MG|LBP|MF|D|CP|CM|SP|S|K|E|DJ|HP)[- ]?\d{2,5}[A-Z]{0,5}(?![A-Z0-9])',re.I)
def now():return datetime.now(timezone.utc).isoformat()
def write_new(path,row):
    with path.open('x',encoding='utf8') as f:
        json.dump(row,f,ensure_ascii=True,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno())
def append(row):
    with (HERE/'live-query-counts.jsonl').open('a',encoding='utf8') as f:
        f.write(json.dumps(row,ensure_ascii=True,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
def permit():
    p=authority('business')
    if hashlib.sha256(DECISION.read_bytes()).hexdigest()!=SHA or not (HERE/'live-query-reservation-1.json').is_file():
        raise PermissionError('extra_owner_record_missing')
    return p
def normalized_brands(row):
    t=str(row.get('brand_name') or '')+' '+str(row.get('title') or '')
    found=[]
    for key,aliases in BRANDS.items():
        if any((a in t if not a.isascii() else re.search(r'(?<![A-Za-z])'+re.escape(a)+r'(?![A-Za-z])',t,re.I)) for a in aliases):
            found.append(key)
    return found
def price_band(x):
    # Treat numeric amount only as a source-displayed hint. No actual total,
    # no guess from promotional text or currency/unit ambiguity.
    if type(x) not in (int,float,str):return None
    if not re.fullmatch(r'\s*\d+(?:\.\d{1,2})?\s*',str(x)):return None
    try:v=Decimal(str(x).strip())
    except InvalidOperation:return None
    if not 0<v<=1000000:return None
    return 'under_500' if v<500 else '500_to_1000' if v<=1000 else 'over_1000'
def derive(payload,scan,leads):
    seen=set();out=[]
    by_url={x['url']:x for x in leads}
    for i,row in enumerate(payload['data']['rows'],1):
        r={'row':i,'identity_verified':False,'quote_verified':False,'recommendation_allowed':False}
        if not isinstance(row,dict):r['classification']='invalid_row';out.append(r);continue
        title=row.get('title');url=row.get('direct_link')
        if not isinstance(title,str) or not 0<len(title)<=500:reason='invalid_title'
        elif ACCESSORY.search(title):reason='accessory_or_condition_ambiguous'
        elif not PRINTER.search(title):reason='category_unresolved'
        elif row.get('mall_name')!='京东' or str(row.get('mall_id'))!='183':reason='outside_approved_platform'
        elif not safe_url(url):reason='unapproved_link'
        elif url in seen:reason='duplicate_link'
        else:reason='unverified_printer_lead';seen.add(url)
        r.update(classification=reason,brand_hints=normalized_brands(row),
            model_token_hints=sorted({re.sub(r'\s+','',x.group().upper()) for x in MODEL.finditer(title or '')})[:8] if isinstance(title,str) else [],
            numeric_price_bands={k:b for k in PRICE_FIELDS if (b:=price_band(row.get(k)))},
            price_field_presence=[k for k in PRICE_FIELDS if row.get(k) not in (None,'')],
            coupon_or_activity_present=bool(row.get('coupon') or row.get('activity')),
            approved_native_detail=bool(reason=='unverified_printer_lead' and detail(url)))
        if reason=='unverified_printer_lead':
            review=by_url[url]['constraint_review'];hint=review.get('model_comparison_hint')
            r.update(known_model_hint=hint['model_id'] if hint else None,
                 known_model_conflict=bool(hint and hint['required_failed']),
                 research_only=True,hard_conditions=review['hard_conditions'],
                 needs_verification=review['needs_verification'],
                 quote_status=review['quote_assessment']['status'])
        out.append(r)
    if dict(Counter(r['classification'] for r in out))!=scan['reason_counts']:
        raise ValueError('derived_classification_mismatch')
    return out
def diagnose(rows):
    leads=[r for r in rows if r['classification']=='unverified_printer_lead']
    # Replay-safe triage, not recommendation: prioritize known, non-conflicting
    # model clues and a direct route for further research. Never infer quote.
    ordered=sorted(leads,key=lambda r:(not bool(r.get('known_model_hint')),
        bool(r.get('known_model_conflict')),not r['approved_native_detail'],r['row']))
    return {'rows':len(rows),'lead_count':len(leads),
        'known_model_count':sum(bool(r.get('known_model_hint')) for r in leads),
        'unknown_model_count':sum(not r.get('known_model_hint') for r in leads),
        'unknown_with_model_token_count':sum(not r.get('known_model_hint') and bool(r['model_token_hints']) for r in leads),
        'with_price_field_count':sum(bool(r['price_field_presence']) for r in leads),
        'with_numeric_price_band_count':sum(bool(r['numeric_price_bands']) for r in leads),
        'all_identity_unverified':all(not r['identity_verified'] for r in leads),
        'all_quote_unverified':all(not r['quote_verified'] for r in leads),
        'triage_order_only':[r['row'] for r in ordered],
        'recommendation_allowed':False}
def run():
    proof=permit()
    if SLOT.exists() or SNAP.exists():raise PermissionError('extra_slot_already_consumed')
    u=ModelUnified();u.query_mode='category_discovery'
    u.submit('想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用')
    u.submit('确认这些需求')
    q=u.suggestion()
    if q['action']!='research':raise PermissionError('research_not_ready')
    u.research(q);e=prepare(u)
    if not e or not is_current(u,e):raise PermissionError('search_binding')
    body=request_body(u,e)
    _,load_key,_=legacy._default_transport();key=load_key()
    if not isinstance(key,str) or not key:raise PermissionError('missing_key')
    if permit()!=proof or not is_current(u,e):raise PermissionError('authority_changed')
    binding={'task':HERE.name,'slot':2,'session_task':e['task_id'],'query_id':e['query_id'],
             'revision':e['revision'],'request_digest':e['request_digest'],'at':now(),
             'source':'haina_discount_search_pro','owner_decision_sha256':SHA,
             'formal_acceptance':False,'max_transport_requests':1,'synthetic_only':True}
    write_new(SLOT,binding)
    result={**binding,'actual_queries':0,'transport_requests':0,'status':'OUTCOME_UNKNOWN',
        'raw_retained':False,'formal_acceptance':False,'recommendation_allowed':False,'quota_rechecked':False}
    try:
        if permit()!=proof or not is_current(u,e):raise PermissionError('authority_changed')
        result.update(actual_queries=1,transport_requests=1)
        captured=now();payload=_fetch(body,key)
        result.update(http_status=200,provider_error_code=payload.get('error_code') if isinstance(payload,dict) else None)
        scan=inspect(u,e,payload,captured_at=captured,transient=True)
        leads=scan.pop('transient_leads',[])
        result['scan']=scan
        if scan['status']!='COMPLETE_UNATTESTED_SCAN':
            result['status']='REAL_QUERY_RESPONSE_NOT_ACCEPTED';return result
        rows=derive(payload,scan,leads);diag=diagnose(rows)
        snapshot={**binding,'captured_at':captured,'source_scope':'historical_derived_observations_only',
            'retention':'no_raw_payload_title_link_content_image_coupon_text',
            'price_interpretation':'unverified numeric bands, not regional delivered quotes',
            'confirmed_demand':e['confirmed'],'scan_counts':scan['reason_counts'],'rows':rows,
            'diagnosis':diag,'source_attested':False,'recommendation_allowed':False}
        write_new(SNAP,snapshot)
        result.update(status='REAL_QUERY_DERIVED_REPLAY_SAVED',snapshot=SNAP.name,diagnosis=diag)
        # Browser read-only capability check; never relogin or bypass a challenge.
        # Keep the same in-memory leads; use the existing bounded ordinary Chrome
        # observer only for a known model and native detail link.
        from normal_chrome import ready,observe
        result['browser_ready']=ready()
        result['detail_observations']=[]
        if result['browser_ready']:
            eligible=[l for l in leads if l['native_detail_route'] and l['constraint_review'].get('model_comparison_hint')]
            for idx,l in enumerate(eligible[:2],1):
                mid=l['constraint_review']['model_comparison_hint']['model_id']
                reservation=HERE/f'detail-reservation-{idx}-owner-replay.json'
                if reservation.exists():continue
                write_new(reservation,{'query_id':e['query_id'],'revision':e['revision'],'at':now(),'model_hint':mid,'read_only':True,'formal_acceptance':False})
                obs=observe(l['url'],mid);obs.pop('transient',None)
                result['detail_observations'].append({'model_hint':mid,'observation':obs})
        return result
    except HTTPError as exc:
        result.update(status='REAL_HTTP_REJECTED',http_status=exc.code);return result
    except Exception as exc:
        result.update(error_type=type(exc).__name__);return result
    finally:append(result)
if __name__=='__main__':
    if sys.argv[1:]==['--replay']:
        d=json.loads(SNAP.read_text(encoding='utf8'))
        assert d['source_scope']=='historical_derived_observations_only'
        assert diagnose(d['rows'])==d['diagnosis']
        print(json.dumps({'replay':'PASS','new_model_calls':0,'new_search_calls':0,'diagnosis':d['diagnosis']},ensure_ascii=True))
    else:print(json.dumps(run(),ensure_ascii=True,allow_nan=False))
