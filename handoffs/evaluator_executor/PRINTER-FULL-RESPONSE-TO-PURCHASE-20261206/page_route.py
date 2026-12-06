"""Bounded ordinary-navigation diagnostics; no raw page data is persisted.
Only a visible, unambiguous same-model link to an approved JD product detail
may be followed from the original trusted intermediary landing page.
"""
from urllib.parse import urlsplit
from purchase_link import safe_url, detail, check_model

def route_class(url):
    if not safe_url(url):return "outside_approved_https"
    p=urlsplit(url)
    if detail(url):return "jd_product_detail"
    if p.netloc=="item.jd.com":return "jd_non_detail"
    if p.netloc in ("go.smzdm.com","www.smzdm.com","smzdm.com"):return "smzdm_intermediary"
    return "approved_intermediary"

def page_summary(browser, obs):
    signals=obs.get("signals",{})
    docs=list(browser.docs)
    response_codes=[]
    for x in browser.responses:
        code=x.get("status")
        if isinstance(code,(int,float)) and 100<=code<=599:response_codes.append(int(code))
    return {"document_route_classes":[route_class(u) for u in docs[:8]],
            "document_http_statuses":response_codes[:8],
            "trusted_chain":signals.get("chain_public_and_trusted") is True,
            "final_detail":signals.get("final_is_detail") is True,
            "model_title":signals.get("model_in_visible_product_title") is True}

def choose_visible_target(model, landing, data):
    if route_class(landing) not in ("smzdm_intermediary","approved_intermediary"):
        return None,"not_approved_intermediary"
    if not isinstance(data,dict) or data.get("url")!=landing:
        return None,"landing_changed"
    if data.get("access_challenge") is not False:
        return None,"challenge_or_unknown"
    titles=data.get("titles")
    links=data.get("links")
    if not isinstance(titles,list) or not isinstance(links,list) or len(links)>30:
        return None,"invalid_visible_content"
    if not any(check_model(model,t) for t in titles):
        return None,"same_model_heading_missing"
    # No search, hidden href, rewritten tracking link, or cart/checkout action.
    allowed_labels={"去购买","去京东购买","直达链接","查看商品","前往京东","京东购买"}
    targets=set()
    for link in links:
        if not isinstance(link,dict):continue
        u=link.get("href")
        if link.get("visible") is True and link.get("label") in allowed_labels and detail(u):
            targets.add(u)
    if len(targets)!=1:return None,"no_unique_visible_detail_link"
    return next(iter(targets)),"unique_same_model_visible_detail_link"

def inspect_landing(browser,obs,model):
    signals=obs.get("signals",{})
    if signals.get("chain_public_and_trusted") is not True or signals.get("login_or_captcha_page") is not False or not browser.docs:
        return None,"untrusted_or_challenged_landing"
    landing=browser.docs[-1]
    if route_class(landing) not in ("smzdm_intermediary","approved_intermediary"):
        return None,"not_approved_intermediary"
    try:
        js="""(()=>{const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility==='visible'&&s.display!=='none'};const labels=new Set(['去购买','去京东购买','直达链接','查看商品','前往京东','京东购买']);const scope=document.querySelector('main,article,[role=main]')||document.body;const titles=Array.from(scope.querySelectorAll('h1')).filter(visible).map(e=>e.innerText.trim()).slice(0,8);const links=Array.from(scope.querySelectorAll('a[href]')).filter(e=>visible(e)&&labels.has((e.innerText||'').trim())).slice(0,31).map(e=>({href:e.href,label:e.innerText.trim(),visible:true}));const text=(document.body?.innerText||'').slice(0,3000);return {url:location.href,titles,links,access_challenge:/验证码|安全验证|访问受限|访问异常|请先登录/.test(text)}})()"""
        data=browser.call("Runtime.evaluate",{"expression":js,"returnByValue":True},timeout=8)["result"].get("value")
        return choose_visible_target(model,landing,data)
    except Exception:
        return None,"landing_inspection_failed"
