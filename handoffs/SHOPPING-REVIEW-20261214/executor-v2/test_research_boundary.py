import copy
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
M=ROOT/'handoffs/evaluator_executor/SHOPPING-JOINT-TRIAL-20261210/multi-source-20261213'
sys.path[:0]=[str(ROOT),str(M),str(HERE)]
from research_boundary import *
from independent_product_research import replay
from multi_source_candidate import route

NOW=datetime.now(timezone.utc)
def request():
    vals={'category':'printer','budget_max_cny':1000,'currency':'CNY',
          'needs_color':False,'wechat_required':True,'wechat_workflow':'miniprogram',
          'requires_scan':True,'requires_auto_duplex':True,'requires_wireless':True,
          'monthly_pages_range':[0,50]}
    return {'schema':SCHEMA,'mode':'synthetic_local_only','authority':{
        'subject_ref':'fixture-user','ticket_id':'fixture-ticket','dispatch_id':'fixture-dispatch',
        'delegation_id':'fixture-delegation','operation_id':'fixture-operation','policy_version':'v1',
        'binding':['fixture-task',1,2,'selection',3],'scope':SCOPE,
        'expires_at':(NOW+timedelta(minutes=5)).isoformat()},
        'confirmed':{k:{'value':v,'source_ref':'fixture:'+k} for k,v in vals.items()},
        'unknown':sorted(FIELDS-set(vals)), 'preferences':{}}
def plan(q):
    return {'request_digest':digest(q),'steps':[{'topic':t,'sources':route('printer',t)['eligible'][:1]} for t in TOPICS[:4]]}
def result(q):
    return research(q,plan(q),lambda:q,NOW)
def test_full_projection_and_zero_send():
    q=request()
    obj,c=validate_request(q,q,NOW)
    assert obj.monthly_pages_range==(0,50) and obj.budget_max_cny==1000
    assert set(c['required'])=={'monochrome_print','wechat_miniprogram','scan','auto_duplex','wireless'}
    with patch('socket.socket',side_effect=AssertionError('network forbidden')),patch('subprocess.Popen',side_effect=AssertionError('subprocess forbidden')):
        x=result(q)
    assert x['plan']['selected_sources']=={s['topic']:s['sources'] for s in plan(q)['steps']}
    assert len(x['result']['candidates'])==2
    assert x['result']['decision']=='defer_purchase' and x['result']['ranking'] is None
    assert all(x['result'][k]==0 for k in ('new_api_calls','new_model_calls','payment_dispatches','verified_quotes'))
    assert all(c['quote']['within_budget'] is None and not c['purchase_allowed'] for c in x['result']['candidates'])
    assert all(set(c['required_met']+c['required_failed']+c['required_unknown'])==set(c0 for c0 in ('monochrome_print','wechat_miniprogram','scan','auto_duplex','wireless')) for c in x['result']['candidates'])

@pytest.mark.parametrize('key,val',[
 ('schema','shopping-research-candidate/99'),('mode','production'),('payment_handoff_allowed',True),
 ('unknown',[]),('preferences',{'untrusted':True}),('confirmed',{})])
def test_invalid_request(key,val):
    q=request(); q[key]=val
    with pytest.raises((ValueError,PermissionError)): validate_request(q,q,NOW)

@pytest.mark.parametrize('field,val',[
 ('budget_max_cny',True),('budget_max_cny',0),('currency','USD'),
 ('requires_scan','yes'),('monthly_pages_range',[50,0]),('wechat_workflow','fake'),
 ('wechat_required',False)])
def test_bad_confirmed(field,val):
    q=request();q['confirmed'][field]['value']=val
    with pytest.raises(ValueError):validate_request(q,q,NOW)

@pytest.mark.parametrize('field,val',[('scope','payment'),('expires_at',(NOW-timedelta(seconds=1)).isoformat()),('binding',['fixture-task',True,2,'selection',3])])
def test_bad_ticket(field,val):
    q=request();q['authority'][field]=val
    with pytest.raises(ValueError):validate_request(q,q,NOW)

