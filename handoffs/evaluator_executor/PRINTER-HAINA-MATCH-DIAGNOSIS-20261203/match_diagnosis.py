"""Packet-local, offline-first diagnostic; matching predicates remain frozen.
No supplier response is persisted. Synthetic calls never yield displayable items.
"""
from pathlib import Path
import importlib.util
import json
from collections import Counter

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "PRINTER-HAINA-LIVE-CLOSURE-20261202" / "haina_live.py"

def _load(name):
    spec = importlib.util.spec_from_file_location(name, OLD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

legacy = _load("_match_legacy_five")
full = _load("_match_full_thirty")
full.MAX_PRODUCTS_INSPECTED = 30
# All new reservations and ledgers remain inside the new packet.
full.PACKET_DIR = HERE
_original_full = full.normalize_sku_payload

def access_gate(receipt, *, now=None):
    if isinstance(receipt, dict) and receipt.get("mode") == "owner_directed_one_shot_20261202":
        return {"status": "BLOCKED", "reasons": ["previous_exception_exhausted"],
                "network_requests": 0, "api_key_read": False}
    return legacy.evaluate_access_gate(receipt, now=now)

def _field_shapes(row):
    fields = ("title", "url", "union_spec", "spec_detail", "sku_prop", "cate3_name",
              "category", "final_price", "id", "mall_name", "shop_name",
              "observed_at", "updated_at", "timestamp")
    return {f: ("missing" if f not in row else type(row[f]).__name__) for f in fields}

def _categorize(flat, audits, model):
    # Independent categorical observations in addition to the actual first failing gate.
    # No title, link, seller, source ID or raw provider values in this diagnostic.
    seen = set()
    rows = []
    for audit, entry in zip(audits, flat):
        _, entity, _, sku, _, row = entry
        out = {"ordinal": audit["ordinal"], "reason": audit["reason"]}
        if not isinstance(row, dict):
            out["shape"] = type(row).__name__
            rows.append(out)
            continue
        out["fields"] = _field_shapes(row)
        title = legacy._safe_text(row.get("title"), 500)
        spec = row.get("union_spec")
        if spec is None:
            spec = row.get("spec_detail")
        spec_text = (json.dumps(spec, ensure_ascii=False, default=str)[:4000]
                     if isinstance(spec, (dict, list)) else spec[:4000] if isinstance(spec, str) else "")
        prop = legacy._safe_text(row.get("sku_prop"), 300) or ""
        axes = sku.get("sku_axes") if isinstance(sku.get("sku_axes"), dict) else {}
        category = (legacy._safe_text(row.get("cate3_name"), 120)
                    or legacy._safe_text(row.get("category"), 120)
                    or legacy._safe_text(entity.get("entity_type"), 120) or "")
        host = legacy._host(row.get("url"))
        if title:
            exact, reason = legacy._model_match(model, title, " ".join(
                (spec_text, prop, json.dumps(axes, ensure_ascii=False, default=str)[:1000])))
            material = "|".join(str(x or "") for x in
                                (row.get("id"), sku.get("sku_id"), entity["sku_result"].get("spu_id")))
            material = material if material.strip("|") else title + "|" + (host or "")
            duplicate = material in seen
            seen.add(material)
            out.update(model_match=exact, model_reason=reason,
                       accessory=any(x in title for x in legacy.ACCESSORY_HINTS),
                       used=any(x in title for x in legacy.USED_HINTS),
                       bundle=any(x in title for x in legacy.BUNDLE_HINTS),
                       printer_kind=("打印机" in title or "打印机" in category
                                     or "printer" in title.lower() or "printer" in category.lower()),
                       duplicate=duplicate)
        out["source"] = "trusted" if legacy._trusted_retail_host(host) else "untrusted" if host else "missing"
        out["sku_axes_type"] = type(sku.get("sku_axes")).__name__
        rows.append(out)
    return rows

def _summary(result):
    keys = ("status", "reason", "returned_count", "inspected_count", "not_inspected_count",
            "accepted_count", "rejected_count")
    out = {k: result[k] for k in keys if k in result}
    reasons = Counter(r["reason"] for r in result["row_audits"])
    out["reason_counts"] = dict(reasons)
    assert out["returned_count"] == out["inspected_count"] + out["not_inspected_count"]
    assert out["inspected_count"] == out["accepted_count"] + out["rejected_count"] == sum(reasons.values())
    return out

def _compare(model, query, payload, *, captured_at, allow_display, allow_links, now=None):
    # The same immutable in-memory payload and timestamp feed both frozen predicates.
    old = legacy.normalize_sku_payload(model, query, payload, captured_at=captured_at,
            allow_display=False, allow_links=False, now=now)
    new = _original_full(model, query, payload, captured_at=captured_at,
            allow_display=allow_display, allow_links=allow_links and allow_display, now=now)
    flattened, error = legacy._flatten_products(payload) if isinstance(payload, dict) else (None, "invalid")
    rows = _categorize(flattened[0], new["row_audits"], model) if not error else []
    assert len(rows) == new["inspected_count"]
    new["diagnosis"] = {"old": _summary(old), "full": _summary(new), "rows": rows,
                        "shape_audits": new["count_audits"],
                        "additional_accepted": new["accepted_count"] - old["accepted_count"],
                        "rule_changes": False}
    return new

def diagnose_fixture(model, payload, *, captured_at, now=None):
    """Test-only; does not expose a supplier candidate or call any transport."""
    result = _compare(model, legacy.QUERIES[model], payload, captured_at=captured_at,
                      allow_display=False, allow_links=False, now=now)
    return {"source_mode": "synthetic", "items": [], "diagnosis": result["diagnosis"]}

def run_authorized(receipt, *, cancel_event=None):
    """Conditional actual transport. No retries; two fixed searches, four HTTP max.
    Does not renew the consumed owner exception. Returns only in memory.
    """
    gate = access_gate(receipt)
    if gate["status"] == "BLOCKED":
        return {"status": "BLOCKED", "gate": gate, "business_calls": 0,
                "transport_requests": 0, "results": [], "raw_response_saved": False}
    return full.run_live_queries(receipt, cancel_event=cancel_event)

# Keep the original module untouched. The isolated module reuses its transport,
# credentials gate and counter/reservation logic with the extended scan only.
full.normalize_sku_payload = _compare

def save_diagnosis_evidence(result, receipt, *, output_dir=None):
    """Persist only diagnostic categories/counts and response digests with permission.
    No provider titles, item IDs, URL, prices, credentials or raw payloads.
    """
    gate = access_gate(receipt)
    if (gate.get("allow_audit_retention") is not True
            or result.get("gate", {}).get("allow_audit_retention") is not True):
        raise PermissionError("diagnostic_retention_not_authorized")
    from datetime import datetime, timezone
    from uuid import uuid4
    output_dir = Path(output_dir) if output_dir else HERE / "evidence" / "executor"
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for entry in result.get("results", []):
        if entry.get("source_mode") != "real_live":
            continue
        rows.append({"model_id": entry["model_id"],
                     "response_sha256": entry.get("response_sha256"),
                     "diagnosis": entry["diagnosis"]})
    safe = {"task_id": HERE.name, "status": result["status"],
            "business_calls": result["business_calls"],
            "transport_requests": result["transport_requests"],
            "summaries": result.get("call_summaries", []), "diagnostics": rows,
            "raw_response_saved": False}
    path = output_dir / ("diagnosis-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                         + "-" + uuid4().hex[:8] + ".json")
    with path.open("x", encoding="utf-8") as stream:
        json.dump(safe, stream, ensure_ascii=False, indent=2)
    return path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="海纳商品匹配诊断（默认仅检查权限）")
    parser.add_argument("--execute-authorized", action="store_true",
                        help="仅凭有效当期账户及用途回执，执行本包固定两次查询")
    args = parser.parse_args()
    receipt = full.load_manual_receipt(HERE / "account_access_receipt.json")
    gate = access_gate(receipt)
    if not args.execute_authorized or gate["status"] == "BLOCKED":
        print(json.dumps({"task_id": HERE.name, "gate": gate,
                          "network_requests": 0, "credentials_read": False}, ensure_ascii=False))
    else:
        result = run_authorized(receipt)
        safe = {"task_id": HERE.name, "status": result["status"],
                "business_calls": result["business_calls"],
                "transport_requests": result["transport_requests"]}
        # Retention is an independent permission; never dump the result/items.
        try:
            safe["evidence"] = str(save_diagnosis_evidence(result, receipt))
        except (PermissionError, OSError):
            safe["evidence"] = "not_authorized_or_unavailable"
        print(json.dumps(safe, ensure_ascii=False))
