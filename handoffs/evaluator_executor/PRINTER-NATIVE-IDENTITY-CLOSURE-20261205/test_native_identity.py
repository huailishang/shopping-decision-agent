import unittest
from native_identity import native_locator,user_page_lead,TARGETS
from native_decision import build_decision,read_observation,Session,FIXED
class NativeTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(test_mode=False)
        for t in (FIXED,"确认这些需求","接受未知，先研究"):self.s.send(t)
    def test_native_locator_is_not_identity(self):
        self.assertEqual(native_locator(TARGETS["HL-L1238W"])["locator_type"],"numeric_detail")
        self.assertEqual(native_locator(TARGETS["M232dw"])["locator_type"],"opaque_product_route")
        for url in ("https://go.smzdm.com/abc","http://item.jd.com/100126724020.html","https://item.jd.com.evil.com/100126724020.html","https://127.0.0.1/100126724020.html","https://item.jd.com/100126724020.html?x=1"):
            self.assertIsNone(native_locator(url))
    def test_user_observation_is_not_verification(self):
        lead=user_page_lead("M232dw",TARGETS["M232dw"],"惠普 M232dw 激光打印机","", "")
        self.assertEqual(lead["status"],"user_observed_native_lead")
        self.assertFalse(lead["native_identity_verified"])
        self.assertIsNone(lead["budget_met"])
    def test_wrong_model_accessory(self):
        for title in ("惠普 M232dwc 激光打印机","惠普 M232dw 打印机粉盒","惠普 M232dw 打印机二手","惠普 M232dw M233dw 打印机"):
            self.assertEqual(user_page_lead("M232dw",TARGETS["M232dw"],title,"","")["status"],"rejected_or_unknown")
    def test_real_observation_layers(self):
        r=build_decision(self.s.view(),read_observation())
        self.assertEqual(len(r["public_page_leads"]),1)
        self.assertEqual(r["native_candidates"],[])
        self.assertEqual(r["verified_quotes"],[])
        self.assertIsNone(r["within_budget"])
        self.assertFalse(r["purchasable"])
    def test_version_and_no_display(self):
        v=self.s.view()
        lead=user_page_lead("M232dw",TARGETS["M232dw"],"惠普 M232dw 激光打印机","","")
        stale={"version":v["version"]-1,"lead":lead}
        r=build_decision(v,None,stale)
        self.assertFalse(r["public_page_leads"])
        self.assertFalse(r["intermediary"]["display_items"])
        self.assertFalse(build_decision({**v,"active":False},read_observation())["public_page_leads"])
    def test_restricted_and_old_price(self):
        obs=read_observation()
        r=build_decision(self.s.view(),{**obs,"access_status":"restricted_or_login_page","price":600})
        self.assertFalse(r["public_page_leads"])
        self.assertFalse(r["verified_quotes"])
        self.assertIsNone(r["within_budget"])
if __name__=="__main__":unittest.main()
