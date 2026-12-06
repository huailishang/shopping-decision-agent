"""Owner-authorized executor-only real observation, NOT independent acceptance.
No saved product text, links, IDs, page content, or credentials.
"""
import datetime as dt
import hashlib
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
from full_response import HERE, PREV, legacy, compare, MAX_BYTES
from purchase_link import Session, FIXED, build_decision, read_observation, safe_url, detail, check_model, demand_digest, HOSTS
from page_route import page_summary, inspect_landing
import normal_chrome
from source_strategy import historical_pro, route
from discount_source import SOURCE as DISCOUNT_SOURCE, ENDPOINT as DISCOUNT_ENDPOINT, adapt as adapt_discount, fetch_documented_endpoint

TASK="PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206"
MODEL="M232dw"
ROOT=HERE.parents[2]
OUT=HERE/"evidence/executor"
# A second query is separately authorized by the owner. Keep prior attempt and
# evidence immutable; each authorized attempt has its own reservation.
ATTEMPT="2146"
PREFLIGHT=OUT/("owner-authorization-preflight-20261206-"+ATTEMPT+".json")
def now():return dt.datetime.now(dt.timezone.utc)
def fresh(receipt):
    try:
        observed=dt.datetime.fromisoformat(receipt["account"]["observed_at"])
        authorized=dt.datetime.fromisoformat(receipt["authorized_at"])
        a=receipt["account"]
        alternative = receipt.get("source_tool") == DISCOUNT_SOURCE
        source_ok = ((alternative and receipt.get("endpoint") == DISCOUNT_ENDPOINT
                      and receipt.get("new_endpoint_explicitly_authorized") is True
                      and receipt.get("transport_limit") == 1)
                     or (receipt.get("source_tool","sku_search") == "sku_search"
                         and receipt.get("transport_limit") == 4))
        return (receipt["task"]==TASK and receipt["attempt"]==ATTEMPT and receipt["model"]==MODEL
            and source_ok and receipt["business_limit"]==1 and receipt["product_action_limit"]==4
            and all(receipt[k] is True for k in ("free_only","query_authorized","executor_observation_authorized","transient_display_and_links"))
            and receipt["raw_retention"] is False and receipt["transactions"] is False
            and 0<=(now()-authorized).total_seconds()<=4*3600
            and (0<=(now()-observed).total_seconds()<=300 or
                 (receipt.get("owner_quota_assumption") is True
                  and 0<=(now()-observed).total_seconds()<=24*3600
                  and observed.astimezone().date()==now().astimezone().date()))
            and a["billed"]==0 and a["remaining_calculated"]>=a["worst_transport_units_assumed"]+a["shared_reserve_assumed"])
    except (KeyError,TypeError,ValueError):return False
