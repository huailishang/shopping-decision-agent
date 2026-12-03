"""Windows native single-input prototype. Ordinary sessions are not recorded."""
from pathlib import Path
import argparse,json,sys
from datetime import datetime,timezone
from uuid import uuid4
from e2e_session import Session,MODELS
H=Path(__file__).resolve().parent
def capture_client(root,path):
    # PrintWindow renders only this HWND's client area; never capture the desktop.
    import ctypes as c
    from ctypes import wintypes as w
    from PIL import Image
    u=c.windll.user32;g=c.windll.gdi32
    for fn,types,result in [(u.GetDC,[w.HWND],w.HDC),(u.ReleaseDC,[w.HWND,w.HDC],c.c_int),(u.PrintWindow,[w.HWND,w.HDC,w.UINT],w.BOOL),(g.CreateCompatibleDC,[w.HDC],w.HDC),(g.CreateCompatibleBitmap,[w.HDC,c.c_int,c.c_int],w.HBITMAP),(g.SelectObject,[w.HDC,w.HGDIOBJ],w.HGDIOBJ),(g.DeleteObject,[w.HGDIOBJ],w.BOOL),(g.DeleteDC,[w.HDC],w.BOOL),(g.GetDIBits,[w.HDC,w.HBITMAP,w.UINT,w.UINT,c.c_void_p,c.c_void_p,w.UINT],c.c_int)]:
        fn.argtypes=types;fn.restype=result
    root.update_idletasks();root.update()
    u.GetAncestor.argtypes=[w.HWND,w.UINT];u.GetAncestor.restype=w.HWND
    hwnd=u.GetAncestor(root.winfo_id(),2);width,height=root.winfo_width(),root.winfo_height()
    dc=u.GetDC(hwnd);mem=g.CreateCompatibleDC(dc);bmp=g.CreateCompatibleBitmap(dc,width,height);old=g.SelectObject(mem,bmp)
    try:
        if not u.PrintWindow(hwnd,mem,1):raise RuntimeError('client-only PrintWindow failed')
        g.SelectObject(mem,old)
        class Info(c.Structure):
            _fields_=[('size',w.DWORD),('width',w.LONG),('height',w.LONG),('planes',w.WORD),('bits',w.WORD),('compression',w.DWORD),('image_size',w.DWORD),('x',w.LONG),('y',w.LONG),('used',w.DWORD),('important',w.DWORD)]
        info=Info(c.sizeof(Info),width,-height,1,32,0,width*height*4,0,0,0,0)
        buf=c.create_string_buffer(width*height*4)
        if g.GetDIBits(mem,bmp,0,height,buf,c.byref(info),0)!=height:raise RuntimeError('incomplete client image')
        img=Image.frombuffer('RGB',(width,height),buf.raw,'raw','BGRX',0,1)
        if len(img.getcolors(256) or [])==1:raise RuntimeError('blank image; no desktop fallback')
        img.save(path)
    finally:
        g.SelectObject(mem,old);g.DeleteObject(bmp);g.DeleteDC(mem);u.ReleaseDC(hwnd,dc)
