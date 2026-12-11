"""Targeted boundary tests; invented rows, not actual products."""
import unittest
from datetime import datetime,timezone,timedelta
from model_session import ModelUnified
from search_binding import prepare
from dynamic_discovery import inspect,MAX_RECORDS

class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        u=ModelUnified()
        u.submit('想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用')
        u.submit('确认这些需求')
        q=u.suggestion()
        assert q['action']=='research'
        u.research(q)
        cls.u=u;cls.envelope=prepare(u)
        assert cls.envelope
        cls.now=datetime.now(timezone.utc)
    def row(self,title,n=123456789012,host='item.jd.com'):
        return {'title':title,'mall_name':'京东','mall_id':183,
                'direct_link':'https://'+host+'/'+str(n)+'.html'}
    def audit(self,rows,age=0):
        return inspect(self.u,self.envelope,{'error_code':0,'data':{'rows':rows}},
                       captured_at=(self.now-timedelta(seconds=age)).isoformat(),now=self.now)
    def test_full_scan_unknown_model_and_denials(self):
        rows=[None]*5+[self.row('虚构品牌 ZX900 打印机'),self.row('虚构品牌 ZX900 打印机'),
             self.row('打印机硒鼓',2),self.row('二手打印机',3),self.row('打印机',4,'bad.example')]
        r=self.audit(rows)
        self.assertEqual(r['returned_count'],10)
        self.assertEqual(r['inspected_count'],10)
        self.assertEqual(sum(r['reason_counts'].values()),10)
        self.assertEqual(r['unverified_lead_count'],1)
        self.assertEqual(r['native_route_lead_count'],1)
        self.assertEqual(r['verified_sales_pages'],0)
        self.assertFalse(r['recommendation_allowed'])
        self.assertFalse(r['source_attested'])
        self.assertNotIn('items',r)
    def test_transient_leads_never_promoted(self):
        rows=[None]*5+[self.row('虚构品牌 ZX900 打印机'),self.row('打印机硒鼓',2)]
        r=inspect(self.u,self.envelope,{'error_code':0,'data':{'rows':rows}},
                  captured_at=self.now.isoformat(),now=self.now,transient=True)
        self.assertEqual(r['inspected_count'],7)
        self.assertEqual(len(r['transient_leads']),1)
        lead=r['transient_leads'][0]
        self.assertEqual(lead['query_id'],self.envelope['query_id'])
        self.assertFalse(lead['identity_verified'])
        self.assertFalse(lead['quote_verified'])
        self.assertFalse(lead['recommendation_allowed'])
        self.assertFalse(r['source_attested'])
        self.assertNotIn('transient_leads',self.audit(rows))

    def test_limit_and_stale(self):
        self.assertEqual(self.audit([None]*(MAX_RECORDS+1))['status'],'BLOCKED_LIMIT')
        self.assertEqual(self.audit([],age=601)['status'],'BLOCKED_STALE')
    def test_cross_task_binding(self):
        other=ModelUnified()
        r=inspect(other,self.envelope,{'error_code':0,'data':{'rows':[]}},
                  captured_at=self.now.isoformat(),now=self.now)
        self.assertEqual(r['status'],'BLOCKED_BINDING')
    def test_withdrawal(self):
        # Separate state so test order does not invalidate the other cases.
        u=ModelUnified()
        u.submit('想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用')
        u.submit('确认这些需求');u.research(u.suggestion());e=prepare(u)
        u.submit('结束')
        r=inspect(u,e,{'error_code':0,'data':{'rows':[]}},
                  captured_at=self.now.isoformat(),now=self.now)
        self.assertEqual(r['status'],'BLOCKED_BINDING')

if __name__=='__main__':unittest.main()
