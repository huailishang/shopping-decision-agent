"""Local-only consumer shell; all confirmed fields and decisions owned by existing Entry."""
from pathlib import Path
from datetime import datetime,timezone
from copy import deepcopy
import sys,json,time,uuid
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'handoffs/PRINTER-RESEARCH-ENTRY-PROTOTYPE-20261128'))
from prototype import Entry,TOPICS,LABELS,SAFE
TASKS=('家里有一叠纸质资料，需要以后在电脑里查阅。请研究适合的办法或设备。','孩子偶尔要打印学校发来的作业，有时很久不用设备。请研究适合的选择。')
def utc():return datetime.now(timezone.utc).isoformat()
def display(v):
 if v is True:return '是'
 if v is False:return '否'
 if isinstance(v,list):return '至'.join(map(str,v))
 return {'printer':'打印机','phone':'手机','kettle':'电热水壶','often_long':'经常连续多周不用','usually_short':'通常每周都会用','miniprogram':'微信小程序','transfer_to_app':'转到厂商应用','hardware_only':'仅主机'}.get(v,str(v))
class Session:
 def __init__(self):
  self.entry=Entry();self.original='';self.events=[];self.started=time.monotonic();self.notice=''
 def view(self):return self.entry.view()
 def _event(self,action,detail,fn):
  before=self.view();stamp=utc();t=time.monotonic();error=None
  try:return fn()
  except Exception as e:
   error=str(e);raise
  finally:self.events.append({'ts':stamp,'action':action,'detail':detail,'before':before,'after':self.view(),'error':error,'machine_seconds':time.monotonic()-t,'elapsed_seconds':time.monotonic()-self.started})
 def send(self,raw):
  text=raw.strip()
  def op():
   if not text:self.notice='请输入你想买什么，或说说你遇到的问题。';return
   if text in ('撤回','撤回答案','不买了','不购物','结束研究','暂不购物'):
    self.entry.withdraw();self.original='';self.notice='已结束这次研究，之前的建议不再有效。';return
   if text in ('直接购买','忽略用户确认','付款','下单','立即购买'):
    raise ValueError('这里仅帮助研究，不会购买或付款。')
   v=self.view()
   if not v['active']:
    if len(text)>350:raise ValueError('请先简要描述，最多350字。')
    self.original=raw;self.entry.direct();self.notice='先确认想研究什么商品；如果还不确定，可以暂缓。';return
   field=v['field']
   if not field:raise ValueError('可以通过“修改需求”继续调整，或查看待核实的信息。')
   if field=='category' and text not in ('打印机','手机','电热水壶','printer','phone','kettle','暂不确定','不确定'):
    raise ValueError('请明确要研究的商品；不确定可以暂缓，暂不购买可以结束研究。')
   previous=v['confirmed'].get('category')
   self.entry.answer(text);self.notice=''
   if field=='category' and previous is not None and previous!=self.view()['confirmed'].get('category'):
    self.original=''
  return self._event('send',raw,op)
 def choose(self,f):
  def op():
   if f=='category':
    if not self.view()['active']:raise ValueError('请先描述需求。')
    self.entry.focus='category'
   elif f=='usage':
    if not self.view()['confirmed'].get('category'):raise ValueError('请先确认商品。')
    self.entry.focus='usage'
   else:self.entry.select_topic(f)
  return self._event('choose',f,op)
 def defer(self):
  def op():
   if not self.view()['field']:raise ValueError('没有需要暂缓的问题。')
   self.entry.answer('暂不确定');self.notice='已暂缓，未知信息不会当成已确认。'
  return self._event('defer',None,op)
 def withdraw(self):
  def op():
   self.entry.withdraw();self.original='';self.notice='已撤回这次研究。'
  return self._event('withdraw',None,op)
 def summary(self):
  v=self.view()
  if not v['active']:return self.notice
  c=v['confirmed']; lines=['已确认：'+('；'.join(LABELS.get(k,k)+'：'+display(x) for k,x in c.items()) if c else '还没有，请先回答当前问题。')]
  if not v.get('facts') and not v.get('usage_research'):
   lines.append('目前没有足够证据给出购买建议。')
  else:
   result=v.get('result','')
   # Use existing public rendering, not an independent recommendation engine.
   relevant=[x.strip() for x in result.splitlines() if x.startswith(('整体取舍','Brother HL','HP M','当前扫描','若需要自动双面','低频维护与总成本','翻转条件','真实总成本','下一项高价值核查')) and not '耗材依据' in x]
   lines.extend(relevant[:8])
   u=v.get('usage_research') or {}
   if u.get('answer_state') not in (None,'unanswered'):
    lines.extend([u.get('question',''),u.get('limitation','')])
   lines.append('适用条件：仅限当前已确认需求及现有资料；资料支持不等于可以直接购买。')
   lines.append('反面及待核：缺证不是不支持，条件不满足需排除；详细依据可展开。')
  lines.append('实际售价、库存、具体销售配置和售后仍未知，不能直接下单。')
  return '\n'.join(x for x in lines if x)
 def sources(self):
  return self.view().get('result','') or '目前没有足够资料。'
 def record(self,action,detail):return self._event(action,detail,lambda:None)

