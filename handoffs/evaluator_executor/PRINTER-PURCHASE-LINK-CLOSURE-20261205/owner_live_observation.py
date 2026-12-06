"""One owner-authorized, no-retention, real MCP + visible Chrome observation.
No retry, no raw provider/page content, URL, SKU, screenshots or secret in output.
No independent witness: any observed success remains provisional.
"""
import datetime as dt, ipaddress, json, os, pathlib, re, socket, subprocess, sys, tempfile, time
from urllib.parse import urlsplit, urlunsplit
from urllib.request import urlopen
from websockets.sync.client import connect
from purchase_link import Session,FIXED,build_decision,read_observation,check_model,native_locator
import haina_live as h
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OUT=HERE/"evidence/executor"
MODEL="M232dw"
HOSTS={"item.jd.com","union-click.jd.com","go.smzdm.com","www.smzdm.com","smzdm.com","u.jd.com","3.cn","www.3.cn"}
SUFFIXES=("jd.com","jd.hk","jdcdn.com","360buyimg.com","360buy.com","jdcloud.com","jdpay.com","smzdm.com","3.cn","zdmimg.com","360buyimg.com.cn")
def now(): return dt.datetime.now(dt.timezone.utc)
def safe_ip(ip):
    try:
        a=ipaddress.ip_address(ip)
        return a.is_global and not a.is_reserved and not a.is_multicast
    except ValueError:return False
def parsed(u):
    if not isinstance(u,str) or len(u)>4096 or "\\" in u or any(ord(c)<=32 or ord(c)==127 for c in u):return None
    try:
        p=urlsplit(u)
        return p if p.scheme=="https" and not p.username and not p.password and p.port in (None,443) and p.hostname and p.netloc==p.hostname else None
    except ValueError:return None
def nav_ok(u):
    p=parsed(u)
    return bool(p and p.hostname in HOSTS)
def public_dns(host):
    try:
        a={x[4][0] for x in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)}
        return bool(a) and all(safe_ip(i) for i in a)
    except OSError:return False
def detail(u):
    p=parsed(u)
    return bool(p and native_locator(urlunsplit((p.scheme,p.netloc,p.path,"",""))))
