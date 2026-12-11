"""Frozen local-only checks. Fixtures are invented, not live evidence."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from datetime import datetime,timezone
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from test_search_binding import Checks as OldChecks
from unified import digest
from search_binding import prepare,is_current,request_body,retire
from dynamic_discovery import inspect
from model_session import ModelUnified
from turn_dispatch import TurnDispatch
import live_search

def scan(u,envelope):
    payload={'error_code':0,'data':{'rows':[
        {'title':'合成测试 HL-L1238W 打印机','mall_name':'京东','mall_id':183,
         'direct_link':'https://item.jd.com/123456789012.html','price':1},
        {'title':'合成测试打印机硒鼓','mall_name':'京东','mall_id':183,
         'direct_link':'https://item.jd.com/123456789013.html'}]}}
    return inspect(u,envelope,payload,captured_at=datetime.now(timezone.utc).isoformat(),transient=True)

class JointChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.u=OldChecks().ready()
        cls.envelope=prepare(cls.u)
        assert cls.envelope
    def test_rehashed_four_counterexamples(self):
        u=self.u;e=self.envelope
        self.assertEqual(e['pending_confirmation_count'],0)
        self.assertTrue(is_current(u,e))
        for key,val in [('pending_confirmation_count',1),('confirmed',{}),('basis_ids',[]),('query_id','invalid-id')]:
            with self.subTest(field=key):
                x=deepcopy(e);x[key]=val;x.pop('request_digest');x['request_digest']=digest(x)
                self.assertFalse(is_current(u,x))
                with self.assertRaises(ValueError):request_body(u,x)
    def test_actual_pending_cannot_be_zeroed(self):
        u=deepcopy(self.u);e=deepcopy(self.envelope)
        u.pending.append({'turn':len(u.raw),'source':'synthetic unresolved','fields':['requires_scan'],'status':'pending_confirmation'})
        self.assertFalse(is_current(u,e))
        self.assertIsNone(prepare(u))
        x=deepcopy(e);x['pending_confirmation_count']=0;x.pop('request_digest');x['request_digest']=digest(x)
        with self.assertRaises(ValueError):request_body(u,x)
    def test_type_tamper_without_rehash(self):
        e=deepcopy(self.envelope);e['recommendation_allowed']=0
        self.assertFalse(is_current(self.u,e))
    def test_retired_query_id_cannot_reappear(self):
        u=deepcopy(self.u);e=deepcopy(self.envelope);retire(u)
        self.assertFalse(is_current(u,e))
        new=prepare(u);self.assertNotEqual(new['query_id'],e['query_id'])
        self.assertFalse(is_current(u,e))
    def test_model_inflight_blocks_search(self):
        u=deepcopy(self.u);e=deepcopy(self.envelope);u._model_inflight=True
        self.assertFalse(is_current(u,e));self.assertIsNone(prepare(u))
    def test_unrecognized_revision_disables_old_plan(self):
        u=deepcopy(self.u);e=deepcopy(self.envelope)
        raw='一千不够，八百封顶，另外得有扫描'
        self.assertTrue(TurnDispatch(u,lambda _:None).eligible(raw))
        u.submit(raw)
        self.assertFalse(is_current(u,e))
        self.assertIsNone(prepare(u))
    def test_discovery_count_and_unknown(self):
        r=scan(self.u,self.envelope)
        self.assertEqual(r['returned_count'],2)
        self.assertEqual(sum(r['reason_counts'].values()),2)
        self.assertEqual(r['unverified_lead_count'],1)
        lead=r['transient_leads'][0];review=lead['constraint_review']
        self.assertEqual(lead['query_id'],self.envelope['query_id'])
        self.assertEqual(review['hard_conditions']['budget_max_cny'],'unknown')
        self.assertEqual(review['model_research_hint']['model_id'],'HL-L1238W')
        self.assertTrue(review['model_research_hint']['research_only'])
        self.assertFalse(lead['identity_verified']);self.assertFalse(lead['quote_verified'])
        self.assertFalse(lead['recommendation_allowed']);self.assertEqual(r['actual_queries'],0)
    def test_no_external_authority(self):
        with patch('live_search._fetch',side_effect=AssertionError('no transport')):
            r=live_search.execute(self.u,self.envelope)
        self.assertEqual(r['actual_queries'],0)
        self.assertFalse(r['recommendation_allowed'])

if __name__=='__main__':unittest.main()
