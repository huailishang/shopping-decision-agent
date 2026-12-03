import unittest
from datetime import datetime, timezone, timedelta
from html import escape
from dataclasses import replace
from retail_evidence import Capture, FIELDS, parse_fixture, synthetic_decision, audit_prior, offline_journey, HistoricalProvider

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
MID = "HL-L1238W"
SKU = "999999990003"  # fixture only; never retrieved
URL = "https://item.jd.com/" + SKU + ".html"
CONF = {"category":"printer", "delivery_region":"河南周口鹿邑县",
        "budget_scope":"device_delivered", "budget_max_cny":1000,
        "needs_color":False, "requires_scan":False, "requires_auto_duplex":False,
        "wechat_required":False}
HARD = {MID:{"all_hard_requirements_verified":True}}
VALUES = dict(zip(FIELDS, [MID, MID, "single_new_printer", "printer", SKU,
   "合成卖家", "合成单机配置", "new", "89900", "CNY", "1000", "0",
   CONF["delivery_region"], "in_stock", "unconditional", "合成耗材",
   "合成售后", (NOW + timedelta(minutes=10)).isoformat()]))
def cap(changes=None, omit=(), extra="", **kwargs):
    values = {**VALUES, **(changes or {})}
    body = ("<html><body>" + "".join("<p>"+escape(k+":"+str(v))+"</p>" for k,v in values.items() if k not in omit)
           + extra + "</body></html>").encode("utf8")
    return replace(Capture(URL,body,NOW.isoformat(),"synthetic","ok"), **kwargs)
def decision(capture, confirmed=CONF, hard=HARD, now=NOW):
    return synthetic_decision(confirmed, [(MID,capture)], hard, now)

class RetailEvidenceTests(unittest.TestCase):
    def test_positive(self):
        row = parse_fixture(cap(), MID, CONF, NOW)
        self.assertEqual(set(row["field_proof"]), set(FIELDS))
        d = decision(cap())
        self.assertTrue(d["simulated"])
        self.assertEqual(d["status"], "verified_recommendation")
        self.assertEqual(d["candidates"][0]["quote_gate"]["delivered_total_minor"], 90900)
        self.assertFalse(d["transactions_enabled"])
    def test_missing_each_field(self):
        for field in FIELDS:
            with self.subTest(field=field):
                self.assertNotEqual(decision(cap(omit=(field,)))["status"], "verified_recommendation")
    def test_wrong_sku(self):
        self.assertNotEqual(decision(cap({"sku_id":"999999"}))["status"],"verified_recommendation")
    def test_wrong_model(self):
        self.assertNotEqual(decision(cap({"selected_model_id":"HL-L1238WXL"}))["status"],"verified_recommendation")
    def test_wrong_region(self):
        self.assertNotEqual(decision(cap({"delivery_region":"河南"}))["status"],"verified_recommendation")
    def test_expired(self):
        self.assertNotEqual(decision(cap(), now=NOW+timedelta(minutes=11))["status"],"verified_recommendation")
    def test_over_budget(self):
        self.assertEqual(decision(cap({"price_minor":"100000"}))["candidates"][0]["status"],"excluded")
    def test_stock(self):
        self.assertNotEqual(decision(cap({"stock":"out_of_stock"}))["status"],"verified_recommendation")
    def test_promo(self):
        self.assertNotEqual(decision(cap({"promotion_eligibility":"unknown"}))["status"],"verified_recommendation")
    def test_duplicate(self):
        self.assertIsNone(parse_fixture(cap(extra="<p>price_minor:1</p>"),MID,CONF,NOW)["quote"])
    def test_hidden(self):
        self.assertIsNone(parse_fixture(cap(omit=("price_minor",),extra="<script>price_minor:1</script>"),MID,CONF,NOW)["quote"])
    def test_restricted(self):
        self.assertIsNone(parse_fixture(cap(extra="<p>请登录</p>"),MID,CONF,NOW)["quote"])
    def test_malformed_encoding(self):
        self.assertIsNone(parse_fixture(cap(body=b"\xff"),MID,CONF,NOW)["quote"])
    def test_search_page(self):
        self.assertIsNone(parse_fixture(cap(url="https://search.jd.com/"),MID,CONF,NOW)["quote"])
    def test_mode_isolation(self):
        for mode in ("live","historical","user"):
            with self.subTest(mode=mode):
                self.assertIsNone(parse_fixture(cap(mode=mode),MID,CONF,NOW)["quote"])
    def test_hard_condition(self):
        self.assertNotEqual(decision(cap(),{**CONF,"requires_scan":True})["status"],"verified_recommendation")
    def test_negative_amount(self):
        self.assertIsNone(parse_fixture(cap({"price_minor":"-1"}),MID,CONF,NOW)["quote"])
    def test_prior(self):
        a = audit_prior()
        self.assertEqual(len(a),4)
        self.assertEqual(sum(r["historical_artifact_hash_matches"] for r in a),3)
        self.assertFalse(any(r["current_quote_verified"] for r in a))
    def test_offline_journey(self):
        v = offline_journey()
        self.assertEqual(v["decision"]["status"],"conditional")
        self.assertFalse(v["decision"]["simulated"])
        self.assertTrue(v["decision"]["candidates"])
        self.assertTrue(all(x["quote"] is None for x in v["decision"]["candidates"]))
    def test_user_link_not_quote(self):
        p = HistoricalProvider()
        self.assertTrue(p.add_target(MID, URL))
        self.assertFalse(p.add_target(MID,URL+"?token=x"))
        self.assertTrue(all(x["quote"] is None for x in p(CONF)))

if __name__ == "__main__":
    unittest.main(verbosity=2)
