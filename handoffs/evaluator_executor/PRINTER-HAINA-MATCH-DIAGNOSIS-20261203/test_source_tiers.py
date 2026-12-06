import unittest
import source_tier_window as s
import source_followup_20261205 as f
import match_diagnosis as d

class SourceTierTests(unittest.TestCase):
    def test_real_summary(self):
        r=s.replay_result()
        self.assertEqual(s.source_tiers(r),{"returned":17,"inspected":17,"native_candidate":0,
            "intermediary_model_lead":4,"wrong_model":13,"other_rejected":0})
        decision=s.build_decision({"version":1,"decision":{"research":[]}},r,{"status":"INTERNAL_ONLY"})
        self.assertEqual(decision["source_mode"],"diagnostic_replay")
        self.assertEqual(decision["real_candidate_count"],0)
        self.assertFalse(decision["candidates"])
        self.assertIn("非当前查询",decision["next_actions"][0])
        self.assertIn("4条",decision["next_actions"][0])
        self.assertFalse(decision["purchase_recommendation_approved"])
        self.assertEqual(decision["verified_quotes"],0)
    def test_host_separation(self):
        self.assertEqual(f.source_category("go.smzdm.com"),"smzdm_intermediary")
        self.assertFalse(d.legacy._trusted_retail_host("go.smzdm.com"))
        self.assertEqual(f.source_category("item.jd.com"),"native_retail_domain")
        self.assertNotEqual(f.source_category("smzdm.com.evil.example"),"smzdm_intermediary")
        self.assertNotEqual(f.source_category("evilsmzdm.com"),"smzdm_intermediary")
    def test_default_gate_unchanged(self):
        self.assertEqual(d.access_gate(None)["status"],"BLOCKED")
        self.assertEqual(d.access_gate({"mode":"owner_directed_one_shot_20261202"})["status"],"BLOCKED")
    def test_no_stale_results(self):
        self.assertFalse(d.legacy.result_is_current((1,"x"),(1,"x"),2,True))
        self.assertFalse(d.legacy.result_is_current((1,"x"),None,1,True))
        self.assertFalse(d.legacy.result_is_current((1,"x"),(1,"x"),1,False))
if __name__=="__main__":
    unittest.main()
