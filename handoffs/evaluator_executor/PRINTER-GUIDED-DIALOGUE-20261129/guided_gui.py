"""One-turn guided conversation window, Windows Tk, no real-user logging."""
import sys,json
from pathlib import Path
from guided_session import Session
HERE=Path(__file__).resolve().parent
def gui(smoke=False):
 import tkinter as tk
 from tkinter import ttk
 s=Session();root=tk.Tk();root.title('购物研究助手');root.geometry('840x720');root.minsize(550,460)
 style=ttk.Style(root);style.configure('Main.TButton',font=('Microsoft YaHei UI',12,'bold'),padding=9)
 style.configure('Reply.TButton',font=('Microsoft YaHei UI',10),padding=5)
 frame=ttk.Frame(root,padding=16);frame.pack(fill='both',expand=True)
 ttk.Label(frame,text='购物研究助手',font=('Microsoft YaHei UI',20,'bold')).pack(anchor='w')
 ttk.Label(frame,text='说出需求，我会一步一步帮你研究。只研究，不下单。').pack(anchor='w',pady=(0,8))
 bottom=ttk.Frame(frame);bottom.pack(side='bottom',fill='x')
 question=ttk.Label(bottom,wraplength=750,font=('Microsoft YaHei UI',13,'bold'),justify='left');question.pack(fill='x',pady=(8,4))
 quick=ttk.Frame(bottom);quick.pack(fill='x')
 hint=ttk.Label(bottom,wraplength=750,foreground='#505f73');hint.pack(anchor='w',pady=(4,3))
 bar=ttk.Frame(bottom);bar.pack(fill='x')
 text=tk.StringVar();entry=ttk.Entry(bar,textvariable=text,font=('Microsoft YaHei UI',12));entry.pack(side='left',fill='x',expand=True,ipady=8)
 primary=ttk.Button(bar,style='Main.TButton',command=lambda:act_primary());primary.pack(side='right',padx=(7,0))
 extra=ttk.Frame(bottom);extra.pack(fill='x')
 source=ttk.Button(extra,text='查看理由与来源',command=lambda:open_details())
 end=ttk.Button(extra,text='结束研究',command=lambda:act('结束'))
 body=ttk.Frame(frame);body.pack(fill='both',expand=True)
 out=tk.Text(body,wrap='word',font=('Microsoft YaHei UI',11),padx=10,pady=10,state='disabled',relief='flat',background='#f5f7fa');out.pack(side='left',fill='both',expand=True)
 scroll=ttk.Scrollbar(body,command=out.yview);scroll.pack(side='right',fill='y');out.configure(yscrollcommand=scroll.set)
 popup=None;popup_version=None;controls=[];keyboard=False;max_primary=0;stale_closed=False
 def close_details():
  nonlocal popup,popup_version
  if popup is not None:
   try:popup.destroy()
   except tk.TclError:pass
  popup=None;popup_version=None
 def refresh():
  nonlocal max_primary,stale_closed
  v=s.view()
  if popup is not None and (v['version']!=popup_version or v['phase']!='result'):
   close_details();stale_closed=True
  out.configure(state='normal');out.delete('1.0','end');out.insert('end',s.summary());out.configure(state='disabled')
  question.configure(text=v['question'] or ('继续提问，或告诉我你想修改什么。' if v['phase']=='result' else '接下来：'+v['primary_action']))
  hint.configure(text=v['input_hint'])
  primary.configure(text=v['primary_action'])
  for child in quick.winfo_children():child.destroy()
  # Wrap context shortcuts into two columns; all are optional answers, not primary actions.
  for i,(label,answer) in enumerate(v['choices']):
   b=ttk.Button(quick,text=label,style='Reply.TButton',command=lambda a=answer:shortcut(a));b.grid(row=i//2,column=i%2,sticky='w',padx=(0,5),pady=2)
  source.pack_forget();end.pack_forget()
  if v['result']:source.pack(side='left',pady=(5,0))
  if v['active']:end.pack(side='right',pady=(5,0))
  max_primary=max(max_primary,int(bool(primary.winfo_manager())))
 def act(t):
  try:s.send(t)
  except (ValueError,TypeError) as exc:s.notice='暂时无法理解这条输入，请用一句明确的话回答。'
  text.set('');refresh();entry.focus_set()
 def act_primary():
  controls.append('primary')
  v=s.view();raw=text.get().strip()
  if raw:act(raw)
  elif v['phase']=='confirm':act('确认这些需求')
  elif v['phase']=='research':act('开始研究')
  else:entry.focus_set()
 def on_enter(event):
  nonlocal keyboard
  keyboard=True;controls.append('keyboard');act_primary();return 'break'
 entry.bind('<Return>',on_enter)
 def shortcut(t):
  controls.append('shortcut');act(t)
 def open_details():
  nonlocal popup,popup_version
  v=s.view()
  if not v['result']:return
  close_details();controls.append('details')
  popup=tk.Toplevel(root);popup.title('详细理由与来源');popup.geometry('700x580')
  popup_version=v['version']
  t=tk.Text(popup,wrap='word',font=('Microsoft YaHei UI',10));t.pack(side='left',fill='both',expand=True)
  sc=ttk.Scrollbar(popup,command=t.yview);sc.pack(side='right',fill='y');t.configure(yscrollcommand=sc.set);t.insert('1.0',s.sources());t.configure(state='disabled')
  popup.protocol('WM_DELETE_WINDOW',close_details)
 def resize(e):
  w=max(400,root.winfo_width()-45);question.configure(wraplength=w);hint.configure(wraplength=w)
 root.bind('<Configure>',resize)
 refresh();entry.focus_set()
 errors=[]
 if smoke:
  from PIL import ImageGrab
  dest=HERE/'evidence/window-smoke';dest.mkdir(parents=True,exist_ok=True)
  def capture(name):
   # Screenshot only our synthetic test window client rectangle.
   root.update_idletasks();root.update()
   x,y=root.winfo_rootx(),root.winfo_rooty()
   w,h=root.winfo_width(),root.winfo_height()
   ImageGrab.grab(bbox=(x,y,x+w,y+h)).save(dest/name)
  def journey():
   try:
    root.lift();root.focus_force();root.update()
    def send(t,key=False):
     text.set(t)
     if key:entry.focus_force();root.update();entry.event_generate('<Return>');root.update()
     else:primary.invoke();root.update()
    send('想买打印机给孩子打印作业',True);assert s.view()['phase']=='confirm'
    primary.invoke();root.update();assert s.view()['phase']=='ask'
    f=s.view()['field'];assert f in ('needs_color','requires_scan','requires_auto_duplex','wechat_required')
    b=next(x for x in quick.winfo_children() if '否' in x.cget('text'));b.invoke();root.update()
    assert s.view()['confirmed'][f] is False and s.view()['field']!=f
    capture('wide.png')
    send('预算1000元，每月0到50页，实际在河南使用');assert s.view()['phase']=='confirm'
    primary.invoke();root.update()
    send('关键条件还不确定，按已有条件先研究，接受未知');assert s.view()['facts'] and s.view()['result']
    send('耗材成本有什么依据？',True);assert s.view()['answer']
    source.invoke();root.update();assert popup is not None
    send('把预算改成500元');assert not s.view()['facts'] and not s.view()['result'] and popup is None and stale_closed
    end.invoke();root.update()
    root.geometry('600x510');root.update()
    send('想比较两份汽车保险',True);assert s.view()['route']=='unsupported'
    capture('compact.png')
    send('改成打印机');assert s.view()['route']=='supported'
    end.invoke();root.update();assert not s.view()['active']
    assert keyboard and max_primary==1 and 'shortcut' in controls and 'details' in controls
    report={'controls_invoked':True,'keyboard_send':keyboard,'supported_journey':True,'unsupported_journey':True,'stale_details_closed':stale_closed,'visible_primary_action_count_max':max_primary,'user_data_collected':False,'controls':controls,'synthetic_trace':s.transcript}
    (dest/'journeys.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('NATIVE_GUIDED_WINDOW_PASS',flush=True)
   except Exception as e:
    errors.append(repr(e));print('NATIVE_GUIDED_WINDOW_FAIL',repr(e),flush=True)
   finally:close_details();root.destroy()
  root.after(200,journey)
 root.mainloop()
 if errors:raise SystemExit(1)
if __name__=='__main__':gui('--smoke' in sys.argv)
