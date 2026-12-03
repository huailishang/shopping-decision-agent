import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from threading import Event
from match_diagnosis import diagnose_fixture, run_authorized, access_gate, legacy, full

NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
MODEL = "HL-L1238W"

def row(n, title="兄弟 HL-L1238W 打印机", url="https://item.jd.com/123.html"):
    return {"id": str(n), "title": title, "url": url, "cate3_name": "打印机"}

def payload(rows):
    groups = [rows[i:i+20] for i in range(0,len(rows),20)]
    return {"error_code": 0, "data": [{"sku_result": {"sku_count": len(groups),
        "sku_list": [{"sku_id": str(i), "sku_products_count": len(group),
                      "sku_products": group} for i,group in enumerate(groups)]}}]}

def diag(rows, captured=NOW):
    return diagnose_fixture(MODEL, payload(rows), captured_at=captured.isoformat(), now=NOW)

class DiagnosisTests(unittest.TestCase):
    def test_same_response_rank_cutoff_and_conservation(self):
        rows = [row(i, "其他型号打印机") for i in range(5)] + [row(5)]
        d = diag(rows)
        self.assertEqual(d["source_mode"], "synthetic")
        self.assertEqual(d["items"], [])
        a = d["diagnosis"]
        self.assertEqual((a["old"]["accepted_count"], a["full"]["accepted_count"]), (0, 1))
        self.assertEqual(a["full"]["inspected_count"], 6)
        self.assertEqual(a["additional_accepted"], 1)
        self.assertEqual(legacy.MAX_PRODUCTS_INSPECTED, 5)

    def test_cap_30(self):
        a = diag([row(i) for i in range(31)])["diagnosis"]["full"]
        self.assertEqual((a["returned_count"], a["inspected_count"], a["not_inspected_count"]), (31,30,1))

    def test_reasons_and_fields(self):
        rows = [row(1, "兄弟 HL-L1238W 打印机 硒鼓"), row(2, "兄弟 HL-L1238W 打印机 翻新"),
                row(3, "兄弟 HL-L1238W 打印机 套餐"), row(4, url="https://evil.example/123"),
                row(5, "兄弟 HL-L1238W HL-L1230W 打印机"), row(6), row(6)]
        a = diag(rows)["diagnosis"]
        self.assertEqual(a["full"]["accepted_count"], 1)
        self.assertEqual(a["full"]["rejected_count"], 6)
        self.assertTrue(a["rows"][0]["accessory"])
        self.assertTrue(a["rows"][1]["used"])
        self.assertTrue(a["rows"][2]["bundle"])
        self.assertEqual(a["rows"][3]["source"], "untrusted")
        self.assertFalse(a["rows"][4]["model_match"])
        self.assertTrue(a["rows"][6]["duplicate"])
        self.assertEqual(a["rows"][0]["fields"]["title"], "str")

    def test_stale_and_future(self):
        for when in (NOW-timedelta(seconds=601), NOW+timedelta(seconds=1)):
            a = diag([row(1)], when)["diagnosis"]["full"]
            self.assertEqual(a["accepted_count"], 0)
            self.assertEqual(a["reason"], "capture_time_future_or_stale")

    def test_gate_blocks_missing_and_old_exception(self):
        with patch.object(full, "run_live_queries", side_effect=AssertionError("network forbidden")):
            for receipt in (None, {"mode":"owner_directed_one_shot_20261202"}):
                result = run_authorized(receipt)
                self.assertEqual(result["status"], "BLOCKED")
                self.assertEqual(result["transport_requests"], 0)

    def test_no_display_and_late(self):
        result = diag([row(1)])
        self.assertEqual(result["items"], [])
        self.assertFalse(legacy.result_is_current((1,"a"), (2,"b"), 2, True))
        self.assertFalse(legacy.result_is_current((1,"a"), (1,"a"), 1, False))
        self.assertTrue(legacy.result_is_current((1,"a"), (1,"a"), 1, True))

if __name__ == "__main__":
    unittest.main()
