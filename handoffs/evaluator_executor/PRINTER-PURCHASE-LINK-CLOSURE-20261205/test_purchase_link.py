"""Minimal synthetic logic probes only; never retained as real evidence."""
import unittest,tempfile
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from purchase_link import Session,FIXED,decision,validate_receipt,demand_digest,sha
class LinkTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(test_mode=False)
        for t in (FIXED,"确认这些需求","接受未知，先研究"):self.s.send(t)
        self.assertTrue(self.s.eligible())
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        def proof(name,data):
            (self.root/"private").mkdir(exist_ok=True)
            (self.root/"private"/name).write_bytes(data);return {"path":"private/"+name,"sha256":sha(data)}
        now=datetime.now(timezone.utc).isoformat()
        # Synthetic URL and receipts only, never opened and never stored in the runtime evidence directory.
        link="https://go.smzdm.com/SYNTHETIC_ONLY?ref=test"
        target="https://item.jd.com/123456789.html"
        title="兄弟 HL-L1238W 黑白激光打印机"
        self.r={"authorization":{"query_or_owner_link_allowed":True,"display_allowed":True,"audit_allowed":True,"reference":"TEST ONLY"},
          "observer_role":"authorized_executor","observer_reference":"TEST ONLY","demand_sha256":demand_digest(self.s.view()),
          "source_record":{"source":"haina","platform":"JD","record_id":"synthetic","session_id":"test","url":link,"model_id":"HL-L1238W","title":title,"observed_at":now,"proof":proof("source.txt",b"TEST synthetic source")},
          "page_observation":{"record_id":"synthetic","session_id":"test","redirect_chain":[link,target],"hop_ips":["1.1.1.1","8.8.8.8"],"final_url":target,"original_url_sha256":sha(link.encode()),
           "method":"normal_browser_observer","state":"visible_sales_detail","item_kind":"printer","condition":"new","configuration":"single_printer","model_id":"HL-L1238W","title":title,"specification":"HL-L1238W 单机新机","observed_at":now,"proof":proof("page.txt",b"TEST synthetic page")}}
    def check(self,r):return validate_receipt(r,self.s.view(),self.root)
    def test_positive_logic_missing_price(self):
        status,item=self.check(self.r);self.assertEqual(status,"accepted_observer_evidence")
        self.assertEqual(item["url"],self.r["source_record"]["url"])
        d=decision(self.s,self.r,self.root);self.assertEqual(len(d["native_candidates"]),1)
        self.assertIsNone(d["within_budget"]);self.assertFalse(d["purchasable"]);self.assertFalse(d["verified_quotes"])
    def test_bad_link_wrong_model(self):
        for u in ("https://127.0.0.1/a","http://item.jd.com/123456789.html","https://item.jd.com.evil.test/a","https://item.jd.com/search"):
            r=deepcopy(self.r);r["page_observation"]["redirect_chain"][-1]=u;r["page_observation"]["final_url"]=u;self.assertIsNone(self.check(r)[1])
        r=deepcopy(self.r);r["page_observation"]["hop_ips"][-1]="192.168.0.1";self.assertIsNone(self.check(r)[1])
        for title in ("兄弟 HL-L1238W 粉盒","HP M232dw 激光打印机","兄弟 HL-L1238W 二手打印机"):
            r=deepcopy(self.r);r["page_observation"]["title"]=title;self.assertIsNone(self.check(r)[1])
    def test_change_and_permission(self):
        r=deepcopy(self.r);r["authorization"]["display_allowed"]=False;self.assertIsNone(self.check(r)[1])
        r=deepcopy(self.r);r["page_observation"]["original_url_sha256"]="bad";self.assertIsNone(self.check(r)[1])
        r=deepcopy(self.r);r["page_observation"]["proof"]["sha256"]="bad";self.assertIsNone(self.check(r)[1])
        self.s.send("预算改成800元");self.assertFalse(decision(self.s,self.r,self.root)["native_candidates"])
    def test_no_receipt(self):
        self.assertFalse(decision(self.s)["native_candidates"])
if __name__=="__main__":unittest.main()
