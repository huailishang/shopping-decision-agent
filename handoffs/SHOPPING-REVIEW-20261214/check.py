from pathlib import Path
import hashlib,json,re,sys,subprocess,os
O=Path(__file__).resolve().parent
R=O.parents[1]
I=R.parent/'intent-demand-lab'
H=R.parent/'personal-agent-hub'
D=R/'handoffs/evaluator_executor/SHOPPING-JOINT-TRIAL-20261210'
M=D/'multi-source-20261213'
S=D/'structured-api-20261212'
N=H/'handoffs/evaluator_executor/P0-PERSONAL-JOINT-01/review-n03-20261214'
T=I/'handoffs/INTENT-R9-USER-VALUE-20261208'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(ok,label):
    if not ok:raise SystemExit('FAIL '+str(label))
def verify(base,items,label):
    bad=[k for k,v in items.items() if not (base/k).is_file() or sha(base/k)!=v]
    print(label,len(items)-len(bad),'/',len(items),bad)
    check(not bad,label)
def audit():
    c=M/'INTENT_RESEARCH_CANDIDATE_20261214.json'
    check(sha(c)=='79a717415c66583fb5e0b78d9f49b849591324ae5511b409dc6a261ffb7a33b6','candidate')
    x=read(c)
    verify(R,x['files']|x['upstream_readonly'],'shopping+intent')
    n=N/'FREEZE.json'
    check(sha(n)=='f80c9a107d1bd83df79ceee07c8ff01431d0e38725d1d64ad9fa0f2090ed1ed4','N04')
    y=read(n)
    verify(H,{f['path']:f['sha256'] for f in y['files']},'N04')
    verify(H,y['shopping_observation_only'],'observe')
    for name in ('BASELINE','CANDIDATE'):
        verify(I,{k:v for v,k in (line.split(None,1) for line in (T/(name+'.sha256')).read_text('utf-8-sig').splitlines() if line.strip())},name)
    hashes=set()
    for name,num,rows in [('joint',4,33),('independent',2,13)]:
        p=read(M/(name+'-live-reservation-20261214.json'))
        z=read(M/(name+'-live-receipt-20261214.json'))
        calls=z['calls']
        check(p['max_business_attempts']==len(calls)==num and p['free_only'] and p['no_retry'] and len(p['plan'])==num,name)
        check(not z['raw_retained'] and not z['purchase_allowed'] and not z['formal_acceptance'] and z['new_model_calls']==0,name)
        for a,b in zip(p['plan'],calls):
            h=b['response_sha256']
            check(h not in hashes and re.fullmatch('[a-f0-9]{64}',h) and a=={k:b[k] for k in ('source','sample')} and b['business_attempted'] and b['http']==200 and b['status']=='candidate_rows' and b['at']>=p['at'],name)
            if b['source']=='haojingke':check(b['business_code']==200,name)
            hashes.add(h)
        check(sum(a['rows'] for a in calls)==rows,name)
        if name=='joint':
            check([(a['source'],a['sample'],a['rows']) for a in calls]==[(a['source'],a['sample'],a['normalized']) for a in z['summaries']] and sum(a['exact_whole_candidate'] for a in z['summaries'])==7 and z['verified_sale_sku_count']==0,name)
            for a in z['haina_parameter_history']:
                f=R/'reports'/('haina_mcp_probe_20261114_'+a['sample']+'_param.json')
                b=read(f)
                check(sha(f)==a['receipt_sha256'] and a['observed_at']==b['observed_at'] and b['rpc_http']==200 and b['business_code']==0 and a['historical_only'],f)
        else:
            items=z['research']['candidates']
            check(sha(M/'manufacturer_candidate_20261214.json')==z['catalog_sha256'] and z['received_rows']==rows==sum(z['rejected'].values())+len(items) and z['verified_live_quote_count']==0,name)
            check(sorted(a['model_candidate'] for a in items)==['HL-L1238W']*3+['M232DW']*2 and len({a['source_ref'] for a in items})==5 and all(a['quote']['status'].startswith('unverified') for a in items),name)
        print(name,num,rows,'metadata only')
    z=read(S/'live-continuation.json')
    check(len(z['calls'])==z['business_attempts']==2 and all(a['http']==200 for a in z['calls']) and not z['decision']['recommendation_allowed'] and z['decision']['native_sku_candidate_count']==0,'structured')
    print('structured',z['decision']['eligible_research_sale_candidates'])
if __name__=='__main__':
    if (O/'FREEZE.json').exists():
        lock=read(O/'FREEZE.json')
        verify(R,lock['files'],'review')
        for root in [R,I,H]:
            check(subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==lock['heads'][root.name],root.name)
    audit()
    logs=[json.loads(l) for l in (D/'native-business-results.jsonl').read_text('utf-8-sig').splitlines()]
    check([a['aggregate_reserved'] for a in logs]==[8,9,10,11] and [a['exit'] for a in logs]==[1,0,1,1] and all(a['hook_count']==1 and a['gate_claimed'] and a['cleanup_verified'] and not a['tool_calls'] for a in logs),'DSH')
    print('historical native tokens',[a['usage'][0]['totalTokens'] for a in logs])
    if sys.argv[1:]==['--offline']:
        env={**os.environ,'PYTHONPATH':str(R),'PYTHONDONTWRITEBYTECODE':'1','PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1'}
        def run(*args):
            return subprocess.check_output([sys.executable,'-B',*args],env=env,cwd=R,timeout=90)
        paths=sorted(M.glob('test_*.py'))+sorted(S.glob('test_*.py'))+[R/'tests/test_product_compare_p0.py']
        check(len(paths)==8,'suite files')
        output=run('-m','pytest','-p','no:cacheprovider','-q','-vv',*paths).decode('utf8')
        def ids(log):return sorted(l.split(' PASSED')[0].replace(chr(92),'/') for l in log.splitlines() if ' PASSED [' in l)
        check(len(ids(output))==127 and ids(output)==ids((O/'tests.txt').read_text('utf-8-sig')),'suite')
        check(json.loads(run(M/'intent_research_joint_fixture.py'))==read(M/'intent-research-joint-receipt-20261214.json'),'fixture')
        print('127 passed, fixture JSON equal')
        print(run(O/'probe.py').decode('ascii').strip())
    print('Evidence check only. Formal admission BLOCKED.')
