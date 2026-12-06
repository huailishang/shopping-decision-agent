"""Packet-local purchase link evidence consumer. No network or self-attestation.
Only an authorized observer's local, evidence-bound receipt may be consumed.
Receipt validation is not independent verification of the observer's claims.
"""
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
import hashlib, ipaddress, json, sys
HERE=Path(__file__).resolve().parent
EVIDENCE=HERE/"evidence/executor"
sys.path.insert(0,str(HERE.parent/"PRINTER-NATIVE-IDENTITY-CLOSURE-20261205"))
from native_decision import Session,FIXED,build_decision,read_observation
from native_identity import native_locator,check_model
from live_candidate import CRITICAL

# First vertical slice is JD. Other redirect hosts need explicit review.
HOSTS={"item.jd.com","go.smzdm.com","www.smzdm.com","smzdm.com",
       "u.jd.com","3.cn","www.3.cn"}
MODELS={"HL-L1238W","M232dw"}

def sha(data):return hashlib.sha256(data).hexdigest()
def demand_digest(view):
    c=view.get("confirmed",{})
    data={k:c.get(k) for k in (*CRITICAL,"monthly_pages_range","device_deployment_region")}
    return sha(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())

def safe_url(url):
    if not isinstance(url,str) or not url or len(url)>4096 or any(ord(x)<=32 or ord(x)==127 for x in url) or "\\" in url:
        return False
    try:
        p=urlsplit(url)
        return p.scheme=="https" and p.netloc in HOSTS and not p.username and not p.password and not p.fragment
    except ValueError:return False

def detail(url):
    if not safe_url(url):return False
    p=urlsplit(url)
    # Strip query for route classification only; original link is never modified.
    return bool(native_locator(urlunsplit((p.scheme,p.netloc,p.path,"",""))))

def proof(root,entry):
    # Evidence must be inside the approved local evidence root, not a URL or secret file.
    if not isinstance(entry,dict):return False
    path=entry.get("path")
    if not isinstance(path,str) or not path or not isinstance(entry.get("sha256"),str):return False
    try:
        root=root.resolve(); p=(root/path).resolve()
        if not p.is_relative_to(root/"private") or not p.is_file() or p.stat().st_size>10_000_000 or p.stat().st_size<1:return False
        return sha(p.read_bytes())==entry["sha256"]
    except (OSError,ValueError):return False

def stamp(value):
    dt=datetime.fromisoformat(value)
    if dt.tzinfo is None:raise ValueError("timezone missing")
    return dt

def validate_receipt(receipt,view,root=EVIDENCE,now=None):
    """Returns a reason and candidate. Does not create a receipt or perform a browser check."""
    if not isinstance(receipt,dict):return "no_approved_observation",None
    try:
        auth=receipt["authorization"]; row=receipt["source_record"]; page=receipt["page_observation"]
        if not all(auth.get(k) is True for k in ("query_or_owner_link_allowed","display_allowed","audit_allowed")) or not str(auth.get("reference","")).strip():
            return "permission_missing",None
        if receipt.get("observer_role") not in ("authorized_executor","authorized_observer") or not str(receipt.get("observer_reference","")).strip():
            return "observer_missing",None
        if receipt.get("demand_sha256")!=demand_digest(view):return "demand_changed",None
        if row.get("source") not in ("haina","owner_haina_link") or row.get("platform")!="JD" or not str(row.get("record_id","")).strip():
            return "source_unbound",None
        if row.get("record_id")!=page.get("record_id") or not row.get("session_id") or row.get("session_id")!=page.get("session_id"):
            return "source_unbound",None
        link=row["url"]; chain=page["redirect_chain"]
        if not isinstance(chain,list) or not 1<=len(chain)<=8 or chain[0]!=link or chain[-1]!=page.get("final_url") or not all(safe_url(x) for x in chain) or not detail(chain[-1]):
            return "bad_link_or_target",None
        # Browser/official observer must record public endpoint IP for every observed hop.
        # No DNS lookup or redirect-following is performed by this offline consumer.
        ips=page.get("hop_ips")
        if not isinstance(ips,list) or len(ips)!=len(chain):
            return "unverified_hop_network",None
        for ip in ips:
            addr=ipaddress.ip_address(ip)
            if not addr.is_global or addr.is_multicast or addr.is_reserved:
                return "non_public_hop",None
        if page.get("original_url_sha256")!=sha(link.encode("utf8")):
            return "source_unbound",None
        if page.get("method") not in ("normal_browser_observer","authorized_official_detail") or page.get("state")!="visible_sales_detail" or page.get("item_kind")!="printer" or page.get("condition")!="new" or page.get("configuration")!="single_printer":
            return "not_verified_sales_page",None
        mid=row.get("model_id")
        if mid not in MODELS or mid!=page.get("model_id") or not check_model(mid,row.get("title")) or not check_model(mid,page.get("title"),page.get("specification","")) or not str(page.get("specification","")).strip() or page["specification"].strip() in ("未知","待核","不详","unknown","-"):
            return "wrong_model_or_configuration",None
        if not proof(root,row.get("proof")) or not proof(root,page.get("proof")) or row["proof"]["sha256"]==page["proof"]["sha256"]:
            return "evidence_missing",None
        now=now or datetime.now(timezone.utc)
        a,b=stamp(row["observed_at"]),stamp(page["observed_at"])
        if not 0<=(b-a).total_seconds()<=4*3600 or not 0<=(now-b).total_seconds()<=24*3600:
            return "stale_or_unbound_time",None
        research=next((r for r in view.get("decision",{}).get("research",[]) if r.get("model_id")==mid),None)
        if not research or research.get("status")=="excluded" or not research.get("hard") or any(v!="met" for v in research["hard"].values()):
            return "hard_requirement_not_verified",None
        return "accepted_observer_evidence",{
            "model_id":mid,"title":page["title"],"url":link,"platform":"JD",
            "source":row["source"],"record_id":row["record_id"],"observed_at":page["observed_at"],
            "seller":page.get("seller") or "未知","configuration":page["specification"],
            "status":"purchase_link_observed_price_unknown","purchase_link_verified":True,
            "verification_method":page["method"],"native_sku_verified":False,
            "quote_verified":False,"budget_met":None,"purchasable":False,
            "fact_ids":research.get("fact_ids",[]),"reason":research["reason"],
            "tradeoff":"兄弟偏单打印与分离耗材；惠普多功能可能冗余。实际耗材成本、库存、配送及到手价均待核。",
            "price_status":"unknown_not_platform_quote"}
    except (KeyError,TypeError,ValueError,AttributeError,OverflowError):
        return "malformed_receipt",None

def load_receipt(root=EVIDENCE):
    p=root/"approved-observation.json"
    if not p.is_file():return None
    try:
        if not p.resolve().is_relative_to(root.resolve()) or p.stat().st_size>100_000:return None
        return json.loads(p.read_text(encoding="utf8"))
    except (OSError,ValueError):return None

def decision(session,receipt=None,root=EVIDENCE):
    v=session.view()
    out=build_decision(v,read_observation())
    out["purchase_link_status"]="need_confirmed_demand"
    if not session.eligible():return out
    reason,item=validate_receipt(receipt,v,root)
    out["purchase_link_status"]=reason
    if item:
        out["native_candidates"].append(item)
        out["intermediary"]["note"]="同一海纳记录与原商城销售页的本机授权观察证据已接入；独立复核待完成。"
        out["next_action"]="可自行打开已观察的原始购买链接；到手价、库存、运费及优惠仍需按实际收货地核对。"
    return out
