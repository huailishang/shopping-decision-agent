"""Read-only evidence check for the frozen trial. No network, no credentials.
This implementation verifies the local evidence and reports missing live
proof. It deliberately cannot certify human observations or replace L3.
"""
import argparse,hashlib,json,re,sqlite3,sys
from pathlib import Path
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OLD=HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'
TASK=HERE.name
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def read_json(p):
    return json.loads(p.read_text(encoding='utf8'))
def rows(p):
    if not p.is_file():return []
    return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines() if s.strip()]
def matches(base,items):
    return sum((base/k).is_file() and sha(base/k)==v for k,v in items.items()),len(items)
def test_log(name,expected):
    p=HERE/name
    if not p.is_file():return {'status':'MISSING','expected':expected}
    t=p.read_text(encoding='utf8',errors='replace')
    count=re.findall(r'Ran (\d+) tests? in ',t)
    ok=bool(count and int(count[-1])==expected and re.search(r'^OK\s*$',t,re.M)
            and not re.search(r'^FAILED\s*\(',t,re.M))
    return {'status':'PASS' if ok else 'FAIL','observed':int(count[-1]) if count else None,
            'expected':expected,'sha256':sha(p)}
def receipt_rows():
    model=rows(HERE/'native-business-results.jsonl')
    search=rows(HERE/'live-query-counts.jsonl')
    # Only correlate completed native receipts with the durable cumulative DB.
    verified=[]
    db=OLD/'model-executor-budget.sqlite'
    if model and db.is_file():
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as c:
            for r in model:
                if r.get('flow')!=TASK+'-executor-native' or r.get('outcome')!='success':continue
                if r.get('hook_count')!=1 or r.get('tool_calls')!=0 or r.get('gate_claimed') is not True or r.get('cleanup_verified') is not True:continue
                if not all(isinstance(r.get(k),str) and re.fullmatch(r'[0-9a-f]{64}',r[k]) for k in ('request_digest','response_sha256')):continue
                stage=c.execute('SELECT phase,evidence FROM dh_workflow_stages WHERE task=? AND name=?',(r['flow'],r['stage'])).fetchone()
                # Exact digest checked by provider's verified_reply, not by trusting a flag.
                from organization_os.kernel import canonical
                from organization_os.adapter import digest
                if stage==('COMPLETE',digest(canonical(r))):verified.append(r)
    return model,verified,search
