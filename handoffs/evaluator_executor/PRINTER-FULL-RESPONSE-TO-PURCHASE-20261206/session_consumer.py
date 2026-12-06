"""Session-local consumer of a real browser observation. No receipt files.
The independent witness must be an actual separate authorized observer supplied
by the host; none is installed in this packet. Never use this as proof of identity.
"""
from full_response import PREV
from purchase_link import Session, FIXED, build_decision, read_observation, demand_digest, safe_url, detail, check_model
import importlib.util
import datetime as dt
import ipaddress

def utcnow(): return dt.datetime.now(dt.timezone.utc)

class LiveSession:
    def __init__(self, session, authorization, witness=None):
        self.session=session
        self.version=session.version
        self.demand=demand_digest(session.view())
        self.authorization=authorization
        self.witness=witness
        self.row=None
        self.observed=None
        self.witnessed=False
        self.closed=False
        self.clicked=False
        self.actions=0
    def authorized(self):
        a=self.authorization
        return isinstance(a,dict) and all(a.get(k) is True for k in ("query_or_owner_link_allowed","display_allowed","links_allowed","transient_audit_allowed","independent_witness_available")) and bool(a.get("reference")) and callable(self.witness)
    def active(self):
        return not self.closed and self.session.eligible() and self.session.version==self.version and demand_digest(self.session.view())==self.demand
    def observe(self,row,browser):
        if not self.authorized() or not self.active() or self.actions>=3 or self.row is not None:return "blocked_preflight"
        mid=row.get("model_id")
        if row.get("source_mode")!="real_live" or not safe_url(row.get("source_url")) or not check_model(mid,row.get("title")):return "bad_source"
        research=next((r for r in self.session.view()["decision"]["research"] if r["model_id"]==mid),None)
        if not research or research.get("status")=="excluded" or not research.get("hard") or any(v!="met" for v in research["hard"].values()):return "hard_gate"
        try:
            captured=dt.datetime.fromisoformat(row["captured_at"])
            if not 0 <= (utcnow()-captured).total_seconds() <= 600:return "stale_source"
        except (TypeError,ValueError,KeyError):return "bad_time"
        self.actions+=1
        obs=browser.visit(row["source_url"])
        chain=list(browser.docs)
        responses=list(browser.responses)
        valid=obs.get("state")=="visible_sales_detail" and chain and chain[0]==row["source_url"] and all(safe_url(u) for u in chain) and detail(chain[-1]) and bool(responses)
        try:
            valid=valid and all(ipaddress.ip_address(x["remoteIPAddress"]).is_global and not ipaddress.ip_address(x["remoteIPAddress"]).is_reserved and not ipaddress.ip_address(x["remoteIPAddress"]).is_multicast and safe_url(x["url"]) for x in responses)
        except (KeyError,ValueError,TypeError):valid=False
        valid=valid and check_model(mid,obs.get("title"),obs.get("specification","")) and bool(obs.get("specification"))
        if not valid:return "page_unverified"
        # The observer sees the SAME source/chain/page in memory and must
        # independently observe it. No self-issued witness reference or disk receipt.
        if self.witness("page",row,obs,chain) is not True:return "independent_witness_missing"
        self.row=dict(row);self.observed=dict(obs, observed_at=utcnow().isoformat(), final_url=chain[-1])
        self.witnessed=True
        return "witnessed_page"
    def decision(self,session,ignored=None):
        d=build_decision(session.view(),read_observation())
        d["purchase_link_status"]="no_witnessed_session_observation"
        if not self.active():
            self.close();return d
        if not self.authorized() or not self.witnessed or not self.row:return d
        if (utcnow()-dt.datetime.fromisoformat(self.observed["observed_at"])).total_seconds()>600:
            self.close();return d
        mid=self.row["model_id"]
        research=next(r for r in d["research"] if r["model_id"]==mid)
        d["native_candidates"].append({"model_id":mid,"title":self.observed["title"],"url":self.row["source_url"],
          "seller":"未知","source":"海纳（值得买）","observed_at":self.observed["observed_at"],"configuration":self.observed["specification"],
          "reason":research["reason"],"tradeoff":"实际耗材成本、库存、运费及到手价待核。",
          "quote_verified":False,"budget_met":None,"purchasable":False})
        d["purchase_link_status"]="witnessed_transient_observation"
        d["next_action"]="用户可主动打开原始链接；实际价格、库存和地区报价均待核。"
        return d
    def click(self,url,browser):
        d=self.decision(self.session)
        if self.actions>=4 or not d["native_candidates"] or url!=d["native_candidates"][0]["url"]:return False
        self.actions+=1
        obs=browser.visit(url)
        chain=list(browser.docs)
        signals=obs.get("signals",{})
        from urllib.parse import urlsplit
        def route(u):
            p=urlsplit(u);return (p.scheme,p.netloc,p.path)
        valid=bool(obs.get("state")=="visible_sales_detail" and 1<=len(chain)<=8 and chain[0]==url and
            all(safe_url(u) for u in chain) and detail(chain[-1]) and
            route(chain[-1])==route(self.observed["final_url"]) and
            signals.get("chain_public_and_trusted") is True and
            signals.get("explicit_new") is True and signals.get("single_unit") is True and
            check_model(self.row["model_id"],obs.get("title"),obs.get("specification","")))
        self.clicked=bool(valid and self.active() and self.witness("user_click",self.row,obs,chain) is True)
        return self.clicked
    def close(self):
        self.row=None;self.observed=None;self.witness=None;self.authorization=None;self.witnessed=False;self.closed=True

def launch_window(live,browser,*,smoke=False):
    # Reuse original UI/rendering, only swap its input/decision and click adapters.
    spec=importlib.util.spec_from_file_location("_transient_window",PREV/"purchase_window.py")
    window=importlib.util.module_from_spec(spec);spec.loader.exec_module(window)
    window.Session=lambda **kw:live.session
    window.load_receipt=lambda:None
    window.decision=live.decision
    class Click:
        def open(self,url,new=2):return live.click(url,browser)
    window.webbrowser=Click()
    try:window.gui(smoke=smoke)
    finally:live.close()

def consume_response(live,browser,model,query,payload,*,captured_at,raw_bytes):
    """Call only from a newly authorized, externally witnessed transport.
    No network search here; browser actions are bounded by LiveSession.
    Caller owns the transient browser and must clean up in finally.
    """
    from full_response import compare
    if not live.authorized() or not live.active():
        return {"status":"BLOCKED_PREFLIGHT","product_browser_actions":0}
    result=compare(model,query,payload,captured_at=captured_at,raw_bytes=raw_bytes,
                   allow_display=True,allow_links=True)
    items=result.pop("items",[])
    reasons={}
    try:
        for row in items:
            if live.actions>=3:break
            status=live.observe(row,browser)
            reasons[status]=reasons.get(status,0)+1
            if status=="witnessed_page":break
        result.update(observation_reasons=reasons,product_browser_actions=live.actions,
                      witnessed_page=live.witnessed)
        return result
    finally:
        items.clear()
