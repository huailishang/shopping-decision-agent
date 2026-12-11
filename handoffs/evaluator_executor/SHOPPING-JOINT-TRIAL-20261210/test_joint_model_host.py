"""Offline tests. Fixture facts are never real provider evidence."""
import json,unittest,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
from unittest.mock import patch
from joint_first_request_preflight import build
from native_business_provider import request_hash,approval_for
import joint_model_host as host

class HostGate(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.req=build('1'*32)
        self.digest=request_hash(self.req)
        def put(name,v):
            (self.root/name).write_text(json.dumps(v),encoding='utf8')
        put('first-live-request-pending.json',dict(session_task=self.req['task_id'],request_digest=self.digest))
        put('OWNER_AUTHORIZATION.json',{'fixture':True})
        self.facts=self.root/'model-provider-facts.json'
        self.patches=[patch.object(host,'HERE',self.root),patch.object(host,'FACTS',self.facts),
                      patch.object(host,'require',return_value=8),
                      patch.object(host,'read_limits',return_value=({'personal_data_transfer':False},''))]
        for p in self.patches:p.start();self.addCleanup(p.stop)
        refs={}
        for k in ('terms','metering','settlement','free_route'):
            f=self.root/(k+'.fixture')
            f.write_text('synthetic fixture only:'+k,encoding='utf8')
            refs[k]={'path':f.name,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
        self.record=dict(task=host.TASK,provider=host.PROVIDER,model=host.MODEL,
            endpoint=host.ENDPOINT,scope='synthetic_developer_test',free_only=True,
            paid_fallback=False,raw_retention=False,previous_settlement_verified=True,
            max_units_per_request=2,observed_at=datetime.now(timezone.utc).isoformat(),evidence=refs)
    def put(self):self.facts.write_text(json.dumps(self.record),encoding='utf8')
    def test_missing_facts_blocks(self):
        with self.assertRaisesRegex(PermissionError,'joint_provider_facts_missing'):
            host.derive(self.req,self.digest)
    def test_derives_deterministic_receipt_from_fixture(self):
        self.put()
        a=host.derive(self.req,self.digest)
        self.assertEqual(a,host.derive(self.req,self.digest))
        self.assertTrue(a['automatic_host_binding'])
        self.assertEqual(a['executor_cap'],8)
        self.assertFalse(a['paid_allowed'])
    def test_modified_request_rejected(self):
        self.put()
        changed=dict(self.req,text='另一条未授权请求')
        with self.assertRaisesRegex(PermissionError,'joint_synthetic_snapshot_not_bound'):
            host.derive(changed,request_hash(changed))
    def test_evidence_modified_rejected(self):
        self.put()
        (self.root/'terms.fixture').write_text('changed',encoding='utf8')
        with self.assertRaisesRegex(PermissionError,'joint_provider_evidence_invalid:terms'):
            host.derive(self.req,self.digest)
    def test_unknown_settlement_blocks(self):
        self.record['previous_settlement_verified']=False
        self.put()
        with self.assertRaisesRegex(PermissionError,'joint_provider_facts_invalid'):
            host.derive(self.req,self.digest)
    def test_paid_fallback_blocks(self):
        self.record['paid_fallback']=True
        self.put()
        with self.assertRaisesRegex(PermissionError,'joint_provider_facts_invalid'):
            host.derive(self.req,self.digest)
if __name__=='__main__':unittest.main()
