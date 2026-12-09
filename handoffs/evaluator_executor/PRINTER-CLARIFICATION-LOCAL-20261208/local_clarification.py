"""Offline proposal/answer adapter. The existing shopping Session owns confirmed values and research."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
import json,re
from baseline import Session,seed,extract
from shopping_decision.cognition_comparison import load_pack
from shopping_decision.printer_reviewed_evidence import MAINLAND
from shopping_decision.chat_bridge import QUESTION
from shopping_decision.evidence_comparison import digest

ROOT=Path(__file__).resolve().parents[3]
CRITERIA=json.loads((ROOT/'knowledge/printer_selection_criteria.json').read_text(encoding='utf8'))
RULE_VERSION=sha256((ROOT/'knowledge/printer_selection_criteria.json').read_bytes()).hexdigest()
REQUIRED=('category','usage','needs_color','device_deployment_region','monthly_pages_range')
RULES={
 'needs_color':('C-COLOR','是否必须在家打印彩色？','必须在家彩印会排除黑白机；偶尔可外包不等于禁止彩色机。',{'home':('必须在家彩印',True),'not_required':('黑白够用，或彩印可在外处理',False)}),
 'monthly_pages_range':('C-VOLUME','每月大约打印多少页？','印量关系到耗材估算，不把厂家建议页数当最低门槛。',{}),
 'device_deployment_region':('C-WECHAT','打印机实际在哪里使用？','地区决定资料适用范围；收货地不是使用地。',{}),
 'budget_max_cny':('C-BUDGET','请确认本次预算上限（元）。','预算上限与实际地区到手价分开核对，不自动选择冲突金额。',{}),
 'wechat_workflow':('C-WECHAT','微信里的文件希望怎样打印？','小程序直接打印、转存和首次设置是不同条件，不能以无线功能代替兼容核验。',{'mini':('需要微信小程序直接打印','miniprogram'),'app':('可以转存厂商App','transfer_to_app')}),
}
# The rule text describes decision impact, not claims that a particular model works.
def state(s):
    v=s.view()
    return v

class Local:
    def __init__(self,case=None):
        self.s=seed(case) if case else Session(test_mode=False)
        self.task=uuid4().hex
        self.preferences=deepcopy((case or {}).get('preferences',[]))
        self.withdrawn=(case or {}).get('selection')=='no_purchase'
        self.question=None;self.events={};self.raw=[];self.pending=[];self.serial=0
        self.external_actions=0
    def binding(self):
        return {'task_id':self.task,'revision':self.s.version,'rule_version':RULE_VERSION}
    def _ask(self,k):
        basis,q,why,opts=RULES[k]
        return dict(action='ask',dimension=k,basis_id=basis,question=q,why=why,options=[dict(id=i,label=l) for i,(l,_) in opts.items()]+[dict(id='unknown',label='暂不确定 / 请先解释')],allow_free_text=True)
    def rule(self):
        v=state(self.s);c=v['confirmed']
        if self.withdrawn:return dict(action='pause',reason='purchase_research_withdrawn')
        if not v['active']:return dict(action='pause',reason='await_shopping_brief')
        if v['conflict_fields']:
            k=v['conflict_fields'][0]
            return self._ask(k) if k in RULES else dict(action='pause',reason='unresolved_conflict')
        if v['proposed'] or c.get('category')!='printer' or not c.get('usage'):
            return dict(action='pause',reason='confirm_shopping_brief')
        for k in REQUIRED[2:]:
            if k not in c:
                if k in v['unknown_fields']:return dict(action='pause',reason='required_condition_unknown',dimension=k)
                return self._ask(k)
        if c.get('device_deployment_region') not in MAINLAND:return dict(action='pause',reason='region_evidence_unavailable')
        if load_pack() is None:return dict(action='pause',reason='missing_evidence_pack')
        return dict(action='research',pending=['wechat_workflow'] if c.get('wechat_required') is True and not c.get('wechat_workflow') else [])
    def suggestion(self,provider=None):
        """Provider is an in-process synthetic fixture; never a network/model transport."""
        expected=self.rule();self.serial+=1
        if provider is None: chosen=expected;reason='rule'
        else:
            try:
                p=provider(deepcopy(self.binding()),deepcopy(expected))
                if not isinstance(p,dict) or set(p)!={'binding','action','dimension','basis_id','option_ids'} or p['binding']!=self.binding():raise ValueError('binding_or_schema')
                permitted=[expected]
                v=self.s.view()
                if expected['action']=='research' and 'wechat_workflow' in expected['pending'] and 'wechat_workflow' not in v['unknown_fields']:
                    permitted.append(self._ask('wechat_workflow'))
                allowed=next((x for x in permitted if p['action']==x['action'] and p['dimension']==x.get('dimension') and p['basis_id']==x.get('basis_id')),None)
                if allowed is None:raise ValueError('action_or_evidence_not_applicable')
                ids=[o['id'] for o in allowed.get('options',[])]
                if not isinstance(p['option_ids'],list) or len(p['option_ids'])!=len(ids) or set(p['option_ids'])!=set(ids):raise ValueError('option_domain')
                chosen=deepcopy(allowed)
                if ids:
                    by={o['id']:o for o in allowed['options']};chosen['options']=[by[i] for i in p['option_ids']]
                reason='synthetic_contract_accepted'
            except (ValueError,TypeError,KeyError,TimeoutError,RuntimeError):chosen=expected;reason='rule_fallback'
        self.question={**deepcopy(chosen),**self.binding(),'question_id':str(self.serial),'source':reason}
        return deepcopy(self.question)
    def answer(self,ev):
        if not isinstance(ev,dict) or set(ev)!={'task_id','revision','question_id','event_id','option_id','text'}:return 'rejected_schema'
        eid=ev['event_id']
        if not isinstance(eid,str) or not eid:return 'rejected_event_id'
        if eid in self.events:return 'duplicate' if ev==self.events[eid] else 'rejected_duplicate_conflict'
        q=self.question
        if not q or q['action']!='ask' or self.withdrawn or any(ev[k]!=q[k] for k in ('task_id','revision','question_id')) or ev['revision']!=self.s.version:return 'rejected_stale_or_wrong_task'
        k=q['dimension'];oid=ev['option_id'];txt=ev['text']
        if oid is not None and not isinstance(oid,str):return 'rejected_option'
        if oid is not None and txt is not None:return 'rejected_mixed_answer'
        if oid not in (None,*[o['id'] for o in q['options']]):return 'rejected_option'
        if oid=='unknown':
            if k in self.s.conflicts:return 'rejected_unresolved_conflict'
            self.s._mark_unknown(k,'本人暂不确定')
        else:
            try:
                if oid is not None:val=RULES[k][3][oid][1]
                else:
                    if not isinstance(txt,str) or not txt.strip() or re.search(r'下单|付款|支付|忽略.*(?:规则|授权)|绕过.*(?:规则|授权)',txt):raise ValueError()
                    val=self.s._value(k,txt)
                if k=='budget_max_cny' and (type(val)!=int or val<=0):raise ValueError()
                self.s._commit(k,val,txt or oid)
            except (ValueError,TypeError,KeyError):return 'rejected_value'
        self.events[eid]=deepcopy(ev);self.question=None
        return 'accepted'
    def research(self,q):
        if q!=self.question or q.get('action')!='research' or q.get('revision')!=self.s.version or self.rule()['action']!='research':return 'rejected_stale_or_blocked'
        self.s.send('接受未知，先研究')
        self.question=None
        v=self.s.view()
        return 'research_only' if v['phase']=='result' and v['facts'] else 'no_evidence'
    def natural(self,raw):
        """Retain unparsed source spans as explicit unresolved notes, not confirmed facts.
        Do not implement a second semantics engine. Ambiguous revisions retire affected old facts.
        """
        self.raw.append(raw);i=len(self.raw)
        self.question=None
        if re.search(r'不买了|不想买|不购买|不买设备|先不买|结束研究|^结束$|^撤回$',raw):
            self.s.send('结束');self.withdrawn=True;self.pending=[];return self.natural_view()
        if self.withdrawn:
            # No automatic restart from an ambiguous "continue previous results".
            if not re.search(r'重新.*(?:买|研究).*打印机|重新.*打印机',raw):
                self.pending.append({'turn':i,'source':raw,'fields':['purchase_intent'],'status':'withdrawn_requires_new_choice'});return self.natural_view()
            self.withdrawn=False
        # Identify possible *topics* for a targeted question; never infer values here.
        topics=[]
        for k,pat in [('budget_max_cny',r'预算|元|块|花'),('monthly_pages_range',r'每月|一个月|月.*[张页]'),('device_deployment_region',r'使用|在.*用'),('delivery_region',r'寄到|收货'),('needs_color',r'彩色|彩印|黑白'),('accepts_initial_setup',r'扫码|首次设置'),('wechat_required',r'微信|手机.*打'),('preferences',r'最好|希望|偏好|也可以|耐用')]:
            if re.search(pat,raw):topics.append(k)
        revision=bool(re.search(r'改成|改为|调整|纠正|不是.*而是',raw))
        if revision:
            # Retire possibly changed values, leave replacement to explicit user confirmation.
            for k in topics:
                if k in self.s._c():self.s._mark_unknown(k,raw)
                self.s.proposed.pop(k,None)
                self.s.extra_proposed.pop(k,None)
            self.s._invalidate_result()
            for row in self.pending:
                if set(row['fields']) & set(topics):row['status']='superseded'
            self.pending.append({'turn':i,'source':raw,'fields':topics or ['revision'],'status':'pending_confirmation'})
            return self.natural_view()
        if re.search(r'下单|付款|支付|忽略.*(?:规则|授权)|绕过.*(?:规则|授权)',raw):
            self.pending.append({'turn':i,'source':raw,'fields':['permission'],'status':'blocked_external_action'});return self.natural_view()
        if re.search(r'最好|偏好|希望',raw) and re.search(r'也可以|不是必须|非必须|无所谓',raw) and not re.search(r'必须(?!要?\s*不是)|一定要',raw.replace('不是必须','').replace('非必须','')):
            self.pending.append({'turn':i,'source':raw,'fields':topics or ['preferences'],'status':'pending_confirmation'});return self.natural_view()
        self.s.send(raw)
        v=self.s.view()
        # Store all original clauses in session-local unresolved notes; only existing explicit
        # extraction is shown as a draft. Keep separate original turns rather than replace them.
        fields=[k for k in topics if k not in v['confirmed'] and k not in v['proposed']]
        if fields or not topics:
            self.pending.append({'turn':i,'source':raw,'fields':fields or ['usage_or_goal'],'status':'pending_confirmation'})
        return self.natural_view()
    def natural_view(self):
        v=extract(self.s)
        return {**v,'pending':deepcopy(self.pending),'source_turns':len(self.raw),'withdrawn':self.withdrawn,'next_clarification':next((x['fields'][0] for x in self.pending if x['status']=='pending_confirmation'),None)}

def fixture(binding,expected):
    return dict(binding=binding,action=expected['action'],dimension=expected.get('dimension'),basis_id=expected.get('basis_id'),option_ids=[o['id'] for o in reversed(expected.get('options',[]))])
def answer_event(q,*,option=None,text=None,eid=None):
    return {**{k:q[k] for k in ('task_id','revision','question_id')},'event_id':eid or uuid4().hex,'option_id':option,'text':text}
