import copy,json,sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
import pytest
HERE=Path(__file__).resolve().parent
V=HERE.parent/'executor-v2'
sys.path.insert(0,str(V))
import test_research_boundary as old
import research_v3 as r
NOW=datetime(2026,12,14,9,10,tzinfo=timezone.utc)

def req(now=NOW):
    q=old.request()
    q['authority']['expires_at']=(now+timedelta(minutes=5)).isoformat()
    return q

def plan(q,source=None):
    p=old.plan(q)
    if source:p['steps'][0]['sources']=[source]
    return {'binding':r.round1_binding(q),'steps':p['steps']}

def run(q,now=NOW,source=None):
    return r.research(q,plan(q,source),lambda:q,lambda:now)

def summary(q,b):
    items=[]
    for c in b['result']['candidates']:
        g={'supports':c['required_met'],'counterevidence':c['required_failed'],
           'preference_supports':c['preferred_met'],'preference_counterevidence':c['preferred_failed']}
        items.append({'model_id':c['model_id'],**{k:[c['evidence_ids'][f] for f in fs] for k,fs in g.items()},
            'unknown':sorted(set(c['required_unknown']+c['preferred_unknown']+['independent_review','consumables_cost','live_quote'])),
            'next_action':c['next_action']})
    return {'binding':r.round2_binding(q,b),'items':items}

def deliver(q,b,now,prior=None,current=True):
    return r.validate_delivery(q,b,b,lambda:q if current else None,lambda:now,prior)

def test_single_pinned_read():
    q=req()
    pure=Path.read_bytes; reads=[]
    def read(p):
        if p==r.CAT:
            reads.append(p)
            if len(reads)>1:return pure(p)+b' '
        return pure(p)
    with patch.object(Path,'read_bytes',read):
        b=run(q)
    assert len(reads)==1 and b['evidence']['sha256']==r.CAT_SHA

def test_changed_catalog_rejected_before_parse():
    q=req();pure=Path.read_bytes
    with patch.object(Path,'read_bytes',lambda p:pure(p)+b' ' if p==r.CAT else pure(p)),patch.object(r,'load_official_catalog',side_effect=AssertionError('must not parse')):
        with pytest.raises(ValueError,match='catalog hash'):run(q)

def test_midnight_expiry_and_recompute():
    start=datetime(2027,1,13,23,59,55,tzinfo=timezone.utc)
    end=start+timedelta(seconds=10);q=req(start)
    b=run(q,start); assert not b['evidence']['source_stale']
    with pytest.raises(ValueError,match='expired'):deliver(q,b,end)
    fresh=run(q,end)
    assert fresh['evidence']['source_stale']
    assert all(not c['facts'] and not c['evidence_ids'] and c['required_unknown'] for c in fresh['result']['candidates'])
    deliver(q,fresh,end)

def test_cross_midnight_during_research_blocks_delivery():
    start=datetime(2027,1,13,23,59,55,tzinfo=timezone.utc)
    q=req(start);clocks=iter([start]*4+[start+timedelta(seconds=10)])
    with pytest.raises(ValueError,match='expired'):r.research(q,plan(q),lambda:q,lambda:next(clocks))

def test_ticket_expiry_within_operation():
    q=req();clocks=iter([NOW]*4+[NOW+timedelta(minutes=5)])
    with pytest.raises(ValueError,match='expired'):r.research(q,plan(q),lambda:q,lambda:next(clocks))

@pytest.mark.parametrize('point',range(1,6))
def test_revocation_at_each_read(point):
    q=req();n=0
    def read():
        nonlocal n
        n+=1
        return q if n<point else None
    with pytest.raises(PermissionError):r.research(q,plan(q),read,lambda:NOW)

def test_delivery_revocation_and_replay():
    q=req();b=run(q);receipt=deliver(q,b,NOW)
    assert deliver(q,b,NOW,receipt)==receipt
    with pytest.raises(PermissionError):deliver(q,b,NOW,receipt,False)

