import copy,sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
import pytest
HERE=Path(__file__).resolve().parent
# Explicit isolated test import paths, never host runtime registration.
sys.path.insert(0,str(HERE.parent/'executor-v3'))
import test_research_v3 as old
import research_v5 as r
import research_boundary as legacy
import intent_research_consumer as r8
NOW=old.NOW

class HostFixture:
    """Synthetic callback fixture ONLY; production authority remains existing SA."""
    def __init__(self,now=NOW):
        self.q=old.req(now)
        self.reg=r.registration()
        self.q.update(schema=r.REQUEST,validator_sha256=self.reg['implementation_sha256'])
        self.now=now
        self.high=None
        self.status='new'
        self.bundle=None
        self.claims=0
        self.lookups=0
        self.time_available=True
        self.revoked=False
    def observe(self,key,ts):
        if not self.time_available or self.high is not None and ts<self.high:return False
        self.high=ts
        return True
    def lookup(self,key):
        self.lookups+=1
        state={'identity':list(r.identity(self.q)),'state':self.status}
        if self.bundle is not None:state.update(bundle=self.bundle,receipt=self.bundle['receipt'])
        return state
    def claim(self,key):
        if self.status!='new' or key!=r.identity(self.q):return False
        self.status='pending';self.claims+=1;return True
    def boundary(self,clock=None):
        return r.Boundary(lambda:self.reg,lambda:None if self.revoked else self.q,
                          clock or (lambda:self.now),self.observe,self.lookup,self.claim)
    def proposal(self,b):
        return {'binding':b.round1_binding(self.q),'steps':old.plan(r.project(self.q))['steps']}
    def start(self,b=None):
        b=b or self.boundary();return b.start(self.q,self.proposal(b))
    def commit(self,bundle):
        self.bundle=copy.deepcopy(bundle);self.status='committed'

def test_new_version_and_no_old_validator():
    h=HostFixture();b=h.boundary();x=h.start(b)
    assert x['receipt']['schema']==r.RECEIPT
    assert x['receipt']['request_digest']==r.digest(h.q)
    assert x['plan']['request_digest']==r.digest(h.q)
    with pytest.raises(ValueError):legacy.validate_request(h.q,h.q,NOW)
    with pytest.raises(ValueError):legacy.validate_delivery(r.project(h.q),x,x,r.project(h.q),NOW)
    with pytest.raises(ValueError):r8.research(h.q,[])
    with pytest.raises((PermissionError,ValueError)):b.start(r.project(h.q),h.proposal(b))

@pytest.mark.parametrize('field',['request','receipt','capability','implementation_sha256'])
def test_bad_registry(field):
    h=HostFixture();h.reg[field]='old'
    with pytest.raises(PermissionError):h.start()
    assert h.claims==0

@pytest.mark.parametrize('version',['shopping-research-candidate/1','shopping-research-candidate/2','shopping-research-candidate/99'])
def test_downgrade_or_unknown(version):
    h=HostFixture();h.q['schema']=version
    with pytest.raises(PermissionError):h.start()
    assert h.claims==0

def test_old_receipt_and_forged_pin():
    h=HostFixture();b=h.boundary();x=h.start(b)
    for field,value in [('schema','shopping-research-receipt/2'),('validator_sha256','0'*64)]:
        y=copy.deepcopy(x);y['receipt'][field]=value
        with pytest.raises(ValueError):b.validate_delivery(h.q,y,y)

def test_wrong_model_binding():
    h=HostFixture();b=h.boundary();p=h.proposal(b);p['binding']['validator_sha256']='bad'
    with pytest.raises(ValueError):b.start(h.q,p)
    assert h.claims==0

@pytest.mark.parametrize('seq',[[0,20,2,1,1],[0,2,3,0,0],[0,0,0,0,2,3,0,0,0,0]])
def test_adjacent_and_cross_cutoff_rollback(seq):
    start=datetime(2027,1,13,23,59,59,tzinfo=timezone.utc)
    h=HostFixture(start);it=iter(seq)
    b=h.boundary(lambda:start+timedelta(seconds=next(it,seq[-1])))
    with pytest.raises((ValueError,PermissionError),match='rollback|expired'):h.start(b)

def test_exact_source_cutoff_and_ticket_cutoff():
    start=datetime(2027,1,13,23,59,59,tzinfo=timezone.utc)
    h=HostFixture(start);b=h.boundary();x=h.start(b);h.commit(x)
    h.now=start+timedelta(seconds=1)
    with pytest.raises(ValueError,match='expired'):b.recover(h.q)
    h.now=start+timedelta(minutes=5)
    with pytest.raises(ValueError,match='expired'):b.recover(h.q)

