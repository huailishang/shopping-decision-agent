from __future__ import annotations

import unittest
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from threading import Event

from haina_live import (
    MODELS, QUERIES, evaluate_access_gate, normalize_sku_payload,
    run_live_queries, result_is_current, build_professional_decision,
    write_audit_receipt,
)

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
CAPTURE = NOW.isoformat()


def receipt(**overrides):
    value = {
        "verified_at": NOW.isoformat(),
        "verified_by": "manual-test-only",
        "period": "2026-12",
        "free_remaining": 100,
        "worst_units_per_request": 1,
        "shared_reserve": 5,
        "stats_delay_seconds": 60,
        "capability_enabled": True,
        "no_charge_proven": True,
        "evidence_refs": {
            "quota": "test-only quota evidence",
            "terms_query_parse": "test-only query/parse terms",
            "display": "test-only display permission",
            "audit_retention": "test-only retention permission",
            "links": "test-only link permission",
        },
        "permissions": {
            "query": True,
            "parse": True,
            "display": True,
            "audit_retention": True,
            "links": True,
        },
    }
    value.update(overrides)
    return value


def product(title="兄弟 HL-L1238W 黑白激光打印机 全新",
            item_id="provider-item-001",
            url="https://item.jd.com/123456789.html",
            **extra):
    row = {
        "id": item_id,
        "title": title,
        "url": url,
        "mall_name": "京东",
        "shop_name": "测试店铺",
        "shop_type": "自营",
        "final_price": "899.00",
        "cate3_name": "打印机",
    }
    row.update(extra)
    return row


def payload(rows, *, error_code=0, sku_id="provider-sku-001"):
    return {
        "error_code": error_code,
        "data": [{
            "entity_name": "兄弟 HL-L1238W",
            "sku_result": {
                "spu_id": "provider-spu-001",
                "sku_count": 1,
                "sku_list": [{
                    "sku_id": sku_id,
                    "sku_axes": {},
                    "sku_products_count": len(rows),
                    "sku_products": rows,
                }],
            },
        }],
    }


class GateTests(unittest.TestCase):
    def test_missing_receipt_blocks(self):
        gate = evaluate_access_gate(None, now=NOW)
        self.assertEqual(gate["status"], "BLOCKED")
        self.assertIn("missing_manual_account_receipt", gate["reasons"])

    def test_monthly_30000_is_not_current_balance(self):
        r = receipt()
        r.pop("free_remaining")
        r["monthly_free_limit"] = 30000
        gate = evaluate_access_gate(r, now=NOW)
        self.assertEqual(gate["status"], "BLOCKED")
        self.assertTrue(any(x == "invalid_free_remaining" for x in gate["reasons"]))

    def test_fresh_free_balance_must_cover_all_transport_requests_and_reserve(self):
        r = receipt(free_remaining=8)
        gate = evaluate_access_gate(r, now=NOW)
        self.assertEqual(gate["status"], "BLOCKED")
        self.assertEqual(gate["required_free_units"], 9)

    def test_stale_future_and_naive_receipts_block(self):
        for verified_at in (
            (NOW - timedelta(seconds=301)).isoformat(),
            (NOW + timedelta(seconds=1)).isoformat(),
            "2026-12-02T12:00:00",
        ):
            with self.subTest(verified_at=verified_at):
                gate = evaluate_access_gate(receipt(verified_at=verified_at), now=NOW)
                self.assertEqual(gate["status"], "BLOCKED")

    def test_query_or_parse_permission_missing_blocks(self):
        for field in ("query", "parse"):
            p = dict(receipt()["permissions"])
            p[field] = False
            gate = evaluate_access_gate(receipt(permissions=p), now=NOW)
            self.assertEqual(gate["status"], "BLOCKED")

    def test_display_and_audit_are_separate_permissions(self):
        p = dict(receipt()["permissions"])
        p["display"] = False
        gate = evaluate_access_gate(receipt(permissions=p), now=NOW)
        self.assertEqual(gate["status"], "INTERNAL_ONLY")
        self.assertFalse(gate["allow_display"])
        p = dict(receipt()["permissions"])
        p["audit_retention"] = False
        gate = evaluate_access_gate(receipt(permissions=p), now=NOW)
        self.assertEqual(gate["status"], "INTERNAL_ONLY")

    def test_link_permission_is_independent(self):
        p = dict(receipt()["permissions"])
        p["links"] = False
        gate = evaluate_access_gate(receipt(permissions=p), now=NOW)
        self.assertEqual(gate["status"], "DISPLAY")
        self.assertFalse(gate["allow_links"])

    def test_no_charge_and_capability_must_be_proven(self):
        for change in ({"no_charge_proven": False}, {"capability_enabled": False}):
            gate = evaluate_access_gate(receipt(**change), now=NOW)
            self.assertEqual(gate["status"], "BLOCKED")


