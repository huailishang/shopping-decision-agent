"""Native listing locator and conservative source evidence, packet-local."""
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler,ProxyHandler
from urllib.error import HTTPError
import hashlib,ipaddress,json,re,socket,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(HERE.parent/"PRINTER-HAINA-LIVE-CLOSURE-20261202"))
from shopping_decision.retail import allowed_product_url,inspect_public_page,MAX_BYTES
from haina_live import _model_match,ACCESSORY_HINTS,USED_HINTS,BUNDLE_HINTS
TARGETS={"HL-L1238W":"https://item.jd.com/100126724020.html",
"M232dw":"https://item.jd.com/product/I0co29Xw3Ol5hq5iOZFwcQ.html"}
EVIDENCE=HERE/"evidence/executor"
def native_locator(url):
    try:
        p=urlsplit(url)
        if p.scheme!="https" or p.netloc!="item.jd.com" or p.query or p.fragment:return None
        if allowed_product_url(url):
            return {"platform":"JD","locator_type":"numeric_detail","locator":p.path[1:-5]}
        m=re.fullmatch(r"/product/([A-Za-z0-9_-]{8,80})\.html",p.path)
        if m:return {"platform":"JD","locator_type":"opaque_product_route","locator":m.group(1)}
    except (TypeError,ValueError):pass
    return None
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def check_model(model,title,configuration=""):
    if not isinstance(title,str) or not isinstance(configuration,str):return False
    return (_model_match(model,title,configuration)[0] and
            ("打印机" in title or "printer" in title.lower()) and
            not any(x in title+" "+configuration for x in ACCESSORY_HINTS+USED_HINTS+BUNDLE_HINTS))
def public_probe():
    """One bounded preselected public detail probe, no redirects or credentials."""
    EVIDENCE.mkdir(parents=True,exist_ok=True)
    url=TARGETS["M232dw"]
    row={"url":url,"model_id":"M232dw","observed_at":datetime.now(timezone.utc).isoformat(),
         "source":"direct_public_page","http_attempts":0,"native_identity_verified":False,
         "quote_verified":False,"raw_saved":False,"locator":native_locator(url)}
    with (EVIDENCE/"public-detail-reservation.json").open("x",encoding="utf8") as f:json.dump(row,f,ensure_ascii=False)
    try:
        ips={a[4][0] for a in socket.getaddrinfo("item.jd.com",443,type=socket.SOCK_STREAM)}
        if not ips or not all(ipaddress.ip_address(ip).is_global for ip in ips):
            raise ValueError("non_public_dns")
        req=Request(url,headers={"User-Agent":"ShoppingDecisionReadOnlyCheck/1.0","Accept":"text/html"})
        row["http_attempts"]=1
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=10) as response:
            row["http_status"]=response.status
            if response.url!=url or "text/html" not in response.headers.get("Content-Type","").lower():
                raise ValueError("unexpected_public_response")
            body=response.read(MAX_BYTES+1)
            if len(body)>MAX_BYTES:raise ValueError("body_too_large")
            row["sha256"]=hashlib.sha256(body).hexdigest()
            row["bytes"]=len(body)
            info=inspect_public_page(body,"M232dw")
            row.update(access_status=info["access_status"],model_anchor=info["model_anchor_found"],
                       missing_fields=info["missing_fields"])
    except HTTPError as e:
        row.update(http_status=e.code,access_status="restricted_or_error",error_type=type(e).__name__)
    except Exception as e:
        row.update(access_status="unreachable_or_unverified",error_type=type(e).__name__)
    with (EVIDENCE/"public-detail-result.json").open("x",encoding="utf8") as f:json.dump(row,f,ensure_ascii=False,indent=2)
    print(json.dumps(row,ensure_ascii=False))
    return row
def user_page_lead(model,url,title,configuration,seller):
    """User observations are a review aid, not independent platform verification."""
    loc=native_locator(url)
    if not loc or model not in TARGETS or not check_model(model,title,configuration):
        return {"status":"rejected_or_unknown","native_identity_verified":False,"quote_verified":False}
    return {"status":"user_observed_native_lead","model_id":model,"url":url,
            "locator":loc,"title":title,"configuration":configuration or "未知",
            "seller":seller or "未知","native_identity_verified":False,"quote_verified":False,
            "budget_met":None,"purchasable":False,
            "reason":"用户原页观察，需独立核验同一商品身份；不是平台已验证回执"}
if __name__=="__main__":public_probe()