def test_restart_clock_high_water_and_unavailable():
    h=HostFixture();x=h.start();h.commit(x)
    h.now+=timedelta(seconds=10);assert h.boundary().recover(h.q)==x
    h.now-=timedelta(seconds=2)
    with pytest.raises(PermissionError,match='clock'):h.boundary().recover(h.q)
    h.now+=timedelta(seconds=5);h.time_available=False
    with pytest.raises(PermissionError,match='clock'):h.boundary().recover(h.q)

def test_original_recover_no_recompute_or_new_claim():
    h=HostFixture();b=h.boundary();x=h.start(b);h.commit(x);h.now+=timedelta(seconds=1)
    with patch.object(r.v3,'research',side_effect=AssertionError('must not recompute')):
        y=h.boundary().recover(h.q)
        assert y==x and r.digest(y)==r.digest(x)
        with pytest.raises(PermissionError):h.start()
    assert h.claims==1

def test_pending_missing_original_and_revocation():
    h=HostFixture();x=h.start()
    with patch.object(r.v3,'research',side_effect=AssertionError('must not recompute')):
        with pytest.raises(PermissionError):h.boundary().recover(h.q)
        with pytest.raises(PermissionError):h.start()
    h.status='committed'
    with pytest.raises(PermissionError):h.boundary().recover(h.q)
    h.commit(x);h.revoked=True
    with pytest.raises(PermissionError):h.boundary().recover(h.q)
    assert h.claims==1

def test_conflicting_request_or_prior():
    h=HostFixture();b=h.boundary();x=h.start(b);h.commit(x)
    y=copy.deepcopy(x);y['receipt']['result_id']='other'
    with pytest.raises(PermissionError):b.validate_delivery(h.q,y,x,x['receipt'])
    h.q['authority']['operation_id']='another'
    with pytest.raises(ValueError):b.recover(h.q)

@pytest.mark.parametrize('s',['   ','河南\n周口','河南\u200b周口','未知','待定','N/A','---','省市区','中国','河南省鹿邑县12号'])
def test_invalid_region_returns_intent(s):
    h=HostFixture();h.q['unknown'].remove('delivery_region')
    h.q['confirmed']['delivery_region']={'value':s,'source_ref':'fixture:region'}
    with pytest.raises(r.RegionClarification) as e:h.start()
    assert e.value.clarification['target']=='intent' and e.value.clarification['status']=='unknown'
    assert h.claims==0

def test_unknown_region_and_valid_region():
    h=HostFixture();x=h.start()
    assert 'delivery_region' in {c['field'] for c in x['result']['clarifications']}
    h=HostFixture();h.q['unknown'].remove('delivery_region')
    h.q['confirmed']['delivery_region']={'value':'河南省周口市鹿邑县','source_ref':'fixture:region'}
    x=h.start()
    assert 'delivery_region' not in {c['field'] for c in x['result']['clarifications']}

def test_summary_binding_and_zero_send():
    h=HostFixture();b=h.boundary()
    with patch('socket.socket',side_effect=AssertionError('network')),patch('subprocess.Popen',side_effect=AssertionError('process')):
        x=h.start(b);h.commit(x)
        p=old.summary(r.project(h.q),b.unwrap(h.q,x,r.project(h.q)))
        p['binding']=b.round2_binding(h.q,x)
        assert b.validate_summary(h.q,x,x,p)['model_calls']==0
        p['binding']['validator_sha256']='bad'
        with pytest.raises(ValueError):b.validate_summary(h.q,x,x,p)
    assert x['result']['new_model_calls']==x['result']['new_api_calls']==x['result']['payment_dispatches']==0

def test_registry_changes_mid_operation():
    h=HostFixture();calls=0
    def clock():
        nonlocal calls
        calls+=1
        if calls==4:h.reg={'request':'old'}
        return h.now
    with pytest.raises(PermissionError):h.start(h.boundary(clock))

def test_revoked_during_recovery():
    h=HostFixture();x=h.start();h.commit(x);b=h.boundary()
    original=h.lookup
    def lookup(key):
        result=original(key);h.revoked=True;return result
    b.lookup=lookup
    with pytest.raises(PermissionError):b.recover(h.q)

def test_invalid_region_revoked_is_not_clarification():
    h=HostFixture();h.q['unknown'].remove('delivery_region')
    h.q['confirmed']['delivery_region']={'value':'   ','source_ref':'fixture:region'}
    h.revoked=True
    with pytest.raises(PermissionError):h.start()
    assert h.claims==0

