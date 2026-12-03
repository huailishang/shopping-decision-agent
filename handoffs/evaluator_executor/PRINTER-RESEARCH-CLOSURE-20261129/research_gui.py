"""Independent native window, no network or transactions."""
import sys
from research_session import Session
def gui(smoke=False):
 import tkinter as tk
 from tkinter import ttk
 s=Session();root=tk.Tk();root.title('购物研究助手');root.geometry('820x740');root.minsize(620,500)
 frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True)
 ttk.Label(frame,text='购物研究助手',font=('Microsoft YaHei UI',20,'bold')).pack(anchor='w')
 ttk.Label(frame,text='说出你的需要，确认后一起研究。这里只研究，不下单。').pack(anchor='w',pady=(4,12))
 bottom=ttk.Frame(frame);bottom.pack(side='bottom',fill='x',pady=8)
 text=tk.StringVar();entry=ttk.Entry(bottom,textvariable=text,font=('Microsoft YaHei UI',12));entry.pack(side='left',fill='x',expand=True,ipady=7)
 main=ttk.Button(bottom,text='发送',command=lambda:act(text.get()));main.pack(side='right',padx=6)
 entry.bind('<Return>',lambda _:main.invoke())
 actions=ttk.Frame(frame);actions.pack(side='bottom',fill='x')
 body=ttk.Frame(frame);body.pack(fill='both',expand=True)
 out=tk.Text(body,wrap='word',font=('Microsoft YaHei UI',11),padx=12,pady=12,state='disabled');out.pack(side='left',fill='both',expand=True)
 bar=ttk.Scrollbar(body,command=out.yview);bar.pack(side='right',fill='y');out.configure(yscrollcommand=bar.set)
 def put():
  v=s.view();out.configure(state='normal');out.delete('1.0','end');out.insert('end',s.summary());out.configure(state='disabled')
  confirm.configure(state='normal' if v['proposed'] else 'disabled')
  research.configure(state='normal' if v['route']=='supported' and v['confirmed'] and not v['proposed'] else 'disabled')
  details.configure(state='normal' if v['result'] else 'disabled')
  end.configure(state='normal' if v['active'] else 'disabled')
 def act(t):
  s.send(t);text.set('');put();entry.focus_set()
 def source():
  popup=tk.Toplevel(root);popup.title('研究理由与资料来源');popup.geometry('720x620')
  t=tk.Text(popup,wrap='word');t.pack(side='left',fill='both',expand=True)
  scroll=ttk.Scrollbar(popup,command=t.yview);scroll.pack(side='right',fill='y');t.configure(yscrollcommand=scroll.set);t.insert('1.0',s.sources());t.configure(state='disabled')
 confirm=ttk.Button(actions,text='确认这些需求',command=lambda:act('确认这些需求'));confirm.pack(side='left')
 research=ttk.Button(actions,text='开始研究',command=lambda:act('开始研究'));research.pack(side='left',padx=6)
 details=ttk.Button(actions,text='详细理由与来源',command=source);details.pack(side='left')
 end=ttk.Button(actions,text='结束',command=lambda:act('结束'));end.pack(side='right')
 put();entry.focus_set();errors=[]
 if smoke:
  def journey():
   try:
    def send(t):text.set(t);main.invoke();root.update()
    send('想买家用打印机，给孩子打印作业，只需黑白，每月0到50页，实际在河南使用，预算1000元。')
    assert not s.view()['confirmed'] and s.view()['proposed'];confirm.invoke();root.update()
    research.invoke();root.update();assert s.view()['facts'] and s.view()['result'];details.invoke();root.update()
    for child in root.winfo_children():
     if isinstance(child,tk.Toplevel):child.destroy()
    send('把预算改成500元');assert not s.view()['facts'] and not s.view()['result'];confirm.invoke();research.invoke();root.update();assert s.view()['confirmed']['budget_max_cny']==500
    end.invoke();send('想比较两份汽车保险');assert s.view()['route']=='unsupported';send('改成打印机');assert s.view()['route']=='supported';end.invoke();assert not s.view()['active']
    assert all(x is False for x in s.view()['safe'].values())
    print('NATIVE_WINDOW_PASS',flush=True)
   except Exception as e:errors.append(repr(e));print('NATIVE_WINDOW_FAIL',repr(e),flush=True)
   finally:root.destroy()
  root.after(100,journey)
 root.mainloop()
 if errors:raise SystemExit(1)
if __name__=='__main__':gui('--smoke' in sys.argv)
