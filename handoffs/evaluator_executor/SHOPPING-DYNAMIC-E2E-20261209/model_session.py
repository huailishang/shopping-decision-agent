"""Proposal consumer over the same shopping Session. No external transport.
Accepts only a validated, version-bound reply to the current request.
The live automatic window transport remains a separate, explicitly gated task.
"""
from copy import deepcopy
from unified import Unified,answer_event
from guided_session import bridge_text
from model_proposal import request,validate,current,BLOCK

class ModelUnified(Unified):
    def __init__(self):
        super().__init__()
        self.model_next=None
        self.model_pending=[]
        self.route_status='offline_rule_fallback'
        self._confirmation_snapshot=None

    def offer(self,req,reply,*,source='offline_replay'):
        if source not in ('native_dsh_replay','synthetic_fixture'):
            return 'rejected_source'
        # First-turn bridge only; subsequent model replies are not yet wired.
        if self.s.active or self.raw or self.withdrawn or BLOCK.search(req.get('text','')):
            return 'rejected_active_or_blocked'
        try:
            p=validate(req,reply)
            if req!=request(self,req['text']) or not current(self,req,p):
                return 'rejected_stale'
        except (ValueError,TypeError,KeyError):
            return 'rejected_schema'
        self.submit(req['text'])
        if not self.s.active or self.withdrawn or self.s.route!='supported':
            return 'rejected_nonshopping_or_unsupported'
        # Never overwrite confirmed values. The old Session owns confirmation.
        for row in p['candidates']:
            k=row['field']; val=row['value']
            if row['status']=='conflict':
                self.s.proposed.pop(k,None);self.s.conflicts.add(k)
            elif row['strength']=='hard' and val is not None and k not in self.s._c() and k not in ('delivery_region','budget_scope'):
                if k in self.s.conflicts:continue
                old=self.s.proposed.get(k)
                if old and old['value']!=val:
                    self.s.proposed.pop(k,None);self.s.conflicts.add(k)
                else:self.s.proposed[k]={'value':deepcopy(val),'source':row['quote'],'kind':'模型候选，待本人确认'}
            else:
                # Do not allow the rule draft to silently strengthen uncertain
                # model-supplied budget, preferences, or contradictory values.
                if k not in ('category','usage') and k in self.s.proposed and row['strength']!='hard':
                    self.s.proposed.pop(k,None)
                self.model_pending.append(deepcopy(row))
        self.s._invalidate_result()
        self.question=None
        self.model_next=deepcopy(p['next'])
        self._confirmation_snapshot=deepcopy(self.s.view()['proposed'])
        self.route_status=source
        self.notice='模型候选已整理，须本人确认；未确认项不会成为硬约束。'
        return 'pending_confirmation'

    def offer_followup(self,req,reply,*,source='synthetic_fixture'):
        """Offline bridge for a single answer to the current displayed question.
        The existing answer path, not the model, commits the user's answer.
        Never treats a fixture as a new live inference or authorizes transport.
        """
        if source not in ('native_dsh_replay','synthetic_fixture'):
            return 'rejected_source'
        q=self.question
        if (not self.s.active or self.withdrawn or not q or
                q.get('action')!='ask' or self._confirmation_snapshot is not None):
            return 'rejected_active_or_blocked'
        try:
            if req!=request(self,req['text']) or req.get('question_binding')!=q:
                return 'rejected_stale'
            if BLOCK.search(req['text']):
                return 'rejected_active_or_blocked'
            p=validate(req,reply)
            if not current(self,req,p):
                return 'rejected_stale'
            if any(row['field']!=q['dimension'] or row['status']=='conflict'
                   for row in p['candidates']):
                return 'rejected_requires_general_confirmation'
        except (ValueError,TypeError,KeyError,AttributeError):
            return 'rejected_schema'
        # Apply the same event path as a human typing the answer. If a model
        # disagrees, do not replace the confirmed value with its guess.
        result=self.submit(req['text'])
        self.model_next=None
        self.route_status='offline_rule_fallback'
        if result!='accepted':
            return result
        v=self.s.view()
        confirmed=v['confirmed']
        if any(row['value']!=confirmed.get(row['field']) for row in p['candidates']):
            self.notice='已记录本人回答；模型解释与确认状态不一致，回退规则。'
            return 'accepted_rule_fallback'
        expected=self.rule()
        m=p['next']
        if (m and expected.get('action')=='ask'
                and m['dimension']==expected.get('dimension')
                and m['basis_id']==expected.get('basis_id')
                and m['dimension'] not in confirmed
                and not v['conflict_fields'] and not self.withdrawn):
            self.model_next=deepcopy(m)
            self.route_status=source
            self.notice='已记录本人回答；下一问采用经校验的模型候选。'
            return 'accepted_followup_question'
        return 'accepted_rule_fallback'

    def submit(self,raw):
        q=self.question
        if q and q.get('source')=='model_replay_validated' and raw.strip() in [o['label'] for o in q['options']]:
            return self.choose(q,next(o['id'] for o in q['options'] if o['label']==raw.strip()))
        confirm=raw.strip() in ('确认这些需求','确认以上需求','确认','对，这些需求正确','都对')
        previous=deepcopy(self._confirmation_snapshot)
        result=super().submit(raw)
        if confirm and previous is not None:
            v=self.s.view()
            if (not v['proposed'] and not v['conflict_fields'] and
                all(v['confirmed'].get(k)==x['value'] for k,x in previous.items())):
                self._confirmation_snapshot=None
            else:self.model_next=None;self._confirmation_snapshot=None
        else:self.model_next=None;self._confirmation_snapshot=None
        if self.withdrawn:
            self.model_pending=[];self.route_status='offline_rule_fallback'
        elif previous is None and not confirm:
            # Subsequent turns are local rules, not another native model call.
            if not self.model_next:self.route_status='offline_rule_fallback'
            if any(x in raw for x in ('改成','改为','调整','改选','换成')):
                for row in self.model_pending:row['status']='superseded'
        return result

    def suggestion(self,provider=None):
        q=super().suggestion(provider)
        m=self.model_next
        if (m and self._confirmation_snapshot is None and q['action']=='ask' and
            q.get('dimension')==m['dimension'] and q.get('basis_id')==m['basis_id'] and
            m['dimension'] not in self.s._c() and not self.s.conflicts and not self.withdrawn):
            # Dynamic labels and order, canonical typed values. Unknown is never false.
            q={**q,'question':m['question'],'why':m['why'],
               'options':deepcopy(m['options'])+[{'id':'unknown','label':'暂不确定 / 自由回答'}],
               'source':'model_replay_validated'}
            self.question=deepcopy(q)
        return q

    def choose(self,q,oid):
        if q.get('source')!='model_replay_validated':return super().choose(q,oid)
        if q!=self.question or q.get('revision')!=self.s.version or self.withdrawn:
            return 'rejected_stale_or_wrong_task'
        opt=next((o for o in q['options'] if o['id']==oid),None)
        if opt is None:return 'rejected_option'
        ev=answer_event(q,option='unknown') if oid=='unknown' else answer_event(q,text=bridge_text(q['dimension'],opt['value']))
        result=self.answer(ev)
        if result=='accepted':
            self.raw.append(opt['label'])
            if oid!='unknown' and q['dimension'] in self.s.mapping:self.s.mapping[q['dimension']]['source']=opt['label']
            self.model_next=None;self.notice='已记下本人答复。'
        return result
