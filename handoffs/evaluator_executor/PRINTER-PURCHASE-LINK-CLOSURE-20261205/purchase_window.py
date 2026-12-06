"""Small ordinary-window adapter for the existing Session and professional research."""
import argparse, json, tkinter as tk, webbrowser
from tkinter import ttk, messagebox
from purchase_link import Session,FIXED,decision,load_receipt,EVIDENCE

def gui(smoke=False):
    session=Session(test_mode=False); receipt=load_receipt(); bound_version=None
    root=tk.Tk(); root.title("购物决策助手｜购买链接");root.geometry("860x690");root.minsize(580,500)
    outer=ttk.Frame(root,padding=10);outer.pack(fill="both",expand=True)
    ttk.Label(outer,text="购物决策助手",font=("Microsoft YaHei UI",16,"bold")).pack(anchor="w")
    summary=ttk.Label(outer,wraplength=780,justify="left");summary.pack(fill="x")
    bottom=ttk.Frame(outer);bottom.pack(side="bottom",fill="x")
    question=ttk.Label(bottom,wraplength=780,justify="left");question.pack(fill="x")
    bar=ttk.Frame(bottom);bar.pack(fill="x");var=tk.StringVar()
    entry=ttk.Entry(bar,textvariable=var);entry.pack(side="left",fill="x",expand=True)
    body=tk.Text(outer,wrap="word",state="disabled");body.pack(fill="both",expand=True)
    actions=ttk.Frame(bottom);actions.pack(fill="x")
    def current():
        return decision(session,receipt if bound_version==session.version else None)
    def render():
        d=current();v=session.view();summary.config(text=session.summary())
        question.config(text=v.get("question") or "可修改需求；旧商品证据不会自动沿用。")
        send.config(text=v.get("primary_action","发送"))
        lines=[d["direction"]]
        if session.eligible():
            lines.append("\n专业型号研究")
            for r in d["research"]:lines.append(r["model_id"]+"｜"+r["status"]+"｜"+r["reason"])
            lines.append("\n真实商品综合推荐")
            if d["native_candidates"]:
                for r in d["native_candidates"]:
                    lines.extend([r["title"],"型号："+r["model_id"]+"；店铺："+r["seller"],
                        "来源："+r["source"]+"；核验日期："+r["observed_at"],
                        "配置："+r["configuration"],r["reason"],r["tradeoff"],
                        "购买链接已观察，实际价格待核；不保证预算满足或库存。"])
            else:
                lines.append("当前没有获准且已核验的真实购买链接。以下只提供研究方向，不是可购买商品。")
                lines.append("状态："+d["purchase_link_status"])
            lines.extend(["\n地区完整报价：未知。",d["next_action"]])
        purchase.config(state="normal" if d["native_candidates"] else "disabled")
        body.config(state="normal");body.delete("1.0","end");body.insert("1.0","\n".join(lines));body.config(state="disabled")
    def act(raw):
        nonlocal bound_version,receipt
        was_eligible=session.eligible();old=session.version
        session.send(raw)
        if bound_version is not None and session.version!=old:
            receipt=None;bound_version=None
        elif receipt is not None and not was_eligible and session.eligible() and bound_version is None:
            bound_version=session.version
        var.set("");render()
    def submit():
        text=var.get().strip()
        if text:act(text)
        elif session.view().get("phase")=="confirm":act("确认这些需求")
        elif session.view().get("phase")=="research":act("开始研究")
    def open_purchase():
        d=current()
        if not d["native_candidates"]:render();return
        r=d["native_candidates"][0]
        if messagebox.askyesno("打开外部商城","将使用原始链接打开正常消费者浏览器。重定向可能随时间变化；请确认对应商品，不自动登录或下单。",parent=root):
            webbrowser.open(r["url"],new=2)
    def resize(_):
        for label in (summary,question):label.config(wraplength=max(350,root.winfo_width()-32))
    send=ttk.Button(bar,command=submit,text="发送");send.pack(side="right")
    purchase=ttk.Button(actions,text="打开原始购买链接",command=open_purchase);purchase.pack(side="left")
    ttk.Button(actions,text="退出",command=root.destroy).pack(side="right")
    entry.bind("<Return>",lambda _:submit());root.bind("<Configure>",resize);render()
    if smoke:
        try:
            assert receipt is None,"Smoke must not consume actual observation"
            for t in (FIXED,"确认这些需求","接受未知，先研究"):act(t)
            root.update();assert session.eligible() and purchase.instate(["disabled"])
            assert "专业型号研究" in body.get("1.0","end") and not current()["native_candidates"]
            old=session.version;act("预算改成800元");assert old!=session.version and purchase.instate(["disabled"])
            print(json.dumps({"mode":"actual_local_window_no_live_link","visible":bool(body.winfo_viewable()),"recommendations":0,"external_clicks":0,"demand_change":True},ensure_ascii=False))
        finally:root.destroy()
    else:root.mainloop()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");gui(p.parse_args().smoke)
