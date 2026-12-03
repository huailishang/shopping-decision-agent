"""Thin internal historical-audit replay; not a live API or retail quote.
Reuses exact-model extraction and existing guided research. No raw response,
links, store names or titles copied into new evidence. No network/model calls.
"""
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re, json, sys
H = Path(__file__).resolve().parent
ROOT = H.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(H.parent/"PRINTER-END-TO-END-DECISION-20261129"))
from shopping_decision.model_identifiers import extract_model_tokens
from e2e_session import Session, HARD, MODELS

SOURCES = {
    "HL-L1238W": "haina_mcp_probe_20261114_brother_sku_detail.json",
    "M232dw": "haina_mcp_probe_20261114_hp_sku_detail.json",
}
# Printer-specific identity policy is deliberately kept separate from generic
# provenance and budget reasoning. HP titles can use M232dw or bare 232dw.
def model_tokens(text, target):
    tokens = set(extract_model_tokens(text))
    if target.upper().startswith("M"):
        tokens.update("M"+m.upper() for m in re.findall(
            r"(?<![A-Za-z0-9])([0-9]{3}[A-Za-z]{1,3})(?![A-Za-z0-9])",
            text, re.I))
    return tokens

def classify(row, target):
    title = row.get("title_excerpt") or ""
    spec = row.get("sku_prop_excerpt") or ""
    wanted = target.upper()
    a, b = model_tokens(title,target), model_tokens(spec,target)
    if wanted not in a:
        return "other_or_unknown_model"
    if (a | b) - {wanted}:
        return "mixed_or_conflicting_model"
    if any(word in title+spec for word in ("二手","翻新","拆机","套装","套餐","多规格")):
        return "ambiguous_condition_or_package"
    return "exact_title_lead"

def price_hint(value):
    try:
        d = Decimal(str(value).strip().removeprefix("¥").removeprefix("￥"))
        return d if d.is_finite() and d > 0 else None
    except (InvalidOperation, ValueError):
        return None

def inspect_history(target, budget):
    file = ROOT/"reports"/SOURCES[target]
    d = json.loads(file.read_text(encoding="utf8"))
    if d.get("operation") != "mcp_tool_call_once" or d.get("tool") != "product_sku_search" or d.get("business_code") != 0 or d.get("rpc_http") != 200 or d.get("rpc_is_error") is not False:
        raise ValueError("historical audit not a successful SKU call")
    observed = datetime.fromisoformat(d["observed_at"])
    if observed.tzinfo is None or observed > datetime.now(timezone.utc):
        raise ValueError("invalid observation time")
    counts = {}
    seen = set()
    n = 0
    prices = []
    unknown_id = 0
    reported_group_rows = 0
    for entity in d["sku_entities"]:
        for group in entity["skus"]:
            reported_group_rows += group["sku_products_count_reported"]
            for row in group["products"]:
                n += 1
                key = row.get("item_id_sha256")
                if isinstance(key,str) and re.fullmatch("[0-9a-f]{64}",key):
                    if key in seen:
                        counts["duplicate_supplier_id"] = counts.get("duplicate_supplier_id",0)+1
                        continue
                    seen.add(key)
                else:
                    unknown_id += 1
                reason = classify(row,target)
                counts[reason] = counts.get(reason,0)+1
                if reason=="exact_title_lead":
                    val=price_hint(row.get("price_provider_unverified"))
                    if val is not None: prices.append(val)
    return {"model":target,"source":"reports/"+file.name,"observed_at":d["observed_at"],
            "raw_response_retained":False,"historical_records":n,"reported_group_rows":reported_group_rows,
            "unavailable_excerpt_count":max(0,reported_group_rows-n),"classification_counts":counts,
            "unknown_supplier_id":unknown_id,"usable_price_hint_count":len(prices),
            "historical_hint_at_or_below_budget_count":sum(p<=Decimal(str(budget)) for p in prices),
            "platform_sku_verified":False,"live_delivered_price_verified":False}

def compare_internal():
    s=Session()
    for t in ("想买家用打印机，黑白，每月0到50页，实际在河南使用，预算1000元到手，收货地河南周口鹿邑县，不需要扫描，不需要自动双面，微信打印非必须","确认这些需求","接受未知，先研究"):
        s.send(t)
    v=s.view()
    budget=v["confirmed"].get("budget_max_cny")
    if budget is None:raise ValueError("budget not confirmed")
    rows=[]
    for mid,name in MODELS.items():
        row=inspect_history(mid,budget)
        facts=[f for f in v.get("facts",[]) if f.get("candidate_id")==name]
        # Preserve the original engine's hard-condition reasons rather than
        # infer that a historical listing satisfies them.
        old=next((x for x in v["decision"]["candidates"] if x["model_id"]==mid),None)
        row["manufacturer_fact_count"]=len(facts)
        row["model_research_present"]=bool(facts and old)
        row["status"]="historical_candidate_lead_only"
        rows.append(row)
    # This is research priority only, not a ranked purchasing recommendation.
    priority=[r["model"] for r in rows if r["model_research_present"] and r["historical_hint_at_or_below_budget_count"]>0]
    return {"mode":"internal_historical_audit_only","budget_max_cny":budget,
            "source_permission":"pending","account_free_quota":"unverified",
            "rows":rows,"recheck_priority":priority,"current_purchase_recommendation":None,
            "transactions_enabled":False,"new_api_calls":0,
            "limitations":["历史供应商摘要不是今日可用商品或原始响应","价格只是历史参考，不能确认地区到手价","未核准真实数据展示和实时调用，不生成购买链接"]}

if __name__=="__main__":
    print(json.dumps(compare_internal(),ensure_ascii=False,indent=2))
