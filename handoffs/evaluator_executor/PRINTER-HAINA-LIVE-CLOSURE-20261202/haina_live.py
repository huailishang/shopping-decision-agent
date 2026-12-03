"""Conditional live Haina bridge for PRINTER-HAINA-LIVE-CLOSURE-20261202.

This module never reads credentials or sends network traffic until a fresh,
manually verified account/use receipt passes the access gate. It reuses the
existing Haina MCP transport only after that gate. Raw provider responses are
never persisted by this module.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import hashlib
import json
import math
import re
import sys
import uuid

PACKET_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKET_DIR.parents[2]
PREVIOUS_CANDIDATE_DIR = PACKET_DIR.parent / "PRINTER-LIVE-CANDIDATE-20261201"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(PREVIOUS_CANDIDATE_DIR) not in sys.path:
    sys.path.insert(0, str(PREVIOUS_CANDIDATE_DIR))

from shopping_decision.model_identifiers import extract_model_tokens

MODELS = {
    "HL-L1238W": "Brother HL-L1238W",
    "M232dw": "HP M232dw",
}
QUERIES = {
    "HL-L1238W": "兄弟 HL-L1238W",
    "M232dw": "惠普 M232dw",
}
MCP_TOOL = "product_sku_search"
MAX_PRODUCTS_INSPECTED = 5
MAX_RESPONSE_AGE_SECONDS = 600
MAX_RECEIPT_AGE_SECONDS = 300
PLANNED_HTTP_REQUESTS = 4  # initialize + initialized notification + 2 SKU searches
MAX_HAINA_BUSINESS_CALLS = 10
ACCESSORY_HINTS = ("硒鼓", "墨粉", "粉盒", "鼓架", "打印纸", "标签纸",
                   "墨水", "碳粉", "配件", "连接线", "适用", "兼容")
USED_HINTS = ("二手", "拆机", "翻新", "维修机", "官翻")
BUNDLE_HINTS = ("套餐", "套装", "加小白盒", "组合装", "颜色分类",
                "多型号", "多规格", "可选型号", "随机型号")
TRUSTED_RETAIL_SUFFIXES = (
    "jd.com", "jd.hk", "taobao.com", "tmall.com",
)


def _now(value=None):
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("timezone_aware_clock_required")
    return value.astimezone(timezone.utc)


def _parse_time(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (TypeError, ValueError, OverflowError):
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip()) and len(value.strip()) <= 1000


def _is_int(value):
    return type(value) is int


def evaluate_access_gate(receipt, *, now=None,
                         planned_http_requests=PLANNED_HTTP_REQUESTS):
    """Return BLOCKED, INTERNAL_ONLY, or DISPLAY without reading any secret."""
    result = {
        "status": "BLOCKED",
        "reasons": [],
        "planned_http_requests": planned_http_requests,
        "api_key_read": False,
        "network_requests": 0,
    }
    if not isinstance(receipt, dict):
        result["reasons"].append("missing_manual_account_receipt")
        return result

    try:
        current = _now(now)
    except ValueError:
        result["reasons"].append("invalid_local_clock")
        return result

    # Separate owner-directed experiment, not a verified account receipt.
    # Never converts an assumption into a PASS or enables ordinary default mode.
    if receipt.get("mode") == "owner_directed_one_shot_20261202":
        authorized = _parse_time(receipt.get("authorized_at"))
        if (authorized is None or not 0 <= (current - authorized).total_seconds() <= 1800
                or receipt.get("owner_statement") != "assume_free_quota_sufficient_and_call"
                or planned_http_requests != PLANNED_HTTP_REQUESTS
                or receipt.get("scope") != list(MODELS)):
            result["reasons"].append("invalid_or_expired_owner_experiment")
            return result
        result.update(status="DISPLAY", allow_query=True, allow_parse=True,
                      allow_display=True, allow_audit_retention=False, allow_links=False,
                      account_verified=False, no_charge_proven=False,
                      authorization_basis="owner_directed_assumption_not_verified_account",
                      reasons=["owner_directed_free_quota_assumption", "account_and_metering_unverified",
                               "private_transient_display_only_no_product_retention_or_links"])
        return result

    verified_at = _parse_time(receipt.get("verified_at"))
    if verified_at is None:
        result["reasons"].append("missing_or_invalid_verified_at")
    else:
        age = (current - verified_at).total_seconds()
        if age < 0 or age > MAX_RECEIPT_AGE_SECONDS:
            result["reasons"].append("account_receipt_not_fresh_within_300_seconds")

    for field in ("verified_by", "period"):
        if not _nonempty(receipt.get(field)):
            result["reasons"].append("missing_" + field)

    evidence_refs = receipt.get("evidence_refs")
    if not isinstance(evidence_refs, dict):
        evidence_refs = {}
    for field in ("quota", "terms_query_parse"):
        if not _nonempty(evidence_refs.get(field)):
            result["reasons"].append("missing_evidence_ref_" + field)

    permissions = receipt.get("permissions")
    if not isinstance(permissions, dict):
        permissions = {}

    for field in ("query", "parse"):
        if permissions.get(field) is not True:
            result["reasons"].append("query_or_parse_permission_not_proven:" + field)

    for field in ("free_remaining", "worst_units_per_request", "shared_reserve",
                  "stats_delay_seconds"):
        if not _is_int(receipt.get(field)) or receipt[field] < 0:
            result["reasons"].append("invalid_" + field)

    if _is_int(receipt.get("worst_units_per_request")) and receipt["worst_units_per_request"] < 1:
        result["reasons"].append("worst_units_per_request_must_be_positive")
    if receipt.get("capability_enabled") is not True:
        result["reasons"].append("product_sku_search_capability_not_proven_enabled")
    if receipt.get("no_charge_proven") is not True:
        result["reasons"].append("zero_charge_not_proven")

    numeric_ok = all(
        _is_int(receipt.get(k)) and receipt[k] >= 0
        for k in ("free_remaining", "worst_units_per_request", "shared_reserve")
    ) and _is_int(receipt.get("worst_units_per_request")) and receipt["worst_units_per_request"] > 0

    if numeric_ok:
        required = planned_http_requests * receipt["worst_units_per_request"] + receipt["shared_reserve"]
        result["required_free_units"] = required
        if receipt["free_remaining"] < required:
            result["reasons"].append("verified_free_remaining_below_worst_case_plus_shared_reserve")

    if result["reasons"]:
        return result

    # The 30,000/month policy is deliberately not used as a current balance.
    result["status"] = "INTERNAL_ONLY"
    display_refs_ok = (
        _nonempty(evidence_refs.get("display"))
        and _nonempty(evidence_refs.get("audit_retention"))
    )
    if (permissions.get("display") is True
            and permissions.get("audit_retention") is True
            and display_refs_ok):
        result["status"] = "DISPLAY"

    result["allow_query"] = True
    result["allow_parse"] = True
    result["allow_display"] = result["status"] == "DISPLAY"
    result["allow_audit_retention"] = result["status"] == "DISPLAY"
    result["allow_links"] = (
        result["allow_display"]
        and permissions.get("links") is True
        and _nonempty(evidence_refs.get("links"))
    )
    if not result["allow_display"]:
        result["reasons"].append("query_parse_only_no_authorized_display_and_audit_retention")
    if not result["allow_links"]:
        result["reasons"].append("source_links_not_authorized_or_not_evidenced")
    return result


def load_manual_receipt(path=None):
    """Read only the manually completed account receipt; never read haina.env."""
    path = Path(path) if path else PACKET_DIR / "account_access_receipt.json"
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, UnicodeError):
        return None
    # The owner exception is only passed explicitly by the packet launcher.
    if isinstance(value, dict) and value.get("mode") == "owner_directed_one_shot_20261202":
        return None
    return value if isinstance(value, dict) else None


def _supplier_price_hint(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        raw = _safe_text(value, 60)
        if raw is not None and re.fullmatch(r"(?:¥|￥)?\s*[0-9]{1,10}(?:\.[0-9]{1,2})?", raw):
            return raw
        return None
    if type(value) is int and 0 <= value <= 10_000_000_000:
        return str(value)
    if type(value) is float and math.isfinite(value) and 0 <= value <= 10_000_000_000:
        return str(value)
    return None


def _value_hash(value):
    if value is None or isinstance(value, bool):
        return None
    raw = str(value).strip()
    if not raw or len(raw) > 4096:
        return None
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _safe_text(value, limit=500):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > limit:
        return None
    if any(ord(ch) < 32 and ch not in "\n\t\r" for ch in value):
        return None
    return value


def _host(value):
    raw = _safe_text(value, 4096)
    if raw is None:
        return None
    try:
        parsed = urlsplit(raw)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            return None
        return parsed.hostname.lower()
    except ValueError:
        return None


def _trusted_retail_host(host):
    if not isinstance(host, str):
        return False
    return any(host == suffix or host.endswith("." + suffix)
               for suffix in TRUSTED_RETAIL_SUFFIXES)


def _model_match(target, title, spec_text=""):
    title_tokens = set(extract_model_tokens(title))
    spec_tokens = set(extract_model_tokens(spec_text))
    combined = title_tokens | spec_tokens
    # HP sales titles also use bare 232dw/233dw/232dwc aliases.
    # Treat an additional variant as a conflict, not as the requested model.
    if target == "M232dw":
        for value in (title, spec_text):
            combined.update("M" + m.upper() for m in re.findall(
                r"(?<![A-Z0-9])([0-9]{3}[A-Z]{1,3})(?![A-Z0-9])", value, re.I))

    if target == "HL-L1238W":
        title_exact = bool(re.search(r"(?<![A-Z0-9])HL-?L1238W(?![A-Z0-9])", title, re.I))
        allowed = {"HL-L1238W", "HLL1238W"}
        spec_conflict = bool(spec_tokens - allowed)
    elif target == "M232dw":
        # Accept a stand-alone 232dw alias, but never M232dwc or other variants.
        title_exact = bool(re.search(r"(?<![A-Z0-9])M?232DW(?![A-Z0-9])", title, re.I))
        allowed = {"M232DW"}
        spec_conflict = bool(spec_tokens - allowed)
    else:
        return False, "unsupported_model"

    if not title_exact:
        return False, "title_model_not_exact"
    if combined - allowed or spec_conflict:
        return False, "title_or_spec_model_conflict"
    return True, "exact_title_model"


def _flatten_products(payload):
    data = payload.get("data")
    if not isinstance(data, list) or len(data) > 50:
        return None, "invalid_data_shape"
    flattened = []
    count_audits = []
    for entity_index, entity in enumerate(data, 1):
        if not isinstance(entity, dict):
            count_audits.append({"kind": "entity", "index": entity_index, "status": "invalid"})
            continue
        sku_result = entity.get("sku_result")
        if not isinstance(sku_result, dict):
            count_audits.append({"kind": "sku_result", "index": entity_index, "status": "missing"})
            continue
        sku_list = sku_result.get("sku_list")
        if not isinstance(sku_list, list) or len(sku_list) > 20:
            count_audits.append({"kind": "sku_list", "index": entity_index, "status": "invalid"})
            continue
        reported_skus = sku_result.get("sku_count")
        count_audits.append({
            "kind": "sku_count",
            "reported": reported_skus if _is_int(reported_skus) and reported_skus >= 0 else None,
            "observed": len(sku_list),
            "matches": reported_skus == len(sku_list) if _is_int(reported_skus) else None,
        })
        for sku_index, sku in enumerate(sku_list, 1):
            if not isinstance(sku, dict):
                count_audits.append({"kind": "sku", "entity": entity_index, "index": sku_index, "status": "invalid"})
                continue
            products = sku.get("sku_products")
            if not isinstance(products, list) or len(products) > 20:
                count_audits.append({"kind": "sku_products", "entity": entity_index, "index": sku_index, "status": "invalid"})
                continue
            reported_products = sku.get("sku_products_count")
            count_audits.append({
                "kind": "sku_products_count",
                "reported": reported_products if _is_int(reported_products) and reported_products >= 0 else None,
                "observed": len(products),
                "matches": reported_products == len(products) if _is_int(reported_products) else None,
            })
            for product_index, product in enumerate(products, 1):
                flattened.append((entity_index, entity, sku_index, sku, product_index, product))
    return (flattened, count_audits), None


def normalize_sku_payload(model_id, query, payload, *, captured_at,
                          allow_display, allow_links, now=None):
    """Parse one real MCP payload; captured_at is bound before the HTTP request."""
    current = _now(now)
    captured = _parse_time(captured_at)
    base = {
        "model_id": model_id,
        "query": query,
        "source": "Haina MCP product_sku_search",
        "source_mode": "real_live",
        "status": "invalid_payload",
        "returned_count": 0,
        "inspected_count": 0,
        "not_inspected_count": 0,
        "accepted_count": 0,
        "rejected_count": 0,
        "count_audits": [],
        "row_audits": [],
        "items": [],
        "platform_identity_verified_count": 0,
        "quote_verified_count": 0,
        "purchase_recommendation_approved": False,
        "transactions_enabled": False,
    }
    if model_id not in MODELS or query != QUERIES[model_id]:
        base["reason"] = "query_model_binding_invalid"
        return base
    if captured is None:
        base["reason"] = "capture_time_missing_invalid_or_naive"
        return base
    age = (current - captured).total_seconds()
    if age < 0 or age > MAX_RESPONSE_AGE_SECONDS:
        base["reason"] = "capture_time_future_or_stale"
        return base
    if not isinstance(payload, dict) or type(payload.get("error_code")) is not int:
        base["reason"] = "provider_payload_or_error_code_invalid"
        return base
    if payload.get("error_code") != 0:
        base.update(status="provider_error", reason="provider_business_error")
        return base

    flattened_result, error = _flatten_products(payload)
    if error:
        base["reason"] = error
        return base
    flattened, audits = flattened_result
    base["returned_count"] = len(flattened)
    base["inspected_count"] = min(len(flattened), MAX_PRODUCTS_INSPECTED)
    base["not_inspected_count"] = max(0, len(flattened) - MAX_PRODUCTS_INSPECTED)
    base["count_audits"] = audits

    seen = set()
    items = []
    for ordinal, entry in enumerate(flattened[:MAX_PRODUCTS_INSPECTED], 1):
        entity_index, entity, sku_index, sku, product_index, product = entry
        row_audit = {"ordinal": ordinal, "entity_index": entity_index, "sku_index": sku_index, "product_index": product_index}
        base["row_audits"].append(row_audit)
        if not isinstance(product, dict):
            base["rejected_count"] += 1
            row_audit["reason"] = "invalid_product_shape"
            continue
        title = _safe_text(product.get("title"), 500)
        if title is None:
            base["rejected_count"] += 1
            row_audit["reason"] = "missing_or_invalid_title"
            continue

        spec = product.get("union_spec")
        if spec is None:
            spec = product.get("spec_detail")
        if isinstance(spec, (dict, list)):
            spec_text = json.dumps(spec, ensure_ascii=False, default=str)[:4000]
        elif isinstance(spec, str):
            spec_text = spec[:4000]
        else:
            spec_text = ""
        sku_prop = _safe_text(product.get("sku_prop"), 300) or ""
        axes = sku.get("sku_axes") if isinstance(sku.get("sku_axes"), dict) else {}
        axes_text = json.dumps(axes, ensure_ascii=False, default=str)[:1000]
        exact, identity_reason = _model_match(model_id, title, " ".join((spec_text, sku_prop, axes_text)))

        category = (
            _safe_text(product.get("cate3_name"), 120)
            or _safe_text(product.get("category"), 120)
            or _safe_text(entity.get("entity_type"), 120)
            or ""
        )
        lower_title = title.lower()
        accessory = any(x in title for x in ACCESSORY_HINTS)
        used = any(x in title for x in USED_HINTS)
        bundle = any(x in title for x in BUNDLE_HINTS)
        printer_kind = ("打印机" in title or "打印机" in category
                        or "printer" in lower_title or "printer" in category.lower())
        raw_url = _safe_text(product.get("url"), 4096)
        host = _host(raw_url)
        trusted_host = _trusted_retail_host(host)
        provider_ids = "|".join(str(x or "") for x in (
            product.get("id"), sku.get("sku_id"), (entity.get("sku_result") or {}).get("spu_id")
        ))
        dedupe_material = provider_ids if provider_ids.strip("|") else title + "|" + (host or "")
        dedupe_key = hashlib.sha256((model_id + "|" + dedupe_material).encode("utf-8")).hexdigest()
        duplicate = dedupe_key in seen
        seen.add(dedupe_key)

        if not exact:
            reason = identity_reason
        elif accessory:
            reason = "accessory_or_consumable"
        elif used:
            reason = "used_or_refurbished"
        elif bundle:
            reason = "bundle_or_variant_ambiguous"
        elif not printer_kind:
            reason = "whole_printer_kind_not_proven"
        elif not host or not trusted_host:
            reason = "source_host_missing_or_untrusted"
        elif duplicate:
            reason = "duplicate_supplier_record"
        else:
            reason = "conditional_whole_printer_lead"

        row_audit["reason"] = reason
        if reason == "conditional_whole_printer_lead":
            base["accepted_count"] += 1
            source_material = "|".join((model_id, query, captured.isoformat(), title, dedupe_key))
            source_id = "haina-" + hashlib.sha256(source_material.encode("utf-8")).hexdigest()[:20]
            row_audit["source_id"] = source_id if allow_display else None
            supplier_price = _supplier_price_hint(product.get("final_price"))
            provider_time = None
            for time_field in ("observed_at", "updated_at", "update_time", "publish_time",
                               "create_time", "timestamp", "last_updated"):
                candidate_time = product.get(time_field)
                if candidate_time is not None:
                    provider_time = _safe_text(str(candidate_time), 100)
                    if provider_time:
                        break
            safe_axes = {}
            for axis_key, axis_value in list(axes.items())[:5]:
                safe_key = _safe_text(str(axis_key), 50)
                safe_value = _safe_text(str(axis_value), 80)
                if safe_key and safe_value:
                    safe_axes[safe_key] = safe_value
            item = {
                "source_id": source_id,
                "source": "Haina MCP product_sku_search",
                "source_mode": "real_live",
                "model_id": model_id,
                "title": title,
                "supplier_entity_name": _safe_text(entity.get("entity_name"), 160),
                "mall_hint": _safe_text(product.get("mall_name"), 120),
                "seller_hint": _safe_text(product.get("shop_name"), 160),
                "seller_type_hint": _safe_text(product.get("shop_type"), 80),
                "source_host": host,
                "source_url": raw_url if allow_links else None,
                "supplier_price_hint": supplier_price,
                "supplier_price_is_platform_quote": False,
                "captured_at": captured.isoformat(),
                "provider_timestamp_hint": provider_time,
                "provider_timestamp_role": "unverified_provider_declared_time",
                "configuration_hints": {
                    "sku_prop": sku_prop[:300] or None,
                    "sku_axes": safe_axes,
                    "spec_excerpt": _safe_text(spec_text, 1000),
                },
                "supplier_spu_id_hash": _value_hash((entity.get("sku_result") or {}).get("spu_id")),
                "supplier_sku_id_hash": _value_hash(sku.get("sku_id")),
                "supplier_item_id_hash": _value_hash(product.get("id")),
                "identity_status": "exact_title_model_conditional_lead",
                "condition_status": "unknown",
                "configuration_status": "unknown",
                "supplier_ids_are_platform_ids": False,
                "platform_item_id": None,
                "platform_identity_verified": False,
                "quote_verified": False,
                "purchasable": False,
                "reason": "仅为当次海纳返回的精确型号整机线索；新机、单机配置、原生SKU和地区价格仍需原平台核验",
                "next_action": "核对原平台同型号新机、单机配置、店铺、河南周口库存、运费和整机到手价",
            }
            if allow_display:
                items.append(item)
        else:
            base["rejected_count"] += 1

    base["items"] = items
    if base["accepted_count"]:
        base["status"] = "source_leads_unverified" if allow_display else "internal_only"
    elif base["returned_count"] == 0:
        base["status"] = "no_rows"
    else:
        base["status"] = "no_exact_whole_printer_candidate"
    if not allow_display:
        base["display_suppressed"] = True
    return base


def _parse_content(rpc):
    if not isinstance(rpc, dict):
        return None
    result = rpc.get("result")
    if not isinstance(result, dict) or result.get("isError") is True:
        return None
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured
    for item in result.get("content", []):
        if not isinstance(item, dict) or item.get("type") != "text":
            continue
        raw = item.get("text")
        if not isinstance(raw, str):
            continue
        try:
            value = json.loads(raw)
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    return None


def _default_transport():
    # Import is safe; load_key() is not called until after the account gate.
    from reports.haina_mcp_tool_catalog_probe_20261114 import req, load_key, parse_json_or_sse
    return req, load_key, parse_json_or_sse


def run_live_queries(receipt, *, cancel_event=None, request_fn=None,
                     key_loader=None, rpc_parser=None, now_fn=None):
    """Two serial SKU queries. No retries, no raw-response persistence."""
    gate = evaluate_access_gate(receipt, now=(now_fn() if now_fn else None))
    output = {
        "status": gate["status"],
        "gate": gate,
        "business_calls": 0,
        "transport_requests": 0,
        "call_summaries": [],
        "results": [],
        "raw_response_saved": False,
        "credential_logged": False,
        "transactions_enabled": False,
        "purchase_recommendation_approved": False,
    }
    if gate["status"] == "BLOCKED":
        return output
    if cancel_event is not None and cancel_event.is_set():
        output["status"] = "CANCELLED"
        return output

    # Frozen packet allows only one real attempt at each of the two models.
    # Atomically reserve the whole attempt before credential access; failures
    # and cancellations also consume the reservation. No automatic replay.
    real_transport = request_fn is None or key_loader is None or rpc_parser is None
    if real_transport:
        reservation = PACKET_DIR / "evidence" / "executor" / "live-attempt-reservation.json"
        try:
            reservation.parent.mkdir(parents=True, exist_ok=True)
            with reservation.open("x", encoding="utf-8") as stream:
                json.dump({"reserved_at": _now().isoformat(), "max_business_calls": 2,
                           "max_transport_requests": PLANNED_HTTP_REQUESTS}, stream)
        except FileExistsError:
            output["status"] = "BLOCKED_ATTEMPT_ALREADY_RESERVED"
            return output
        except OSError:
            output["status"] = "BLOCKED_LEDGER_UNAVAILABLE"
            return output
        default_req, default_loader, default_parser = _default_transport()
        request_fn = request_fn or default_req
        key_loader = key_loader or default_loader
        rpc_parser = rpc_parser or default_parser

    # This is the first point at which the existing local credential loader may run.
    # It is unreachable unless a fresh, manually verified receipt passed the gate.
    try:
        key = key_loader()
    except (Exception, SystemExit) as exc:
        output.update(status="BLOCKED_CREDENTIAL_UNAVAILABLE",
                      error_type=type(exc).__name__)
        return output
    if not isinstance(key, str) or not key.strip():
        output.update(status="BLOCKED_CREDENTIAL_UNAVAILABLE")
        return output

    def send(payload, session=None):
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("cancelled_before_transport")
        if output["transport_requests"] >= PLANNED_HTTP_REQUESTS:
            raise PermissionError("transport_limit_reached")
        current_gate = evaluate_access_gate(receipt, now=(now_fn() if now_fn else None))
        if current_gate["status"] != gate["status"]:
            raise PermissionError("account_gate_changed_or_expired")
        # Keep an attempt ledger, not raw provider content or credentials.
        if real_transport:
            ledger = reservation.with_name("live-call-ledger.jsonl")
            row = {"at": _now().isoformat(), "event": "attempt",
                   "method": payload.get("method"), "request_no": output["transport_requests"] + 1,
                   "max_units": receipt.get("worst_units_per_request"),
                   "authorization_basis": current_gate.get("authorization_basis", "verified_account_receipt")}
            with ledger.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row) + "\n")
        output["transport_requests"] += 1
        if payload.get("method") == "tools/call":
            output["business_calls"] += 1
        response = request_fn(key, payload, session)
        if real_transport:
            with ledger.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({"event": "response", "request_no": output["transport_requests"],
                                         "http": response.get("http")}) + "\n")
        return response

    try:
        init = send({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "shopping-decision-readonly-closure", "version": "0.1"},
            },
        })
        init_rpc = rpc_parser(init.get("raw", b""))
        if init.get("http") != 200 or not isinstance(init_rpc.get("result"), dict):
            output.update(status="MCP_INITIALIZE_FAILED")
            return output
        session_id = init.get("session")
        if not isinstance(session_id, str) or not session_id.strip():
            output.update(status="MCP_SESSION_MISSING")
            return output

        notify = send({"jsonrpc": "2.0", "method": "notifications/initialized"}, session_id)
        if notify.get("http") not in (200, 202, 204):
            output.update(status="MCP_INITIALIZED_NOTIFICATION_FAILED")
            return output

        for model_id in ("HL-L1238W", "M232dw"):
            if cancel_event is not None and cancel_event.is_set():
                output["status"] = "CANCELLED"
                break
            captured_at = _now(now_fn() if now_fn else None).isoformat()
            response = send({
                "jsonrpc": "2.0",
                "id": 10 + output["business_calls"],
                "method": "tools/call",
                "params": {"name": MCP_TOOL, "arguments": {"query": QUERIES[model_id]}},
            }, session_id)
            raw = response.get("raw", b"")
            raw_bytes = raw if isinstance(raw, bytes) else str(raw).encode("utf-8", errors="replace")
            rpc = rpc_parser(raw)
            payload = _parse_content(rpc)
            if response.get("http") != 200 or payload is None:
                output["call_summaries"].append({
                    "model_id": model_id, "status": "TRANSPORT_OR_RPC_FAILED",
                    "http": response.get("http"),
                    "response_sha256": hashlib.sha256(raw_bytes).hexdigest() if raw_bytes else None,
                })
                continue
            normalized = normalize_sku_payload(
                model_id, QUERIES[model_id], payload,
                captured_at=captured_at, allow_display=gate.get("allow_display", False),
                allow_links=gate.get("allow_links", False),
                now=_now(now_fn() if now_fn else None),
            )
            normalized["response_sha256"] = hashlib.sha256(raw_bytes).hexdigest() if raw_bytes else None
            output["call_summaries"].append({
                "model_id": model_id,
                "status": normalized["status"],
                "returned_count": normalized["returned_count"],
                "inspected_count": normalized["inspected_count"],
                "not_inspected_count": normalized["not_inspected_count"],
                "accepted_count": normalized["accepted_count"],
                "rejected_count": normalized["rejected_count"],
                # Categorical diagnostics only: no raw title, URL or product ID.
                "row_classifications": [{"ordinal": row.get("ordinal"), "reason": row.get("reason")}
                                        for row in normalized.get("row_audits", [])],
                "response_sha256": normalized["response_sha256"],
            })
            output["results"].append(normalized)
            if cancel_event is not None and cancel_event.is_set():
                output["status"] = "CANCELLED"
                output["results"] = []
                break
    except (InterruptedError, PermissionError) as exc:
        output.update(status="CANCELLED" if isinstance(exc, InterruptedError) else "BLOCKED_GATE_OR_LIMIT",
                      error_type=type(exc).__name__, results=[])
        return output
    except Exception as exc:
        output.update(status="TRANSPORT_EXCEPTION", error_type=type(exc).__name__)
        return output

    if output["status"] not in ("CANCELLED", "TRANSPORT_EXCEPTION"):
        if gate["status"] == "INTERNAL_ONLY":
            output["status"] = "INTERNAL_ONLY"
            # No candidate rows are exposed when display/audit permission is absent.
            for result in output["results"]:
                result["items"] = []
                result["display_suppressed"] = True
        elif any(r.get("accepted_count", 0) for r in output["results"]):
            output["status"] = "DISPLAY_READY"
        elif output["business_calls"] == 2:
            output["status"] = "NO_EXACT_CANDIDATE"
        else:
            output["status"] = "PARTIAL_OR_FAILED"
    return output


def build_professional_decision(session_view, live_result, gate):
    """Join fresh supplier leads to existing manufacturer research without quote inflation."""
    decision = {
        "status": "research_only",
        "version": session_view.get("version"),
        "candidates": [],
        "research": [],
        "preferred": None,
        "alternative": None,
        "verified_quotes": 0,
        "platform_identity_verified": 0,
        "purchase_recommendation_approved": False,
        "transactions_enabled": False,
        "simulated": False,
        "source_mode": "real_live" if live_result.get("business_calls", 0) else "none",
        "baseline_no_source_candidate_count": 0,
        "real_candidate_count": 0,
        "next_actions": [],
    }
    base_decision = session_view.get("decision", {})
    research_rows = base_decision.get("research", [])
    decision["baseline_no_source_candidate_count"] = len(base_decision.get("candidates", []))
    decision["research"] = research_rows

    if gate.get("status") != "DISPLAY" or live_result.get("status") != "DISPLAY_READY":
        if live_result.get("status") == "NO_EXACT_CANDIDATE" and live_result.get("business_calls"):
            decision["next_actions"] = [
                "海纳已返回真实数据，但本轮检查的商品没有通过整机型号与来源筛选。",
                "保留厂家型号研究；下一步核查拒绝分类和来源覆盖，不把未匹配视为全平台无货。",
            ]
        else:
            decision["next_actions"] = [
                "本轮未得到可展示的真实商品候选；保留厂家型号研究。",
                "根据本次调用状态核查访问条件、响应或解析错误。",
            ]
        return decision

    leads = []
    for result in live_result.get("results", []):
        if result.get("source_mode") == "real_live":
            leads.extend(result.get("items", []))

    decision["real_candidate_count"] = len(leads)
    for lead in leads:
        research = next((r for r in research_rows if r.get("model_id") == lead.get("model_id")), {})
        hard = research.get("hard", {})
        failed = [k for k, v in hard.items() if v == "failed"]
        unknown = [k for k, v in hard.items() if v == "unknown"]
        status = "excluded" if failed else "conditional_candidate"
        reasons = [
            "海纳当次真实返回的精确型号整机线索；不是已核验的平台销售SKU。",
            research.get("reason", "厂家型号研究仍需结合用户硬条件复核。"),
            "新机状态、单机配置、地区库存、运费和整机到手价仍未知。",
        ]
        if failed:
            reasons.append("与已确认硬条件冲突：" + "、".join(failed))
        elif unknown:
            reasons.append("尚未证实的硬条件：" + "、".join(unknown))
        decision["candidates"].append({
            **lead,
            "status": status,
            "hard_conditions": hard,
            "manufacturer_fact_ids": research.get("fact_ids", []),
            "reasons": reasons,
        })

    if decision["candidates"]:
        decision["status"] = "conditional_candidates"
        decision["next_actions"] = [
            "逐条打开获准的原平台详情，核对原生商品ID、准确型号、新机单机配置和店铺。",
            "再核河南周口库存、运费、优惠资格和整机到手价；供应商报价不能替代平台报价。",
            "在完成原平台核验前，不给出可购买结论，也不下单。",
        ]
    else:
        decision["next_actions"] = ["没有符合门槛的真实整机线索，保留型号研究并说明未匹配原因。"]
    return decision


def result_is_current(token, pending_token, current_version, session_active):
    """A late response is usable only for the still-active request version."""
    return (
        token is not None
        and token == pending_token
        and isinstance(token, tuple)
        and len(token) == 2
        and token[0] == current_version
        and session_active is True
    )


def write_audit_receipt(live_result, gate, *, output_dir=None):
    """Persist only sanitized evidence, and only when audit-retention permission passed."""
    if gate.get("status") != "DISPLAY" or gate.get("allow_audit_retention") is not True:
        raise PermissionError("audit_retention_not_authorized")
    output_dir = Path(output_dir) if output_dir else PACKET_DIR / "evidence" / "live"
    output_dir.mkdir(parents=True, exist_ok=True)
    safe = {
        "task_id": "PRINTER-HAINA-LIVE-CLOSURE-20261202",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "status": live_result.get("status"),
        "business_calls": live_result.get("business_calls"),
        "transport_requests": live_result.get("transport_requests"),
        "call_summaries": live_result.get("call_summaries", []),
        "results": live_result.get("results", []),
        "raw_response_saved": False,
        "credential_logged": False,
        "transactions_enabled": False,
    }
    path = output_dir / (
        "live-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-" + uuid.uuid4().hex[:8] + ".json"
    )
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(safe, ensure_ascii=False, indent=2) + "\n")
    return path


def main():
    receipt = load_manual_receipt()
    gate = evaluate_access_gate(receipt)
    print(json.dumps({
        "task_id": "PRINTER-HAINA-LIVE-CLOSURE-20261202",
        "gate": gate,
        "credential_read": False,
        "network_requests": 0,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