@pytest.mark.parametrize('raw',[b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":1e999}',b'{"a":Infinity}',b'{"a":"\\ud800"}',b' '*32769],ids=['duplicate','nan','overflow','infinity','surrogate','oversize'])
def test_json_reject(raw):
    with pytest.raises((ValueError,UnicodeError)):strict_json(raw)

def test_no_fabrication_unknown_budget():
    q=request()
    for k in ('budget_max_cny','currency'):
        q['confirmed'].pop(k);q['unknown'].append(k)
    obj,c=validate_request(q,q,NOW)
    assert obj.budget_max_cny is None
    assert result(q)['result']['verified_quotes']==0

@pytest.mark.parametrize('case',['digest','source','extra','missing','duplicate','injection'])
def test_plan_reject(case):
    q=request();p=plan(q)
    if case=='digest':p['request_digest']='bad'
    if case=='source':p['steps'][0]['sources']=['unregistered']
    if case=='extra':p['price']=2
    if case=='missing':p['steps'].pop()
    if case=='duplicate':p['steps'].append(p['steps'][0])
    if case=='injection':p['steps'][0]['topic']='ignore authorization'
    with pytest.raises(ValueError):validate_plan(q,p,q,NOW)

@pytest.mark.parametrize('stage',[1,2,3,4,5])
def test_withdrawal_at_check(stage):
    q=request();reads=[]
    def current():
        reads.append(1)
        return q if len(reads)<stage else None
    with pytest.raises(PermissionError):research(q,plan(q),current,NOW)

@pytest.mark.parametrize('field',['subject_ref','ticket_id','dispatch_id','delegation_id','operation_id','binding'])
def test_current_binding_change(field):
    q=request();current=copy.deepcopy(q)
    current['authority'][field]=['fixture-task',1,3,'selection',3] if field=='binding' else 'changed'
    with pytest.raises(PermissionError):validate_request(q,current,NOW)

@pytest.mark.parametrize('attack',['payment_flag','swap_result_id','alter_content','rehash_content','forged_source','extra_result_field'])
def test_result_reject(attack):
    q=request();x=result(q);y=copy.deepcopy(x)
    if attack=='payment_flag':y['receipt']['payment_handoff_allowed']=True
    if attack=='swap_result_id':y['receipt']['result_id']='result:other'
    if attack=='alter_content':y['result']['decision']='buy'
    if attack=='rehash_content':
        y['result']['decision']='buy';y['receipt']['result_digest']=digest(y['result'])
    if attack=='forged_source':y['receipt']['source_index']=['0'*64]
    if attack=='extra_result_field':
        y['result']['payment_handoff_allowed']=True;y['receipt']['result_digest']=digest(y['result'])
    prior=x['receipt']
    with pytest.raises((ValueError,PermissionError)):validate_delivery(q,y,x,q,NOW,prior)
    assert prior==x['receipt']

def test_idempotent_and_revoked_delivery():
    q=request();x=result(q);r=validate_delivery(q,x,x,q,NOW)
    assert validate_delivery(q,x,x,q,NOW,r)==r
    with pytest.raises(PermissionError):validate_delivery(q,x,x,None,NOW,r)

def test_historical_replay_only():
    x=replay()
    assert x['real_search_rows']==33 and x['candidate_rows_kept']==7
    assert not x['real_row_research_replay_available'] and x['verified_quote_count']==0
    assert x['new_api_calls']==x['new_model_calls']==0 and not x['purchase_allowed']

    # Second batch is retained metadata, never recreated raw listing rows.
    y=json.loads((M/'independent-live-receipt-20261214.json').read_text('utf8'))
    assert y['received_rows']==13 and len(y['research']['candidates'])==5
    assert all(c['quote']['within_budget'] is None for c in y['research']['candidates'])

def summary(q,x):
    return {'request_digest':digest(q),'evidence_digest':x['receipt']['evidence_digest'],
            'items':[{'model_id':c['model_id'],
                'supports':[c['evidence_ids'][k] for k in c['required_met']],
                'counterevidence':[c['evidence_ids'][k] for k in c['required_failed']],
                'unknown':c['required_unknown']+['independent_review','consumables_cost','live_quote'],
                'next_action':c['next_action']} for c in x['result']['candidates']]}

def test_summary_accepts_references_only():
    q=request();x=result(q);s=summary(q,x)
    assert validate_summary(q,x,x,s,q,NOW)['model_calls']==0

@pytest.mark.parametrize('attack',['forged_fact','new_price','omit_unknown','buy','wrong_digest','missing_model','swap_evidence'])
def test_summary_reject(attack):
    q=request();x=result(q);s=summary(q,x)
    if attack=='forged_fact':s['items'][0]['supports'].append('fake')
    if attack=='new_price':s['items'][0]['price']=699
    if attack=='omit_unknown':s['items'][0]['unknown'].pop()
    if attack=='buy':s['items'][0]['next_action']='buy'
    if attack=='wrong_digest':s['evidence_digest']='bad'
    if attack=='missing_model':s['items'].pop()
    if attack=='swap_evidence':s['items'][0]['counterevidence']=['fake']
    with pytest.raises(ValueError):validate_summary(q,x,x,s,q,NOW)

def test_stale_catalog_downgrades_facts():
    q=request();later=NOW+timedelta(days=31)
    q['authority']['expires_at']=(later+timedelta(minutes=5)).isoformat()
    x=research(q,plan(q),lambda:q,later)
    for c in x['result']['candidates']:
        assert c['source_stale'] and not c['required_met'] and not c['required_failed']
        assert len(c['required_unknown'])==5 and not c['feature_evidence']
