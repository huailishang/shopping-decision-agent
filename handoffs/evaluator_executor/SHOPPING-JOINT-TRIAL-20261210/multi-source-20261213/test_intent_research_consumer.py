import pytest,json,subprocess,sys
from pathlib import Path
from intent_research_consumer import request,proposal,research,TOPICS
B=['fixture',1,2,'selection',3]
C={'category':'printer','needs_color':False,'wechat_required':True,'wechat_workflow':'miniprogram'}
def test_confirmed_constraints():
    r=request(B,C,1000)
    assert r['required']=={'monochrome_print':True,'wechat_miniprogram':True}
    assert r['budget_max_cny']==1000
def test_missing_workflow_kept_unknown():
    r=request(B,{**C,'wechat_workflow':'unknown'},1000)
    assert r['required']['wechat_workflow_unconfirmed']
    assert 'wechat_miniprogram' not in r['required']
def test_non_requirement_not_exclusion():
    assert 'scan' not in request(B,{**C,'requires_scan':False},1000)['required']
@pytest.mark.parametrize('confirmed,budget',[(dict(C,category='phone'),1000),(dict(C,budget_max_cny=900),1000),(dict(C,needs_color='false'),1000),(dict(C,wechat_workflow='invented'),1000),(C,True),(C,0)])
def test_bad_constraints(confirmed,budget):
    with pytest.raises(ValueError):request(B,confirmed,budget)
@pytest.mark.parametrize('binding',[None,[],['fixture',True,2,'selection',3],['fixture',1,2,'selection',0]])
def test_bad_binding(binding):
    with pytest.raises(ValueError):request(binding,C,1000)
@pytest.mark.parametrize('topics',[[],['printer_discovery'],list(TOPICS)+['payment'],list(TOPICS)+['price_hint'],[{'topic':'model_specs'}],list(TOPICS)+['https://evil.test']])
def test_invalid_model_plan(topics):
    with pytest.raises(ValueError):proposal(request(B,C,1000),topics)
def test_plan_and_quote():
    r=research(request(B,C,1000),list(TOPICS))
    assert not r['plan']['execution_allowed'] and not r['purchase_allowed'] and not r['payment_handoff_allowed']
    assert r['plan']['routes']['model_specs']==['haina']
    assert r['plan']['routes']['independent_comparison']==[]
    assert r['verified_quotes']==0 and len(r['research_candidates'])==2
    assert all(x['quote']['within_budget'] is None for x in r['research_candidates'])
def test_order_is_only_proposal():
    r=request(B,C,1000)
    p=proposal(r,list(reversed(TOPICS)))
    assert p['topics']==list(reversed(TOPICS)) and not p['execution_allowed'] and p['model_calls']==0
def test_actual_upstream_joint():
    f=Path(__file__).with_name('intent_research_joint_fixture.py')
    p=subprocess.run([sys.executable,'-B','-X','utf8',str(f)],capture_output=True,text=True,encoding='utf8',timeout=30,check=True)
    d=json.loads(p.stdout)
    assert d['status']=='LOCAL_SYNTHETIC_CONSUMER_PASS'
    assert all(d[k] for k in ('before_selection_denied','wrong_scope_denied','duplicate_receipt_idempotent','conflict_denied','withdrawal_and_late_result_denied'))
    assert d['new_model_calls']==0 and d['new_api_calls']==0 and not d['formal_acceptance'] and not d['payment_handoff_allowed']


def test_model_source_selection_and_binding():
    from intent_research_consumer import validate_model_plan,digest
    r=request(B,C,1000)
    p=proposal(r,list(TOPICS))
    steps=[{'topic':t,'sources':p['routes'][t][:1]} for t in TOPICS]
    good={'request_digest':digest(r),'steps':steps}
    assert validate_model_plan(r,good)['selected_sources']['model_specs']==['haina']
    with pytest.raises(ValueError):validate_model_plan(r,{**good,'request_digest':'0'*64})
    with pytest.raises(ValueError):validate_model_plan(r,{**good,'steps':[{**x,'sources':['onebound']} if x['topic']=='model_specs' else x for x in steps]})
    with pytest.raises(ValueError):validate_model_plan(r,{**good,'payment_allowed':True})

def test_cost_and_review_unknown():
    out=research(request(B,C,1000),list(TOPICS))
    assert all(x['independent_review_status']=='not_verified' and x['cost_status'].startswith('unknown') for x in out['research_candidates'])
    assert len(next(x for x in out['research_candidates'] if x['model_id']=='HL-L1238W')['consumables_reference'])==2