class NormalizationTests(unittest.TestCase):
    def normalize(self, model="HL-L1238W", query=None, data=None, **kw):
        return normalize_sku_payload(
            model, query or QUERIES[model], data or payload([product()]),
            captured_at=kw.pop("captured_at", CAPTURE),
            allow_display=kw.pop("allow_display", True),
            allow_links=kw.pop("allow_links", True),
            now=kw.pop("now", NOW),
        )

    def test_exact_brother_lead_is_not_a_verified_platform_sku_or_quote(self):
        out = self.normalize()
        self.assertEqual(out["status"], "source_leads_unverified")
        self.assertEqual(out["accepted_count"], 1)
        item = out["items"][0]
        self.assertEqual(item["source_mode"], "real_live")
        self.assertFalse(item["supplier_ids_are_platform_ids"])
        self.assertIsNone(item["platform_item_id"])
        self.assertFalse(item["platform_identity_verified"])
        self.assertFalse(item["quote_verified"])
        self.assertFalse(item["purchasable"])
        self.assertFalse(item["supplier_price_is_platform_quote"])

    def test_hp_exact_model_and_standalone_alias(self):
        for title in ("惠普 M232dw 黑白激光打印机", "HP 232dw Laser Printer"):
            with self.subTest(title=title):
                out = self.normalize(
                    model="M232dw",
                    data=payload([product(title=title)], sku_id="hp-sku"),
                )
                self.assertEqual(out["accepted_count"], 1)

    def test_hp_near_model_variant_is_rejected(self):
        out = self.normalize(
            model="M232dw",
            data=payload([product(title="惠普 M232dwc 黑白激光打印机")]),
        )
        self.assertEqual(out["accepted_count"], 0)
        self.assertEqual(out["rejected_count"], 1)

    def test_independent_title_order_and_paraphrase_probes(self):
        titles = (
            "兄弟 HL-L1238W 黑白激光打印机",
            "黑白激光打印机 Brother HL-L1238W",
            "Brother HL-L1238W monochrome laser printer",
        )
        for i, title in enumerate(titles):
            with self.subTest(title=title):
                out = self.normalize(data=payload([product(title=title, item_id=f"p-{i}")]))
                self.assertEqual(out["accepted_count"], 1)

    def test_accessory_used_bundle_and_wrong_spec_are_rejected(self):
        rows = [
            product(title="兄弟 HL-L1238W 原装硒鼓"),
            product(title="兄弟 HL-L1238W 翻新打印机", item_id="p2"),
            product(title="兄弟 HL-L1238W 打印机套餐套装", item_id="p3"),
            product(title="兄弟 HL-L1238W 打印机", item_id="p4",
                    union_spec={"认证型号": "M232dw"}),
        ]
        out = self.normalize(data=payload(rows))
        self.assertEqual(out["accepted_count"], 0)
        self.assertEqual(out["rejected_count"], 4)

    def test_non_printer_untrusted_host_and_missing_source_are_rejected(self):
        rows = [
            product(title="兄弟 HL-L1238W 产品", item_id="p1", cate3_name="办公用品"),
            product(title="兄弟 HL-L1238W 打印机", item_id="p2",
                    url="https://example.invalid/product/1"),
            product(title="兄弟 HL-L1238W 打印机", item_id="p3", url=None),
        ]
        out = self.normalize(data=payload(rows))
        self.assertEqual(out["accepted_count"], 0)
        self.assertEqual(out["rejected_count"], 3)

    def test_first_five_returned_rows_are_audited_in_order(self):
        rows = [product(item_id=f"p-{i}") for i in range(6)]
        out = self.normalize(data=payload(rows))
        self.assertEqual(out["returned_count"], 6)
        self.assertEqual(out["inspected_count"], 5)
        self.assertEqual(out["not_inspected_count"], 1)
        self.assertEqual(out["accepted_count"], 5)

    def test_duplicate_supplier_record_is_not_counted_twice(self):
        row = product(item_id="same-provider-id")
        out = self.normalize(data=payload([row, deepcopy(row)]))
        self.assertEqual(out["returned_count"], 2)
        self.assertEqual(out["accepted_count"], 1)
        self.assertEqual(out["rejected_count"], 1)

    def test_source_link_is_hidden_without_link_permission(self):
        out = self.normalize(allow_links=False)
        self.assertIsNone(out["items"][0]["source_url"])
        self.assertEqual(out["items"][0]["source_host"], "item.jd.com")

    def test_internal_only_parses_but_suppresses_candidate_rows(self):
        out = self.normalize(allow_display=False)
        self.assertEqual(out["accepted_count"], 1)
        self.assertEqual(out["items"], [])
        self.assertTrue(out["display_suppressed"])

    def test_invalid_naive_future_and_stale_capture_times_are_rejected(self):
        cases = (
            "2026-12-02T12:00:00",
            (NOW + timedelta(seconds=1)).isoformat(),
            (NOW - timedelta(seconds=601)).isoformat(),
        )
        for captured in cases:
            with self.subTest(captured=captured):
                out = self.normalize(captured_at=captured)
                self.assertEqual(out["accepted_count"], 0)
                self.assertEqual(out["status"], "invalid_payload")

    def test_boolean_error_code_is_not_integer_success(self):
        out = self.normalize(data=payload([product()], error_code=True))
        self.assertEqual(out["status"], "invalid_payload")

    def test_wrong_query_binding_is_rejected(self):
        out = self.normalize(query="惠普 M232dw")
        self.assertEqual(out["reason"], "query_model_binding_invalid")


