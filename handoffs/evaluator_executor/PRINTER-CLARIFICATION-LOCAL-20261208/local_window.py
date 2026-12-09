"""Offline synthetic-only ordinary Tk window using the same local adapter and legacy Session."""
import argparse,json,tkinter as tk
from tkinter import ttk
from baseline import CASES,extract
from local_clarification import Local,fixture,answer_event
from guided_session import NAMES,display
C={x['id']:x for x in CASES['snapshots']}
LABELS={**NAMES,'delivery_region':'收货地','budget_scope':'预算口径','wechat_workflow':'微信方式','accepts_initial_setup':'接受首次设置','preferences':'偏好'}
def name(k):return LABELS.get(k,k)
def gui(smoke=False,case='P02',synthetic=False):
    l=Local(C[case]);root=tk.Tk();root.title('购物决策助手｜离线澄清对照（合成案例）')
    root.geometry('900x700');root.minsize(720,560)
    frame=ttk.Frame(root,padding=12);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='打印机专业澄清 · 离线对照',font=('Microsoft YaHei UI',16,'bold')).pack(anchor='w')
    stage=ttk.Label(frame);stage.pack(anchor='w',pady=4)
    bottom=ttk.Frame(frame);bottom.pack(side='bottom',fill='x')
    question=ttk.Label(bottom,font=('Microsoft YaHei UI',11,'bold'),wraplength=780);question.pack(fill='x')
    options=ttk.Frame(bottom);options.pack(fill='x',pady=5)
    notice=ttk.Label(bottom,wraplength=780);notice.pack(fill='x')
    bar=ttk.Frame(bottom);bar.pack(fill='x');val=tk.StringVar()
    entry=ttk.Entry(bar,textvariable=val);entry.pack(side='left',fill='x',expand=True)
    send=ttk.Button(bar,text='回答 / 补充',command=lambda:submit());send.pack(side='right')
    ttk.Button(bar,text='撤回研究',command=lambda:raw('结束')).pack(side='right')
    panes=ttk.Panedwindow(frame,orient='horizontal');panes.pack(fill='both',expand=True)
    def panel(title):
        f=ttk.LabelFrame(panes,text=title,padding=6);panes.add(f,weight=1)
        t=tk.Text(f,wrap='word',width=34,state='disabled',font=('Microsoft YaHei UI',10))
        sc=ttk.Scrollbar(f,command=t.yview);sc.pack(side='right',fill='y');t.pack(fill='both',expand=True);t.configure(yscrollcommand=sc.set)
        return t
    req=panel('已确认需求 / 待确认');result=panel('阶段性研究')
    q=None
    def put(w,t):
        w.configure(state='normal');w.delete('1.0','end');w.insert('1.0',t);w.configure(state='disabled')
    def render(message=''):
        nonlocal q
        v=l.s.view();c=v['confirmed']
        lines=[name(k)+'：'+display(x) for k,x in c.items()]
        if l.preferences:lines+=['偏好（非硬条件）：'+'、'.join(l.preferences)]
        lines+=['待核：'+name(k) for k in v['unknown_fields']]
        lines+=['冲突：'+name(k) for k in v['conflict_fields']]
        lines+=['待确认：'+name(k)+' '+str(x.get('value','')) for k,x in v['proposed'].items()]
        lines+=['原话待确认（第%d轮）：%s'%(x['turn'],x['source']) for x in l.pending if x['status']=='pending_confirmation']
        put(req,'\n'.join(lines) or '尚无已确认需求')
        rows=v['decision']['research']
        if v['phase']=='result' and rows:
            stage.config(text='研究完成｜待核型号，不是购买推荐')
            put(result,'\n'.join([r['model_id']+'｜'+r['status']+'｜'+r['reason'] for r in rows]+['地区报价、真实商品链接、预算满足状态均待核。','',v['result']]))
            q=None;question.config(text='可修改需求或撤回研究；旧结果不会沿用。')
        else:
            put(result,'暂无当前有效研究结果。')
            q=l.suggestion(fixture if synthetic else None)
            stage.config(text='当前动作：'+q['action']+'｜'+q['source'])
            question.config(text=q.get('question') or ('必要条件齐备，可开始已有专业研究。' if q['action']=='research' else '暂停：'+q['reason']))
        for child in options.winfo_children():child.destroy()
        if q and q['action']=='ask':
            for o in q['options']:
                ttk.Button(options,text=o['label'],command=lambda oid=o['id']:choose(oid)).pack(side='left',padx=3)
        elif q and q['action']=='research':ttk.Button(options,text='开始专业研究（其余待核）',command=research).pack(side='left')
        elif q and q.get('reason')=='confirm_shopping_brief':ttk.Button(options,text='确认这些需求',command=lambda:raw('确认这些需求')).pack(side='left')
        notice.config(text=message or (q.get('why','') if q else ''))
    def choose(oid):
        answer=l.answer(answer_event(q,option=oid));render('回答：'+answer)
    def research():
        result_code=l.research(q);render('研究：'+result_code)
    def raw(t):
        l.natural(t);val.set('');render('已更新，未确认内容保留待确认。')
    def submit():
        t=val.get().strip()
        if not t:return
        if q and q['action']=='ask' and not t.startswith(('改成','改为','调整','撤回','结束','先不买')):
            code=l.answer(answer_event(q,text=t));val.set('');render('回答：'+code)
        else:raw(t)
    entry.bind('<Return>',lambda _:submit())
    render();root.update()
    if smoke:
        try:
            assert q['dimension']=='needs_color'
            # Real button invocation: select a color answer, show it, then research.
            next(x for x in options.winfo_children() if '黑白够用' in x.cget('text')).invoke();root.update()
            assert l.s.view()['confirmed']['needs_color'] is False
            assert '彩色打印' in req.get('1.0','end')
            assert q['action']=='research'
            options.winfo_children()[0].invoke();root.update()
            assert l.s.view()['decision']['research'] and '待核型号' in stage.cget('text')
            assert '实际' in result.get('1.0','end') or '报价' in result.get('1.0','end')
            raw('改成一定要在家打彩色，预算1200元。');root.update()
            assert not l.s.view()['decision']['research'] and '暂无当前有效' in result.get('1.0','end')
            assert '待确认' in req.get('1.0','end')
            print(json.dumps(dict(actual_tk=True,choice_visible=True,research_visible=True,old_result_invalidated=True,pending_visible=True,external_actions=l.external_actions),ensure_ascii=False))
        finally:root.destroy()
    else:root.mainloop()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true');p.add_argument('--case',choices=list(C),default='P02');p.add_argument('--synthetic',action='store_true');a=p.parse_args();gui(a.smoke,a.case,a.synthetic)
