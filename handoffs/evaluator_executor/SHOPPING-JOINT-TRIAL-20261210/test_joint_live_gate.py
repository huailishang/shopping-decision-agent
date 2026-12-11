"""Offline checks of the new task's live entry; never transmit."""
import unittest,sys
from pathlib import Path
from unittest.mock import patch,Mock
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from joint_authority import status,require
from joint_launch import compose,compose_model_only,launch_model_only
from native_business_provider import native_call,JOINT_FLOW,FLOW
from live_search import execute,eligible,JOINT_TASK,TASK,SOURCE,ENDPOINT
from test_search_binding import Checks as BaseChecks
from search_binding import prepare
from dynamic_discovery import review_lead,research_comparison
from model_proposal import request

class GateChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.u=BaseChecks().ready()
        cls.envelope=prepare(cls.u)
        assert cls.envelope
    def test_current_gate(self):
        s=status()
        self.assertTrue(s['model_enabled'])
        self.assertTrue(s['business_enabled'])
        self.assertEqual(require('model'),8)
        self.assertEqual(require('business'),1)
        from joint_authority import read_limits
        a,current=read_limits()
        a=dict(a,status='FROZEN_LOCAL_ONLY',limits=dict(a['limits'],model_executor=0,business_executor=0))
        with patch('joint_authority.read_limits',return_value=(a,current)):
            for kind in ('model','business'):
                with self.assertRaises(PermissionError):require(kind)
    def test_model_denied_before_ledger_or_quota(self):
        req=request(self.u,'合成测试')
        with patch('native_business_provider.Kernel',side_effect=AssertionError('ledger must not open')),patch('native_business_provider.probe',side_effect=AssertionError('quota must not query')),patch('native_business_provider.approval_for',side_effect=PermissionError('fixture_missing_request_approval')):
            with self.assertRaises(PermissionError):native_call(req,joint=True)
    def test_business_denied_before_key_or_witness(self):
        key=Mock(side_effect=AssertionError('no key'))
        witness=Mock(side_effect=AssertionError('no witness'))
        with patch('live_search._fetch',side_effect=AssertionError('no network')):
            r=execute(self.u,self.envelope,joint=True,receipt_path=HERE/'nonexistent-fixture-approval.json',witness=witness,key_loader=key)
        self.assertEqual(r['actual_queries'],0)
        key.assert_not_called();witness.assert_not_called()
    def test_window_assembly_denied(self):
        with self.assertRaises(PermissionError):
            compose(session_task=self.envelope['task_id'],witness=None,key_loader=lambda:None)
    def test_model_only_does_not_require_search_witness(self):
        args=compose_model_only(session_task=self.envelope['task_id'])
        self.assertIsNone(args['search_permissions'])
        self.assertTrue(callable(args['provider']))
        self.assertEqual(args['session_task'],self.envelope['task_id'])
        with patch('native_business_provider.approval_for',side_effect=PermissionError('no exact receipt')):
            with self.assertRaises(PermissionError):
                launch_model_only(session_task=self.envelope['task_id'])
    def test_legacy_receipt_rejected(self):
        now=datetime.now(timezone.utc)
        e=self.envelope
        a=dict(task=TASK,source=SOURCE,endpoint=ENDPOINT,request_digest=e['request_digest'],
               slot=1,explicit_query_authorization=True,free_only=True,usage_permission_verified=True,
               display_terms_verified=True,independent_witness_ready=True,authorization_evidence='fixture',
               terms_evidence='fixture',quota_evidence='fixture',witness_reference='fixture',raw_retention=False,
               transactions=False,transport_limit=1,role='executor',remaining_free=10,worst_units=1,
               quota_observed_at=now.isoformat(),authorized_at=now.isoformat())
        self.assertTrue(eligible(e,a,now))
        self.assertFalse(eligible(e,a,now,joint=True))
        a.update(task=JOINT_TASK,session_task=e['task_id'],query_id=e['query_id'],revision=e['revision'])
        self.assertTrue(eligible(e,a,now,joint=True))
        for field in ('session_task','query_id','revision'):
            changed=dict(a);changed[field]='different'
            self.assertFalse(eligible(e,changed,now,joint=True))
        self.assertNotEqual(JOINT_FLOW,FLOW)
    def test_reused_comparison_not_sales_proof(self):
        e=self.envelope
        models,mode=research_comparison(e['confirmed'])
        self.assertTrue(models,mode)
        r=review_lead(self.u,e,'合成测试 HL-L1238W 打印机',(models,mode))
        self.assertEqual(r['model_comparison_hint']['model_id'],'HL-L1238W')
        self.assertTrue(r['model_comparison_hint']['research_only'])
        self.assertIsNone(r['quote_assessment']['within_budget'])
        self.assertEqual(r['hard_conditions']['budget_max_cny'],'unknown')
        r=review_lead(self.u,e,'合成测试 HL-L1238WX 打印机',(models,mode))
        self.assertIsNone(r['model_comparison_hint'])
if __name__=='__main__':unittest.main()
