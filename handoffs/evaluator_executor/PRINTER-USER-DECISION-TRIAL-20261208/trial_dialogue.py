"""Trial-only presentation adapter. Reuse confirmed-demand and research engine.
No provider, no browser action, no raw user text persisted. Operational log is redacted.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse, json, sys
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parent/"PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206"))
from source_strategy_window import base_decision, historical_pro, research_fallback
from purchase_link import Session
import tkinter as tk
from tkinter import ttk

def gui(smoke=False):
    s=Session(test_mode=False)
    root=tk.Tk()
    root.title("购物决策助手｜真人对话试用 v2")
    root.geometry("840x700");root.minsize(600,520)
    style=ttk.Style(root)
    style.configure("Trial.TButton",font=("Microsoft YaHei UI",12),padding=6)
    frame=ttk.Frame(root,padding=14);frame.pack(fill="both",expand=True)
    ttk.Label(frame,text="购物决策助手",font=("Microsoft YaHei UI",18,"bold")).pack(anchor="w")
    ttk.Label(frame,text="说出真实需求，我会先复述，再逐项澄清。只研究，不下单。").pack(anchor="w")
    bottom=ttk.Frame(frame);bottom.pack(side="bottom",fill="x")
    question=ttk.Label(bottom,font=("Microsoft YaHei UI",12,"bold"),wraplength=750,justify="left");question.pack(fill="x",pady=(8,4))
    quick=ttk.Frame(bottom);quick.pack(fill="x")
    hint=ttk.Label(bottom,wraplength=750);hint.pack(fill="x")
    bar=ttk.Frame(bottom);bar.pack(fill="x",pady=5)
    val=tk.StringVar();entry=ttk.Entry(bar,textvariable=val,font=("Microsoft YaHei UI",12));entry.pack(side="left",fill="x",expand=True,ipady=7)
    send=ttk.Button(bar,style="Trial.TButton",command=lambda:submit());send.pack(side="right",padx=(6,0))
    ttk.Button(bottom,text="结束试用",command=root.destroy).pack(anchor="e")
    box=ttk.Frame(frame);box.pack(fill="both",expand=True,pady=(8,0))
    body=tk.Text(box,wrap="word",font=("Microsoft YaHei UI",11),state="disabled",padx=10,pady=10)
    scroll=ttk.Scrollbar(box,command=body.yview);scroll.pack(side="right",fill="y")
    body.pack(side="left",fill="both",expand=True);body.configure(yscrollcommand=scroll.set)
    body.tag_configure("user",foreground="#17568b");body.tag_configure("agent",foreground="#222222")
    audit=H/"trial_runtime.jsonl"
    count=0;errors=[]
    def log(event,**fields):
        if smoke:return
        try:
            with audit.open("a",encoding="utf8") as f:
                f.write(json.dumps({"at":datetime.now(timezone.utc).isoformat(),"event":event,**fields},ensure_ascii=False)+"\n")
        except OSError:pass
    def append(role,t):
        body.configure(state="normal");body.insert("end",role+"："+t+"\n\n",("user" if role=="你" else "agent",));body.configure(state="disabled");body.see("end")
    def refresh():
        v=s.view()
        question.configure(text=v.get("question") or "可以继续追问或修改需求。")
        hint.configure(text=v.get("input_hint",""))
        send.configure(text=v.get("primary_action","发送"))
        for child in quick.winfo_children():child.destroy()
        for i,(label,answer) in enumerate(v.get("choices",[])):
            ttk.Button(quick,text=label,command=lambda a=answer:act(a)).grid(row=i//2,column=i%2,sticky="w",padx=4,pady=2)
        return v
    def reply(v):
        lines=[s.summary()]
        # The base session also supports research accepting unknown conditions.
        if v.get("phase")=="result":
            d=base_decision(s,None)
            if s.eligible():research_fallback(d,historical_pro())
            lines.extend([v.get("result",""),d.get("direction","")])
            for x in d.get("research",[]):lines.append(x["model_id"]+"｜"+x["status"]+"｜"+x["reason"])
            lines.extend(["没有已核验的真实购买链接；地区到手价未知。",d.get("next_action","")])
        if v.get("answer"):lines.append(v["answer"])
        if v.get("question"):lines.append(v["question"])
        return "\n".join(dict.fromkeys(x for x in lines if x))
    def act(raw):
        nonlocal count
        count+=1;append("你",raw);log("submit",turn=count)
        try:
            s.send(raw);v=refresh();append("助手",reply(v));val.set("")
            log("rendered",turn=count,phase=v["phase"],field=v.get("field"),version=v.get("version"),proposed_count=len(v.get("proposed",{})),confirmed_count=len(v.get("confirmed",{})),question_visible=bool(question.winfo_ismapped()))
        except Exception as exc:
            errors.append(type(exc).__name__);append("助手","本次处理发生异常（"+type(exc).__name__+"），请重试或重新启动试用窗口。")
            log("error",turn=count,error_type=type(exc).__name__)
        entry.focus_set()
    def submit():
        raw=val.get().strip();v=s.view()
        if raw:act(raw)
        elif v["phase"]=="confirm":act("确认这些需求")
        elif v["phase"]=="research":act("开始研究")
        else:entry.focus_set()
    def enter(_):
        submit();return "break"
    entry.bind("<Return>",enter)
    def resize(_):
        for widget in (question,hint):widget.configure(wraplength=max(360,root.winfo_width()-40))
    root.bind("<Configure>",resize);refresh();append("助手","你好，请描述你想解决的问题，例如给孩子打印作业。");entry.focus_set();log("window_started")
    if smoke:
        def test():
            try:
                def click(t):
                    val.set(t);send.invoke();root.update()
                click("想买打印机给孩子打印作业")
                assert s.view()["phase"]=="confirm" and "你：想买打印机" in body.get("1.0","end") and "助手：" in body.get("1.0","end")
                send.invoke();root.update()
                assert s.view()["phase"]=="ask" and question.winfo_ismapped() and question.cget("text")
                first=s.view()["field"];click("不需要")
                assert s.view()["field"]!=first or s.view()["phase"]=="confirm"
                click("预算1000元，每月0到50页，实际在河南使用")
                assert "1000" in body.get("1.0","end") and count==4
                assert not errors and body.winfo_ismapped() and entry.winfo_ismapped()
                print(json.dumps({"synthetic_only":True,"real_button_invocations":count,"visible":True,"first_turn_confirm":True,"next_question_visible":True,"errors":errors},ensure_ascii=True),flush=True)
            except Exception as exc:
                errors.append(type(exc).__name__);print("TRIAL_SMOKE_FAILED",repr(exc),flush=True)
            finally:root.destroy()
        root.after(250,test)
    root.mainloop()
    return 1 if errors else 0

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");sys.exit(gui(p.parse_args().smoke))
