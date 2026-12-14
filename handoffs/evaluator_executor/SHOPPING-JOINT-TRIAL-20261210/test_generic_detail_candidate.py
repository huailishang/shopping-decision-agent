"""Synthetic visible-page parser tests: no external navigation."""
import unittest
from generic_detail_candidate import assess_visible_candidate
def sample(model):
    return {'url':'https://item.jd.com/123456789012.html','detail':True,
        'access_challenge':False,'names':[model+' 黑白打印机'],
        'doc_title':model+' 黑白打印机','configs':[model+' 单机 标准配置'],
        'purchase_cta_visible':True}
class Checks(unittest.TestCase):
    def test_multiple_brands(self):
        for model in ('P2206W','M126nw','HL-L1238W','DCP-L2648DW','P3400DN'):
            with self.subTest(model=model):
                r=assess_visible_candidate(sample(model),model)
                self.assertEqual(r['status'],'visible_exact_model_candidate')
                self.assertFalse(r['identity_verified']);self.assertFalse(r['quote_verified'])
                self.assertFalse(r['recommendation_allowed'])
    def test_wrong_selection(self):
        d=sample('P2206W');d['configs']=['P2206NW 单机']
        self.assertEqual(assess_visible_candidate(d,'P2206W')['status'],'unverified_detail')
    def test_variant_and_accessory(self):
        for s in ('青春版','套餐','硒鼓','二手'):
            d=sample('P2206W');d['names'][0]+=' '+s
            self.assertEqual(assess_visible_candidate(d,'P2206W')['status'],'unverified_detail')
    def test_mixed_model(self):
        d=sample('M126nw');d['configs'].append('M128nw')
        self.assertEqual(assess_visible_candidate(d,'M126nw')['status'],'unverified_detail')
    def test_url_and_challenge(self):
        for k,v in [('url','https://item.jd.com.evil.test/123456789012.html'),('access_challenge',True),('configs',[])]:
            d=sample('M126nw');d[k]=v
            self.assertEqual(assess_visible_candidate(d,'M126nw')['status'],'unverified_detail')
if __name__=='__main__':unittest.main()
