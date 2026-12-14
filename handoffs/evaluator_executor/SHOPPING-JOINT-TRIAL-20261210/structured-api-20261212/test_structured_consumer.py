import unittest
from structured_consumer import summarize,compose,TOOLS,now,normalize_parameter,native_id_hash
def payload(entity):return {'error_code':0,'data':[entity]}
def sku_entity(title='Pantum P2206W 打印机',axes=None,price='899',url='https://item.jd.com/123456.html',**extras):
    row={'title':title,'id':'supplier-id','url':url,'final_price':price,'mall_name':'京东','sku_prop':'','spec_detail':{'型号':'P2206W'},**extras}
    return {'entity_name':'奔图 P2206W 打印机','sku_result':{'sku_count':1,'sku_list':[{'sku_id':'supplier-sku','sku_axes':axes or {},'sku_products_count':1,'sku_products':[row]}]}}
class Tests(unittest.TestCase):
    def test_parameter_values_consumed(self):
        a=summarize(TOOLS[1],payload({'entity_name':'奔图 P2206W 打印机','entity_parameter':[{'key':'双面打印','value':'手动双面'},{'key':'打印方式','value':'黑白激光'},{'key':'连接方式','value':'USB+Wi-Fi'}]}),now())
        self.assertEqual(a['normalized_parameter_claims'],{'auto_duplex':False,'monochrome_print':True,'color_print':False,'wireless':True})
        d=compose([{'summary':a}]);self.assertIn('auto_duplex',d['provider_agrees_with_manufacturer'])
    def test_sku_actual_price_hint_only(self):
        a=summarize(TOOLS[2],payload(sku_entity(axes={'版本型号':'P2206W'})),now())
        l=a['sale_leads'][0]
        self.assertTrue(l['eligible_research_candidate']);self.assertEqual(l['price_band'],'500_to_1000')
        self.assertTrue(l['native_platform_sku_hash']);self.assertFalse(l['quote_verified'])
        d=compose([{'summary':a}]);self.assertEqual(d['eligible_research_sale_candidates'],1);self.assertFalse(d['recommendation_allowed'])
    def test_variant_wrong_model_accessory(self):
        for title,axes in [('奔图 P2206W 青春版打印机',{}),('奔图 P2206WA 打印机',{}),('奔图 P2206W 硒鼓',{}),('奔图 P2206W 打印机',{'版本型号':'P2206W 青春版'}),('HP P2206W 打印机',{})]:
            a=summarize(TOOLS[2],payload(sku_entity(title,axes)),now())
            self.assertFalse(a['sale_leads'][0]['eligible_research_candidate']);self.assertIsNone(a['sale_leads'][0]['price_band'])
    def test_conflicts_not_promoted(self):
        a=summarize(TOOLS[1],payload({'entity_name':'奔图 P2206W','entity_parameter':[{'key':'双面打印','value':'自动双面'}]}),now())
        d=compose([{'summary':a}]);self.assertIn('auto_duplex',d['provider_conflicts_with_manufacturer']);self.assertFalse(d['recommendation_allowed'])
    def test_field_presence_not_truth(self):
        a=summarize(TOOLS[2],payload(sku_entity(stock='unknown',coupon='会员专享',shipping_fee=0)),now())
        l=a['sale_leads'][0];self.assertTrue(l['stock_field_present']);self.assertTrue(l['promotion_field_present']);self.assertTrue(l['shipping_field_present']);self.assertFalse(l['quote_verified'])
    def test_invalid_native_link(self):
        self.assertIsNone(native_id_hash('https://item.jd.com.evil.test/123456.html'));self.assertIsNone(native_id_hash('https://union-click.jd.com/abc'))
    def test_negated_wireless_and_unknown(self):
        self.assertEqual(normalize_parameter('无线功能','不支持',''),{'wireless':False})
        self.assertEqual(normalize_parameter('未知参数','可能自动',''),{})
if __name__=='__main__':unittest.main()
