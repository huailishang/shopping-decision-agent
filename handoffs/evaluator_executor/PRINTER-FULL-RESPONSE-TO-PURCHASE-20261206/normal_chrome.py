"""Owner-authorized ordinary Chrome observation. No credential/cookie inspection,
no transaction, no screenshots, no page text or URL in persistent project evidence.
Browser history is managed by the user's regular Chrome profile.
An observed final page is NOT an independently witnessed or per-hop-verified page.
"""
import subprocess,json,time,re
from pathlib import Path
from full_response import PREV
from purchase_link import safe_url,detail,check_model
from page_route import route_class
NODE=Path(r"D:\SoftWare\nodejs\install\node.exe")
CLI=Path(r"D:\SoftWare\VScode\install\Project\OpenCLI\dist\src\main.js")
SESSION="printer-purchase-owner-observation"
def command(*args,timeout=25):
    result=subprocess.run([str(NODE),str(CLI),*args],capture_output=True,encoding="utf8",errors="replace",timeout=timeout)
    if result.returncode!=0:raise RuntimeError("opencli_command_failed")
    if len(result.stdout)>400000:raise ValueError("opencli_output_limit")
    return result.stdout
def ready():
    try:
        return NODE.is_file() and CLI.is_file() and "[OK] Extension: connected" in command("doctor")
    except Exception:return False
def assess_visible(data,model):
    """Use primary title and actually selected options, not recommendation text."""
    result={"state":"normal_chrome_unverified","attempted":False,"method":"owner_authorized_opencli_normal_chrome","per_hop_verified":False}
    if not isinstance(data,dict):raise ValueError("invalid_browser_response")
    final=data.get("url")
    result["final_route_class"]=route_class(final)
    result["final_is_detail"]=bool(data.get("detail") and detail(final))
    if not result["final_is_detail"]:return result
    names=data.get("names",[])
    names=list(dict.fromkeys(x for x in names if isinstance(x,str) and 0<len(x)<=500))
    doc_title=data.get("doc_title","")
    title=names[0] if len(names)==1 and check_model(model,names[0]) and check_model(model,doc_title) else None
    configs=data.get("configs",[])
    config=" ".join(x for x in configs if isinstance(x,str) and len(x)<=500)[:3000]
    signals={"model_title":bool(title),
             "selected_model":bool(re.search(r"(?<![A-Z0-9])M232[ -]?DW(?![A-Z0-9])",config,re.I)),
             "purchase_cta_visible":data.get("purchase_cta_visible") is True,
             "access_challenge":data.get("access_challenge") is not False,
             "explicit_new":bool(re.search(r"全新|原装正品",config+" "+(title or ""))),
             "self_operated_hint":data.get("self_operated_hint") is True,
             "single_unit":bool(re.search(r"单机|标准版|标准配置|单位[：:]?台|1台|一台|主机[×xX* ]?1",config))}
    result["signals"]=signals
    if all(signals[k] for k in ("model_title","selected_model","purchase_cta_visible","single_unit")) and not signals["access_challenge"] and config and check_model(model,title,config):
        result["state"]="normal_chrome_visible_sales_detail"
        result["newness_verified"]=signals["explicit_new"]
        result["transient"]={"title":title,"specification":config,"final_url":final}
    return result

def inspect_current(model):
    result={"state":"normal_chrome_unverified","attempted":False,"method":"owner_authorized_opencli_normal_chrome","per_hop_verified":False}
    try:
        # New JD layout: primary SKU title and selected SKU option elements.
        # Read only product-specific fields and booleans, never body text/cookies.
        js=r"""(()=>{const u=location.href;const p=new URL(u);if(p.protocol!=='https:'||p.hostname!=='item.jd.com'||!(/^\/(?:[0-9]{5,20}|product\/[A-Za-z0-9_-]{8,80})\.html$/.test(p.pathname)))return {url:u,detail:false};const a=s=>Array.from(document.querySelectorAll(s)).filter(e=>e.getClientRects().length).map(e=>(e.innerText||'').trim()).filter(t=>t&&t.length<=500).slice(0,12);let names=a('.page-right-skuname .sku-title-name');if(!names.length)names=a('h1,.sku-name,#name');const configs=a('.specification-item-sku--selected,.specification-series-item--selected,#choose-attrs .selected,#choose-version .selected');const b=(document.body?.innerText||'').slice(0,3000);const cta=Array.from(document.querySelectorAll('button,a,[role=button]')).some(e=>e.getClientRects().length&&/^(加入购物车|立即购买|立即下单)$/.test((e.innerText||'').trim()));return {url:u,detail:true,doc_title:document.title,names,configs,purchase_cta_visible:cta||/加入购物车|立即购买|立即下单/.test(b),self_operated_hint:/京东自营/.test(b),access_challenge:!names.length&&/登录|验证码|安全验证|访问受限|访问异常/.test(b)}})()"""
        data=json.loads(command("browser",SESSION,"eval",js))
        return assess_visible(data,model)
    except Exception as e:
        result["error_type"]=type(e).__name__
        return result

def observe(url,model):
    if not safe_url(url):return {"state":"unapproved_initial_url","attempted":False}
    try:
        command("browser",SESSION,"open",url,timeout=30)
        time.sleep(5)
        result=inspect_current(model)
        result["attempted"]=True
        return result
    except Exception as e:
        return {"state":"normal_chrome_unverified","attempted":True,"method":"owner_authorized_opencli_normal_chrome","per_hop_verified":False,"error_type":type(e).__name__}
