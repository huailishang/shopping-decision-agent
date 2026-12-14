"""Same-item detail/quote candidate regression, all inputs synthetic."""
import unittest
from copy import deepcopy
from datetime import datetime,timezone,timedelta
from bound_sale_flow import assess_bound,read_visible_current,describe
from dynamic_discovery import inspect
from model_session import ModelUnified
from search_binding import prepare
import json
NOW=datetime.now(timezone.utc)
URL='https://item.jd.com/123456789012.html'
def sample(model='P2206W'):
    return {'url':URL,'detail':True,'access_challenge':False,'names':[model+' 黑白打印机'],
        'doc_title':model+' 黑白打印机','configs':[model+' 单机 标准配置'],
        'price_texts':['￥899.00'],'purchase_cta_visible':True}
def fixture_quote(model='P2206W'):
    q={'source_url':URL,'source_kind':'direct_platform_page','model_id':model,
       'selected_model_id':model,'kind':'printer','package_kind':'single_new_printer',
       'sku_id':'123456789012','seller':'合成商家','selected_configuration':'合成标准单机',
       'included_consumables':'合成原装耗材','after_sales':'合成一年保修',
       'condition':'new','currency':'CNY','price_minor':89900,'shipping_minor':1000,
       'required_extras_minor':0,'delivery_region':'合成省市区','stock':'in_stock',
       'promotion_eligibility':'unconditional','retrieved_at':NOW.isoformat(),
       'valid_until':(NOW+timedelta(minutes=5)).isoformat()}
    q['field_sources']={k:URL for k in q}
    return q
class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        u=ModelUnified();u.submit('想买家用黑白打印机，预算1000元以内，每月20页，实际在河南使用')
        u.submit('确认这些需求');u.research(u.suggestion())
        cls.u=u;cls.e=prepare(u)
        row={'title':'合成测试 奔图打印机','mall_name':'京东','mall_id':183,'direct_link':URL,'price':800}
        cls.lead=inspect(u,cls.e,{'error_code':0,'data':{'rows':[row]}},captured_at=datetime.now(timezone.utc).isoformat(),transient=True)['transient_leads'][0]
    def test_unknown_model_resolved_as_candidate(self):
        r=assess_bound(self.u,self.e,self.lead,sample(),synthetic=True)
        self.assertEqual(r['model_candidate'],'P2206W')
        self.assertEqual(r['visible_price_minor'],89900)
        self.assertIsNone(r['within_budget'])
        self.assertFalse(r['recommendation_allowed'])
        self.assertIn('非到手价',describe(r))
    def test_same_model_different_sku(self):
        d=sample();d['url']='https://item.jd.com/123456789013.html'
        self.assertEqual(assess_bound(self.u,self.e,self.lead,d)['reasons'],['different_or_missing_native_item'])
    def test_wrong_model(self):
        l=deepcopy(self.lead);l['title']='奔图 P2206NW 打印机'
        self.assertEqual(assess_bound(self.u,self.e,l,sample())['reasons'],['model_identity_unresolved'])
    def test_multi_model(self):
        d=sample();d['configs'].append('P2206NW')
        self.assertIsNone(assess_bound(self.u,self.e,self.lead,d)['model_candidate'])
    def test_price_ambiguity(self):
        d=sample();d['price_texts'].append('￥999')
        self.assertIsNone(assess_bound(self.u,self.e,self.lead,d)['visible_price_minor'])
    def test_quote_unconfirmed_delivery_and_scope(self):
        r=assess_bound(self.u,self.e,self.lead,sample(),fixture_quote=fixture_quote(),synthetic=True,now=NOW)
        self.assertIsNone(r['fixture_quote_within_budget'])
        self.assertIsNone(r['delivered_total_minor'])
    def test_quote_live_injection_rejected(self):
        with self.assertRaises(ValueError):assess_bound(self.u,self.e,self.lead,sample(),fixture_quote=fixture_quote())
    def test_cross_query(self):
        l=deepcopy(self.lead);l['query_id']='wrong'
        with self.assertRaises(ValueError):assess_bound(self.u,self.e,l,sample())
    def test_withdrawal(self):
        u=deepcopy(self.u);u.submit('结束')
        with self.assertRaises(ValueError):assess_bound(u,self.e,self.lead,sample())
    def test_existing_browser_transport_shape(self):
        calls=[]
        def transport(*args):calls.append(args);return json.dumps(sample())
        d=read_visible_current(transport=transport,expected_url=URL)
        self.assertIn(URL,calls[0][3]);self.assertEqual(len(calls),1);self.assertEqual(calls[0][0],'browser');self.assertEqual(calls[0][2],'eval')
        self.assertEqual(assess_bound(self.u,self.e,self.lead,d,synthetic=True)['status'],'visible_model_candidate')
if __name__=='__main__':unittest.main()
