"""Local checks for dynamic search handoff. No network, external model or real goods."""
import unittest
from copy import deepcopy
from model_session import ModelUnified
from search_binding import prepare,is_current,request_body

class Checks(unittest.TestCase):
    def ready(self,budget=1000):
        u=ModelUnified()
        u.submit('想买家用黑白打印机，预算'+str(budget)+'元以内，每月20页，实际在河南使用')
        u.submit('确认这些需求')
        q=u.suggestion()
        self.assertEqual(q['action'],'research')
        u.research(q)
        return u
    def test_current_query_derived_from_budget(self):
        a=self.ready(1000);b=self.ready(800)
        x=prepare(a);y=prepare(b)
        self.assertIsNotNone(x);self.assertIsNotNone(y)
        self.assertIn('预算上限1000元',x['query'])
        self.assertIn('预算上限800元',y['query'])
        self.assertNotEqual(x['query'],y['query'])
        self.assertEqual(x['actual_queries'],0)
        self.assertFalse(x['recommendation_allowed'])
        self.assertEqual(request_body(a,x)['product_query'],x['query'])
    def test_withdrawal_invalidates(self):
        u=self.ready();x=prepare(u);u.submit('结束')
        self.assertFalse(is_current(u,x))
        self.assertIsNone(prepare(u))
        with self.assertRaises(ValueError):request_body(u,x)
    def test_cross_task_rejected(self):
        a=self.ready();b=self.ready()
        self.assertFalse(is_current(b,prepare(a)))
    def test_modified_digest_rejected(self):
        a=self.ready();x=prepare(a)
        x['query']='手机'
        self.assertFalse(is_current(a,x))
    def test_revision_invalidates(self):
        a=self.ready();x=prepare(a)
        a.submit('预算改成800元')
        self.assertFalse(is_current(a,x))
        self.assertIsNone(prepare(a))
    def test_no_plan_no_request(self):
        a=ModelUnified();self.assertIsNone(prepare(a))

if __name__=='__main__':unittest.main()
