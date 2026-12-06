"""Alternative Haina source, NOT the original SKU response.
Official documentation: https://ai.zhidemai.com/haina-platform/discount_search_pro
Only direct_link is consumed; never parse promotion tokens or guess SKU IDs.
The adapter accepts session-local data and outputs provisional candidates.
No request occurs on import or direct execution.
"""
from collections import Counter
from datetime import datetime, timezone
from urllib.request import Request, build_opener, HTTPRedirectHandler
import json
from full_response import MAX_BYTES, MAX_RECORDS
from purchase_link import detail,check_model,safe_url

ENDPOINT="https://gw-openapi.zhidemai.com/hj-search/discount/v2"
SOURCE="haina_discount_search_pro"
MODEL="M232dw"
QUERY="惠普 M232dw 黑白激光打印机"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def adapt(payload, *, model, captured_at, allow_display=False, allow_links=False, allow_intermediary=False, now=None):
    report={"source":SOURCE,"status":"BLOCKED_PAYLOAD","returned_count":0,
            "inspected_count":0,"rejected_count":0,"pending_count":0,
            "reasons":{},"items":[],"verified_sales_pages":0,"quote_verified":False}
    try:
        clock=now or datetime.now(timezone.utc)
        captured=datetime.fromisoformat(captured_at)
        if model!=MODEL or not 0<=(clock-captured).total_seconds()<=600:
            return report
        if not isinstance(payload,dict) or type(payload.get("error_code")) is not int or payload["error_code"]!=0:
            return report
        if len(json.dumps(payload,ensure_ascii=False).encode("utf8"))>MAX_BYTES:
            return report
        data=payload.get("data")
        rows=data.get("rows") if isinstance(data,dict) else None
        if not isinstance(rows,list):return report
    except (TypeError,ValueError,RecursionError,OverflowError):return report
    report["returned_count"]=len(rows)
    if len(rows)>MAX_RECORDS:
        report.update(status="BLOCKED_LIMIT",not_inspected_count=len(rows))
        return report
    reasons=Counter(); seen=set(); eligible=[]
    for row in rows:
        if not isinstance(row,dict): reason="invalid_row"
        elif not isinstance(row.get("title"),str) or len(row["title"])>500 or not check_model(model,row["title"]):
            reason="wrong_model_or_not_whole_printer"
        elif row.get("mall_name")!="京东" or str(row.get("mall_id"))!="183":
            reason="not_confirmed_jd_source"
        elif not safe_url(row.get("direct_link")):
            reason="missing_or_unapproved_direct_link"
        elif not detail(row["direct_link"]) and allow_intermediary is not True:
            reason="direct_link_not_native_detail_route"
        elif row["direct_link"] in seen:
            reason="duplicate_detail_link"
        else:
            reason="pending_page_verification"
            seen.add(row["direct_link"])
            eligible.append({"model_id":model,"title":row["title"],"source_url":row["direct_link"],
                "source":SOURCE,"source_mode":"real_live_alternative_source",
                "captured_at":captured.isoformat(),"identity_verified":False,
                "quote_verified":False,"budget_met":None,"purchasable":False})
        reasons[reason]+=1
    eligible.sort(key=lambda item:not detail(item["source_url"]))
    report["native_detail_pending_count"]=sum(detail(item["source_url"]) for item in eligible)
    report["intermediary_pending_count"]=len(eligible)-report["native_detail_pending_count"]
    report.update(status="PENDING_PAGE_VERIFICATION" if eligible else "NO_ELIGIBLE_DIRECT_LINK",
                  inspected_count=len(rows),not_inspected_count=0,
                  rejected_count=len(rows)-len(eligible),pending_count=len(eligible),
                  reasons=dict(reasons),
                  items=eligible if allow_display is True and allow_links is True else [])
    return report

def fetch_documented_endpoint(key,*,query=QUERY,timeout=30):
    """Low-level one-shot transport, caller must reserve authorized attempt first.
    Do not call without explicit endpoint permission and free quota basis.
    Never expose raw result to logs or disk. No redirect or retry.
    """
    if query!=QUERY or not isinstance(key,str) or not key or timeout!=30:
        raise ValueError("invalid_discount_request")
    body=json.dumps({"request_from":"haina","question_id":"debug","product_query":query},ensure_ascii=False).encode("utf8")
    req=Request(ENDPOINT,data=body,headers={"x-api-key":key,"Content-Type":"application/json","Accept":"application/json"},method="POST")
    with build_opener(NoRedirect()).open(req,timeout=timeout) as response:
        status=response.status
        if response.url!=ENDPOINT:raise ValueError("unexpected_response_origin")
        raw=response.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("response_too_large")
        return status,json.loads(raw.decode("utf8"))
if __name__=="__main__":
    print(json.dumps({"source":SOURCE,"status":"BLOCKED_NEW_ENDPOINT_AUTHORIZATION_REQUIRED","business_calls":0}))
