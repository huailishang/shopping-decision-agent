"""Run the real Kernel and WorkflowBudget on isolated fixture SQLite only."""
import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from native_business_provider import Kernel,Contract,WorkflowBudget,digest,canonical
import joint_continuation as j

class ContinuationRuntime(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.p=Path(self.temp.name)
        self.k=Kernel(self.p/'fixture.sqlite')
        self.addCleanup(self.k.close)
        self.b=WorkflowBudget(self.k)
        self.k.register(Contract(j.FLOW,'shopping-native-business-joint',8))
        self.b.bind(j.FLOW,tuple((f'turn-{i:02d}',1,j.PROVIDER,j.MODEL) for i in range(1,9)))
        self.b.reserve(j.FLOW,'turn-01',1,j.PROVIDER,j.MODEL)
        self.rs=[];self.es=[]
        self.append(j.FLOW,'turn-01',8,False)
        self.b.finish(j.FLOW,'turn-01',j.fingerprint(self.es[-1]),success=False)
    def append(self,flow,stage,seq,success):
        r=dict(flow=flow,stage=stage,request_digest=f'{seq:064x}',session_task='fixture',
               revision=0,turn=seq,aggregate_reserved=seq,at=f'fixture-{seq}')
        e=dict(r,provider=j.PROVIDER,model=j.MODEL,outcome='success' if success else 'incomplete_or_unknown',
               synthetic_only=True,cleanup_verified=True)
        self.rs.append(r);self.es.append(e)
        self.write()
    def write(self):
        for name,rows in [('reservations',self.rs),('results',self.es)]:
            (self.p/f'native-business-{name}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
    def select(self):
        with patch.object(j,'binding',return_value={'fixture_only':True}):
            return j.select(self.k,self.b,self.p,8,Contract)
    def finish(self,success=True):
        flow,plan,s,offset=self.select()
        stage=plan[s['next_stage']][0]
        seq=self.b.reserve(flow,stage,1,j.PROVIDER,j.MODEL)
        self.append(flow,stage,seq+offset+7,success)
        self.b.finish(flow,stage,j.fingerprint(self.es[-1]),success=success)
        return seq
    def test_seven_slots_no_eighth(self):
        old=self.b.status(j.FLOW)
        for i in range(1,8):self.assertEqual(self.finish(),i)
        self.assertEqual(self.b.status(j.FLOW),old)
        self.assertEqual(self.b.status(j.SUCCESSOR)['phase'],'COMPLETE')
        self.assertEqual(self.b.status(j.SUCCESSOR)['used']+old['used'],8)
        with self.assertRaisesRegex(PermissionError,'not_ready'):self.select()
    def test_two_consecutive_success_then_failure_consumes(self):
        self.assertEqual(self.finish(),1);self.assertEqual(self.finish(),2)
        self.assertEqual(self.finish(False),3)
        self.assertEqual(self.b.status(j.SUCCESSOR)['used'],3)
        self.assertEqual(self.b.status(j.SUCCESSOR)['phase'],'BLOCKED')
        with self.assertRaisesRegex(PermissionError,'not_ready'):self.select()
    def test_frozen_binding_missing_rejects_before_creating(self):
        with patch.object(j,'binding',side_effect=PermissionError('continuation_binding_not_frozen')):
            with self.assertRaisesRegex(PermissionError,'not_frozen'):
                j.select(self.k,self.b,self.p,8,Contract)
        with self.assertRaises(KeyError):self.b.status(j.SUCCESSOR)
    def test_old_stage_remains_unavailable(self):
        self.select()
        with self.assertRaises(PermissionError):
            self.b.reserve(j.FLOW,'turn-01',1,j.PROVIDER,j.MODEL)
    def test_pending_cannot_replay(self):
        f,plan,s,_=self.select()
        self.b.reserve(f,plan[0][0],1,j.PROVIDER,j.MODEL)
        with self.assertRaisesRegex(PermissionError,'not_ready'):self.select()
    def test_stale_stage_atomic_reject(self):
        f,plan,s,_=self.select()
        self.finish()
        with self.assertRaises(PermissionError):
            self.b.reserve(f,plan[0][0],1,j.PROVIDER,j.MODEL)
        self.assertEqual(self.b.status(f)['used'],1)
    def test_second_successor_rejected(self):
        extra=j.FLOW+'-continuation-02'
        self.k.register(Contract(extra,'fixture',1))
        self.b.bind(extra,(('turn-99',1,j.PROVIDER,j.MODEL),))
        with self.assertRaisesRegex(PermissionError,'unexpected_flow'):self.select()
    def test_old_receipt_tamper_rejected(self):
        self.es[0]['exit']=99;self.write()
        with self.assertRaisesRegex(PermissionError,'parent_evidence_changed'):self.select()
    def test_child_receipt_tamper_rejected(self):
        self.finish()
        self.es[1]['exit']=99;self.write()
        with self.assertRaisesRegex(PermissionError,'stage_evidence_mismatch'):self.select()
    def test_missing_receipt_rejected(self):
        self.finish();self.es.pop();self.write()
        with self.assertRaisesRegex(PermissionError,'receipt_count_mismatch'):self.select()
if __name__=='__main__':unittest.main()