def load_old(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
def valid_page(row,browser,obs,start_url=None):
    chain=browser.docs
    signals=obs.get("signals",{})
    return bool(obs.get("state")=="visible_sales_detail" and 1<=len(chain)<=8 and chain[0]==(start_url or row["source_url"])
        and all(safe_url(u) for u in chain) and detail(chain[-1])
        and all(signals.get(k) is True for k in ("chain_public_and_trusted","explicit_new","single_unit","purchase_cta_visible"))
        and check_model(MODEL,obs.get("title"),obs.get("specification","")) and obs.get("specification"))
def main():
    receipt=json.loads(PREFLIGHT.read_text(encoding="utf8"))
    r={"task":TASK,"attempt":ATTEMPT,"mode":"owner_authorized_executor_only","owner_authorized_at":receipt.get("authorized_at"),
       "independent_witness":False,"independent_acceptance":False,"raw_retained":False,
       "business_calls":0,"transport_requests":0,"product_browser_actions":0,"page_verified_by_executor":0,
       "provisional_window_items":0,"formal_recommendations":0,"user_clicks":0,"transactions":0,"new_model_calls":0,
       "account":receipt.get("account",{}),
       "source_tool":receipt.get("source_tool","sku_search"),
       "same_original_sku_response":receipt.get("source_tool","sku_search")=="sku_search",
       "status":"BLOCKED","reason":"preflight"}
    browser=None;profile=None;reserved=False
    def ledger(entry):
        with (OUT/("live-call-ledger-"+ATTEMPT+".jsonl")).open("a",encoding="utf8") as f:f.write(json.dumps(entry)+"\n")
    try:
        f=json.loads((HERE/"FREEZE.json").read_text(encoding="utf8"))
        head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        count=sum(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==v for p,v in f["sha256"].items())
        r["freeze"]={"head_match":head==f["baseline_head"],"passed":count,"total":len(f["sha256"])}
        if head!=f["baseline_head"] or count!=len(f["sha256"]):r["reason"]="freeze_mismatch";return
        if not fresh(receipt):r["reason"]="quota_or_authorization_stale";return
        session=Session(test_mode=False)
        for t in (FIXED,"确认这些需求","接受未知，先研究"):session.send(t)
        research=next((x for x in session.view()["decision"]["research"] if x["model_id"]==MODEL),None)
        if not session.eligible() or not research or research["status"]=="excluded" or not research["hard"] or any(v!="met" for v in research["hard"].values()):r["reason"]="demand_gate";return
        demand=demand_digest(session.view());version=session.version
        old=load_old("_approved_browser",PREV/"owner_live_observation.py")
        old.HOSTS=set(HOSTS)
        profile=tempfile.TemporaryDirectory(prefix="printer-executor-observation-")
        browser=old.Browser(Path(profile.name));browser.start()
        r["browser_ready"]=True
        r["normal_chrome_authorized"]=receipt.get("ordinary_chrome_fallback") is True
        r["normal_chrome_ready"]=r["normal_chrome_authorized"] and normal_chrome.ready()
        if not fresh(receipt):r["reason"]="quota_observation_expired";return
        with (OUT/("live-attempt-reservation-"+ATTEMPT+".json")).open("x",encoding="utf8") as stream:
            json.dump({"task":TASK,"reserved_at":now().isoformat(),"business_limit":1,"transport_limit":receipt["transport_limit"],"product_action_limit":4,
                       "independent_witness":False,"mode":r["mode"]},stream)
        reserved=True
        request,load_key,parse=legacy._default_transport();key=load_key()
        def send(payload,sid=None):
            if not fresh(receipt) or r["transport_requests"]>=4:raise PermissionError("transport_gate")
            business=payload["method"]=="tools/call"
            if business and r["business_calls"]:raise PermissionError("business_limit")
            r["transport_requests"]+=1;r["business_calls"]+=int(business)
            ledger({"event":"attempt","at":now().isoformat(),"method":payload["method"],"request_no":r["transport_requests"]})
            x=request(key,payload,sid)
            ledger({"event":"response","request_no":r["transport_requests"],"http":x.get("http")})
            return x
        if r["source_tool"] == DISCOUNT_SOURCE:
            if not fresh(receipt):r["reason"]="authorization_expired_before_call";return
            captured=now()
            r["business_calls"]=1;r["transport_requests"]=1
            ledger({"event":"attempt","at":captured.isoformat(),"method":DISCOUNT_SOURCE,"request_no":1})
            status,payload=fetch_documented_endpoint(key)
            ledger({"event":"response","request_no":1,"http":status})
            if status!=200:r["reason"]="provider_http_gate";return
            compared=adapt_discount(payload,model=MODEL,captured_at=captured.isoformat(),allow_display=True,allow_links=True,allow_intermediary=r["normal_chrome_authorized"])
            r["alternative_source_only"]=True
        else:
            init=send({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"shopping-decision-readonly-closure","version":"0.1"}}})
            if init["http"]!=200 or not isinstance(parse(init["raw"]).get("result"),dict) or not init["session"]:r["reason"]="initialize_failed";return
            notification=send({"jsonrpc":"2.0","method":"notifications/initialized"},init["session"])
            if notification["http"] not in (200,202,204):r["reason"]="notification_failed";return
            captured=now()
            response=send({"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":legacy.MCP_TOOL,"arguments":{"query":legacy.QUERIES[MODEL]}}},init["session"])
            if response["http"]!=200 or len(response["raw"])>MAX_BYTES:r["reason"]="provider_or_size_gate";return
            payload=legacy._parse_content(parse(response["raw"]))
            if payload is None:r["reason"]="invalid_provider_payload";return
            compared=compare(MODEL,legacy.QUERIES[MODEL],payload,captured_at=captured.isoformat(),raw_bytes=len(response["raw"]),allow_display=True,allow_links=True)
        rows=compared.pop("items",[]);r["comparison"]=compared
        payload=response=init=notification=key=None
        r["eligible_links"]=len(rows)
        if not rows:
            r["status"]="DIAGNOSIS_COMPLETE_NO_ELIGIBLE_LINK" if compared["status"]=="COMPLETE_SCAN" else "BLOCKED"
            r["reason"]="no_eligible_link_or_partial_scan"
            r["source_strategy"]=route(sku_pending=0,verified_pages=0,pro_history=historical_pro())
            return
        observations=[]
        for row in rows[:4]:
            if r["product_browser_actions"]>=4 or session.version!=version or demand_digest(session.view())!=demand:break
            if not safe_url(row.get("source_url")):continue
            r["product_browser_actions"]+=1
            obs=browser.visit(row["source_url"])
            entry={"state":obs.get("state"),"signals":obs.get("signals",{}),"error_type":obs.get("error_type"),"route_summary":page_summary(browser,obs)}
            observations.append(entry)
            r["page_observations"]=observations
            verified=valid_page(row,browser,obs)
            if not verified and r["product_browser_actions"]<4:
                target,reason=inspect_landing(browser,obs,MODEL)
                entry["landing_result"]=reason
                if target and session.version==version and demand_digest(session.view())==demand:
                    r["product_browser_actions"]+=1
                    obs=browser.visit(target)
                    verified=valid_page(row,browser,obs,start_url=target)
                    entry["visible_detail_followup"]={"state":obs.get("state"),"signals":obs.get("signals",{}),"route_summary":page_summary(browser,obs),"verified":verified}
            if not verified and r["normal_chrome_ready"] and r["product_browser_actions"]<4 and session.version==version and demand_digest(session.view())==demand:
                r["product_browser_actions"]+=1
                normal=normal_chrome.observe(row["source_url"],MODEL)
                transient=normal.pop("transient",None)
                entry["ordinary_chrome"]=normal
                if normal.get("state")=="normal_chrome_visible_sales_detail" and transient:
                    # Ordinary browser has no per-hop network proof; record
                    # separately and do not upgrade the formal page gate.
                    r["normal_chrome_visible_pages"]=r.get("normal_chrome_visible_pages",0)+1
                    r["ordinary_page_provisional_only"]=True
                    # Use the actual ordinary shopping window for the same
                    # in-memory provider record. Explicitly provisional: no
                    # independent/per-hop proof or confirmed newness/quote.
                    from provisional_chrome_window import show
                    window_result=show(session,dict(normal,transient=transient),source_row=row,
                        allow_navigation=r["product_browser_actions"]<4,smoke=True)
                    r["ordinary_window"]=window_result
                    r["provisional_window_items"]=int(window_result.get("visible") is True)
                    r["user_clicks"]+=window_result.get("actual_user_clicks",0)
                    r["product_browser_actions"]+=window_result.get("actual_user_clicks",0)
                    r["status"]="ORDINARY_CHROME_PAGE_OBSERVED_PENDING_REVIEW"
                    r["reason"]="independent_source_chain_newness_quote_and_actual_user_click_pending"
                    break
            if not verified:continue
            if not r.get("ordinary_page_provisional_only"):
                r["page_verified_by_executor"]=1
            # Actual local window using existing UI. Provisional ONLY; no fake user click.
            # The ordinary purchase-link button is disabled in this unattended smoke.
            import tkinter as tk
            from tkinter import ttk
            base=build_decision(session.view(),read_observation())
            root=tk.Tk()
            root.title("购物决策助手｜执行者实际观察，独立复核待进行")
            root.geometry("800x540")
            box=ttk.Frame(root,padding=15);box.pack(fill="both",expand=True)
            ttk.Label(box,text="购物决策助手｜待独立复核",font=("Microsoft YaHei UI",16,"bold")).pack(anchor="w")
            text=tk.Text(box,wrap="word");text.pack(fill="both",expand=True)
            lines=[base["direction"],"专业研究："+research["reason"],"真实商品（执行者观察，非独立验收）",obs["title"],
                   "来源：海纳（值得买）","核验日期："+now().isoformat(),"店铺、价格、库存及地区报价待核",
                   "配置："+obs["specification"],"原始购买链接："+row["source_url"],
                   "当前未安排实际用户点击，不宣称预算满足或交易就绪。"]
            text.insert("1.0","\n\n".join(lines));text.config(state="disabled")
            ttk.Button(box,text="打开原始购买链接（独立复核待进行）",state="disabled").pack(anchor="w")
            root.update_idletasks();root.update()
            r["provisional_window_items"]=1 if text.winfo_viewable() else 0
            root.destroy()
            r["status"]="EXECUTOR_PAGE_OBSERVED_PENDING_INDEPENDENT_REVIEW"
            r["reason"]="actual_user_click_and_independent_review_not_run"
            break
        else:
            r["status"]="DIAGNOSIS_COMPLETE_NO_VERIFIED_PAGE";r["reason"]="no_page_verified"
            r["source_strategy"]=route(sku_pending=0,verified_pages=0,pro_history=historical_pro())
        rows.clear()
    except Exception as e:r["reason"]="runtime_blocked";r["error_type"]=type(e).__name__
    finally:
        if browser:
            try:browser.close()
            except Exception:r["browser_cleanup_failed"]=True
        if profile:
            try:profile.cleanup();r["temporary_profile_removed"]=True
            except Exception:r["temporary_profile_removed"]=False
        r["finished_at"]=now().isoformat()
        if reserved:
            with (OUT/("executor-live-observation-"+ATTEMPT+".json")).open("x",encoding="utf8") as f:json.dump(r,f,ensure_ascii=False,indent=2)
        print(json.dumps(r,ensure_ascii=True))
if __name__=="__main__":
    import argparse,re
    parser=argparse.ArgumentParser()
    parser.add_argument("--discount-attempt",help="Explicit new endpoint authorization receipt suffix")
    args=parser.parse_args()
    if args.discount_attempt:
        if not re.fullmatch(r"discount-[0-9]{4,12}",args.discount_attempt):
            raise SystemExit("invalid_attempt")
        ATTEMPT=args.discount_attempt
        PREFLIGHT=OUT/("owner-authorization-preflight-20261206-"+ATTEMPT+".json")
        if not PREFLIGHT.is_file():
            print(json.dumps({"status":"BLOCKED_NEW_ENDPOINT_AUTHORIZATION_REQUIRED","business_calls":0}))
            raise SystemExit(2)
        prospective=json.loads(PREFLIGHT.read_text(encoding="utf8"))
        if prospective.get("source_tool")!=DISCOUNT_SOURCE or not fresh(prospective):
            print(json.dumps({"status":"BLOCKED_NEW_ENDPOINT_AUTHORIZATION_REQUIRED","business_calls":0}))
            raise SystemExit(2)
    main()