class Browser:
    def __init__(self,root):
        self.root=root;self.id=0;self.events=[];self.responses=[];self.blocked=0;self.nav_blocked=0
        self.docs=[];self.ws=None;self.proc=None;self.dns={}
    def start(self):
        chrome=pathlib.Path(os.environ.get("PROGRAMFILES",r"C:\Program Files"))/"Google/Chrome/Application/chrome.exe"
        if not chrome.is_file():raise RuntimeError("browser_not_found")
        self.proc=subprocess.Popen([str(chrome),"--user-data-dir="+str(self.root),"--incognito","--remote-debugging-port=0","--no-first-run","--no-default-browser-check","--disable-background-networking","--no-proxy-server","about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(60):
            portfile=self.root/"DevToolsActivePort"
            if portfile.is_file():break
            time.sleep(.2)
        port=int(portfile.read_text().splitlines()[0])
        with urlopen(f"http://127.0.0.1:{port}/json/list",timeout=3) as f: targets=json.load(f)
        page=next(t for t in targets if t["type"]=="page")
        self.ws=connect(page["webSocketDebuggerUrl"],open_timeout=4,close_timeout=1,max_size=8_000_000)
        self.call("Page.enable");self.call("Network.enable")
        self.call("Network.setCacheDisabled",{"cacheDisabled":True})
        self.call("Network.setBypassServiceWorker",{"bypass":True})
        self.frame=self.call("Page.getFrameTree")["frameTree"]["frame"]["id"]
        self.call("Fetch.enable",{"patterns":[{"urlPattern":"*","requestStage":"Request"}]})
    def send(self,method,params=None):
        self.id+=1;n=self.id
        self.ws.send(json.dumps({"id":n,"method":method,"params":params or {}}))
        return n
    def event(self,msg):
        m=msg.get("method");p=msg.get("params",{})
        if m=="Fetch.requestPaused":
            u=p["request"]["url"]; q=parsed(u);main=p.get("resourceType")=="Document" and p.get("frameId")==self.frame
            ok=False
            if q:
                host=q.hostname
                allowed=host in HOSTS if main else any(host==s or host.endswith("."+s) for s in SUFFIXES)
                if allowed:
                    if host not in self.dns:self.dns[host]=public_dns(host)
                    ok=self.dns[host]
            if main:
                if not ok:self.nav_blocked+=1
                else:self.docs.append(u)
            if not ok:self.blocked+=1
            self.send("Fetch.continueRequest" if ok else "Fetch.failRequest",{"requestId":p["requestId"],**({} if ok else {"errorReason":"BlockedByClient"})})
        elif m=="Network.requestWillBeSent" and p.get("type")=="Document" and p.get("frameId")==self.frame:
            if p.get("redirectResponse"):self.responses.append(p["redirectResponse"])
        elif m=="Network.responseReceived" and p.get("type")=="Document" and p.get("frameId")==self.frame:
            self.responses.append(p["response"])
    def call(self,method,params=None,timeout=8):
        n=self.send(method,params); deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            m=json.loads(self.ws.recv(timeout=max(.1,deadline-time.monotonic())))
            self.event(m)
            if m.get("id")==n:
                if "error" in m:raise RuntimeError("cdp_command_failed")
                return m.get("result",{})
        raise TimeoutError("cdp_timeout")
    def wait(self,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:self.event(json.loads(self.ws.recv(timeout=min(.5,max(.05,end-time.monotonic())))))
            except TimeoutError:pass
    def visit(self,url):
        self.docs=[];self.responses=[];self.nav_blocked=0
        if not nav_ok(url) or not public_dns(urlsplit(url).hostname):
            return {"state":"unsafe_initial_link","attempted":False}
        try:
            self.call("Page.navigate",{"url":url},timeout=12)
            self.wait(8)
            self.call("Runtime.enable")
            js="""(()=>{const a=s=>Array.from(document.querySelectorAll(s)).filter(e=>e.getClientRects().length).map(e=>(e.innerText||'').trim()).filter(Boolean).slice(0,12);return {url:location.href, title:document.title, names:a('h1,.sku-name,#name,[class*=skuName],[class*=sku-name]'), configs:a('#choose-attrs,#choose-version,.Ptable,.parameter2,[class*=selected],[class*=sku-prop]'), text:(document.body?.innerText||'').slice(0,20000)}})()"""
            data=self.call("Runtime.evaluate",{"expression":js,"returnByValue":True},timeout=8)["result"].get("value",{})
            chain=self.docs[:]
            public=bool(self.responses) and all(safe_ip(x.get("remoteIPAddress","")) and nav_ok(x.get("url","")) for x in self.responses)
            final=data.get("url","")
            # Exact top-level observed sequence must start with the original link.
            chain_ok=bool(chain) and chain[0]==url and chain[-1]==final and len(chain)<=8 and public and not self.nav_blocked
            names=data.get("names",[]);configs=data.get("configs",[]);body=data.get("text","")
            name=next((v for v in names if check_model(MODEL,v)),None)
            config=" ".join(configs)[:5000]
            page_signals={"final_is_detail":detail(final),"chain_public_and_trusted":chain_ok,"document_responses":len(self.responses),"document_hops":len(chain),"unsafe_navigation_blocks":self.nav_blocked,"model_in_visible_product_title":bool(name),"purchase_cta_visible":bool(re.search(r"加入购物车|立即购买|立即下单",body)),"login_or_captcha_page":not name and bool(re.search(r"登录|验证码|安全验证|访问受限|访问异常",body[:3000])),"explicit_new":bool(re.search(r"全新|原装正品|京东自营",config+" "+body[:3000])),"single_unit":bool(re.search(r"单机|标准版|标准配置|单位[：:]?台|1台|一台|主机[×xX* ]?1",config+" "+(name or "")))}
            valid=all(page_signals[k] for k in ("final_is_detail","chain_public_and_trusted","model_in_visible_product_title","purchase_cta_visible","explicit_new","single_unit")) and not page_signals["login_or_captcha_page"] and check_model(MODEL,name or "",config)
            return {"state":"visible_sales_detail" if valid else "not_verified_sales_detail","attempted":True,"signals":page_signals, "title":name if valid else None,"specification":config if valid else None}
        except Exception as e:
            return {"state":"browser_observation_failed","attempted":True,"error_type":type(e).__name__,"document_hops":len(self.docs),"unsafe_navigation_blocks":self.nav_blocked}
    def close(self):
        if self.ws:
            try:self.send("Browser.close")
            except Exception:pass
            try:self.ws.close()
            except Exception:pass
        if self.proc:
            try:self.proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                # Only the process started by this run, no shared browser action.
                self.proc.terminate()
                self.proc.wait(timeout=5)
def main():
    report={"task":"PRINTER-PURCHASE-LINK-CLOSURE-20261205","owner_authorization":"2026-12-06T12:55:45+08:00 one additional real query and up to 4 browser product actions","model_requested":MODEL,"raw_response_saved":False,"raw_page_saved":False,"raw_links_saved":False,"product_data_sent_to_external_model":False,"independent_witness_present":False,"transactions":0,"business_calls":0,"transport_requests":0,"product_browser_actions":0,"recommendations":0}
    # Fresh observation from authenticated workbench at 16:18:06 local.
    fresh=dt.datetime.fromisoformat("2026-12-06T16:18:06+08:00")
    report["account_preflight"]={"observed_at":fresh.isoformat(),"remaining_reported":29993,"used":7,"billed":0,"settlement_display":"16:12","statistics_delayed":True,"worst_case_units":4,"shared_reserve_assumed":1000,"terms_effective":"2026-12-01","retention_permission":"not established"}
    def finalize():
        report["finished_at"]=now().isoformat()
        report["purchase_closure_pass"]=False
        with (OUT/"owner-live-observation-20261206-retest.json").open("x",encoding="utf8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
        print(json.dumps(report,ensure_ascii=False))
    browser=None;tmp=None
    try:
        freeze=json.loads((HERE/"FREEZE.json").read_text(encoding="utf8"))
        import hashlib
        head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        checks=sum(hashlib.sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in freeze["sha256"].items())
        report["freeze"]={"head_match":head==freeze["baseline_head"],"passed":checks,"total":len(freeze["sha256"])}
        if head!=freeze["baseline_head"] or checks!=len(freeze["sha256"]):report["status"]="freeze_mismatch";return
        if not 0<=(now()-fresh).total_seconds()<=300:report["status"]="account_observation_expired_refresh_needed";return
        # Browser and real demand preflight BEFORE reservation / credentials.
        s=Session(test_mode=False)
        for t in (FIXED,"确认这些需求","接受未知，先研究"):s.send(t)
        d=build_decision(s.view(),read_observation())
        research=next((x for x in d["research"] if x["model_id"]==MODEL),None)
        report["research_eligible"]=bool(s.eligible() and research and research.get("status")!="excluded" and research.get("hard") and all(v=="met" for v in research["hard"].values()))
        if not report["research_eligible"]:report["status"]="research_hard_gate";return
        tmp=tempfile.TemporaryDirectory(prefix="purchase-observe-")
        browser=Browser(pathlib.Path(tmp.name));browser.start()
        report["browser_started"]=True
        if not 0<=(now()-fresh).total_seconds()<=300:report["status"]="account_observation_expired_refresh_needed";return
        # Atomic one-shot reservation; never reuse, including transport failure.
        with (OUT/"owner-live-attempt-reservation-20261206-retest.json").open("x",encoding="utf8") as f:
            json.dump({"reserved_at":now().isoformat(),"business_limit":1,"transport_limit":4,"browser_limit":4},f)
        req,load_key,parse=h._default_transport();key=load_key()
        def send(payload,session=None):
            if report["transport_requests"]>=4:raise RuntimeError("transport_budget")
            report["transport_requests"]+=1
            if payload["method"]=="tools/call":
                if report["business_calls"]:raise RuntimeError("business_budget")
                report["business_calls"]+=1
            result=req(key,payload,session)
            report.setdefault("transport_statuses",[]).append(result["http"])
            return result
        a=send({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"shopping-decision-readonly-closure","version":"0.1"}}})
        if a["http"]!=200 or not isinstance(parse(a["raw"]).get("result"),dict) or not a["session"]:report["status"]="mcp_initialize_failed";return
        b=send({"jsonrpc":"2.0","method":"notifications/initialized"},a["session"])
        if b["http"] not in (200,202,204):report["status"]="mcp_notification_failed";return
        captured=now()
        c=send({"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":h.MCP_TOOL,"arguments":{"query":h.QUERIES[MODEL]}}},a["session"])
        if c["http"]!=200 or len(c["raw"])>400000:report["status"]="provider_response_failed";return
        payload=h._parse_content(parse(c["raw"]))
        if payload is None:report["status"]="provider_rpc_failed";return
        norm=h.normalize_sku_payload(MODEL,h.QUERIES[MODEL],payload,captured_at=captured.isoformat(),allow_display=True,allow_links=True)
        report["returned_count"]=norm["returned_count"];report["inspected_count"]=norm["inspected_count"];report["exact_leads"]=norm["accepted_count"];report["provider_status"]=norm["status"]
        # Diagnostic enum only, never retain raw provider payload, IDs, titles or links.
        report["parser_reason"]=norm.get("reason")
        rows=[x for x in norm.get("items",[]) if nav_ok(x.get("source_url")) and check_model(MODEL,x.get("title")) and urlsplit(x["source_url"]).hostname in HOSTS]
        report["trusted_eligible_links"]=len(rows)
        if not rows:report["status"]="no_eligible_https_link";return
        # Use one real source record, never synthesize or alter its link.
        row=rows[0]
        report["source_host"]=urlsplit(row["source_url"]).hostname
        report["product_browser_actions"]+=1
        obs=browser.visit(row["source_url"])
        report["observation"]={k:v for k,v in obs.items() if k not in ("title","specification")}
        if obs["state"]!="visible_sales_detail":report["status"]="real_link_opened_but_identity_not_verified";return
        # No retained audit evidence/independent witness: do not bypass receipt gate.
        # A real page can be observed, but no formal recommendation is promoted.
        report["status"]="real_sales_page_observed_independent_witness_required"
    except Exception as e:
        report["status"]="execution_blocked";report["error_type"]=type(e).__name__
    finally:
        if browser:
            try:browser.close()
            except Exception as e:report["browser_close_error"]=type(e).__name__
        if tmp:
            try:tmp.cleanup();report["temporary_browser_profile_removed"]=True
            except Exception as e:report["temporary_browser_profile_removed"]=False;report["cleanup_error_type"]=type(e).__name__
        finalize()
if __name__=="__main__":main()
