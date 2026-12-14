from pathlib import Path
from datetime import datetime,timedelta
from unittest.mock import patch
import json,sys
Z=Path(__file__).resolve().parent
U=Z.parent/'executor-v3'
sys.path.insert(0,str(U))
import test_research_v3 as t
import research_v3 as r
import research_boundary as legacy
def attempt(fn):
    try:fn()
    except (PermissionError,ValueError,KeyError) as e:return 'rejected '+type(e).__name__+' '+str(e)
    return 'accepted'
with patch('socket.socket',side_effect=AssertionError),patch('subprocess.Popen',side_effect=AssertionError):
    x=json.loads((U/'fixture-result.json').read_text('utf8'))
    q=x['request'];now=datetime.fromisoformat(x['clock'])
    b=t.run(q,now)
    print('archive bundle/proposal/validation',x['bundle']==b,x['proposal']==t.summary(q,b),x['validation']==r.validate_summary(q,b,b,x['proposal'],lambda:q,lambda:now))
    print('questions',[v['field'] for v in b['result']['clarifications']])
    later=now+timedelta(seconds=1)
    new=t.run(q,later)
    print('exact cached replay',attempt(lambda:t.deliver(q,b,later,b['receipt'])))
    print('same result',b['result']==new['result'],'same ID',b['receipt']['result_id']==new['receipt']['result_id'],'changed evidence keys',[k for k in b['evidence'] if b['evidence'][k]!=new['evidence'][k]])
    print('recomputed with prior',attempt(lambda:t.deliver(q,new,later,b['receipt'])))
    times=iter([now,now+timedelta(seconds=20),now+timedelta(seconds=2),later,later])
    print('clock +0,+20,+2,+1,+1',attempt(lambda:r.research(q,t.plan(q),lambda:q,lambda:next(times))))
    start=datetime.fromisoformat('2027-01-13T23:59:55+00:00');end=start+timedelta(seconds=10)
    q=t.req(start);a=t.run(q,start)
    print('new expiry',attempt(lambda:t.deliver(q,a,end)))
    print('legacy expiry same trusted artifact',attempt(lambda:legacy.validate_delivery(q,a,a,q,end)))
    print('receipt schema',a['receipt']['schema'])
    q=t.req()
    for k,v in [('budget_scope','device_delivered'),('delivery_region','   ')]:
        q['unknown'].remove(k);q['confirmed'][k]={'value':v,'source_ref':'fixture:'+k}
    print('blank region decision',t.run(q)['result']['decision'],t.run(q)['result']['clarifications'])
    q=t.req()
    for k in ('budget_max_cny','currency','wechat_workflow'):
        del q['confirmed'][k];q['unknown'].append(k)
    print('missing budget and currency',[(c['field'],c['question']) for c in t.run(q)['result']['clarifications']])
    start=datetime.fromisoformat('2027-01-13T23:59:59+00:00')
    q=t.req(start);seq=iter([0,2,3,0,0])
    a=r.research(q,t.plan(q),lambda:q,lambda:start+timedelta(seconds=next(seq)))
    print('cross cutoff then rollback, delivered stale flag',a['evidence']['source_stale'])
