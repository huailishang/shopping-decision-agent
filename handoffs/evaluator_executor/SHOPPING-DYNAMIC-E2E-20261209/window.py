"""Blank interactive integration candidate; offline only, no network or user logs."""
import argparse, tkinter as tk, json, sys, time
from tkinter import ttk
from copy import deepcopy
from threading import Thread,Event
from queue import SimpleQueue,Empty
from model_session import ModelUnified
from turn_dispatch import TurnDispatch
from search_binding import prepare, is_current, retire
from dynamic_discovery import research_priority, describe_research_task
from guided_session import NAMES, display
LABEL={**NAMES,'delivery_region':'收货地','budget_scope':'预算口径','wechat_workflow':'微信方式','accepts_initial_setup':'首次设置'}
def name(k):return LABEL.get(k,k)
def gui(smoke=False,replay=None,provider=None,dispatch_smoke=False,expected_source='synthetic_fixture',search_permissions=None,session_task=None,offline_scan=None,research_consumer=None,detail_consumer=None):
    u=ModelUnified();u.query_mode='category_discovery'
    if replay is not None:u.task=replay["request"]["task_id"]
    if session_task is not None:u.task=session_task
    replay_used=False
    search_envelope=None
    search_result=None
    search_inflight=None
    search_cancel=None
    search_results=SimpleQueue()
    dispatch=TurnDispatch(u,provider)
    root=tk.Tk();root.title('购物决策助手｜统一入口候选（离线）');root.geometry('960x720')
    frame=ttk.Frame(root,padding=12);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='购物决策助手',font=('Microsoft YaHei UI',18,'bold')).pack(anchor='w')
    stage=ttk.Label(frame,wraplength=900);stage.pack(fill='x',pady=5)
    bottom=ttk.Frame(frame);bottom.pack(side='bottom',fill='x')
    question=ttk.Label(bottom,wraplength=900,font=('Microsoft YaHei UI',12,'bold'));question.pack(fill='x')
    why=ttk.Label(bottom,wraplength=900);why.pack(fill='x')
    choices=ttk.Frame(bottom);choices.pack(fill='x',pady=4)
    val=tk.StringVar();bar=ttk.Frame(bottom);bar.pack(fill='x')
    entry=ttk.Entry(bar,textvariable=val);entry.pack(side='left',fill='x',expand=True,ipady=5)
    send=ttk.Button(bar,text='发送',command=lambda:submit());send.pack(side='left')
    ttk.Button(bar,text='撤回',command=lambda:act('结束')).pack(side='left')
    panes=ttk.Panedwindow(frame,orient='horizontal');panes.pack(fill='both',expand=True)
    def panel(title):
        f=ttk.LabelFrame(panes,text=title,padding=6);panes.add(f,weight=1)
        t=tk.Text(f,wrap='word',width=36,state='disabled',font=('Microsoft YaHei UI',10))
        sc=ttk.Scrollbar(f,command=t.yview);sc.pack(side='right',fill='y');t.pack(fill='both',expand=True);t.configure(yscrollcommand=sc.set);return t
    req=panel('当前需求');out=panel('当前研究与搜索状态')
    def put(w,text):
        w.configure(state='normal');w.delete('1.0','end');w.insert('1.0',text);w.configure(state='disabled')
    def poll_model():
        result=dispatch.poll()
        if result is None:
            if dispatch.worker is not None:root.after(50,poll_model)
            return
        send.configure(state='normal');entry.configure(state='normal')
        render();entry.focus_set()
    def act(raw):
        nonlocal replay_used,search_envelope,search_result
        if dispatch.pending is not None:
            if raw not in ('结束','撤回'):return
            dispatch.cancel();send.configure(state='normal');entry.configure(state='normal')
        elif dispatch.start(raw):
            if search_cancel is not None:search_cancel.set()
            retire(u);search_envelope=None;search_result=None
            # Suspend all visible previous research/results during interpretation.
            put(out,'需求正在重新理解；旧搜索与建议暂停。')
            val.set('');send.configure(state='disabled');entry.configure(state='disabled')
            for w in choices.winfo_children():w.configure(state='disabled')
            stage.configure(text='正在获取模型建议；实际来源以调用回执为准。可撤回，本轮不查商品。')
            root.after(50,poll_model);return
        if replay is not None and not replay_used and not u.raw and not u.s.active and raw==replay['request']['text']:
            replay_used=True
            status=u.offer(replay['request'],replay['reply'],source='native_dsh_replay')
            if status!='pending_confirmation':
                u.submit(raw);u.notice='历史模型回复未通过校验，已显式回退本地规则。'
        else:u.submit(raw)
        val.set('');render();entry.focus_set()
    def submit():
        if val.get().strip():act(val.get())
    def choose(q,o):
        if dispatch.pending is not None or q!=u.question:return
        option=next((x for x in q['options'] if x['id']==o),None)
        if provider is not None and option and o!='unknown' and q.get('source')=='model_replay_validated':
            act(option['label']);return
        u.choose(q,o);render();entry.focus_set()
    def research(q):
        if dispatch.pending is not None:return
        u.notice=u.research(q);render()
    def begin_search():
        nonlocal search_inflight,search_result,search_cancel
        if (search_permissions is None and offline_scan is None) or search_inflight is not None or dispatch.pending is not None or not is_current(u,search_envelope):
            return
        from live_search import execute
        snapshot=deepcopy(u);envelope=deepcopy(search_envelope)
        search_inflight=envelope['query_id'];search_result=None
        search_cancel=Event();cancel=search_cancel
        def work():
            try:
                if offline_scan is not None:
                    result=offline_scan(snapshot,envelope)
                    if (result.get('actual_queries')!=0 or result.get('source_attested') is not False
                            or result.get('recommendation_allowed') is not False):
                        raise ValueError('offline_scan_must_not_promote')
                    result['status']='OFFLINE_FIXTURE_ONLY'
                else:
                    result=execute(snapshot,envelope,cancelled=cancel.is_set,**search_permissions)
                if research_consumer is not None and not cancel.is_set() and result.get('status') in ('OFFLINE_FIXTURE_ONLY','LIVE_SCAN_WITNESSED'):
                    result['transient_leads']=research_consumer(snapshot,envelope,result.get('transient_leads',[]))
                # Explicitly injected candidate observer; default production route is unchanged.
                if detail_consumer is not None and not cancel.is_set() and result.get('status')=='OFFLINE_FIXTURE_ONLY':
                    result['transient_leads']=detail_consumer(snapshot,envelope,result.get('transient_leads',[]))
            except Exception as exc:
                result={'status':'LIVE_OUTCOME_UNKNOWN','error_type':type(exc).__name__}
            search_results.put((envelope,result))
        Thread(target=work,daemon=True).start()
        render();root.after(50,poll_search)
    def poll_search():
        nonlocal search_inflight,search_result,search_cancel
        try:envelope,result=search_results.get_nowait()
        except Empty:
            root.after(50,poll_search);return
        search_inflight=None;search_cancel=None
        if is_current(u,envelope) and search_envelope and envelope['query_id']==search_envelope['query_id']:
            search_result=result
        if dispatch.pending is None:render()
    def preview(lead):
        if not is_current(u,search_envelope) or lead.get('query_id')!=search_envelope['query_id'] or lead.get('revision')!=u.s.version:
            return
        review=lead.get('constraint_review',{})
        hard=review.get('hard_conditions',{})
        lines='\n'.join(name(k)+'：待核' for k in hard)
        hint=review.get('model_comparison_hint')
        if hint:
            lines+='\n厂商资料型号线索（不证明同一商品）：'+hint['model_id']
            for k,label in (('required_met','历史资料符合'),('required_failed','资料冲突待核'),('required_unknown','资料未知')):
                lines+='\n'+label+'：'+('、'.join(hint[k]) or '无')
            if hint.get('detail_stale'):lines+='\n型号详情已过期，不能据此判断当前商品。'
        task=review.get('research_task',{})
        if task:
            lines+='\n下一步：'+describe_research_task(task)
            if task.get('model_clues'):lines+='\n型号线索：'+'、'.join(task['model_clues'])
            if task.get('research_topics'):lines+='\n待研究：'+'、'.join(task['research_topics'])
        candidate=review.get('candidate_research')
        if candidate:
            lines+='\n新增型号研究候选（待审、非同SKU证明）：'+candidate['model_id']
            lines+='\n资料符合：'+('、'.join(candidate['required_met']) or '无')
            lines+='\n资料未知：'+('、'.join(candidate['required_unknown']) or '无')
            lines+='\n资料冲突：'+('、'.join(candidate['required_failed']) or '无')
            lines+='\n厂商来源：'+candidate['source_url']
        sale=review.get('synthetic_sale_candidate')
        if sale:
            lines+='\n合成销售详情回放（非真实访问或价格）：'+sale['display']
        quote=review.get('quote_assessment',{})
        if quote.get('within_budget') is None:lines+='\n真实到手价及预算匹配未核实。'
        put(out,'待核项目（未访问、非推荐）\n'+str(lead.get('title'))+'\n'+lines+'\n需另核原生SKU、配置、硬条件、地区总价及库存；当前无详情访问授权。')
    def render():
        nonlocal search_envelope,search_result
        v=u.s.view();q=u.suggestion()
        if not is_current(u,search_envelope):
            if search_cancel is not None:search_cancel.set()
            search_envelope=prepare(u)
            search_result=None
        label='已验证历史真实模型回复回放（本轮不发模型请求）' if u.route_status=='native_dsh_replay' else '离线规则模式（当前未开启真人模型请求）'
        if u.route_status=='synthetic_fixture':label='本地模型接缝试验（非真实推理）'
        if u.route_status=='native_dsh_loopback':label='DSH 原生回环接线试验（固定模拟回复，非真实推理）'
        if u.route_status=='native_dsh_live':label='本次 DSH 真实推理（已核本地调用回执，仅获准合成测试）'
        search_status='商品搜索未执行'
        if search_inflight is not None:search_status='商品搜索处理中；改需求将使结果失效'
        elif search_result is not None:search_status='商品搜索：'+str(search_result.get('status'))
        stage.configure(text=label+'｜'+search_status+'\n'+u.notice)
        lines=['已确认']+[name(k)+'：'+display(x) for k,x in v['confirmed'].items()]
        lines+=['','待确认']+[name(k)+'：'+display(x['value']) for k,x in v['proposed'].items()]
        lines += ['待核：'+name(k) for k in v['unknown_fields']]+['冲突：'+name(k) for k in v['conflict_fields']]
        lines += ['原话待确认：'+r['source'] for r in u.pending if r['status']=='pending_confirmation']
        lines += ['模型待核：'+name(r['field'])+'：'+r['quote'] for r in u.model_pending if r.get('status')!='superseded']
        put(req,'\n'.join(lines))
        for w in choices.winfo_children():w.destroy()
        if not v['active']:
            question.configure(text='请描述你的购物需求（从空白开始）。' if not u.withdrawn else '研究已撤回；明确重新选择才可开始。')
        elif v['phase']=='result':
            question.configure(text='可补充或修改需求；旧研究结果会失效。')
            if search_envelope and search_inflight is None and search_result is None:
                if offline_scan is not None or search_permissions is not None:
                    ttk.Button(choices,text='离线模拟搜索' if offline_scan is not None else '搜索本次需求的商品',command=begin_search).pack(side='left')
                else:
                    ttk.Label(choices,text='真实商品搜索未授权；当前只能研究。').pack(side='left')
            if search_result and search_result.get('status') in ('OFFLINE_FIXTURE_ONLY','LIVE_SCAN_WITNESSED'):
                for lead in search_result.get('transient_leads',[])[:5]:
                    if lead.get('native_detail_route'):
                        ttk.Button(choices,text='查看待核项目（不访问）',command=lambda x=deepcopy(lead):preview(x)).pack(side='left')
        elif q['action']=='confirm_batch':
            question.configure(text='请一次确认：'+'；'.join(name(k)+'：'+display(r['value']) for k,r in q['candidates'].items()))
            ttk.Button(choices,text='确认多项需求',command=lambda:act('确认多项需求')).pack(side='left')
            ttk.Button(choices,text='重新回答',command=lambda:act('重新回答')).pack(side='left')
        elif q['action']=='confirm_semantic':
            candidate=q['candidate']
            question.configure(text='模型理解为：'+name(candidate['field'])+'：'+display(candidate['value'])+'。是否正确？')
            ttk.Button(choices,text='确认模型理解',command=lambda:act('确认模型理解')).pack(side='left')
            ttk.Button(choices,text='重新回答',command=lambda:act('重新回答')).pack(side='left')
        elif q['action']=='ask':
            question.configure(text=q['question']+('（请明确是否必须在家彩印）' if q.get('source')=='model_replay_validated' and q.get('dimension')=='needs_color' else ''))
            for o in q['options']:ttk.Button(choices,text=o['label'],command=lambda o=o,q=q:choose(q,o['id'])).pack(side='left')
        elif q['action']=='research':
            question.configure(text='必要研究条件已齐，可先研究；其余条件仍待核。')
            ttk.Button(choices,text='开始专业研究',command=lambda q=q:research(q)).pack(side='left')
        elif q.get('reason')=='confirm_shopping_brief':
            question.configure(text='请核对当前需求草稿。')
            ttk.Button(choices,text='确认这些需求',command=lambda:act('确认这些需求')).pack(side='left')
        else:question.configure(text='暂缓：'+q.get('reason','需要补充'))
        why.configure(text=q.get('why',''))
        p=u.plan()
        if p:
            rows=v['decision']['research']
            research_lines='\n'.join(r['id']+' '+r['status']+'：'+r['why'] for r in p.get('research_dimensions',[]) if r['status'] in ('active','clarify_workflow','unknown'))
            binding_label='当次查询已生成，等待来源许可及免费额度核验' if search_envelope else '查询计划暂未满足交接条件'
            if search_result is not None:
                binding_label='本次来源状态：'+str(search_result.get('status'))+'；调用次数：'+str(search_result.get('actual_queries','未知'))+'；审查条数：'+str(search_result.get('inspected_count',0))+'；待核线索：'+str(search_result.get('unverified_lead_count',0))
            elif search_inflight is not None:binding_label='本次查询处理中，尚无可核结果'
            if search_result and search_result.get('status') in ('LIVE_SCAN_WITNESSED','OFFLINE_FIXTURE_ONLY'):
                leads=search_result.get('transient_leads',[])
                if leads:
                    ordered=sorted(leads,key=lambda x:research_priority(x.get('constraint_review',{}).get('research_task',{})))
                    binding_label+='\n结论：暂不能推荐；以下是研究核验顺序，不是购买排名。'
                    binding_label+=('\n合成测试线索（非真实商品）：\n' if search_result.get('status')=='OFFLINE_FIXTURE_ONLY' else '\n本次实际检索待核线索（不是推荐）：\n')+'\n'.join(str(x['title'])+'｜'+describe_research_task(x.get('constraint_review',{}).get('research_task',{})) for x in ordered)
                else:binding_label+='\n本次无合格检索线索；不使用旧商品填充。'

            put(out,'已有专业资料支持的型号（非在售商品）\n'+'\n'.join(r['model_id']+'：'+r['status'] for r in rows)+'\n\n本次需求驱动的专业判断\n'+research_lines+'\n\n本次搜索计划\n'+p['query']+'\n预算/收货条件待核：'+('、'.join(name(k) for k in p['missing_sale_fields']) or '无显式缺项')+'\n\n'+binding_label+'。仅报告搜索状态和线索；未核验商品不推荐、不下单。')
        else:put(out,'暂无有效搜索计划或购买推荐。')
    def close():
        if search_cancel is not None:search_cancel.set()
        dispatch.close();root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    entry.bind('<Return>',lambda _:submit())
    render();entry.focus_set();root.update()
    if smoke:
        try:
            assert not u.s.active and not u.s.view()['confirmed']
            if dispatch_smoke:
                def drain():
                    deadline=time.monotonic()+60
                    while dispatch.worker is not None and time.monotonic()<deadline:
                        root.update();time.sleep(.02)
                    assert dispatch.worker is None,'dispatch timeout'
                act('想买打印机，预算一千块以内。')
                assert dispatch.pending is not None
                drain()
                assert u.route_status==expected_source and u.s.view()['proposed']['budget_max_cny']['value']==1000
                act('确认这些需求');q=u.question
                option=next(o for o in q['options'] if o.get('value') is False)
                choose(q,option['id']);assert dispatch.pending is not None
                drain()
                assert u.s.view()['confirmed']['needs_color'] is False
                assert u.question['dimension']=='device_deployment_region' and u.question['source']=='model_replay_validated'
                assert u.route_status==expected_source
                if offline_scan is not None:
                    act('河南');drain()
                    assert u.s.view()['confirmed']['device_deployment_region']=='河南'
                    act('每月20页');drain()
                    assert u.s.view()['confirmed']['monthly_pages_range']==[20,20]
                    q=u.question
                    assert q and q['action']=='research',q
                    research(q)
                    assert is_current(u,search_envelope)
                    search_button=next(w for w in choices.winfo_children() if w.cget('text')=='离线模拟搜索')
                    search_button.invoke()
                    deadline=time.monotonic()+60
                    while search_inflight is not None and time.monotonic()<deadline:
                        root.update();time.sleep(.02)
                    assert search_inflight is None and search_result['status']=='OFFLINE_FIXTURE_ONLY'
                    assert search_result['actual_queries']==0 and not search_result['recommendation_allowed']
                    next(w for w in choices.winfo_children() if w.cget('text')=='查看待核项目（不访问）').invoke()
                    assert '未访问、非推荐' in out.get('1.0','end')
                    if research_consumer is not None:
                        assert '新增型号研究候选' in out.get('1.0','end')
                        assert '厂商来源：' in out.get('1.0','end')
                    if detail_consumer is not None:
                        assert '合成销售详情回放' in out.get('1.0','end')
                        assert '非到手价' in out.get('1.0','end')
                        assert '暂不推荐购买' in out.get('1.0','end')
                    print('joint_window=True same_task=True simulated_search=True detail_preview=True external_actions=0')
                act('结束');assert u.withdrawn and search_envelope is None
                print('automatic_window_seam=True first_and_followup=True button_path=True withdrawal=True external_actions=0')
                return
            if replay is not None:
                act(replay['request']['text'])
                assert u.route_status=='native_dsh_replay' and u.s.view()['proposed']['budget_max_cny']['value']==1000
                act('确认这些需求')
                q=u.question
                assert q['source']=='model_replay_validated' and q['question'] in question.cget('text')
                buttons=[w.cget('text') for w in choices.winfo_children()]
                selected=next(o for o in q['options'] if o.get('value') is False)
                assert selected['label'] in buttons
                val.set(selected['label']);submit()
                assert u.s.view()['confirmed']['needs_color'] is False
                if offline_scan is not None:
                    act('河南');assert u.s.view()['confirmed']['device_deployment_region']=='河南'
                    act('每月20页');assert u.s.view()['confirmed']['monthly_pages_range']==[20,20]
                    q=u.question;assert q and q['action']=='research',q
                    research(q);assert is_current(u,search_envelope)
                    next(w for w in choices.winfo_children() if w.cget('text')=='离线模拟搜索').invoke()
                    deadline=time.monotonic()+60
                    while search_inflight is not None and time.monotonic()<deadline:
                        root.update();time.sleep(.02)
                    assert search_inflight is None and search_result['status']=='OFFLINE_FIXTURE_ONLY'
                    assert search_result['actual_queries']==0 and not search_result['recommendation_allowed']
                    next(w for w in choices.winfo_children() if w.cget('text')=='查看待核项目（不访问）').invoke()
                    assert '未访问、非推荐' in out.get('1.0','end')
                    if research_consumer is not None:
                        assert '新增型号研究候选' in out.get('1.0','end')
                        assert '厂商来源：' in out.get('1.0','end')
                    if detail_consumer is not None:
                        assert '合成销售详情回放' in out.get('1.0','end')
                        assert '非到手价' in out.get('1.0','end')
                        assert '暂不推荐购买' in out.get('1.0','end')
                    print('historical_native_reply_window=True same_task=True research=True simulated_search=True detail_preview=True external_actions=0')
                act('结束');assert u.withdrawn and u.plan() is None and search_envelope is None
                print('native_reply_replay_window=True blank=True dynamic_options_visible=True free_text_equivalent=True withdrawal=True external_actions=0')
                return
            act('想买家用黑白打印机，预算一千块以内，每月20页，实际在河南使用')
            assert u.s.view()['proposed']['budget_max_cny']['value']==1000
            act('确认这些需求')
            assert u.s.view()['confirmed']['budget_max_cny']==1000
            q=u.question
            assert q['action']=='research',q
            research(q)
            assert u.plan() and u.plan()['actual_queries']==0
            assert search_envelope and is_current(u,search_envelope)
            act('结束')
            assert u.plan() is None and search_envelope is None
            print('blank_window=True budget_confirmed=True plan_only=True withdrawal=True external_actions=0')
        finally:close()
    else:root.mainloop()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true');p.add_argument('--native-replay-smoke',action='store_true')
    p.add_argument('--native-approved',action='store_true',help='Only exact synthetic requests with a trusted local approval; otherwise no external call')
    args=p.parse_args()
    if args.native_approved:
        if args.smoke or args.native_replay_smoke:p.error('choose a single mode')
        from native_business_provider import APPROVAL,native_call,check_authority
        import re
        try:
            check_authority()
            a=json.loads(APPROVAL.read_text(encoding='utf8'))
            task=a['session_task']
            if not isinstance(task,str) or not re.fullmatch(r'[0-9a-f]{32}',task) or a.get('scope')!='exact_synthetic_request':
                raise ValueError('invalid synthetic session')
        except (OSError,ValueError,TypeError,KeyError,PermissionError):
            p.error('Native synthetic session approval missing or invalid; no external call')
        gui(provider=native_call,session_task=task)
    else:
        replay=json.loads(sys.stdin.buffer.read().decode('utf8')) if args.native_replay_smoke else None
        gui(args.smoke or args.native_replay_smoke,replay)