def gui(smoke=False,role='executor'):
    import tkinter as tk
    from tkinter import ttk
    from public_discovery import PublicDiscovery
    s=Session(None if smoke else PublicDiscovery(record=False))
    root=tk.Tk();root.title('购物决策助手');root.geometry('860x690');root.minsize(580,500)
    style=ttk.Style(root);style.configure('Main.TButton',font=('Microsoft YaHei UI',12,'bold'),padding=8)
    frame=ttk.Frame(root,padding=14);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='购物决策助手',font=('Microsoft YaHei UI',19,'bold')).pack(anchor='w')
    ttk.Label(frame,text='说出需求，我帮你选；只提供建议，不下单。').pack(anchor='w')
    bottom=ttk.Frame(frame);bottom.pack(side='bottom',fill='x')
    question=ttk.Label(bottom,font=('Microsoft YaHei UI',12,'bold'),wraplength=780,justify='left');question.pack(fill='x',pady=(8,4))
    bar=ttk.Frame(bottom);bar.pack(fill='x')
    val=tk.StringVar();entry=ttk.Entry(bar,textvariable=val,font=('Microsoft YaHei UI',12));entry.pack(side='left',fill='x',expand=True,ipady=7)
    send=ttk.Button(bar,style='Main.TButton',command=lambda:submit());send.pack(side='right',padx=(8,0))
    hint=ttk.Label(bottom,foreground='#52606d',wraplength=780);hint.pack(anchor='w',pady=(4,0))
    links=ttk.Frame(bottom);links.pack(fill='x')
    details=ttk.Button(links,text='详细研究与来源',command=lambda:open_details(False));history=ttk.Button(links,text='查看历史',command=lambda:open_details(True));history.pack(side='left')
    end=ttk.Button(links,text='结束',command=lambda:act('结束'));end.pack(side='right')
    stage=ttk.LabelFrame(frame,text='本轮需求',padding=8);stage.pack(fill='x',pady=(8,5))
    summary=ttk.Label(stage,justify='left',wraplength=790);summary.pack(fill='x')
    resultbox=ttk.LabelFrame(frame,text='综合购物方案',padding=8);resultbox.pack(fill='both',expand=True)
    status=ttk.Label(resultbox,font=('Microsoft YaHei UI',14,'bold'));status.pack(anchor='w')
    next_step=ttk.Label(resultbox,font=('Microsoft YaHei UI',11,'bold'),wraplength=770,justify='left');next_step.pack(fill='x',pady=(3,5))
    body=tk.Text(resultbox,wrap='word',font=('Microsoft YaHei UI',11),height=7,relief='flat',padx=5,pady=5,state='disabled',background='#f5f7fa')
    sb=ttk.Scrollbar(resultbox,command=body.yview);sb.pack(side='right',fill='y');body.pack(side='left',fill='both',expand=True);body.configure(yscrollcommand=sb.set)
    popup=None;popver=None;controls=[];keyboard=False;stale_closed=False
    def close_details():
        nonlocal popup,popver
        if popup is not None:popup.destroy()
        popup=None;popver=None
    def open_details(hist):
        nonlocal popup,popver
        v=s.view();close_details();controls.append('history' if hist else 'details')
        popup=tk.Toplevel(root);popver=v['version'];popup.title('历史（仅本次会话）' if hist else '详细研究与来源');popup.geometry('680x500')
        t=tk.Text(popup,wrap='word',font=('Microsoft YaHei UI',10));t.pack(fill='both',expand=True)
        if hist:
            content='\n\n'.join(str(r['input']) for r in s.transcript)
        else:content=v['result']+'\n\n'+ '\n'.join(x.get('product_url','') for x in v['decision']['candidates'])
        t.insert('1.0',content);t.configure(state='disabled');popup.protocol('WM_DELETE_WINDOW',close_details)
    def refresh():
        nonlocal stale_closed
        v=s.view();d=v['decision']
        if popup is not None and (popver!=v['version'] or not v['active']):close_details();stale_closed=True
        summary.configure(text=s.summary())
        question.configure(text=v['question'] or ('可以追问或修改需求。' if v['phase']=='result' else '请描述需求或继续回答。'))
        hint.configure(text=v['input_hint'] if v['phase']!='ask' else '直接回答，例如“不需要”“暂不确定”，或“接受未知，先研究”。')
        send.configure(text=v['primary_action'])
        details.pack_forget()
        if v['result']:details.pack(side='left',padx=6)
        title={'none':'尚未形成方案','conditional':'未形成购买推荐','blocked':'暂不能推荐','verified_recommendation':'已核验候选（不代表下单授权）'}[d['status']]
        status.configure(text=title)
        next_step.configure(text=('下一步：'+d['next_actions'][0]) if d['next_actions'] else '')
        lines=[]
        if d['preferred']:lines.append('首选：'+MODELS[d['preferred']]+'；备选：'+(MODELS[d['alternative']] if d['alternative'] else '暂无'))
        for x in d['candidates']:
            word={'verified':'已核验','excluded':'排除','needs_verification':'待核实'}[x['status']]
            lines.append(MODELS[x['model_id']]+' · '+word)
            if x.get('quote'):lines.append('到手价：%.2f 元；有效至 %s'%(x['quote_gate']['delivered_total_minor']/100,x['quote']['valid_until']))
            lines.extend(x['reasons'][:3])
        lines.extend(d['next_actions'][1:])
        if not lines:lines=['需求确认后在这里显示型号取舍、商品核验和下一步。']
        body.configure(state='normal');body.delete('1.0','end');body.insert('end','\n'.join(lines));body.configure(state='disabled')
    def act(t):
        s.send(t);val.set('');refresh();entry.focus_set()
    def submit():
        controls.append('send');raw=val.get().strip();v=s.view()
        if raw:act(raw)
        elif v['phase']=='confirm':act('确认这些需求')
        elif v['phase']=='research':act('开始研究')
        else:entry.focus_set()
    def enter(event):
        nonlocal keyboard
        keyboard=True;controls.append('keyboard');submit();return 'break'
    entry.bind('<Return>',enter)
    def resize(e):
        width=max(380,root.winfo_width()-50)
        for x in (question,hint,summary,next_step):x.configure(wraplength=width)
    root.bind('<Configure>',resize);refresh();entry.focus_set()
    def expire():
        if s.researched:refresh()
        root.after(1000,expire)
    root.after(1000,expire)
    errors=[]
    if smoke:
        dest=H/'evidence/gui'/role/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'-'+uuid4().hex[:8])
        dest.mkdir(parents=True)
        def journey():
            try:
                root.lift();root.focus_force();root.update()
                def type_send(t,key=False):
                    val.set(t)
                    if key:entry.focus_force();root.update();entry.event_generate('<Return>')
                    else:send.invoke()
                    root.update()
                type_send('想买家用打印机，给孩子打印作业，只需黑白，每月0到50页，实际在河南使用，预算1000元。',True)
                assert s.view()['phase']=='confirm'
                send.invoke();root.update()
                type_send('接受未知，先研究')
                assert s.view()['decision']['candidates'] and '未形成购买推荐' in status.cget('text')
                assert body.winfo_ismapped() and entry.winfo_ismapped() and status.winfo_ismapped()
                capture_client(root,dest/'wide.png')
                root.geometry('600x520');root.update()
                assert body.winfo_height()>20 and status.winfo_ismapped() and entry.winfo_ismapped() and next_step.winfo_ismapped() and '下一步' in next_step.cget('text')
                capture_client(root,dest/'compact.png')
                details.invoke();root.update();assert popup is not None
                type_send('把预算改成500元');assert not s.view()['decision']['candidates'] and popup is None and stale_closed
                end.invoke();root.update();assert not s.view()['active']
                assert keyboard and 'details' in controls
                (dest/'journeys.json').write_text(json.dumps({'real_controls':True,'keyboard':keyboard,'target_client_only':True,'result_visible':True,'no_real_user_recording':True,'controls':controls,'synthetic_trace':s.transcript,'stale_closed':stale_closed},ensure_ascii=False,indent=2),encoding='utf8')
                print('NATIVE_E2E_GUI',dest.relative_to(H),flush=True)
            except Exception as e:
                errors.append(repr(e));(dest/'failure.json').write_text(json.dumps({'error':repr(e),'controls':controls,'synthetic_trace':s.transcript},ensure_ascii=False),encoding='utf8')
                failed=H/'evidence/gui-failures'/role/dest.name;failed.parent.mkdir(parents=True,exist_ok=True);dest.rename(failed)
                print('NATIVE_E2E_GUI_FAIL',repr(e),flush=True)
            finally:close_details();root.destroy()
        root.after(200,journey)
    root.mainloop()
    return 1 if errors else 0
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true');p.add_argument('--role',choices=['executor','evaluator'],default='executor');a=p.parse_args();sys.exit(gui(a.smoke,a.role))
