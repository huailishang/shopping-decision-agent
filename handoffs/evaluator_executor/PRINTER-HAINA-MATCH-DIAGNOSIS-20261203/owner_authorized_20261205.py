"""New owner-directed bounded experiment, NOT verified account or provider terms.
No product payload, title, URL or ID retained. Default gates stay unchanged.
"""
import hashlib
import json
import subprocess
from pathlib import Path
from datetime import datetime, timezone
import match_diagnosis as diag

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
AUTH = "2026-12-05T08:31:55+00:00"
MODE = "owner_directed_20261205"
def gate(receipt, *, now=None, planned_http_requests=4):
    if receipt.get("mode") != MODE:
        return diag.access_gate(receipt, now=now)
    current = diag.legacy._now(now)
    age = (current - datetime.fromisoformat(AUTH)).total_seconds()
    if not 0 <= age <= 3600 or planned_http_requests != 4 or receipt.get("scope") != list(diag.legacy.MODELS):
        return {"status": "BLOCKED", "reasons": ["invalid_or_expired_new_owner_authorization"], "api_key_read": False}
    return {"status": "INTERNAL_ONLY", "allow_query": True, "allow_parse": True,
            "allow_display": False, "allow_links": False, "allow_audit_retention": False,
            "account_verified": False, "no_charge_proven": False,
            "authorization_basis": "owner_directed_20261205_quota_assumption",
            "reasons": ["new_owner_authorization_for_two_readonly_queries", "provider_terms_and_actual_balance_not_verified"],
            "planned_http_requests": 4, "api_key_read": False, "network_requests": 0}

def main():
    frozen = json.loads((HERE / "FREEZE.json").read_text(encoding="utf-8"))
    checks = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h for p,h in frozen["sha256"].items()}
    head = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True).strip()
    if not all(checks.values()):
        print(json.dumps({"status":"BLOCKED_FROZEN_HASH_MISMATCH","head":head,"checks":checks})); return 2
    receipt = {"mode":MODE,"scope":list(diag.legacy.MODELS),"authorized_at":AUTH,
               "owner_statement":"monthly_30000_account_ok_continue_without_rechecking",
               "account_verified":False,"zero_charge_verified":False}
    diag.full.evaluate_access_gate = gate
    if gate(receipt)["status"] == "BLOCKED":
        print(json.dumps(gate(receipt))); return 2
    result = diag.full.run_live_queries(receipt)
    # Operational counts, rule classifications and response digests only; no product data retention.
    safe = {"authorization": receipt, "head":head, "frozen_checks": checks,
            "status": result["status"], "gate": result["gate"],
            "business_calls":result["business_calls"],"transport_requests":result["transport_requests"],
            "summaries":result["call_summaries"],
            "diagnostics":[{"model_id":r["model_id"],"diagnosis":r.get("diagnosis"),
                            "response_sha256":r.get("response_sha256")} for r in result["results"]],
            "error_type":result.get("error_type"),"raw_response_saved":False,"product_data_saved":False,
            "real_display_permitted":False}
    out = HERE / "evidence/executor/20261205-owner-diagnostic.json"
    with out.open("x",encoding="utf-8") as f: json.dump(safe,f,ensure_ascii=False,indent=2)
    print(json.dumps(safe,ensure_ascii=False))
    return 0 if len(result["results"]) == 2 else 2
if __name__=="__main__":
    raise SystemExit(main())