def test_clock_rollback_rejected():
    q=req();b=run(q)
    with pytest.raises(ValueError,match='time binding'):deliver(q,b,NOW-timedelta(seconds=1))

def test_alternate_plan_blocks_old_summary():
    q=req();a=run(q);b=run(q,source='haojingke');s=summary(q,a)
    assert a['receipt']['evidence_digest']==b['receipt']['evidence_digest']
    assert a['receipt']['plan_digest']!=b['receipt']['plan_digest']
    with pytest.raises(ValueError,match='round2 binding'):r.validate_summary(q,b,b,s,lambda:q,lambda:NOW)
    assert r.validate_summary(q,a,a,s,lambda:q,lambda:NOW)==r.validate_summary(q,a,a,s,lambda:q,lambda:NOW)
    with pytest.raises(PermissionError):deliver(q,b,NOW,a['receipt'])

@pytest.mark.parametrize('field',['round','authority_digest','request_digest','plan_digest','evidence_digest','result_digest','result_id'])
def test_round2_binding_tamper(field):
    q=req();b=run(q);s=summary(q,b);s['binding'][field]='bad'
    with pytest.raises(ValueError,match='round2 binding'):r.validate_summary(q,b,b,s,lambda:q,lambda:NOW)

@pytest.mark.parametrize('field',['round','authority_digest','request_digest'])
def test_round1_binding_tamper(field):
    q=req();p=plan(q);p['binding'][field]='bad'
    with pytest.raises(ValueError,match='round1 binding'):r.research(q,p,lambda:q,lambda:NOW)

def test_clarification_preserved():
    q=req();q['confirmed'].pop('wechat_workflow');q['unknown'].append('wechat_workflow')
    b=run(q)
    a=b['result'];assert a['decision']=='clarify_intent'
    assert {x['field'] for x in a['clarifications']}=={'wechat_workflow','budget_scope','delivery_region'}
    assert all(x['target']=='intent' and x['source_ref'] for x in a['clarifications'])
    assert all('wechat_workflow_unconfirmed' in c['required_unknown'] for c in a['candidates'])
    assert any(c['next_action']=='clarify_intent' for c in a['candidates'])
    assert not a['purchase_allowed']

@pytest.mark.parametrize('wanted',[True,False])
def test_preference_match_and_counterevidence(wanted):
    q=req();q['confirmed'].pop('requires_wireless');q['unknown'].append('requires_wireless')
    q['preferences']={'wireless':wanted}
    b=run(q)
    for c in b['result']['candidates']:
        assert 'wireless' in c['preferred_met' if wanted else 'preferred_failed']
        assert c['facts']['wireless']['value'] is True and c['facts']['wireless']['source_url']
        assert c['evidence_ids']['wireless']
    s=summary(q,b);r.validate_summary(q,b,b,s,lambda:q,lambda:NOW)
    s['items'][0]['preference_supports' if wanted else 'preference_counterevidence']=[]
    with pytest.raises(ValueError):r.validate_summary(q,b,b,s,lambda:q,lambda:NOW)

def test_zero_send_and_no_purchase():
    q=req()
    with patch('socket.socket',side_effect=AssertionError('network')),patch('subprocess.Popen',side_effect=AssertionError('process')):
        b=run(q);r.validate_summary(q,b,b,summary(q,b),lambda:q,lambda:NOW)
    a=b['result'];assert a['new_api_calls']==a['new_model_calls']==a['payment_dispatches']==a['verified_quotes']==0
    assert a['ranking'] is None and not a['purchase_allowed']
    assert all(c['quote']['within_budget'] is None and c['independent_review']=='unknown' and c['consumables_cost']=='unknown' for c in a['candidates'])

def test_second_round_rechecks_current():
    q=req();b=run(q);states=iter([q,None])
    with pytest.raises(PermissionError):r.validate_summary(q,b,b,summary(q,b),lambda:next(states),lambda:NOW)
