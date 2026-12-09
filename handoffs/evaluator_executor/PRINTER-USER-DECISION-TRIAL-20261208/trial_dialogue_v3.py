"""Second trial repair: a state-first UI, using the existing Session and evidence gates."""
from pathlib import Path
from datetime import datetime, timezone
import argparse, json, sys
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parent/"PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206"))
import source_strategy_window
from purchase_link import Session
from guided_session import NAMES, display
import tkinter as tk
from tkinter import ttk

FIELDS={**NAMES,"delivery_region":"收货地","budget_scope":"预算口径","wechat_workflow":"微信打印方式","accepts_initial_setup":"接受首次设置"}
NEEDED=("category","usage","needs_color","device_deployment_region","monthly_pages_range")
SKIP="接受未知，先研究"
SAMPLE="我准备购买一台家用打印机，主要给3岁的孩子打印学习资料。每月打印0—50页，以黑白为主，预算1000元以内，希望能够微信打印，比较看重耐用性和后续使用成本，优先考虑兄弟和惠普品牌。实际使用地和收货地都是河南周口鹿邑县。"
def missing(v):
    return [k for k in NEEDED if v.get("confirmed",{}).get(k) is None]
def name(k):return FIELDS.get(k,k)
def value(k,v):
    if k=="category":return {"printer":"打印机"}.get(v,str(v))
    if k=="budget_max_cny":return str(v)+" 元"
    if k=="monthly_pages_range" and isinstance(v,list):return str(v[0])+"—"+str(v[-1])+" 页/月"
    if k=="budget_scope":return {"device_delivered":"整机到手价"}.get(v,str(v))
    return display(v)

