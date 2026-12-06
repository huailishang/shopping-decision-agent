"""Single authorized local run. No default live mode or self-issued witness.
A separate authorized observer must supply a live witness host; no product
data is sent to another model or persisted. This module never opens orders.
"""
import datetime as dt
import hashlib
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
from full_response import HERE, PREV, legacy, MAX_BYTES
from session_consumer import LiveSession, consume_response, launch_window, utcnow

TASK = "PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206"
MODEL = "M232dw"
ROOT = HERE.parents[2]
OUT = HERE / "evidence/executor"

def preflight(live, account):
    a = live.authorization
    if not live.authorized() or not live.active():
        return "independent_witness_or_confirmed_session_missing"
    if a.get("task") != TASK or a.get("owner_new_single_query") is not True or a.get("model") != MODEL:
        return "new_single_query_authorization_missing"
    try:
        issued = dt.datetime.fromisoformat(a["authorized_at"])
        if not 0 <= (utcnow() - issued).total_seconds() <= 4 * 3600:
            return "authorization_expired"
    except (KeyError, TypeError, ValueError):
        return "authorization_time_invalid"
    if not isinstance(account, dict) or account.get("mode") == "owner_directed_one_shot_20261202":
        return "account_unverified"
    gate = legacy.evaluate_access_gate(account, planned_http_requests=4)
    if gate["status"] == "BLOCKED" or not gate.get("allow_query") or not gate.get("allow_parse"):
        return "account_unverified"
    permissions, refs = account.get("permissions", {}), account.get("evidence_refs", {})
    if not all(permissions.get(k) is True and isinstance(refs.get(k), str) and refs[k].strip()
               for k in ("display", "links", "transient_audit")):
        return "session_permissions_unverified"
    return None

def run_once(session, authorization, account, witness=None):
    """Only an approved local witness host can invoke this with real evidence.
    witness.preflight() requires actual independent attendance; witness(stage,
    row, page, chain) performs actual in-session observation. No default host.
    An assertion from this program alone is not independent acceptance.
    """
    live = LiveSession(session, authorization, witness)
    report = {"task": TASK, "status": "BLOCKED", "business_calls": 0,
              "transport_requests": 0, "product_browser_actions": 0,
              "raw_retained": False, "transactions": 0, "user_click_observed": False}
    report["reason"] = preflight(live, account)
    if report["reason"]:
        live.close()
        return report
    check = getattr(witness, "preflight", None)
    if not callable(check) or check() is not True:
        live.close()
        report["reason"] = "actual_independent_witness_not_ready"
        return report
    freeze = json.loads((HERE / "FREEZE.json").read_text(encoding="utf8"))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if head != freeze["baseline_head"] or not all(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h for p, h in freeze["sha256"].items()):
        live.close()
        report["reason"] = "freeze_mismatch"
        return report
    spec = importlib.util.spec_from_file_location("_existing_purchase_browser", PREV / "owner_live_observation.py")
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    browser = None
    profile = None
    reserved = False
    def ledger(entry):
        with (OUT / "live-call-ledger.jsonl").open("a", encoding="utf8") as f:
            f.write(json.dumps(entry) + "\n")
    try:
        profile = tempfile.TemporaryDirectory(prefix="full-response-session-")
        browser = old.Browser(Path(profile.name))
        browser.start()
        if preflight(live, account):
            report["reason"] = "preflight_expired"
            return report
        with (OUT / "live-attempt-reservation.json").open("x", encoding="utf8") as f:
            json.dump({"task": TASK, "reserved_at": utcnow().isoformat(), "business_limit": 1,
                       "transport_limit": 4, "product_browser_limit": 4}, f)
        reserved = True
        request, load_key, parse = legacy._default_transport()
        key = load_key()
        def send(payload, sid=None):
            if preflight(live, account) or report["transport_requests"] >= 4:
                raise PermissionError("transport_gate")
            business = payload["method"] == "tools/call"
            if business and report["business_calls"]:
                raise PermissionError("business_limit")
            report["transport_requests"] += 1
            report["business_calls"] += int(business)
            ledger({"event": "attempt", "at": utcnow().isoformat(), "method": payload["method"], "request_no": report["transport_requests"]})
            result = request(key, payload, sid)
            ledger({"event": "response", "request_no": report["transport_requests"], "http": result.get("http")})
            return result
        init = send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "shopping-decision-readonly-closure", "version": "0.1"}}})
        if init["http"] != 200 or not isinstance(parse(init["raw"]).get("result"), dict) or not init["session"]:
            report["reason"] = "initialize_failed"
            return report
        notified = send({"jsonrpc": "2.0", "method": "notifications/initialized"}, init["session"])
        if notified["http"] not in (200, 202, 204):
            report["reason"] = "notification_failed"
            return report
        captured = utcnow()
        response = send({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": legacy.MCP_TOOL, "arguments": {"query": legacy.QUERIES[MODEL]}}}, init["session"])
        if response["http"] != 200 or len(response["raw"]) > MAX_BYTES:
            report["reason"] = "provider_or_size_gate"
            return report
        payload = legacy._parse_content(parse(response["raw"]))
        if payload is None:
            report["reason"] = "invalid_provider_payload"
            return report
        report["comparison"] = consume_response(live, browser, MODEL, legacy.QUERIES[MODEL], payload,
                                                captured_at=captured.isoformat(), raw_bytes=len(response["raw"]))
        payload = response = init = notified = key = None
        if not live.witnessed:
            report["reason"] = "no_witnessed_sales_page"
            return report
        launch_window(live, browser)
        report["user_click_observed"] = bool(live.clicked)
        report["status"] = "OBSERVED_PENDING_INDEPENDENT_REVIEW" if live.clicked else "BLOCKED"
        report["reason"] = "independent_review_required" if live.clicked else "no_witnessed_user_click"
    except (Exception, SystemExit) as exc:
        report["reason"] = "runtime_blocked"
        report["error_type"] = type(exc).__name__
    finally:
        report["product_browser_actions"] = live.actions
        live.close()
        if browser:
            try:
                browser.close()
            except Exception:
                report["browser_cleanup_failed"] = True
        if profile:
            try:
                profile.cleanup()
            except Exception:
                report["profile_cleanup_failed"] = True
        if reserved:
            with (OUT / "live-summary.json").open("x", encoding="utf8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
    return report

if __name__ == "__main__":
    print(json.dumps({"status": "BLOCKED", "reason": "requires_authorized_live_independent_witness_host",
                      "business_calls": 0, "transport_requests": 0}))
    raise SystemExit(2)
