from pathlib import Path
import json,sys,copy
from datetime import datetime,timedelta
from unittest.mock import patch
B=Path(__file__).resolve().parent
V=B.parent/'executor-v2'
sys.path.insert(0,str(V))
import test_research_boundary as t
import research_boundary as rb
x=json.loads((V/'offline-fixture-result.json').read_text('utf8'))
q=x['request']
now=datetime.fromisoformat(q['authority']['expires_at'])-timedelta(minutes=5)
def run(q,when=now):
    return rb.research(q,t.plan(q),lambda:q,when)
def outcome(fn):
    try:fn()
    except (ValueError,PermissionError) as e:return 'rejected '+str(e)
    return 'accepted'
with patch('socket.socket',side_effect=AssertionError),patch('subprocess.Popen',side_effect=AssertionError):
    a=run(q)
    print('archived bundle',a==x['bundle'],'summary',rb.validate_summary(q,a,a,x['summary_proposal'],q,now)==x['summary_validation'])
    for key in ('flag','id','revoked','expired'):
        y=copy.deepcopy(a)
        if key=='flag':y['receipt']['payment_handoff_allowed']=True
        if key=='id':y['receipt']['result_id']='other'
        print(key,outcome(lambda:rb.validate_delivery(q,y,a,None if key=='revoked' else q,now+timedelta(minutes=5) if key=='expired' else now)))
    p=t.plan(q);p['steps'][0]['sources']=['haojingke']
    alt=rb.research(q,p,lambda:q,now)
    print('alternate plan',a['plan']!=alt['plan'],'result changed',a['result']!=alt['result'],'same ID',a['receipt']['result_id']==alt['receipt']['result_id'])
    print('prior conflict',outcome(lambda:rb.validate_delivery(q,alt,alt,q,now,a['receipt'])))
    print('summary from first plan on alternate',outcome(lambda:rb.validate_summary(q,alt,alt,x['summary_proposal'],q,now)))
    u=copy.deepcopy(q)
    del u['confirmed']['wechat_workflow'];u['unknown'].append('wechat_workflow')
    z=run(u)
    print('unresolved workflow',rb.validate_request(u,u,now)[1].get('questions'),[(c['required_unknown'],c['next_action']) for c in z['result']['candidates']])
    u=copy.deepcopy(q)
    del u['confirmed']['requires_wireless'];u['unknown'].append('requires_wireless');u['preferences']={'wireless':True}
    print('preferences missing evidence',[(c['model_id'],set(c['preferred_met']+c['preferred_failed'])-set(c['evidence_ids'])) for c in run(u)['result']['candidates']])
    # 10 seconds across midnight at the 30-day cutoff, within one five-minute ticket
    start=datetime.fromisoformat('2027-01-13T23:59:55+00:00');end=start+timedelta(seconds=10)
    u=copy.deepcopy(q);u['authority']['expires_at']=(start+timedelta(minutes=5)).isoformat()
    old=run(u,start);new=run(u,end)
    print('day31 fresh computation stale',new['result']['candidates'][0]['source_stale'],'old stale',old['result']['candidates'][0]['source_stale'],'old delivery',outcome(lambda:rb.validate_delivery(u,old,old,u,end)))
    # At the byte boundary, change only the second read, never the real catalog.
    pure=Path.read_bytes
    with patch.object(Path,'read_bytes',lambda self: pure(self)+b' ' if self==rb.CAT else pure(self)):
        alt=run(q)
    print('split catalog read same result',a['result']==alt['result'],'different source hash',a['receipt']['source_index']!=alt['receipt']['source_index'])
