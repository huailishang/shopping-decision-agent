"""Proposal consumer over the same shopping Session. No external transport.
Accepts only a validated, version-bound reply to the current request.
The live automatic window transport remains a separate, explicitly gated task.
"""
from copy import deepcopy
import re
from unified import Unified,answer_event
from guided_session import bridge_text
from model_proposal import request,validate,current,BLOCK

def accepted_source(req,reply,source,receipt=None):
    if source in ('native_dsh_replay','synthetic_fixture','native_dsh_loopback'):
        return receipt is None
    if source=='native_dsh_live' and receipt is not None:
        from native_business_provider import verified_reply
        return verified_reply(req,reply,receipt)
    return False

class ModelUnified(Unified):
    def __init__(self):
        super().__init__()
        self.model_next=None
        self.model_pending=[]
        self.route_status='offline_rule_fallback'
        self._confirmation_snapshot=None
        self._semantic_answer=None
        self._batch=None

    def offer(self,req,reply,*,source='offline_replay',receipt=None):
        if not accepted_source(req,reply,source,receipt):
            return 'rejected_source'
        # First-turn bridge; follow-up uses the separately bound consumer.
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
            if k=='usage':
                # Preserve the literal user goal instead of treating model
                # paraphrases as contradictory facts about the same goal.
                if row['status']=='conflict':
                    self.s.proposed.pop(k,None);self.s.conflicts.add(k)
                elif k not in self.s.conflicts and k not in self.s._c():
                    self.s.proposed[k]={'value':req['text'],'source':req['text'],'kind':'本人原话，待确认'}
                self.model_pending.append({**deepcopy(row),'status':'superseded' if row['status']!='conflict' else 'conflict'})
                continue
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

    def offer_followup(self,req,reply,*,source='synthetic_fixture',receipt=None):
        """Offline bridge for a single answer to the current displayed question.
        The existing answer path, not the model, commits the user's answer.
        Never treats a fixture as a new live inference or authorizes transport.
        """
        if not accepted_source(req,reply,source,receipt):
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
                return self.stage_batch(req,p,source)
        except (ValueError,TypeError,KeyError,AttributeError):
            return 'rejected_schema'
        # Apply the same event path as a human typing the answer. If a model
        # disagrees, do not replace the confirmed value with its guess.
        result=self.submit(req['text'])
        self.model_next=None
        self.route_status='offline_rule_fallback'
        if result!='accepted':
            # Existing rule failed to decode a free-form answer. A model may
            # suggest a typed interpretation, but only the user can approve it.
            # Restrict to one unambiguous hard value of the current question.
            rows=p['candidates']
            if (result=='rejected_value' and len(rows)==1 and len(p['units'])==1
                    and rows[0]['strength']=='hard' and rows[0]['value'] is not None
                    and rows[0]['field']==q['dimension'] and self.question==q
                    and self.s.version==q['revision'] and not self.withdrawn):
                row=rows[0]
                try:
                    canonical_text=bridge_text(q['dimension'],row['value'])
                    if self.s._value(q['dimension'],canonical_text)!=row['value']:
                        raise ValueError('roundtrip')
                except (ValueError,KeyError,TypeError):
                    return result
                self._semantic_answer={'question':deepcopy(q),'row':deepcopy(row),
                    'text':canonical_text,'raw':req['text'],'turn':len(self.raw),
                    'next':deepcopy(p['next']),'source':source}
                self.route_status=source
                self.notice='模型理解出的答案待本人确认；尚未更新已确认需求。'
                return 'pending_semantic_confirmation'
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

    def offer_revision(self,req,reply,*,source='synthetic_fixture',receipt=None):
        if not accepted_source(req,reply,source,receipt):
            return 'rejected_source'
        if not self.s.active or self.withdrawn or self._batch or self._semantic_answer or self.s.proposed or self.s.conflicts or BLOCK.search(req.get('text','')):
            return 'rejected_active_or_blocked'
        if self.s.view()['phase']!='result' and not re.search(r'改成|改为|调整|纠正|不是.*而是',req['text']):
            return 'rejected_requires_general_confirmation'
        try:
            p=validate(req,reply)
            if req!=request(self,req['text']) or not current(self,req,p):
                return 'rejected_stale'
        except (ValueError,TypeError,KeyError):
            return 'rejected_schema'
        return self.stage_batch(req,p,source)

    def rule(self):
        # Preserve required-domain questions; resolve the evidence gap only
        # when the user has explicitly required WeChat printing.
        expected=super().rule()
        if expected.get('action')=='research':
            from research_dynamic import assess
            v=self.s.view()
            if 'wechat_workflow' not in v['unknown_fields'] and any(
                    x['status']=='clarify_workflow' for x in assess(v['confirmed'])):
                return self._ask('wechat_workflow')
        return expected

    def stage_batch(self,req,p,source):
        rows=p['candidates']
        revision=self.s.view()['phase']=='result' or bool(re.search(r'改成|改为|调整|纠正|不是.*而是',req['text']))
        if not (len(p['units'])>=2 or revision):
            return 'rejected_requires_general_confirmation'
        if (not rows or len({r['field'] for r in rows})!=len(rows)
                or self.s.proposed or self.s.conflicts or self._batch is not None
                or any(r['status']=='conflict' or r['strength']!='hard' or r['value'] is None
                       or r['field'] in ('category','usage','delivery_region','budget_scope') for r in rows)
                or any(unit.get('status')!='understood' for unit in p['units'])):
            return 'rejected_requires_general_confirmation'
        draft={}
        for row in rows:
            k=row['field']
            try:
                if self.s._value(k,bridge_text(k,row['value']))!=row['value']:
                    return 'rejected_requires_general_confirmation'
            except (ValueError,KeyError,TypeError):
                return 'rejected_requires_general_confirmation'
            draft[k]={'value':deepcopy(row['value']),'source':row['quote'],'kind':'模型理解，待本人确认'}
        self.s._invalidate_result()
        self.raw.append(req['text']);self.question=None;self.model_next=None
        self._batch={'task':self.task,'revision':self.s.version,'turn':len(self.raw),
                     'draft':draft,'source':source,'next':deepcopy(p['next'])}
        self.route_status=source
        self.notice='已整理多项需求，须本人确认后才更新；旧研究已失效。'
        return 'pending_batch_confirmation'

    def submit(self,raw):
        batch=self._batch
        if batch is not None:
            self._batch=None
            if raw.strip()=='确认多项需求':
                if (self.withdrawn or batch['task']!=self.task or batch['revision']!=self.s.version
                        or batch['turn']!=len(self.raw) or self.s.proposed or self.s.conflicts):
                    return 'rejected_stale_or_wrong_task'
                trial=deepcopy(self.s);trial.proposed=deepcopy(batch['draft'])
                trial._confirm_all()
                if any(trial._c().get(k)!=r['value'] for k,r in batch['draft'].items()):
                    self.notice='多项需求不能全部确认，请重新回答。'
                    return 'rejected_batch_commit'
                self.s.entry.state=trial.entry.state
                self.s.entry.focus=None
                self.s.mapping=trial.mapping
                self.s.unknown.difference_update(batch['draft'])
                self.s._invalidate_result();self.raw.append(raw)
                self.model_next=batch['next'];self.route_status=batch['source']
                self.notice='本人已确认多项需求；将根据新条件重新研究。'
                return 'accepted'
            if raw.strip()=='重新回答':
                self.notice='未采纳多项解释，请重新回答。'
                return 'semantic_declined'
        if raw.strip()=='确认多项需求':
            return 'rejected_no_semantic_candidate'
        pending=self._semantic_answer
        if pending is None and raw.strip() in ('确认模型理解','重新回答'):
            return 'rejected_no_semantic_candidate'
        if pending is not None:
            self._semantic_answer=None
            if raw.strip()=='确认模型理解':
                q=pending['question'];row=pending['row']
                if (q!=self.question or q['revision']!=self.s.version
                        or self.withdrawn or pending['turn']!=len(self.raw)):
                    self.notice='该模型解释已失效，请重新回答。'
                    return 'rejected_stale_or_wrong_task'
                result=self.answer(answer_event(q,text=pending['text']))
                if result=='accepted':
                    if row['field'] in self.s.mapping:self.s.mapping[row['field']]['source']=pending['raw']
                    for note in self.pending:
                        if note['turn']==pending['turn'] and note['status']=='pending_confirmation':
                            note['status']='confirmed'
                    self.raw.append(raw)
                    expected=self.rule();m=pending['next']
                    if (m and expected.get('action')=='ask' and m['dimension']==expected.get('dimension')
                            and m['basis_id']==expected.get('basis_id')):
                        self.model_next=deepcopy(m)
                    self.route_status=pending['source']
                    self.notice='已按本人确认的模型解释更新需求。'
                    return 'accepted'
                self.notice='模型解释无法由原有需求状态接收，请重新回答。'
                return result
            if raw.strip()=='重新回答':
                self.notice='未采纳模型解释，请自由补充或更正。'
                return 'semantic_declined'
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

    def plan(self):
        if self._batch is not None or self._semantic_answer is not None:
            return None
        return super().plan()

    def suggestion(self,provider=None):
        if self._batch is not None:
            b=self._batch
            if b['task']==self.task and b['revision']==self.s.version and b['turn']==len(self.raw) and not self.withdrawn:
                return {'action':'confirm_batch','candidates':deepcopy(b['draft']),
                        'why':'一次核对多项需求，已确认旧值不会自动覆盖。'}
            self._batch=None
        if self._semantic_answer is not None:
            q=self._semantic_answer['question']
            if q==self.question and q['revision']==self.s.version and not self.withdrawn:
                row=self._semantic_answer['row']
                return {**deepcopy(q),'action':'confirm_semantic','candidate':deepcopy(row),
                        'why':'模型解释需要本人确认后才进入现有需求状态。'}
            self._semantic_answer=None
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
