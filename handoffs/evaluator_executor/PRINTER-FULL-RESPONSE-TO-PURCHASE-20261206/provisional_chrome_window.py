"""Use the existing ordinary shopping window for a real Chrome page observation.
The view-only candidate is NOT a formal recommendation, receipt, or verified quote.
No source record or page contents are persisted. The user must act voluntarily.
"""
import importlib.util
import json
from full_response import PREV
from purchase_link import Session,FIXED,build_decision,read_observation,demand_digest,detail,check_model
from normal_chrome import inspect_current,command,SESSION

def show(session,observation,*,source_row=None,allow_navigation=False,smoke=True):
    transient=observation.get("transient") or {}
    mid="M232dw"
    url=transient.get("final_url")
    if observation.get("state")!="normal_chrome_visible_sales_detail" or not detail(url) or not check_model(mid,transient.get("title"),transient.get("specification","")):
        return {"status":"no_actual_page","visible":False,"formal_recommendations":0}
    bound_version=session.version; bound_demand=demand_digest(session.view())
    signals=observation.get("signals",{})
    result={"status":"provisional_current_page","visible":False,"view_button_enabled":False,
            "actual_user_clicks":0,"formal_recommendations":0,"transactions":0,
            "original_source_record_bound":bool(source_row),"newness_verified":observation.get("newness_verified") is True,
            "quote_verified":False,"raw_retained":False}
    spec=importlib.util.spec_from_file_location("_ordinary_provisional_window",PREV/"purchase_window.py")
    window=importlib.util.module_from_spec(spec);spec.loader.exec_module(window)
    def current_active():
        return session.eligible() and session.version==bound_version and demand_digest(session.view())==bound_demand
    def decide(s,receipt=None):
        d=build_decision(s.view(),read_observation())
        d["purchase_link_status"]="provisional_observed_page_not_formal_recommendation"
        if not current_active():return d
        research=next((x for x in d["research"] if x["model_id"]==mid and x.get("status")!="excluded" and x.get("hard") and all(v=="met" for v in x["hard"].values())),None)
        if not research:return d
        # Local UI presentation only. No change to formal decision consumers.
        d["native_candidates"].append({"model_id":mid,"title":"【待复核的真实京东页面】"+transient["title"],"url":url,
            "seller":"京东自营标识已观察" if signals.get("self_operated_hint") else "店铺待核",
            "source":"普通 Chrome 实际页面观察；"+("同次来源记录" if source_row else "原海纳记录已清理，来源绑定待复核"),
            "observed_at":"本次会话","configuration":transient["specification"],
            "reason":research["reason"],"tradeoff":"仅查看真实页面；新机状态、地区到手价、库存及独立复核仍待确认。",
            "quote_verified":False,"budget_met":None,"purchasable":False,
            "provisional_view_only":True,"purchase_link_verified":False})
        d["next_action"]="可自主查看当前已观察的详情页；不是正式购买推荐。"
        return d
    window.Session=lambda **kw:session
    window.load_receipt=lambda:None
    window.decision=decide
    import tkinter as tk
    from tkinter import ttk
    original_tk=window.tk.Tk
    original_confirm=window.messagebox.askyesno
    class ViewOnly:
        def open(self,target,new=2):
            if not allow_navigation or result["actual_user_clicks"] or not current_active() or target!=url or not detail(target):
                return False
            result["actual_user_clicks"]+=1
            # A normal user-approved viewing action only, not add-to-cart/order.
            command("browser",SESSION,"open",target,timeout=30)
            return True
    window.webbrowser=ViewOnly()
    window.messagebox.askyesno=lambda *a,**kw:original_confirm("查看京东商品详情","仅打开当前已观察的商品详情页，新机状态、到手价、库存和来源绑定仍待核。不自动登录、加购或下单。",**kw)
    def walk(widget):
        yield widget
        for child in widget.winfo_children():yield from walk(child)
    def make_root(*args,**kwargs):
        root=original_tk(*args,**kwargs)
        def verify():
            root.title("购物决策助手｜真实页面观察（待复核）")
            root.update_idletasks()
            root.update()
            result["window_viewable"]=bool(root.winfo_viewable())
            result["window_state"]=root.state()
            result["layout"]=[{"class":widget.winfo_class(),"width":widget.winfo_width(),"height":widget.winfo_height(),"requested_height":widget.winfo_reqheight(),"mapped":bool(widget.winfo_ismapped())} for widget in walk(root)]
            for widget in walk(root):
                if isinstance(widget,ttk.Button) and widget.cget("text")=="打开原始购买链接":
                    widget.configure(text="查看已观察的京东商品页面")
                    if not allow_navigation:widget.configure(state="disabled")
                    result["view_button_enabled"]=not widget.instate(["disabled"])
                if isinstance(widget,tk.Text):
                    body=widget.get("1.0","end")
                    result["body_viewable"]=bool(widget.winfo_viewable())
                    result["body_contains_page"]="待复核的真实京东页面" in body
                    result["body_contains_research"]="专业型号研究" in body
                    result["visible"]=bool(result["body_viewable"] and result["body_contains_page"] and result["body_contains_research"])
            if smoke:root.after(1500,root.destroy)
        root.after(800,verify)
        return root
    window.tk.Tk=make_root
    try:window.gui(smoke=False)
    finally:
        window.tk.Tk=original_tk
        window.messagebox.askyesno=original_confirm
    return result

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--interactive",action="store_true",help="Owner launches a view-only trial on the current browser page")
    args=parser.parse_args()
    s=Session(test_mode=False)
    for text in (FIXED,"确认这些需求","接受未知，先研究"):s.send(text)
    actual=inspect_current("M232dw")
    # User's current tab has already been opened. No extra navigation or fake click.
    print(json.dumps(show(s,actual,allow_navigation=True,smoke=not args.interactive),ensure_ascii=True))
