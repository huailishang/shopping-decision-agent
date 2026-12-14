"""Local source and decision negative controls; no additional network."""
import unittest
from dynamic_source_decision import query_for,select_sources,run
class Checks(unittest.TestCase):
    def hit(self,url,heading,kind='manufacturer_product'):
        return {'url':url,'heading':heading,'kind':kind}
    def test_arbitrary_model_query(self):
        self.assertIn('"ZX900"',query_for('brother','ZX900'))
        with self.assertRaises(ValueError):query_for('brother','X OR site:evil.test')
    def test_exact_and_suffix(self):
        r=select_sources('brother','L2648DW',[self.hit('https://www.brother.cn/printer/fb/dcp-l2648dw','DCP-L2648DW'),
            self.hit('https://www.brother.cn/printer/fb/dcp-l2648dwx','DCP-L2648DWX')])
        self.assertEqual(r['status'],'official_prefix_completion_candidate')
        self.assertEqual(r['rejected']['wrong_model'],1)
        self.assertFalse(r['identity_verified'])
    def test_variants_not_merged(self):
        r=select_sources('pantum','P2206W',[self.hit('https://www.pantum.cn/a','P2206W'),self.hit('https://www.pantum.cn/b','P2206W(青春版)')])
        self.assertEqual(r['status'],'multiple_model_or_variant_candidates')
        self.assertFalse(r['recommendation_allowed'])
    def test_host_spoof(self):
        r=select_sources('hp','M126NW',[self.hit('https://support.hp.com.evil.test/a','M126nw'),
            self.hit('https://support.hp.com@evil.test/a','M126nw'),self.hit('https://support.hp.com/a?redirect=evil','M126nw')])
        self.assertEqual(r['status'],'no_usable_source')
    def test_nonmanufacturer_cannot_promote(self):
        r=select_sources('deli','P3400DN',[self.hit('https://www.cqc.com.cn/cert.pdf','P3400DN','certification_record'),
            self.hit('https://www.jd.com/list','P3400DN','retail_catalogue')])
        self.assertEqual(r['status'],'nonmanufacturer_evidence_only')
        self.assertTrue(all(not c['reviewed'] for c in r['candidates']))
    def test_false_source_type(self):
        r=select_sources('hp','M126NW',[self.hit('https://www.jd.com/list','M126nw')])
        self.assertEqual(r['status'],'no_usable_source')
    def test_actual_replay(self):
        d=run()
        self.assertEqual(sum(d['states'].values()),11)
        self.assertEqual(d['states']['variant_needs_resolution'],2)
        self.assertEqual(d['states']['source_candidate_only'],1)
        self.assertEqual(d['states']['listing_model_needed'],6)
        self.assertEqual(d['states']['model_facts_available'],2)
        self.assertFalse(d['recommendation_allowed'])
        self.assertIsNone(d['local_catalogue_receipt'])
        self.assertTrue(all(not r['identity_verified'] and not r['quote_verified'] for r in d['candidate_rows']))
        self.assertEqual(d['new_haina_calls'],0)
if __name__=='__main__':unittest.main()