def test_invalid_region_expired_is_not_clarification():
    h=HostFixture();h.q['unknown'].remove('delivery_region')
    h.q['confirmed']['delivery_region']={'value':'   ','source_ref':'fixture:region'}
    h.now+=timedelta(minutes=5)
    with pytest.raises(ValueError,match='expired'):h.start()
    assert h.claims==0

def test_invalid_region_only_returns_opaque_source_ref():
    h=HostFixture();h.q['unknown'].remove('delivery_region')
    h.q['confirmed']['delivery_region']={'value':'未知地区','source_ref':'fixture:region'}
    with pytest.raises(r.RegionClarification) as e:h.start()
    assert e.value.clarification['source_ref']=='fixture:region'
    assert '未知地区' not in str(e.value.clarification)

def blank_host():
    h=HostFixture();h.q['unknown'].remove('delivery_region')
    h.q['confirmed']['delivery_region']={'value':'   ','source_ref':'fixture:region'}
    return h

@pytest.mark.parametrize('fault',['mode','source','extra','coverage','preference','category','wrong_region_entry','bad_region_source'])
def test_blank_plus_other_error_never_clarifies(fault):
    h=blank_host()
    if fault=='mode':h.q['mode']='wrong'
    if fault=='source':h.q['confirmed']['category']['source_ref']='bad source'
    if fault=='extra':h.q['confirmed']['extra']={'value':'bad','source_ref':'fixture:x'}
    if fault=='coverage':h.q['unknown'].append('delivery_region')
    if fault=='preference':h.q['preferences']['wireless']='yes'
    if fault=='category':h.q['confirmed']['category']['value']='wrong'
    if fault=='wrong_region_entry':h.q['confirmed']['delivery_region']['extra']=1
    if fault=='bad_region_source':h.q['confirmed']['delivery_region']['source_ref']='bad source'
    with pytest.raises((ValueError,PermissionError)) as e:h.start()
    assert not isinstance(e.value,r.RegionClarification)
    assert h.claims==0

@pytest.mark.parametrize('fault',['revoke_first','revoke_second','registry_first','registry_second','expires_second','rollback_second'])
def test_blank_rechecks_after_time_observation(fault):
    h=blank_host();b=h.boundary();n=0
    def observe(key,ts):
        nonlocal n
        n+=1
        if fault=='revoke_first' and n==1 or fault=='revoke_second' and n==2:h.revoked=True
        if fault=='registry_first' and n==1 or fault=='registry_second' and n==2:h.reg={'request':'old'}
        if fault=='expires_second' and n==1:h.now+=timedelta(minutes=5)
        if fault=='rollback_second' and n==1:h.now-=timedelta(seconds=1)
        return h.observe(key,ts)
    b.observe=observe
    with pytest.raises((ValueError,PermissionError)) as e:h.start(b)
    assert not isinstance(e.value,r.RegionClarification)
    assert h.claims==0

def test_valid_blank_single_minimal_clarification():
    h=blank_host()
    with pytest.raises(r.RegionClarification) as e:h.start()
    assert set(e.value.clarification)=={'field','target','status','source_ref','question'}
    assert e.value.clarification['source_ref']=='fixture:region'
    assert h.claims==0

@pytest.mark.parametrize('fault',[True,1.0,'1','missing','extra'])
def test_round1_exact_integer_and_keys(fault):
    h=HostFixture();b=h.boundary();p=h.proposal(b)
    if fault=='missing':del p['binding']['round']
    elif fault=='extra':p['binding']['extra']=1
    else:p['binding']['round']=fault
    with pytest.raises(ValueError):b.start(h.q,p)
    assert h.claims==0

@pytest.mark.parametrize('fault',[True,2.0,'2','missing','extra'])
def test_round2_exact_integer_and_keys(fault):
    h=HostFixture();b=h.boundary();x=h.start(b);h.commit(x)
    p=old.summary(r.project(h.q),b.unwrap(h.q,x,r.project(h.q)))
    p['binding']=b.round2_binding(h.q,x)
    if fault=='missing':del p['binding']['round']
    elif fault=='extra':p['binding']['extra']=1
    else:p['binding']['round']=fault
    with patch.object(r.v3,'validate_summary',side_effect=AssertionError('invalid binding must not reach summary')):
        with pytest.raises(ValueError):b.validate_summary(h.q,x,x,p)
    assert h.claims==1

def test_old_pin_rejected_even_when_same_schema():
    h=HostFixture()
    h.q['validator_sha256']='572bba2e4a105bfcc60642aef102d794a713f0523b5a62b425e4897a75bbca5d'
    with pytest.raises(PermissionError):h.start()
    assert h.claims==0
