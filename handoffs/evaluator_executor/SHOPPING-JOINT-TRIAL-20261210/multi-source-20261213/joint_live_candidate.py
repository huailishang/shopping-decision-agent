"""One-shot, read-only integration candidate using existing provider route and normalization."""
import os,sys,json,subprocess,hashlib,re
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
from itertools import combinations
from multi_source_candidate import HERE,ROOT,route,normalized,match,assess_quote
SAMPLES={'brother':('HL-L1238W',r'兄弟|brother'),'hp':('M232dw',r'惠普|(?<![a-z])hp(?![a-z])')}
RUN=HERE/'joint-live-receipt-20261214.json'
SLOT=HERE/'joint-live-reservation-20261214.json'
def now():return datetime.now(timezone.utc).isoformat()
def write_new(p,d):
    with p.open('x',encoding='utf8') as f:
        json.dump(d,f,ensure_ascii=True,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno())
def plan():
    eligible=route('printer','printer_discovery')['eligible']
    return [{'source':source,'sample':sample} for sample in SAMPLES for source in eligible if source in ('haojingke','yuantoutao')]
def exact_candidate(sample,row,n):
    model,brand=SAMPLES[sample]
    t=row.get('goods_name',row.get('title',''))
    return (isinstance(t,str) and re.search(brand,t,re.I) is not None
            and re.search(r'(?<![A-Za-z0-9_-])'+re.escape(model)+r'(?![A-Za-z0-9_-])',t,re.I) is not None
            and n['kind']!='accessory' and '打印机' in t and not n['variant_ambiguous']
            and n['model_tokens']==[model.upper()])
def summarize(capture):
    rows=[];rejected=Counter()
    for e in capture.get('rows',[]):
        try:
            if e['sample'] not in SAMPLES or {'source':e['source'],'sample':e['sample']} not in plan():raise ValueError('scope')
            n=normalized(e['source'],e['row'],e['observed_at'],e['ref'],endpoint=e['endpoint'])
            n['sample']=e['sample'];n['exact_candidate']=exact_candidate(e['sample'],e['row'],n);rows.append(n)
        except (ValueError,TypeError,KeyError,OverflowError):rejected['normalization_rejected']+=1
    summaries=[]
    for t in plan():
        a=[x for x in rows if x['source']==t['source'] and x['sample']==t['sample']]
        summaries.append({**t,'normalized':len(a),'exact_whole_candidate':sum(x['exact_candidate'] for x in a),'accessory':sum(x['kind']=='accessory' for x in a),'ambiguous_variant':sum(x['variant_ambiguous'] for x in a),'platform_item_claims':sum(bool(x['platform_item_id_claim']) for x in a),'price_hints':sum(bool(x['price_hints']) for x in a),'platforms':sorted({x['platform'] for x in a if x['platform']})})
    pair_counts=Counter();pair_refs=[]
    for a,b in combinations(rows,2):
        if a['source']==b['source'] or a['sample']!=b['sample'] or not a['exact_candidate'] or not b['exact_candidate']:continue
        m=match(a,b);pair_counts[m['status']]+=1
        if m['status']=='same_item_candidate_only':
            pair_refs.append({'sample':a['sample'],'platform':a['platform'],'refs':[a['source_ref'],b['source_ref']],'status':m['status'],'sale_sku_verified':False})
    history=[]
    for sample in SAMPLES:
        p=ROOT/'reports'/('haina_mcp_probe_20261114_'+sample+'_param.json')
        d=json.loads(p.read_text(encoding='utf8'))
        history.append({'sample':sample,'observed_at':d['observed_at'],'http':d['rpc_http'],'business_code':d['business_code'],'exact_requested_model':SAMPLES[sample][0].lower() in str(d.get('input_query','')).lower(),'receipt_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'historical_only':True})
    return {'calls':capture.get('calls',[]),'capture_error':capture.get('error'),'summaries':summaries,'rejected':dict(rejected),'pair_counts':dict(pair_counts),'same_item_candidate_refs':pair_refs,'haina_parameter_history':history,'verified_sale_sku_count':0,'quote':assess_quote(None,model_id='unknown',delivery_region=None,budget_scope='unknown',budget_max_cny=1000),'purchase_allowed':False,'new_model_calls':0,'formal_acceptance':False,'production_enabled':False,'raw_retained':False}
def live():
    if SLOT.exists() or RUN.exists():raise PermissionError('reservation_already_used')
    tasks=plan()
    write_new(SLOT,{'at':now(),'plan':tasks,'max_business_attempts':4,'no_retry':True,'free_only':True,'formal_R2_unchanged':True,'new_haina_calls':0,'new_model_calls':0})
    result={'at':now(),'status':'blocked_or_failed','purchase_allowed':False}
    try:
        r=subprocess.run(['D:/SoftWare/DSH/install/DeepSeek Harness.exe','--expose-internals',str(HERE/'joint_live_capture.cjs')],input=json.dumps(tasks),encoding='utf8',capture_output=True,env=dict(os.environ,ELECTRON_RUN_AS_NODE='1'),timeout=150)
        if r.returncode!=0:result['capture_exit']=r.returncode
        capture=json.loads(r.stdout)
        result.update(summarize(capture));result['status']='candidate_only' if result['calls'] else 'blocked_or_failed'
    except Exception as e:result['error_type']=type(e).__name__
    finally:write_new(RUN,result)
    return result
if __name__=='__main__':
    if sys.argv[1:]==['--live']:print(json.dumps(live(),ensure_ascii=True))
    else:print(json.dumps(plan(),ensure_ascii=True))