def run(mode):
    f=read_json(HERE/'FREEZE.json');b=read_json(HERE/'FREEZE_BASELINE.json')
    a=read_json(HERE/'OWNER_AUTHORIZATION.json')
    checks={
      'contract':matches(HERE,f['contract_sha256']),
      'protected':matches(ROOT,f['protected_shopping_sha256']),
      'historical_receipts':matches(ROOT,b['local_receipt_file_sha256']),
      'originals':matches(HERE/'executor-originals',b['allowed_existing_write_sha256'])}
    if f.get('revision')=='R2':
        checks['amendment']=matches(HERE,f['amendment_sha256'])
        amend=read_json(HERE/'FREEZE_AMENDMENT_R2.json')
        date_copies={r[k]:r[v] for r in amend['date_test_transitions'].values()
                     for k,v in (('historical_copy','historical_sha256'),('approved_copy','approved_sha256'))}
        checks['date_copies']=matches(HERE,date_copies)
    integrity=all(x==y for x,y in checks.values())
    tests={k:test_log(n,total) for k,n,total in [
        ('VP01','executor-r2-vp01.log',697),('VP02','executor-r2-vp02.log',42),
        ('VP03','executor-r2-vp03.log',14),('live_gate','executor-r2-live-gate.log',6)]}
    p=HERE/'executor-window-03.log'
    window=p.read_text(encoding='utf8',errors='replace') if p.is_file() else ''
    offline_window=all(s in window for s in ('joint_window=True','same_task=True','simulated_search=True','detail_preview=True','withdrawal=True','external_actions=0'))
    model,verified,search=receipt_rows()
    reservations=rows(HERE/'native-business-reservations.jsonl')
    slots=list(HERE.glob('live-query-reservation-*.json'))
    limits=a['limits']
    details=list(HERE.glob('detail-reservation-*.json'))
    detail_rows=rows(HERE/'detail-counts.jsonl')
    quota_ok=(len(reservations)<=limits['model_executor'] and len(slots)<=limits['business_executor']
        and len(details)<=limits['detail_executor'] and len(detail_rows)<=len(details)
        and len(model)<=len(reservations) and len(search)<=len(slots))
    zero_live=limits['model_executor']==limits['business_executor']==limits['detail_executor']==0
    binding=[]
    for r in search:
        if r.get('status')!='LIVE_SCAN_WITNESSED' or r.get('source_attested') is not True:continue
        counts=r.get('reason_counts',{})
        returned=r.get('returned_count')
        if type(returned) is not int or returned<0 or r.get('inspected_count')!=returned or r.get('not_inspected_count')!=0:continue
        if not isinstance(counts,dict) or any(type(v) is not int or v<0 for v in counts.values()) or sum(counts.values())!=returned:continue
        if r.get('actual_queries')!=1 or r.get('transport_requests')!=1 or r.get('raw_retained') is not False:continue
        if not all(r.get(k) is not None for k in ('session_task','revision','query_id','request_digest')):continue
        matching=[m for m in verified if m.get('session_task')==r['session_task'] and type(m.get('revision')) is int and m['revision']<=r['revision']]
        if len({m.get('turn') for m in matching})>=2:binding.append(r['query_id'])
    # Human baseline, exact current SKU/detail/region/quote evidence and
    # independent witness have no admitted records in this packet. Even when
    # candidate receipts appear, their existence is not proof of these gates.
    ac={'AC-01':'PASS' if integrity and quota_ok and tests['VP01']['status']=='PASS' else 'FAIL',
        'AC-02':'PARTIAL_OFFLINE' if offline_window and tests['VP03']['status']=='PASS' else 'FAIL',
        'AC-03':'BLOCKED_AUTHORITY' if zero_live else 'UNVERIFIED_REAL_INTERACTION',
        'AC-04':'BLOCKED_AUTHORITY' if zero_live else 'UNVERIFIED_WITNESS_OR_RESEARCH',
        'AC-05':'BLOCKED_AUTHORITY' if zero_live else 'UNVERIFIED_DETAIL_IDENTITY',
        'AC-06':'BLOCKED_AUTHORITY' if zero_live else 'UNVERIFIED_REGION_QUOTE_AND_ARRIVAL',
        'AC-07':'NOT_RUN_HUMAN_PAIR',
        'AC-08':'NOT_RUN_INDEPENDENT_HOLDOUT'}
    return {'task':TASK,'mode':mode,'read_only':True,'integrity':checks,'tests':tests,
        'offline_window':offline_window,'quota_consistent':quota_ok,'model_receipt_count':len(model),
        'verified_native_receipt_count':len(verified),'search_receipt_count':len(search),
        'same_task_scan_count':len(binding),'model_reservations':len(reservations),
        'search_reservations':len(slots),'detail_reservations':len(details),'detail_receipt_count':len(detail_rows),'ac':ac,'missing':['current metering, settlement, and request-level approval',
          'same-window real model turns and independent search witness',
          'same-SKU verified detail and fresh regional total price',
          'human paired observation and independent holdout'],
        'status':'PASS' if all(x=='PASS' for x in ac.values()) else 'INCOMPLETE','external_calls':0}
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--offline',action='store_true',required=True)
    parser.add_argument('--mode',choices=('executor','evaluator'),required=True)
    args=parser.parse_args()
    sys.path.insert(0,str(ROOT.parent/'organization-os'/'src'))
    try:result=run(args.mode)
    except Exception as exc:
        result={'task':TASK,'status':'BLOCKED_INVALID_OR_MISSING_EVIDENCE','error_type':type(exc).__name__,'external_calls':0}
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return 0 if result.get('status')=='PASS' else 2
if __name__=='__main__':raise SystemExit(main())
