"""Research parser and session binding; no external requests."""
import unittest
from copy import deepcopy
from datetime import datetime,timezone
from execute_product_research import extract,run,consume_current_leads
from model_session import ModelUnified
from search_binding import prepare
from dynamic_discovery import inspect
class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        u=ModelUnified()
        u.submit('想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用')
        u.submit('确认这些需求');u.research(u.suggestion())
        cls.u=u;cls.e=prepare(u)
        assert cls.e
        row={'title':'合成测试 奔图 P2206W 打印机','mall_name':'京东','mall_id':183,'direct_link':'https://item.jd.com/123456789012.html','price':800}
        cls.leads=inspect(u,cls.e,{'error_code':0,'data':{'rows':[row]}},
            captured_at=datetime.now(timezone.utc).isoformat(),transient=True)['transient_leads']
    def test_replay(self):
        d=run();self.assertEqual(d['source_fetch_attempts'],0)
        self.assertEqual(d['states']['candidate_facts_compared'],3)
        self.assertFalse(d['recommendation_allowed'])
    def test_candidate_bound(self):
        r=consume_current_leads(self.u,self.e,deepcopy(self.leads))[0]
        self.assertEqual(r['constraint_review']['candidate_research']['model_id'],'P2206W')
        self.assertFalse(r['constraint_review']['candidate_research']['identity_verified'])
        self.assertFalse(r['recommendation_allowed'])
    def test_wrong_brand(self):
        l=deepcopy(self.leads);l[0]['title']='合成测试 惠普 P2206W 打印机'
        self.assertNotIn('candidate_research',consume_current_leads(self.u,self.e,l)[0]['constraint_review'])
    def test_wrong_query(self):
        l=deepcopy(self.leads);l[0]['query_id']='other'
        with self.assertRaises(ValueError):consume_current_leads(self.u,self.e,l)
    def test_withdrawn(self):
        u=deepcopy(self.u);u.submit('结束')
        with self.assertRaises(ValueError):consume_current_leads(u,self.e,deepcopy(self.leads))
    def test_hidden_heading(self):
        b='<html><div style="display:none">P2206W黑白激光单功能打印机</div><p>连接方式 USB+WIFI</p></html>'.encode()
        self.assertEqual(extract('P2206W',b),{})
    def test_wrong_model(self):
        b='<html><h1>P2206NW黑白激光单功能打印机</h1><p>连接方式 USB+WIFI</p></html>'.encode()
        self.assertEqual(extract('P2206W',b),{})
    def test_scoped_parser(self):
        b='<html><h1>P2206W黑白激光单功能打印机</h1><p>连接方式 USB+WIFI</p><p>双面打印 手动双面</p></html>'.encode()
        f=extract('P2206W',b);self.assertIs(f['wireless'],True);self.assertIs(f['auto_duplex'],False)
        self.assertNotIn('wechat_miniprogram',f)
if __name__=='__main__':unittest.main()
