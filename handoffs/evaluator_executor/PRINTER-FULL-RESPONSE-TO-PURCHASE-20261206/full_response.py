"""Packet-local bounded same-response comparison; raw records stay in memory."""
import importlib.util
from pathlib import Path
from collections import Counter
import json
import sys

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / "PRINTER-PURCHASE-LINK-CLOSURE-20261205"
OLD = HERE.parent / "PRINTER-HAINA-LIVE-CLOSURE-20261202"
sys.path.insert(0, str(PREV))
from purchase_link import safe_url, check_model
import haina_live as legacy

MAX_RECORDS = 100
MAX_BYTES = 400000

def isolated(name):
    spec = importlib.util.spec_from_file_location(name, OLD / "haina_live.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

full = isolated("_packet_full_response")
full.MAX_PRODUCTS_INSPECTED = MAX_RECORDS
# Use only previously approved exact HTTPS JD/intermediary hosts, in addition
# to the legacy preliminary classification; final source validation below.
from purchase_link import HOSTS
trusted = full._trusted_retail_host
full._trusted_retail_host = lambda host: trusted(host) or host in HOSTS

def summary(result):
    keys = ("returned_count", "inspected_count", "not_inspected_count",
            "accepted_count", "rejected_count", "status")
    out = {k: result[k] for k in keys}
    out["reason_counts"] = dict(Counter(x["reason"] for x in result["row_audits"]))
    assert out["returned_count"] == out["inspected_count"] + out["not_inspected_count"]
    assert out["inspected_count"] == out["accepted_count"] + out["rejected_count"] == sum(out["reason_counts"].values())
    return out

def compare(model, query, payload, *, captured_at, raw_bytes, allow_display=False,
            allow_links=False, now=None):
    if type(raw_bytes) is not int or not 0 < raw_bytes <= MAX_BYTES:
        return {"status": "BLOCKED_SIZE", "baseline": None, "full": None, "items": []}
    try:
        if len(json.dumps(payload, ensure_ascii=False).encode("utf8")) > MAX_BYTES:
            return {"status": "BLOCKED_SIZE", "baseline": None, "full": None, "items": []}
    except (TypeError, ValueError, RecursionError):
        return {"status": "BLOCKED_SHAPE", "baseline": None, "full": None, "items": []}
    kw = dict(captured_at=captured_at, now=now)
    old = legacy.normalize_sku_payload(model, query, payload, allow_display=False, allow_links=False, **kw)
    # This is an internal in-memory parse, not a permission to display.
    new = full.normalize_sku_payload(model, query, payload, allow_display=True, allow_links=True, **kw)
    if new["status"] in ("invalid_payload", "provider_error"):
        return {"status": "BLOCKED_PAYLOAD", "reason": new.get("reason"), "baseline": summary(old), "full": summary(new), "items": []}
    flattened, err = full._flatten_products(payload)
    if err:
        return {"status": "BLOCKED_SHAPE", "baseline": summary(old), "full": summary(new), "items": []}
    flat, shape = flattened
    missing = Counter()
    for entry in flat[:MAX_RECORDS]:
        row = entry[-1]
        if isinstance(row, dict):
            for key in ("title", "url", "id", "mall_name", "shop_name", "final_price"):
                if row.get(key) in (None, ""): missing[key] += 1
        else: missing["invalid_product_shape"] += 1
    accepted = iter(new["items"])
    eligible = []
    for audit in new["row_audits"]:
        if audit["reason"] != "conditional_whole_printer_lead": continue
        item = next(accepted)
        if not safe_url(item.get("source_url")):
            audit["reason"] = "outside_approved_https_jd_slice"
        elif not check_model(model, item.get("title")):
            audit["reason"] = "whole_printer_title_not_verified"
        else:
            audit["reason"] = "eligible_link_pending_page_verification"
            eligible.append((audit["entity_index"],item))
            continue
        new["accepted_count"] -= 1
        new["rejected_count"] += 1
    # Separate provider-declared count inconsistencies from missing/unparseable
    # branches. Count metadata is not an identity or safety predicate for an
    # individually parsed record. It still prevents a completeness claim.
    gaps = Counter()
    affected_entities = set()
    unscoped_hard_gap = False
    for a in shape:
        kind = a["kind"] if a["kind"] in ("entity","sku_result","sku_list","sku","sku_products","sku_count","sku_products_count") else "unknown"
        if a.get("status") in ("missing","invalid"):
            gaps["hard_"+kind+"_"+a["status"]] += 1
            # _flatten_products preserves ancestry. Quarantine the entire affected
            # entity; a malformed sibling must not poison a different valid entity.
            index = a.get("index") if kind in ("entity","sku_result","sku_list") else a.get("entity")
            if type(index) is int and 1 <= index <= len(payload["data"]):
                affected_entities.add(index)
            else:
                unscoped_hard_gap = True
        elif a.get("matches") is False:
            gaps["count_mismatch_"+kind] += 1
        elif a.get("matches") is None and kind in ("sku_count","sku_products_count"):
            gaps["count_unknown_"+kind] += 1
    hard_gaps = sum(v for k,v in gaps.items() if k.startswith("hard_"))
    structural_gaps = sum(gaps.values())
    partial = bool(new["not_inspected_count"] or structural_gaps)
    status = "PARTIAL" if partial else "COMPLETE_SCAN"
    new["status"] = status
    # Keep the root/payload and record-cap gates. Isolate known-invalid entity
    # subtrees instead of blocking unrelated candidates. Never claim the partial
    # response is complete, nor that a pending link is a verified product.
    isolated_items = [item for entity,item in eligible if entity not in affected_entities]
    permitted = allow_display is True and allow_links is True
    can_verify = permitted and not unscoped_hard_gap and new["not_inspected_count"] == 0
    disposition = ("permission_blocked" if not permitted else
                   "unscoped_structure_blocked" if unscoped_hard_gap else
                   "scan_limit_blocked" if new["not_inspected_count"] else
                   "unaffected_entity_verification_only" if hard_gaps and isolated_items else
                   "affected_entity_quarantined" if hard_gaps else
                   "individual_verification_only" if partial else
                   "normal_individual_verification")
    # Counts only may leave the session; never export row audits, IDs or hashes.
    return {"status":status, "baseline":summary(old), "full":summary(new),
            "missing_fields":dict(missing), "structure_gap_count":structural_gaps,
            "structure_gap_reasons":dict(gaps), "hard_structure_gap_count":hard_gaps,
            "quarantined_entity_count":len(affected_entities),
            "quarantined_candidate_count":len(eligible)-len(isolated_items),
            "candidate_disposition":disposition,
            "pending_page_verification_count":len(isolated_items) if can_verify else 0,
            "items":isolated_items if can_verify else [],
            "raw_retained":False, "verified_sales_pages":0}
