"""Reuse the existing confirmed-demand Session and four separate evidence layers.
Only public page observation is replayed; never convert a locator into a verified SKU.
"""
import json,sys
from pathlib import Path
from native_identity import HERE,EVIDENCE,TARGETS,native_locator,user_page_lead
sys.path.insert(0,str(HERE.parent/"PRINTER-LIVE-CANDIDATE-20261201"))
from live_candidate import Session,FIXED

def build_decision(view,observation=None,manual=None):
    research=view.get("decision",{}).get("research",[])
    eligible=view.get("phase")=="result" and view.get("active") is True
    result={"version":view.get("version"),"research":research if eligible else [],
            "intermediary":{"status":"historical_aggregate_only","display_items":[],
                            "note":"海纳前包仅有中转域诊断摘要，不能恢复具体跳转目标"},
            "native_candidates":[],"public_page_leads":[],"verified_quotes":[],
            "within_budget":None,"purchasable":False,"transactions_enabled":False,
            "direction":"先确认需求","next_action":"完成需求确认后再研究"}
    if not eligible:return result
    c=view.get("confirmed",{})
    by_model={r["model_id"]:r for r in research}
    if c.get("needs_color") is False and c.get("requires_scan") is False and c.get("requires_auto_duplex") is False:
        preferred="HL-L1238W"
        result["direction"]="优先研究兄弟 HL-L1238W：黑白单打印满足功能方向，避免为非必要功能付费；预算及耗材成本仍待核。"
    else:
        preferred=None
        result["direction"]="按修改后的硬条件重新研究；扫描或自动双面需求可优先核对惠普 M232dw，若需要彩印则这两款不合适。"
    if isinstance(observation,dict) and observation.get("source")=="direct_public_page" and observation.get("http_status")==200 and observation.get("access_status")=="partial_public_page" and observation.get("model_anchor") is True:
        mid=observation.get("model_id")
        if mid in by_model and by_model[mid].get("status")!="excluded" and observation.get("url")==TARGETS.get(mid) and native_locator(observation["url"]):
            result["public_page_leads"].append({"model_id":mid,"url":observation["url"],
              "observed_at":observation.get("observed_at"),"locator":observation.get("locator"),
              "status":"direct_page_model_anchor_only","native_identity_verified":False,
              "quote_verified":False,"seller":"未知","configuration":"未知"})
    if manual and manual.get("version")==view.get("version"):
        lead=manual.get("lead",{})
        if lead.get("status")=="user_observed_native_lead" and by_model.get(lead.get("model_id"),{}).get("status") not in (None,"excluded"):
            result["public_page_leads"].append(lead)
    region=c.get("delivery_region") or "实际收货地"
    result["next_action"]=f"打开原商城页，确认同型号新机单机配置、店铺及商品编号；再选{region}核库存、运费、优惠和到手价。缺项不判预算满足。"
    return result

def read_observation():
    p=EVIDENCE/"public-detail-result.json"
    return json.loads(p.read_text(encoding="utf8")) if p.is_file() else None
