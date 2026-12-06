import unittest, json, sys
from datetime import datetime,timezone
from copy import deepcopy
from full_response import compare,legacy,OLD,MAX_RECORDS
from session_consumer import LiveSession,Session,FIXED,consume_response
sys.path.insert(0,str(OLD))
from test_live_closure import product,payload

MODEL="M232dw"
def run(p,**kw):
    now=datetime.now(timezone.utc)
    return compare(MODEL,legacy.QUERIES[MODEL],p,captured_at=now.isoformat(),
                   raw_bytes=len(json.dumps(p).encode()),now=now,**kw)
def bad(i):return product("HP M232dw 粉盒",item_id=str(i))
def good(i,url="https://item.jd.com/123456789.html"):
    return product("HP M232dw 黑白激光打印机 全新",item_id=str(i),url=url)

class Tests(unittest.TestCase):
    def test_six_and_fifteen(self):
        for index in (5,14):
            rows=[bad(i) for i in range(15)];rows[index]=good(index)
            p=payload(rows);before=deepcopy(p);r=run(p,allow_display=True,allow_links=True)
            self.assertEqual(p,before);self.assertEqual(legacy.MAX_PRODUCTS_INSPECTED,5)
            self.assertEqual((r["baseline"]["inspected_count"],r["baseline"]["accepted_count"]),(5,0))
            self.assertEqual((r["full"]["inspected_count"],r["full"]["accepted_count"]),(15,1))
            self.assertEqual(r["verified_sales_pages"],0);self.assertEqual(len(r["items"]),1)
            print(json.dumps({"synthetic_only":True,"position":index+1,"baseline":r["baseline"],"full":r["full"]},ensure_ascii=True))
    def test_scope_and_permission(self):
        rows=[good(0,"https://go.smzdm.com/TEST"),good(1,"https://item.jd.com.evil.test/TEST"),good(2,"http://item.jd.com/123.html"),good(3,"https://detail.tmall.com/TEST"),bad(4),good(5,"https://item.jd.com/234.html")]
        rows[5].pop("final_price")
        r=run(payload(rows),allow_display=True,allow_links=True)
        self.assertEqual(r["full"]["accepted_count"],2);self.assertEqual(r["missing_fields"]["final_price"],1)
        self.assertEqual(len(r["items"]),2);self.assertEqual(r["verified_sales_pages"],0)
        self.assertFalse(run(payload(rows),allow_display=True)["items"])
    def test_limit_and_shape(self):
        p=payload([bad(i) for i in range(20)])
        p["data"]*=6
        r=run(p,allow_display=True,allow_links=True)
        self.assertEqual((r["status"],r["full"]["returned_count"],r["full"]["inspected_count"],r["full"]["not_inspected_count"]),("PARTIAL",120,MAX_RECORDS,20))
        self.assertFalse(r["items"])
        self.assertEqual(r["candidate_disposition"],"scan_limit_blocked")
        q=payload([good(1)]);q["data"][0]["sku_result"]["sku_count"]=2
        result=run(q,allow_display=True,allow_links=True)
        self.assertEqual(result["status"],"PARTIAL")
        self.assertEqual(result["structure_gap_reasons"],{"count_mismatch_sku_count":1})
        self.assertEqual(result["candidate_disposition"],"individual_verification_only")
        self.assertEqual(result["pending_page_verification_count"],1)
        self.assertEqual(len(result["items"]),1)
        self.assertEqual(result["verified_sales_pages"],0)
        self.assertFalse(run(q,allow_display=True)["items"])
        # Unknown count metadata is also incomplete, not an unsafe row.
        del q["data"][0]["sku_result"]["sku_count"]
        result=run(q,allow_display=True,allow_links=True)
        self.assertEqual(result["structure_gap_reasons"],{"count_unknown_sku_count":1})
        self.assertEqual(result["status"],"PARTIAL")
        self.assertEqual(len(result["items"]),1)
        # A malformed entity is quarantined, not an authorization to use it.
        # An intact sibling can proceed to individual page verification ONLY.
        q["data"].append({"sku_result":None})
        result=run(q,allow_display=True,allow_links=True)
        self.assertEqual(result["status"],"PARTIAL")
        self.assertEqual(result["hard_structure_gap_count"],1)
        self.assertEqual(result["candidate_disposition"],"unaffected_entity_verification_only")
        self.assertEqual(result["quarantined_entity_count"],1)
        self.assertEqual(len(result["items"]),1)
        self.assertEqual(result["verified_sales_pages"],0)
        # Reproduce the real diagnostic category with synthetic data, not the
        # discarded provider response: invalid SKU list in a separate entity.
        q=payload([good(1)])
        q["data"].insert(0,{"sku_result":{"sku_list":None}})
        result=run(q,allow_display=True,allow_links=True)
        self.assertEqual(result["structure_gap_reasons"],{"hard_sku_list_invalid":1})
        self.assertEqual(result["status"],"PARTIAL")
        self.assertEqual(result["pending_page_verification_count"],1)
        # A malformed sibling SKU inside the candidate's own entity quarantines
        # that entity, even though the valid row still parses.
        q=payload([good(1)])
        q["data"][0]["sku_result"]["sku_list"].append(None)
        q["data"][0]["sku_result"]["sku_count"]=2
        result=run(q,allow_display=True,allow_links=True)
        self.assertEqual(result["status"],"PARTIAL")
        self.assertEqual(result["candidate_disposition"],"affected_entity_quarantined")
        self.assertEqual(result["quarantined_candidate_count"],1)
        self.assertFalse(result["items"])
        self.assertFalse(run({"error_code":0,"data":None},allow_display=True,allow_links=True)["items"])
        # Soft discrepancy never permits an unsafe link or an accessory.
        z=payload([good(1,"https://item.jd.com.evil.test/TEST"),bad(2)])
        z["data"][0]["sku_result"]["sku_count"]=2
        result=run(z,allow_display=True,allow_links=True)
        self.assertEqual(result["status"],"PARTIAL")
        self.assertFalse(result["items"])
        self.assertEqual(result["full"]["rejected_count"],2)
    def test_bounded_visible_landing(self):
        from page_route import choose_visible_target,route_class,page_summary
        landing="https://www.smzdm.com/TEST"
        target="https://item.jd.com/123456789.html"
        data={"url":landing,"titles":["HP M232dw 黑白激光打印机 全新"],"access_challenge":False,
              "links":[{"href":target,"label":"去京东购买","visible":True}]}
        self.assertEqual(choose_visible_target(MODEL,landing,data)[0],target)
        for changed in (
            dict(data,access_challenge=True),
            dict(data,titles=["HP M232dw 粉盒"]),
            dict(data,url="https://www.smzdm.com/OTHER"),
            dict(data,links=[{"href":target,"label":"立即下单","visible":True}]),
            dict(data,links=[{"href":"https://item.jd.com.evil.test/TEST","label":"去购买","visible":True}]),
            dict(data,links=[{"href":target,"label":"去购买","visible":False}]),
            dict(data,links=data["links"]+[{"href":"https://item.jd.com/234567890.html","label":"去购买","visible":True}]),
        ):
            self.assertIsNone(choose_visible_target(MODEL,landing,changed)[0])
        self.assertEqual(route_class(target),"jd_product_detail")
        self.assertEqual(route_class(landing),"smzdm_intermediary")
        class SyntheticBrowser:
            docs=[landing,target]
            responses=[{"status":302},{"status":200}]
        summary=page_summary(SyntheticBrowser(),{"signals":{"chain_public_and_trusted":True}})
        self.assertEqual(summary["document_http_statuses"],[302,200])
        self.assertNotIn(landing,json.dumps(summary))
        self.assertNotIn(target,json.dumps(summary))
    def test_discount_documented_direct_link(self):
        from discount_source import adapt
        now=datetime.now(timezone.utc)
        url="https://item.jd.com/123456789.html"
        row={"title":"HP M232dw 黑白激光打印机 全新","mall_name":"京东","mall_id":183,
             "url":"https://www.smzdm.com/TEST","direct_link":url,"price":600}
        cases=[row,dict(row),dict(row,title="HP M232dw 粉盒"),
               dict(row,mall_name="淘宝"),dict(row,direct_link="https://item.jd.com.evil.test/123.html"),
               dict(row,direct_link="https://go.smzdm.com/TEST"),dict(row,direct_link=None)]
        p={"error_code":0,"data":{"rows":cases}}
        k=dict(model=MODEL,captured_at=now.isoformat(),now=now)
        r=adapt(p,**k,allow_display=True,allow_links=True)
        self.assertEqual((r["returned_count"],r["inspected_count"],r["pending_count"],r["rejected_count"]),(7,7,1,6))
        self.assertEqual(r["items"][0]["source_url"],url)
        self.assertEqual(r["items"][0]["source_mode"],"real_live_alternative_source")
        self.assertIsNone(r["items"][0]["budget_met"])
        self.assertEqual(r["verified_sales_pages"],0)
        self.assertFalse(adapt(p,**k,allow_display=True)["items"])
        self.assertFalse(adapt({"error_code":0,"data":{"rows":[row]*101}},**k,allow_display=True,allow_links=True)["items"])
        self.assertFalse(adapt({"error_code":1},**k,allow_display=True,allow_links=True)["items"])
        del r["items"]
        self.assertNotIn(url,json.dumps(r));self.assertNotIn(row["title"],json.dumps(r))
    def test_ordinary_chrome_primary_title_selected_variant(self):
        from normal_chrome import assess_visible
        url="https://item.jd.com/123456789.html"
        t="HP M232dw 黑白激光打印机"
        row={"url":url,"detail":True,"doc_title":t+" - 京东","names":[t],
             "configs":["M232dw","单机"],"purchase_cta_visible":True,
             "self_operated_hint":True,"access_challenge":False}
        r=assess_visible(row,MODEL)
        self.assertEqual(r["state"],"normal_chrome_visible_sales_detail")
        self.assertFalse(r["newness_verified"])
        self.assertFalse(r["per_hop_verified"])
        self.assertEqual(r["transient"]["final_url"],url)
        for bad in (dict(row,names=[]),dict(row,names=[t,"其他型号打印机"]),
                    dict(row,doc_title="其他型号打印机"),dict(row,configs=["M233dw","单机"]),
                    dict(row,access_challenge=True),dict(row,url="https://item.jd.com.evil.test/123.html")):
            self.assertNotIn("transient",assess_visible(bad,MODEL))
    def test_no_witness_and_changed_demand(self):
        s=Session(test_mode=False)
        for t in (FIXED,"确认这些需求","接受未知，先研究"):s.send(t)
        self.assertTrue(s.eligible())
        a={k:True for k in ("query_or_owner_link_allowed","display_allowed","links_allowed","transient_audit_allowed","independent_witness_available")}
        a["reference"]="synthetic test only"
        live=LiveSession(s,a)
        self.assertFalse(live.authorized())
        self.assertEqual(consume_response(live,None,MODEL,legacy.QUERIES[MODEL],{},captured_at="",raw_bytes=1)["status"],"BLOCKED_PREFLIGHT")
        self.assertFalse(live.decision(s)["native_candidates"]);self.assertFalse(live.click("https://item.jd.com/123.html",None))
        s.send("预算改成800元");self.assertFalse(live.decision(s)["native_candidates"]);self.assertTrue(live.closed)

if __name__=="__main__":unittest.main()
