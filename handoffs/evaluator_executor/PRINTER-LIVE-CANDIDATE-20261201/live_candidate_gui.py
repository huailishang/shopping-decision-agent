"""Normal offline window and explicitly labeled smoke mode; no network or user recording."""
import argparse,json
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from live_candidate import Session, FIXED, MODELS
from e2e_gui import capture_client

def gui(smoke_dir=None):
    s=Session();root=tk.Tk();root.title('购物决策助手｜真实渠道尚未放行')
    root.geometry('860x690');root.minsize(580,500)
    frame=ttk.Frame(root,padding=12);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='购物决策助手',font=('Microsoft YaHei UI',18,'bold')).pack(anchor='w')
    ttk.Label(frame,text='当前仅做型号研究，不下单、不展示模拟商品。').pack(anchor='w')
    bottom=ttk.Frame(frame);bottom.pack(side='bottom',fill='x')
    question=ttk.Label(bottom,wraplength=500);question.pack(fill='x')
    val=tk.StringVar();bar=ttk.Frame(bottom);bar.pack(fill='x')
    ent=ttk.Entry(bar,textvariable=val);ent.pack(side='left',fill='x',expand=True,ipady=5)
    send=ttk.Button(bar,text='发送');send.pack(side='right')
    end=ttk.Button(bar,text='结束',command=lambda:act('退出'));end.pack(side='right')
    summary=ttk.Label(frame,wraplength=500,justify='left');summary.pack(fill='x')
    next_step=ttk.Label(frame,wraplength=500,justify='left',font=('Microsoft YaHei UI',11,'bold'));next_step.pack(fill='x')
    box=ttk.Frame(frame);box.pack(fill='both',expand=True)
    body=tk.Text(box,wrap='word',font=('Microsoft YaHei UI',11),state='disabled');body.pack(side='left',fill='both',expand=True)
    sb=ttk.Scrollbar(box,command=body.yview);sb.pack(side='right',fill='y');body.configure(yscrollcommand=sb.set)
    def render():
        v=s.view();d=v['decision']
        summary.configure(text=s.summary());question.configure(text=v['question'] or '输入追问或修改需求。')
        send.configure(text=v['primary_action'])
        next_step.configure(text='下一步：'+('；'.join(d['next_actions']) if d['next_actions'] else '确认需求后研究'))
        lines=[]
        for r in d['research']:
            lines.append(MODELS[r['model_id']]+'｜'+{'excluded':'排除','needs_verification':'有硬条件待核','research_only':'型号研究，非购买推荐'}[r['status']])
            lines.append(r['reason']);lines.append('证据编号：'+'、'.join(r['fact_ids']))
        if v['phase']=='result' and not d['research']:lines.append('现有型号研究不足，请补充关键条件。')
        if not lines:lines=['请先描述要解决的问题。']
        body.configure(state='normal');body.delete('1.0','end');body.insert('1.0','\n'.join(lines));body.configure(state='disabled')
    def act(text):
        s.send(text);val.set('');render();ent.focus_set()
    def submit():
        t=val.get().strip();v=s.view()
        if t:act(t)
        elif v['phase']=='confirm':act('确认这些需求')
        elif v['phase']=='research':act('开始研究')
    send.configure(command=submit)
    ent.bind('<Return>',lambda e:(submit(),'break')[1])
    def resize(e):
        for item in (question,summary,next_step):item.configure(wraplength=max(360,root.winfo_width()-40))
    root.bind('<Configure>',resize);render()
    if smoke_dir:
        folder=Path(smoke_dir);folder.mkdir(parents=True,exist_ok=True)
        trace=[]
        try:
            root.update()
            for t in (FIXED,'确认这些需求','接受未知，先研究'):
                val.set(t);send.invoke();root.update();trace.append({'phase':s.view()['phase'],'version':s.version})
            assert s.view()['phase']=='result' and not s.view()['decision']['candidates']
            for name,size in [('wide','860x690'),('compact','580x500')]:
                root.geometry(size);root.update()
                assert body.winfo_viewable() and next_step.winfo_viewable() and ent.winfo_viewable()
                assert '渠道暂不可用' in next_step.cget('text')
                capture_client(root,folder/(name+'.png'))
                trace.append({'size':size,'body_visible':True,'next_step_visible':True,'entry_visible':True})
            val.set('预算改成800元');send.invoke();root.update()
            assert s.view()['confirmed']['budget_max_cny']==800 and not s.view()['decision']['candidates']
            end.invoke();root.update();assert not s.view()['active']
            trace.append({'budget_change':True,'exit':True})
            (folder/'controls.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding='utf8')
        finally:root.destroy()
    else:root.mainloop()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--smoke-dir');gui(p.parse_args().smoke_dir)