class ExecutionSafetyTests(unittest.TestCase):
    def test_blocked_gate_never_reads_key_or_calls_transport(self):
        calls = {"key": 0, "request": 0}
        def key_loader():
            calls["key"] += 1
            raise AssertionError("must not read credential")
        def request_fn(*args):
            calls["request"] += 1
            raise AssertionError("must not send network request")
        out = run_live_queries(
            None, key_loader=key_loader, request_fn=request_fn,
            rpc_parser=lambda raw: {},
        )
        self.assertEqual(out["status"], "BLOCKED")
        self.assertEqual(calls, {"key": 0, "request": 0})
        self.assertEqual(out["business_calls"], 0)
        self.assertEqual(out["transport_requests"], 0)

    def test_pre_cancelled_query_never_reads_key_or_calls_transport(self):
        calls = {"key": 0, "request": 0}
        event = Event()
        event.set()
        out = run_live_queries(
            receipt(), cancel_event=event,
            key_loader=lambda: calls.__setitem__("key", calls["key"] + 1),
            request_fn=lambda *args: calls.__setitem__("request", calls["request"] + 1),
            rpc_parser=lambda raw: {},
            now_fn=lambda: NOW,
        )
        self.assertEqual(out["status"], "CANCELLED")
        self.assertEqual(calls, {"key": 0, "request": 0})

    def test_late_or_cancelled_version_result_is_discarded(self):
        token = (7, "request-a")
        self.assertTrue(result_is_current(token, token, 7, True))
        self.assertFalse(result_is_current(token, token, 8, True))
        self.assertFalse(result_is_current(token, None, 7, True))
        self.assertFalse(result_is_current(token, token, 7, False))

    def test_decision_keeps_real_lead_conditional_not_purchase_approved(self):
        gate = evaluate_access_gate(receipt(), now=NOW)
        lead = self.normalize_lead()
        session_view = {
            "version": 3,
            "decision": {"research": [{
                "model_id": "HL-L1238W",
                "hard": {"needs_color": "met", "requires_scan": "met"},
                "fact_ids": ["FACT-1"],
                "reason": "厂家资料研究",
            }]},
        }
        live_result = {
            "status": "DISPLAY_READY",
            "business_calls": 2,
            "results": [{"source_mode": "real_live", "items": [lead]}],
        }
        out = build_professional_decision(session_view, live_result, gate)
        self.assertEqual(out["status"], "conditional_candidates")
        self.assertEqual(out["candidates"][0]["status"], "conditional_candidate")
        self.assertFalse(out["purchase_recommendation_approved"])
        self.assertFalse(out["transactions_enabled"])
        self.assertEqual(out["verified_quotes"], 0)

    def normalize_lead(self):
        return normalize_sku_payload(
            "HL-L1238W", QUERIES["HL-L1238W"], payload([product()]),
            captured_at=CAPTURE, allow_display=True, allow_links=True, now=NOW,
        )["items"][0]

    def test_colour_hard_requirement_excludes_black_white_only_lead(self):
        gate = evaluate_access_gate(receipt(), now=NOW)
        lead = self.normalize_lead()
        session_view = {
            "version": 4,
            "decision": {"research": [{
                "model_id": "HL-L1238W",
                "hard": {"needs_color": "failed"},
                "fact_ids": ["FACT-COLOR"],
                "reason": "该型号不能满足必须彩印的硬条件",
            }]},
        }
        live_result = {
            "status": "DISPLAY_READY",
            "business_calls": 2,
            "results": [{"source_mode": "real_live", "items": [lead]}],
        }
        out = build_professional_decision(session_view, live_result, gate)
        self.assertEqual(out["candidates"][0]["status"], "excluded")
        self.assertFalse(out["purchase_recommendation_approved"])

    def test_audit_write_refuses_without_retention_permission(self):
        with self.assertRaises(PermissionError):
            write_audit_receipt({"status": "DISPLAY_READY"}, {"status": "INTERNAL_ONLY"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
