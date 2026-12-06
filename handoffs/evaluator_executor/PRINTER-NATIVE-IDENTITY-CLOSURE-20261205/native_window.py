"""Ordinary local shopping entry; reuse Session, no background network or user input recording."""
import argparse,json,tkinter as tk,webbrowser
from tkinter import ttk,simpledialog,messagebox
from native_decision import Session,FIXED,build_decision,read_observation
from native_identity import TARGETS,user_page_lead,EVIDENCE

def gui(smoke=False):
    s=Session(test_mode=False)
    obs=read_observation();manual=None
    root=tk.Tk();root.title("购物决策助手｜原平台身份核验");root.geometry("860x690");root.minsize(580,500)
    top=ttk.Frame(root,padding=8);top.pack(fill="both",expand=True)
    ttk.Label(top,text="购物决策助手",font=("Microsoft YaHei UI",16,"bold")).pack(anchor="w")
    summary=ttk.Label(top,wraplength=780,justify="left");summary.pack(fill="x")
    direction=ttk.Label(top,wraplength=780,justify="left",font=("Microsoft YaHei UI",11,"bold"));direction.pack(fill="x",pady=3)
    bottom=ttk.Frame(top);bottom.pack(side="bottom",fill="x")
    question=ttk.Label(bottom,wraplength=780,justify="left");question.pack(fill="x")
    var=tk.StringVar();bar=ttk.Frame(bottom);bar.pack(fill="x")
    entry=ttk.Entry(bar,textvariable=var);entry.pack(side="left",fill="x",expand=True)
    actions=ttk.Frame(bottom);actions.pack(fill="x",pady=3)
    body=tk.Text(top,wrap="word",height=8,state="disabled",font=("Microsoft YaHei UI",10))
    body.pack(fill="both",expand=True)
    current={}
    def render():
        nonlocal current
        v=s.view();current=build_decision(v,obs,manual)
        summary.config(text=s.summary())
        direction.config(text=current["direction"])
        question.config(text=(v.get("question") or "可直接修改预算、收货地、扫描或自动双面要求。"))
        send.config(text=v.get("primary_action","发送"))
        eligible=s.eligible()
        for b in (brother,hp,manual_btn):b.config(state="normal" if eligible else "disabled")
        lines=[]
        if eligible:
            lines.extend(["① 专业型号研究"])
            for r in current["research"]:
                lines.append(r["model_id"]+"｜"+r["status"]+"｜"+r["reason"])
            lines.extend(["","② 海纳中转线索",current["intermediary"]["note"],"",
                          "③ 原平台身份","已独立核验商品：0；以下是待核验线索，不是购买推荐。"])
            for r in current["public_page_leads"]:
                lines.append(r["model_id"]+"｜"+r["status"]+"｜"+r["url"])
                lines.append("观察时间："+str(r.get("observed_at","用户本次观察"))+"；卖家、实际配置须核实。")
            lines.extend(["","④ 地区完整报价：无；预算是否满足：未知。",current["next_action"]])
        else:lines=["描述并确认需求，再查看研究及原商城核验入口。"]
        body.config(state="normal");body.delete("1.0","end");body.insert("1.0","\n".join(lines));body.config(state="disabled")
    def act(raw):
        nonlocal manual
        old=s.version;s.send(raw)
        if old!=s.version:manual=None
        var.set("");render()
    def submit():
        raw=var.get().strip()
        if raw:act(raw)
        elif s.view().get("phase")=="confirm":act("确认这些需求")
        elif s.view().get("phase")=="research":act("开始研究")
    def open_page(mid):
        if s.eligible():webbrowser.open(TARGETS[mid])
    def observe():
        nonlocal manual
        if not s.eligible():return
        mid=simpledialog.askstring("原页观察","型号：HL-L1238W 或 M232dw",parent=root)
        if mid not in TARGETS:return
        vals=[]
        for q in ("原平台商品详情URL（不含跟踪参数）","页面商品标题","所选规格（未知可留空）","店铺（未知可留空）"):
            a=simpledialog.askstring("原页观察",q,parent=root)
            if a is None:return
            vals.append(a)
        lead=user_page_lead(mid,*vals)
        if lead["status"]!="user_observed_native_lead":
            messagebox.showwarning("未接受","URL、整机型号或商品配置存在冲突。",parent=root);return
        manual={"version":s.version,"lead":lead};render()
    def cancel():
        nonlocal manual
        manual=None;render()
    def resize(event):
        for x in (summary,direction,question):x.config(wraplength=max(350,root.winfo_width()-32))
    send=ttk.Button(bar,text="发送",command=submit);send.pack(side="right")
    brother=ttk.Button(actions,text="兄弟原页",command=lambda:open_page("HL-L1238W"));brother.pack(side="left")
    hp=ttk.Button(actions,text="惠普原页",command=lambda:open_page("M232dw"));hp.pack(side="left")
    manual_btn=ttk.Button(actions,text="记录原页观察",command=observe);manual_btn.pack(side="left")
    ttk.Button(actions,text="取消观察",command=cancel).pack(side="left")
    ttk.Button(actions,text="退出",command=root.destroy).pack(side="right")
    entry.bind("<Return>",lambda e:submit());root.bind("<Configure>",resize);render()
    if smoke:
        try:
            for t in (FIXED,"确认这些需求","接受未知，先研究"):act(t)
            assert s.eligible()
            assert current["public_page_leads"] and not current["native_candidates"] and not current["verified_quotes"]
            assert "原平台身份" in body.get("1.0","end")
            metrics=[]
            for size in ("860x690","580x500"):
                root.geometry(size);root.update()
                m={"size":size,"entry":bool(entry.winfo_viewable()),"body":bool(body.winfo_viewable()),"direction":bool(direction.winfo_viewable()),"manual":bool(manual_btn.winfo_viewable())}
                assert all(m[k] for k in ("entry","body","direction","manual"));metrics.append(m)
            old=s.version;act("预算改成800元")
            assert s.version!=old and manual is None
            result={"mode":"actual_public_observation_replay","native_verified":0,"live_network_calls":0,
                    "public_page_leads":1,"sizes":metrics,"changed_version":True,"real_user_input_saved":False}
            with (EVIDENCE/"window-smoke.json").open("x",encoding="utf8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
            print(json.dumps(result,ensure_ascii=False))
        finally:root.destroy()
    else:root.mainloop()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");gui(p.parse_args().smoke)
