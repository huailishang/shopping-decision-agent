"""Offline fixture only; production ledger is never opened by these tests."""
from pathlib import Path
import json,sqlite3,tempfile,unittest
from contextlib import closing
from joint_continuation_preflight import inspect,fingerprint,FLOW,SUCCESSOR,PROVIDER,MODEL

class Continuation(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name);self.db=self.p/'fixture.sqlite'
        plan=[[f'turn-{i:02d}',1,PROVIDER,MODEL] for i in range(1,9)]
        encoded=json.dumps(plan,sort_keys=True,separators=(',',':'),ensure_ascii=False)
        self.r=dict(flow=FLOW,stage='turn-01',request_digest='a'*64,session_task='fixture',
                    revision=0,turn=1,aggregate_reserved=8,at='fixture-time')
        self.e=dict(self.r,provider=PROVIDER,model=MODEL,outcome='incomplete_or_unknown',
                    synthetic_only=True,cleanup_verified=True)
        self.write()
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute('create table dh_workflow_budget(task,plan,fingerprint,cap,used,next_stage,phase)')
            c.execute('create table dh_workflow_stages(task,idx,name,count,provider,model,phase,evidence)')
            c.execute('insert into dh_workflow_budget values(?,?,?,?,?,?,?)',(FLOW,encoded,fingerprint(plan),8,1,0,'BLOCKED'))
            c.execute('insert into dh_workflow_stages values(?,?,?,?,?,?,?,?)',(FLOW,0,'turn-01',1,PROVIDER,MODEL,'BLOCKED',fingerprint(self.e)))
    def write(self):
        for name,row in [('reservations',self.r),('results',self.e)]:
            (self.p/f'native-business-{name}.jsonl').write_text(json.dumps(row)+'\n',encoding='utf8')
    def change(self,sql,args=()):
        with closing(sqlite3.connect(self.db)) as c, c:c.execute(sql,args)
    def check(self):return inspect(self.db,self.p,8)
    def test_exact_parent_and_remaining(self):
        before=self.db.read_bytes()
        v=self.check()
        self.assertEqual(v['remaining'],7)
        self.assertEqual(v['first_new_stage'],'turn-02')
        self.assertFalse(v['live_authorized'])
        self.assertFalse(v['old_request_replay_allowed'])
        self.assertEqual(before,self.db.read_bytes())
    def test_existing_successor_rejected(self):
        self.change('insert into dh_workflow_budget select ?,plan,fingerprint,cap,used,next_stage,phase from dh_workflow_budget where task=?',(SUCCESSOR,FLOW))
        with self.assertRaisesRegex(PermissionError,'existing_continuation'):self.check()
    def test_pending_rejected(self):
        self.change("update dh_workflow_budget set phase='PENDING'")
        with self.assertRaisesRegex(PermissionError,'unexpected_parent_budget'):self.check()
    def test_cap_changed_rejected(self):
        self.change('update dh_workflow_budget set cap=9')
        with self.assertRaisesRegex(PermissionError,'unexpected_parent_budget'):self.check()
    def test_result_mutation_rejected(self):
        self.e['exit']=99;self.write()
        with self.assertRaisesRegex(PermissionError,'failed_stage_evidence_mismatch'):self.check()
    def test_request_digest_mismatch(self):
        self.e['request_digest']='b'*64;self.write()
        with self.assertRaisesRegex(PermissionError,'reservation_result_mismatch'):self.check()
    def test_duplicate_receipt_rejected(self):
        with (self.p/'native-business-results.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(self.e)+'\n')
        with self.assertRaisesRegex(PermissionError,'unexpected_evidence_count'):self.check()
    def test_cleanup_unknown_rejected(self):
        self.e['cleanup_verified']=False;self.write()
        with self.assertRaisesRegex(PermissionError,'failed_receipt_invalid'):self.check()
    def test_plan_integrity_rejected(self):
        self.change("update dh_workflow_budget set fingerprint='bad'")
        with self.assertRaisesRegex(PermissionError,'unexpected_parent_budget'):self.check()
    def test_unapproved_cap_rejected(self):
        with self.assertRaisesRegex(PermissionError,'unexpected_frozen_cap'):inspect(self.db,self.p,9)
if __name__=='__main__':unittest.main()
