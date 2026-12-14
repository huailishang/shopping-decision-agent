import unittest
from structured_trial import summarize,decision,TOOLS,now,historical
class StructuredTrial(unittest.TestCase):
    def test_basic(self):
        r=summarize(TOOLS[0],{'error_code':0,'data':[{'entity_name':'Pantum P2206W printer','brand':'Pantum','features':['monochrome']}]},now())
        self.assertEqual((r['matched_entities'],r['basic_fact_count']),(1,1))
    def test_param(self):
        r=summarize(TOOLS[1],{'error_code':0,'data':[{'entity_name':'Pantum P2206W printer','entity_parameter':[{'key':'duplex','value':'manual'}]}]},now())
        self.assertEqual(r['parameter_count'],1)
    def test_wrong_model_brand_and_variant(self):
        r=summarize(TOOLS[0],{'error_code':0,'data':[{'entity_name':x,'brand':'Pantum'} for x in ('Pantum P2206W youth','Pantum P2206W P2206','HP P2206W','Pantum P2206WA')]},now())
        self.assertEqual(r['matched_entities'],0)
    def test_sku_price_is_not_quote(self):
        r=summarize(TOOLS[2],{'error_code':0,'data':[{'entity_name':'Pantum P2206W printer','sku_result':{'sku_count':1,'sku_list':[{'sku_id':'supplier-only','sku_axes':{'color':'black'},'sku_products_count':1,'sku_products':[{'id':'supplier-item','title':'Pantum P2206W printer','final_price':'899','sku_prop':'black'}]}]}}]},now())
        self.assertEqual(len(r['sale_leads']),1)
        self.assertEqual(r['sale_leads'][0]['price_band'],'500_to_1000')
        self.assertFalse(r['sale_leads'][0]['platform_identity_verified'])
        d=decision([{'summary':r}])
        self.assertEqual(d['sku_candidate_count'],1)
        self.assertFalse(d['recommendation_allowed'])
        self.assertIsNone(d['quote_assessment']['within_budget'])
    def test_historical_not_current(self):
        d=decision([])
        self.assertEqual(d['price_hint_source'],'historical_discount_model_clue_only')
        self.assertEqual(d['historical_discount_bands'],{'500_to_1000':3})
        self.assertFalse(d['same_platform_sku_bound'])
        self.assertTrue(all(p['http']==200 and p['business_code']==0 for p in historical()))
    def test_provider_error(self):
        self.assertEqual(summarize(TOOLS[0],{'error_code':429},now())['status'],'business_error')
if __name__=='__main__':unittest.main()