def gui(smoke=False):
    s=Session(test_mode=False);root=tk.Tk()
    root.title("购物决策助手｜专业试用 v3");root.geometry("960x780");root.minsize(820,650)
    style=ttk.Style(root);style.configure("Action.TButton",font=("Microsoft YaHei UI",11),padding=6)
    frame=ttk.Frame(root,padding=14);frame.pack(fill="both",expand=True)
    ttk.Label(frame,text="购物决策助手",font=("Microsoft YaHei UI",18,"bold")).pack(anchor="w")
    stage=ttk.Label(frame,font=("Microsoft YaHei UI",11,"bold"));stage.pack(anchor="w",pady=(3,8))
    bottom=ttk.Frame(frame);bottom.pack(side="bottom",fill="x")
    question=ttk.Label(bottom,font=("Microsoft YaHei UI",12,"bold"),wraplength=860);question.pack(fill="x")
    quick=ttk.Frame(bottom);quick.pack(fill="x",pady=4)
    hint=ttk.Label(bottom,wraplength=860,foreground="#444444");hint.pack(fill="x")
    bar=ttk.Frame(bottom);bar.pack(fill="x",pady=5)
    val=tk.StringVar();entry=ttk.Entry(bar,textvariable=val,font=("Microsoft YaHei UI",11));entry.pack(side="left",fill="x",expand=True,ipady=6)
    send=ttk.Button(bar,style="Action.TButton",command=lambda:submit());send.pack(side="right",padx=5)
    ttk.Button(bar,text="退出",command=root.destroy).pack(side="right")
    panels=ttk.Panedwindow(frame,orient="horizontal");panels.pack(fill="both",expand=True,pady=(0,10))
    left=ttk.Labelframe(panels,text="当前需求（每次选择后更新）",padding=8)
    right=ttk.Labelframe(panels,text="当前研究结果",padding=8)
    panels.add(left,weight=1);panels.add(right,weight=1)
    def text_widget(parent):
        t=tk.Text(parent,font=("Microsoft YaHei UI",11),wrap="word",state="disabled",padx=6,pady=6,width=36,height=16)
        sc=ttk.Scrollbar(parent,command=t.yview);sc.pack(side="right",fill="y")
        t.pack(side="left",fill="both",expand=True);t.configure(yscrollcommand=sc.set);return t
    req=text_widget(left);out=text_widget(right)
    detail=ttk.Button(frame,text="查看专业研究依据",command=lambda:show_details())
    detail.pack(anchor="e")
    popup=None;popver=None;count=0;errors=[];last=""
    def log(event,**fields):
        if smoke:return
        try:
            with (H/"trial_runtime_v3.jsonl").open("a",encoding="utf8") as f:
                f.write(json.dumps({"at":datetime.now(timezone.utc).isoformat(),"event":event,**fields},ensure_ascii=False)+"\n")
        except OSError:pass
    def put(w,t):
        w.configure(state="normal");w.delete("1.0","end");w.insert("1.0",t);w.configure(state="disabled")
    def show_details():
        nonlocal popup,popver
        v=s.view()
        if v["phase"]!="result" or not v.get("facts"):return
        if popup is not None:popup.destroy()
        popup=tk.Toplevel(root);popup.title("本轮专业知识与来源");popup.geometry("780x640");popver=v["version"]
        t=text_widget(popup);put(t,v["result"])
        def close():
            nonlocal popup,popver
            popup.destroy();popup=None;popver=None
        popup.protocol("WM_DELETE_WINDOW",close)
    def render(v):
        nonlocal popup,popver
        c=v.get("confirmed",{});p=v.get("proposed",{});m=missing(v)
        if popup is not None and (v["phase"]!="result" or popver!=v["version"]):
            popup.destroy();popup=None;popver=None
        lines=["已确认"]
        lines.extend([name(k)+"："+value(k,x) for k,x in c.items() if k!="usage"] or ["尚未确认"])
        if p:
            lines+=["","待确认"]
            lines.extend(name(k)+"："+value(k,x["value"]) for k,x in p.items() if k!="usage")
        if c.get("category")=="printer" or p.get("category",{}).get("value")=="printer":
            lines+=["","专业研究必要条件"]
            lines.extend(("已确认 " if k not in m else "待确认 ")+name(k) for k in NEEDED if k not in ("category","usage"))
        u=v.get("unknown_fields",[])
        if u:lines+=["","已暂缓（不是已满足）","、".join(map(name,u))]
        original=c.get("usage") or p.get("usage",{}).get("value") or s.original
        if original:lines+=["","原始诉求（未结构化部分仍需确认）",str(original)]
        put(req,"\n".join(lines))
        phase=v["phase"];research=v.get("decision",{}).get("research",[])
        status={"ended":"输入需求","clarify":"理解需求","unsupported":"暂不支持该品类","confirm":"确认需求","ask":"专业澄清","research":"准备研究","result":"专业研究结果"}[phase]
        stage.configure(text=status+"  |  已确认 "+str(len(c))+" 项")
        if phase=="result":
            if research:
                lines=["研究候选（不是已核价商品）"]
                for r in research:
                    lines+=["",r["model_id"]+" · "+{"excluded":"排除","needs_verification":"待核","research_only":"可继续研究"}.get(r["status"],r["status"])]
                    lines.append(r["reason"])
                    lines.append("待核："+("、".join(name(k) for k,x in r.get("hard",{}).items() if x=="unknown") or "实时商品与报价"))
                lines+=["","下一步：核实同型号新机、配置、微信使用方式、地区到手价。当前无已核验购买链接。"]
            else:
                lines=["暂未获得适用型号证据。","缺少："+("、".join(map(name,m)) if m else "有效专业资料或适用范围"),"不能据此推荐商品；请补齐条件或核验资料。"]
            if v.get("answer"):lines+=["","追问答复",v["answer"]]
        else:
            lines=["尚未开始型号比较。","确认左侧需求并回答下方问题后，将显示研究候选和依据。"]
            if last:lines+=["","最近一次操作",last]
        put(out,"\n".join(lines));detail.configure(state="normal" if phase=="result" and v.get("facts") else "disabled")
        question.configure(text=v.get("question") or ("研究已完成，可查看依据、追问或修改需求。" if phase=="result" and research else "请继续补充需要核实的条件。"))
        hint.configure(text=v.get("input_hint",""))
        send.configure(text=v.get("primary_action","发送"))
        for child in quick.winfo_children():child.destroy()
        choices=list(v.get("choices",[]))
        if phase=="ask" and m:
            choices=[(label,a) for label,a in choices if a!=SKIP and not (v.get("field") in m and a=="暂不确定")]
            hint.configure(text="先确认必要条件："+ "、".join(map(name,m))+"；其他条件可暂缓。")
        for i,(label,answer) in enumerate(choices):
            ttk.Button(quick,text=("开始专业研究（其余待核）" if answer==SKIP else label),command=lambda a=answer:act(a)).grid(row=i//3,column=i%3,sticky="w",padx=3,pady=2)
    def act(raw):
        nonlocal count,last
        count+=1;log("submit",turn=count);before=s.view();last=""
        try:
            if (raw==SKIP or raw=="开始研究" or ("接受未知" in raw and "研究" in raw)) and missing(before):
                last="还不能开始型号比较，请先确认："+"、".join(map(name,missing(before)))
            elif raw=="暂不确定" and before.get("field") in missing(before):
                last="此项是现有专业研究的必要条件；暂未确认时无法比较型号。"
            else:
                s.send(raw);after=s.view()
                changed=[name(k)+"："+value(k,x) for k,x in after.get("confirmed",{}).items() if k!="usage" and before.get("confirmed",{}).get(k)!=x]
                last="已记录："+"；".join(changed) if changed else (s.notice or "已处理")
            v=s.view();render(v);val.set("")
            log("rendered",turn=count,phase=v["phase"],field=v.get("field"),version=v["version"],confirmed_count=len(v["confirmed"]),missing_required=missing(v),fact_count=len(v.get("facts",[])),research_count=len(v.get("decision",{}).get("research",[])))
        except Exception as e:
            errors.append(type(e).__name__);put(out,"处理异常："+type(e).__name__+"。请重试。");log("error",turn=count,error_type=type(e).__name__)
        entry.focus_set()
    def submit():
        raw=val.get().strip();v=s.view()
        if raw:act(raw)
        elif v["phase"]=="confirm":act("确认这些需求")
        elif v["phase"]=="research":act("开始研究")
        else:entry.focus_set()
    entry.bind("<Return>",lambda _: (submit(),"break")[1])
    render(s.view());entry.focus_set();log("window_started")
    if smoke:
        def test():
            try:
                def click(t):
                    val.set(t);send.invoke();root.update()
                click(SAMPLE);assert s.view()["phase"]=="confirm"
                send.invoke();root.update()
                click("是");assert "微信打印" in req.get("1.0","end")
                click("否");assert "彩色打印" in req.get("1.0","end")
                click(SKIP);assert s.view()["phase"]=="ask" and "还不能开始" in out.get("1.0","end")
                click("河南");assert "河南" in req.get("1.0","end")
                click("0-50");assert "0—50" in req.get("1.0","end")
                click(SKIP);v=s.view();assert v["phase"]=="result" and len(v["facts"])>0 and len(v["decision"]["research"])==2
                assert "HL-L1238W" in out.get("1.0","end") and "M232dw" in out.get("1.0","end")
                detail.invoke();root.update();assert popup is not None
                click("把预算改成800元");assert "800" in req.get("1.0","end") and "HL-L1238W" not in out.get("1.0","end") and popup is None
                assert not errors
                print(json.dumps({"synthetic_only":True,"turns":count,"required_gate":True,"confirmed_visible":True,"research_facts":len(v["facts"]),"research_models":2,"old_result_invalidated":True,"errors":errors}),flush=True)
            except Exception as e:errors.append(type(e).__name__);print("TRIAL_V3_FAIL",repr(e),flush=True)
            finally:root.destroy()
        root.after(250,test)
    root.mainloop()
    return 1 if errors else 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--smoke",action="store_true");sys.exit(gui(p.parse_args().smoke))
