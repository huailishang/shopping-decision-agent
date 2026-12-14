"""Bounded live discovery -> independent manufacturer research. No live quote promotion."""
import json,os,subprocess,hashlib,sys
from datetime import date,datetime,timezone
from collections import Counter
from independent_product_research import HERE, research_input, independent_research
from joint_live_candidate import exact_candidate, plan, write_new
from multi_source_candidate import route
CAT=HERE/'manufacturer_candidate_20261214.json'
SLOT=HERE/'independent-live-reservation-20261214.json'
RUN=HERE/'independent-live-receipt-20261214.json'
REQ={'monochrome_print':True,'wechat_miniprogram':True}
PREF={'wireless':True}
def scoped_plan():
    return [x for x in plan() if x['source']=='haojingke']
def consume(capture,*,today=None):
    rows=[];counts=Counter()
    calls=capture.get('calls',[])
    valid={(x['source'],x['sample'],x['endpoint'],x['at']) for x in calls
           if x.get('http')==200 and x.get('business_code')==200 and x.get('status')=='candidate_rows'}
    for e in capture.get('rows',[]):
        if {'source':e.get('source'),'sample':e.get('sample')} not in scoped_plan():counts['scope_rejected']+=1;continue
        if (e.get('source'),e.get('sample'),e.get('endpoint'),e.get('observed_at')) not in valid:counts['receipt_mismatch']+=1;continue
        try:
            n=research_input(e['source'],e['row'],e['observed_at'],e['ref'],endpoint=e['endpoint'])
            if not exact_candidate(e['sample'],e['row'],n):counts['non_exact_or_non_whole']+=1;continue
            rows.append(n)
        except (ValueError,KeyError,TypeError,OverflowError):counts['invalid_row']+=1
    result=independent_research(rows,required=REQ,preferred=PREF,budget=1000,today=today,catalog_path=CAT)
    # Derived minimal audit only: no raw title, ID, link, provider price, or key.
    return {'calls':calls,'received_rows':len(capture.get('rows',[])),'rejected':dict(counts),
            'research':result,'catalog_sha256':hashlib.sha256(CAT.read_bytes()).hexdigest(),
            'raw_retained':False,'new_model_calls':0,'verified_live_quote_count':0,'purchase_allowed':False,'formal_acceptance':False}
def live():
    if SLOT.exists() or RUN.exists():raise PermissionError('reservation_already_used')
    tasks=scoped_plan()
    if len(tasks)!=2:raise PermissionError('unexpected_plan')
    write_new(SLOT,{'at':datetime.now(timezone.utc).isoformat(),'plan':tasks,'max_business_attempts':2,'no_retry':True,'free_only':True,'formal_R2_unchanged':True})
    result={'status':'blocked_or_failed','purchase_allowed':False}
    try:
        r=subprocess.run(['D:/SoftWare/DSH/install/DeepSeek Harness.exe','--expose-internals',str(HERE/'joint_live_capture.cjs')],input=json.dumps(tasks),encoding='utf8',capture_output=True,env=dict(os.environ,ELECTRON_RUN_AS_NODE='1'),timeout=60)
        if r.returncode!=0:result['capture_exit']=r.returncode
        capture=json.loads(r.stdout)
        result.update(consume(capture));result['status']='candidate_only' if result['research']['output_count'] else 'no_accepted_candidates'
    except Exception as e:result['error_type']=type(e).__name__
    finally:write_new(RUN,result)
    return result
if __name__=='__main__':
    if sys.argv[1:]==['--live']:
        result=live()
        research=result.get('research',{})
        print(json.dumps({'status':result['status'],'calls':result.get('calls',[]),'received_rows':result.get('received_rows'), 'rejected':result.get('rejected'),'research_count':research.get('output_count'),'models':dict(Counter(x['model_candidate'] for x in research.get('candidates',[]))), 'hard_specs_met':sum(not x['required_unknown'] and not x['required_failed'] for x in research.get('candidates',[])), 'verified_live_quote_count':result.get('verified_live_quote_count'),'purchase_allowed':False,'error_type':result.get('error_type')},ensure_ascii=True))
    else:print(json.dumps(scoped_plan()))