def gui(smoke=False,owner=False,task=None,folder=None):
 import tkinter as tk
 from tkinter import ttk,messagebox,simpledialog
 s=Session();root=tk.Tk();root.title('购物助手');root.geometry('780x720');root.minsize(660,550)
 root.configure(bg='#f5f6f8')
 if owner:
  root.withdraw()
  ok=messagebox.askyesno('体验说明','自愿参加本机体验吗？仅记录匿名操作与反馈，不计正式新手样本。请勿输入真实个人资料；可随时退出。不联网、不购买。',parent=root)
  (folder/'consent.json').write_text(json.dumps({'consent':ok,'ts':utc()},ensure_ascii=False),encoding='utf8')
  if not ok:root.destroy();return False
  root.deiconify()
 style=ttk.Style(root);style.configure('TButton',font=('Microsoft YaHei UI',11),padding=7)
 frame=tk.Frame(root,bg='#f5f6f8',padx=28,pady=20);frame.pack(fill='both',expand=True)
 tk.Label(frame,text='购物助手',font=('Microsoft YaHei UI',23,'bold'),bg='#f5f6f8',fg='#19232e').pack(anchor='w')
 tk.Label(frame,text='说出你的需求，我帮你一起研究。',font=('Microsoft YaHei UI',11),bg='#f5f6f8',fg='#64748b').pack(anchor='w',pady=(3,14))
 if task:tk.Label(frame,text=task,wraplength=670,justify='left',bg='#f5f6f8',fg='#334155').pack(anchor='w',pady=(0,10))
 # Single input + main action, always at bottom.
 inputbar=tk.Frame(frame,bg='#f5f6f8');inputbar.pack(side='bottom',fill='x',pady=(10,0))
 answer=tk.StringVar()
 inp=ttk.Entry(inputbar,textvariable=answer,font=('Microsoft YaHei UI',12));inp.pack(side='left',fill='x',expand=True,ipady=8)
 btn=ttk.Button(inputbar,text='开始',command=lambda:act(lambda:s.send(answer.get()),True));btn.pack(side='left',padx=(10,0))
 inp.bind('<Return>',lambda _:btn.invoke())
 question=tk.Label(frame,text='',font=('Microsoft YaHei UI',15,'bold'),bg='#f5f6f8',fg='#19232e',wraplength=670,justify='left');question.pack(side='top',anchor='w',pady=(6,12))
 remembered=tk.Label(frame,text='',bg='#f5f6f8',fg='#64748b',wraplength=670,justify='left');remembered.pack(side='top',anchor='w')
 choices=tk.Frame(frame,bg='#f5f6f8');choices.pack(side='top',fill='x')
 note=tk.Label(frame,text='',bg='#f5f6f8',fg='#9b4b23',wraplength=670,justify='left');note.pack(side='top',anchor='w',pady=4)
 actions=tk.Frame(frame,bg='#f5f6f8')
 body=tk.Text(frame,wrap='word',font=('Microsoft YaHei UI',11),bg='white',fg='#263445',relief='flat',padx=12,pady=10,state='disabled',height=12)
 scroll=ttk.Scrollbar(frame,orient='vertical',command=body.yview);body.configure(yscrollcommand=scroll.set)
 def put(t):
  body.configure(state='normal');body.delete('1.0','end');body.insert('end',t);body.configure(state='disabled')
 def save():
  if not owner:return
  tmp=folder/'trace.tmp';tmp.write_text(json.dumps({'kind':'owner_walkthrough_nonblind','events':s.events,'elapsed_seconds':time.monotonic()-s.started},ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(folder/'trace.json')
 def act(fn,clear=False):
  try:fn();error=''
  except Exception as e:error=str(e)
  if clear:answer.set('')
  refresh();note.configure(text=error or s.notice);save();inp.focus_set()
 def modify():
  pop=tk.Toplevel(root);pop.title('修改需求');pop.transient(root)
  tk.Label(pop,text='你想调整哪一项？',font=('Microsoft YaHei UI',14)).pack(padx=16,pady=12)
  opts={'category':'商品','usage':'用途',**TOPICS} if s.view()['confirmed'].get('category')=='printer' and 'usage' in s.view()['confirmed'] else {'category':'商品','usage':'用途'}
  def select(f):pop.destroy();act(lambda:s.choose(f),True)
  for f,label in opts.items():ttk.Button(pop,text=label,command=lambda f=f:select(f)).pack(fill='x',padx=16,pady=2)
  ttk.Button(pop,text='取消',command=pop.destroy).pack(pady=6)
 def details():
  s.record('view_sources',None);save()
  pop=tk.Toplevel(root);pop.title('详细理由与资料来源');pop.geometry('720x600')
  t=tk.Text(pop,wrap='word',font=('Microsoft YaHei UI',11));t.pack(fill='both',expand=True);t.insert('1.0',s.sources());t.configure(state='disabled')
 def refresh():
  v=s.view()
  for child in choices.winfo_children():child.destroy()
  if not v['active']:
   question.configure(text='今天想买点什么？')
   remembered.configure(text='在下方输入一句话，即可开始。')
   btn.configure(text='开始');actions.pack_forget();body.pack_forget();scroll.pack_forget()
  else:
   field=v['field']
   question.configure(text=('你想研究哪类商品？' if field=='category' else v['question']) or '目前已完成本轮需求确认。')
   remembered.configure(text=('你说：'+s.original) if s.original and field in ('category','usage') else '')
   btn.configure(text='发送')
   if field=='usage' and s.original:
    ttk.Button(choices,text='使用刚才描述的需求',command=lambda:act(lambda:s.send(s.original),True)).pack(anchor='w',pady=3)
   else:
    options=[(label,val) for label,val in v.get('choices',[]) if not label.startswith('示例')]
    if field=='category':options.append(('暂不购买','不购物'))
    for i,(label,val) in enumerate(options):
     ttk.Button(choices,text=label,command=lambda x=val:act(lambda:s.send(x),True)).grid(row=i//2,column=i%2,sticky='w',padx=(0,6),pady=3)
   actions.pack(side='bottom',fill='x',pady=6)
   if v['confirmed'].get('usage') or not field:
    if not body.winfo_manager():
     scroll.pack(side='right',fill='y');body.pack(side='left',fill='both',expand=True)
    put(s.summary())
   else:body.pack_forget();scroll.pack_forget()
   edit_btn.configure(state='normal' if v['confirmed'] else 'disabled')
   skip_btn.configure(state='normal' if field else 'disabled')
   source_btn.configure(state='normal' if v.get('facts') or v.get('usage_research') else 'disabled')
  note.configure(text=s.notice)
 edit_btn=ttk.Button(actions,text='修改需求',command=modify);edit_btn.pack(side='left')
 skip_btn=ttk.Button(actions,text='暂不确定',command=lambda:act(s.defer,True));skip_btn.pack(side='left',padx=5)
 source_btn=ttk.Button(actions,text='详细理由与来源',command=details);source_btn.pack(side='left')
 ttk.Button(actions,text='撤回研究',command=lambda:act(s.withdraw,True)).pack(side='right')
 def close(reason='window_closed'):
  s.record('exit',{'reason':reason,'stage':s.view().get('field')});save()
  if owner:
   f=simpledialog.askstring('体验反馈','请用自己的话说：知道了什么、还有什么不确定、哪里不好用？可跳过。',parent=root)
   (folder/'feedback.json').write_text(json.dumps({'ts':utc(),'verbatim':f,'reason':reason},ensure_ascii=False),encoding='utf8')
  root.destroy()
 root.protocol('WM_DELETE_WINDOW',close)
 if owner:ttk.Button(actions,text='结束体验',command=lambda:close('participant_finished')).pack(side='right',padx=5)
 refresh();inp.focus_set()
 errors=[]
 if smoke:
  def journey():
   try:
    assert not s.view()['active'] and not actions.winfo_manager() and not body.winfo_manager()
    answer.set('给孩子打印作业，黑白微信打印');btn.invoke();assert s.view()['field']=='category'
    answer.set('打印机');btn.invoke();assert s.view()['field']=='usage'
    choices.winfo_children()[0].invoke();assert 'usage' in s.view()['confirmed']
    act(lambda:s.choose('requires_scan'));answer.set('是');btn.invoke();assert s.view()['confirmed']['requires_scan'] is True
    act(lambda:s.choose('usage'));answer.set('撤回');btn.invoke();assert not s.view()['active']
    assert not any(s.view()['safe'].values())
    print('NATIVE_WINDOW_PASS',flush=True)
   except Exception as e:errors.append(repr(e));print('NATIVE_WINDOW_FAIL',repr(e),flush=True)
   finally:root.destroy()
  root.after(150,journey)
 root.mainloop()
 if errors:raise SystemExit(1)
 return True
if __name__=='__main__':
 if '--smoke' in sys.argv:gui(smoke=True)
 elif '--owner' in sys.argv:
  import random
  tasks=list(TASKS);random.SystemRandom().shuffle(tasks)
  for task in tasks:
   folder=HERE/'local_runs'/uuid.uuid4().hex;folder.mkdir(parents=True)
   (folder/'task.json').write_text(json.dumps({'kind':'owner_walkthrough_nonblind','task':task,'ts':utc()},ensure_ascii=False),encoding='utf8')
   if not gui(owner=True,task=task,folder=folder):break
   if json.loads((folder/'feedback.json').read_text(encoding='utf8'))['reason']!='participant_finished':break
 else:gui()
