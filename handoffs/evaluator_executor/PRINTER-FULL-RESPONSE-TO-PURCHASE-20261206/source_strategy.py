"""Choose the next evidence source without issuing an API call.
Historical provider summaries are aggregated only; no item data or links
are recovered. Source choice never upgrades a lead to a verified product.
"""
from collections import Counter
import json
from full_response import HERE
ROOT=HERE.parents[2]
REPORTS=ROOT/"reports"

def historical_pro():
    files=("haina_probe_20261114_hp_jd.json","haina_probe_20261114_brother_broad_jd.json")
    totals=Counter()
    cases=[]
    for name in files:
        data=json.loads((REPORTS/name).read_text(encoding="utf8"))
        if data.get("status")!="success" or data.get("request_mall_id")!="183":
            raise ValueError("historical_pro_evidence_invalid")
        rows=data.get("summaries",[])
        if not isinstance(rows,list) or data.get("rows_returned")!=len(rows):
            raise ValueError("historical_pro_counts_invalid")
        types=Counter("jd_promotion_redirect" if r.get("url_domain_only")=="union-click.jd.com"
                      else "other_unverified" for r in rows)
        counts={"rows":len(rows),"jd_promotion_redirect":types["jd_promotion_redirect"],
                "explicit_item_or_sku_fields":data.get("explicit_item_or_sku_field_count")}
        if type(counts["explicit_item_or_sku_fields"]) is not int:
            raise ValueError("historical_identity_count_unknown")
        totals.update(counts)
        cases.append({"case":data["probe_case"],"observed_at":data["observed_at"],**counts})
    return {"mode":"historical_aggregate_only","cases":cases,"totals":dict(totals),
            "current_api_verified":False,"verified_sales_pages":0}

def route(*,sku_pending,verified_pages,pro_history,jd_union_authorized=False):
    if type(sku_pending) is not int or type(verified_pages) is not int or not 0<=verified_pages<=sku_pending:
        raise ValueError("invalid_candidate_counts")
    if verified_pages:
        return {"next":"consume_same_session_verified_page","formal_recommendation":False}
    if sku_pending:
        return {"next":"inspect_original_or_visible_detail_route_once",
                "if_no_detail":"seek_authorized_native_source",
                "repeat_same_query":False,"formal_recommendation":False}
    totals=pro_history.get("totals",{})
    if jd_union_authorized is True:
        return {"next":"verify_current_official_native_api_contract_before_call",
                "repeat_same_query":False,"formal_recommendation":False}
    return {"next":"research_and_manual_marketplace_search_only",
            "pro_history_has_native_ids":bool(totals.get("explicit_item_or_sku_fields")),
            "jd_union_permission":"not_established","repeat_same_query":False,
            "formal_recommendation":False}

def research_fallback(decision, historical, *, pending=0):
    """Add source guidance to the EXISTING decision, not a new recommendation list."""
    if decision.get("native_candidates"):return decision
    decision["purchase_link_status"]="research_only_no_verified_sales_page"
    decision["next_action"]=(
        "专业研究仍可使用。当前没有核实的商城销售页，不能承诺可购买或预算满足。"
        +(" 本次有待核验商品线索，须完成同一原链接的详情核对。" if pending else "")
        +" 历史商品搜索Pro指定京东后仍返回推广链接（非本次实时搜索）。"
        +" 可由用户在京东按研究型号自主搜索并确认新机单机、店铺、实际到手价；"
         "此操作不是已验证商品购买链接。京东联盟官方商品查询须先核准应用权限及现行接口。")
    decision["source_strategy"]=route(sku_pending=pending,verified_pages=0,pro_history=historical)
    return decision

if __name__=="__main__":
    h=historical_pro()
    print(json.dumps({"history":h,"no_candidate_strategy":route(sku_pending=0,verified_pages=0,pro_history=h),
                      "pending_strategy":route(sku_pending=2,verified_pages=0,pro_history=h),
                      "network_calls":0},ensure_ascii=True))
