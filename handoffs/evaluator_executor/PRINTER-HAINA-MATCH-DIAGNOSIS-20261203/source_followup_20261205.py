"""One bounded source-coverage follow-up, using only remaining packet budget.
No URL/title/raw provider data persists; only source domain classes and aggregate counts.
"""
import json, re, hashlib
from pathlib import Path
from collections import Counter
import match_diagnosis as d
import owner_authorized_20261205 as auth
HERE = Path(__file__).resolve().parent
FIRST = HERE / "evidence/executor/20261205-owner-diagnostic.json"
RUN = HERE / "source-followup-20261205"
original_compare = d._compare
# Only report public registered-domain-like suffixes, never full URL/path/query.
def source_category(host):
    if not host: return "missing"
    if d.legacy._trusted_retail_host(host): return "native_retail_domain"
    if host == "smzdm.com" or host.endswith(".smzdm.com"): return "smzdm_intermediary"
    if host == "zhidemai.com" or host.endswith(".zhidemai.com"): return "zhidemai_intermediary"
    if host == "yangkeduo.com" or host.endswith(".yangkeduo.com") or host == "pinduoduo.com" or host.endswith(".pinduoduo.com"): return "pinduoduo_out_of_scope"
    if host == "douyin.com" or host.endswith(".douyin.com") or host == "jinritemai.com" or host.endswith(".jinritemai.com"): return "douyin_out_of_scope"
    if host == "suning.com" or host.endswith(".suning.com"): return "suning_out_of_scope"
    if host == "vip.com" or host.endswith(".vip.com"): return "vip_out_of_scope"
    # Only allow ordinary DNS suffix; never store IPs, host identifiers or URL components.
    pieces=host.split(".")
    suffix=".".join(pieces[-3:] if host.endswith((".com.cn",".net.cn",".co.uk")) else pieces[-2:])
    if re.fullmatch(r"[a-z][a-z0-9-]{0,40}(?:\.[a-z]{2,12}){1,2}",suffix):
        return "other_domain:"+suffix
    return "other_untrusted"
def compare(model,query,payload,**kw):
    r=original_compare(model,query,payload,**kw)
    flattened,error=d.legacy._flatten_products(payload) if isinstance(payload,dict) else (None,"invalid")
    if not error:
        counts=Counter()
        for audit,entry in zip(r["row_audits"],flattened[0]):
            row=entry[-1]
            if isinstance(row,dict):
                counts[audit["reason"]+"|"+source_category(d.legacy._host(row.get("url")))]+=1
        r["diagnosis"]["source_domain_classes"]=dict(counts)
    return r
def main():
    prior=json.loads(FIRST.read_text(encoding="utf-8"))
    assert prior["business_calls"]==2 and prior["transport_requests"]==4
    assert all(prior["frozen_checks"].values())
    assert not (RUN/"evidence/executor/live-attempt-reservation.json").exists()
    frozen=json.loads((HERE/"FREEZE.json").read_text(encoding="utf-8"))
    checks={p:hashlib.sha256((auth.ROOT/p).read_bytes()).hexdigest()==h for p,h in frozen["sha256"].items()}
    assert all(checks.values())
    receipt=prior["authorization"]
    assert auth.gate(receipt)["status"]=="INTERNAL_ONLY"
    # Second and last batch: retailer-constrained queries, same exact models and gates.
    for model in d.legacy.MODELS:
        q=d.legacy.QUERIES[model]+" 京东"
        d.legacy.QUERIES[model]=q
        d.full.QUERIES[model]=q
    d.full.PACKET_DIR=RUN
    d.full.evaluate_access_gate=auth.gate
    d.full.normalize_sku_payload=compare
    result=d.full.run_live_queries(receipt)
    safe={"status":result["status"],"business_calls":result["business_calls"],"transport_requests":result["transport_requests"],
          "total_business_calls":2+result["business_calls"],"total_transport_requests":4+result["transport_requests"],
          "summaries":result["call_summaries"],"diagnostics":[{"model_id":r["model_id"],"diagnosis":r.get("diagnosis"),
          "response_sha256":r.get("response_sha256")} for r in result["results"]],"raw_response_saved":False,
          "error_type":result.get("error_type"),"product_data_saved":False,"display_permitted":False}
    out=RUN/"evidence/executor/diagnostic.json"
    with out.open("x",encoding="utf-8") as f: json.dump(safe,f,ensure_ascii=False,indent=2)
    print(json.dumps(safe,ensure_ascii=False))
    return 0 if len(result["results"])==2 else 2
if __name__=="__main__":
    raise SystemExit(main())
