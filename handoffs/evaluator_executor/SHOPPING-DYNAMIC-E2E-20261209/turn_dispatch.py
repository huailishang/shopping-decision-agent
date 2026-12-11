"""One nonblocking, version-bound model proposal seam for the ordinary window.

A provider is injected only by a trusted host. No default external provider, no
credential handling, no automatic retry and no claim of live authorization.
Worker threads receive a copy of the request, not the mutable Session.
"""
from copy import deepcopy
from dataclasses import dataclass
from queue import SimpleQueue,Empty
from threading import Thread
from uuid import uuid4
import re
from model_proposal import request,BLOCK

LOCAL_COMMANDS={'确认这些需求','确认以上需求','确认','对，这些需求正确','都对',
                '结束','撤回','先不买','暂不确定','不知道','不确定','退出','确认模型理解','重新回答','确认多项需求'}

@dataclass(frozen=True)
class LocalModelReply:
    """Host-side result, not a label parsed from model output. Live routes stay disabled."""
    text: str
    source: str = 'synthetic_fixture'

    def __post_init__(self):
        if not isinstance(self.text,str) or self.source not in ('synthetic_fixture','native_dsh_loopback'):
            raise ValueError('unapproved_local_reply_source')


class TurnDispatch:
    def __init__(self,session,provider=None):
        self.session=session;self.provider=provider
        self.pending=None;self.results=SimpleQueue();self.worker=None
        self.closed=False

    def eligible(self,raw):
        u=self.session
        if (self.closed or self.provider is None or self.worker is not None or
            not isinstance(raw,str) or not raw.strip() or len(raw)>2000 or
            raw.strip() in LOCAL_COMMANDS or BLOCK.search(raw) or
            re.search(r'不买了|不想买|不购买|不买设备|先不买|结束研究',raw.strip()) or u.withdrawn):
            return False
        if not u.raw and not u.s.active:return True
        if (u.s.active and u._confirmation_snapshot is None and u._semantic_answer is None
                and u._batch is None and not u.s.proposed and not u.s.conflicts
                and (u.s.view()['phase']=='result' or re.search(r'改成|改为|调整|纠正|不是.*而是',raw))):
            return True
        q=u.question
        return bool(u.s.active and q and q.get('action')=='ask' and
            u._confirmation_snapshot is None and u._semantic_answer is None and u._batch is None)

    def start(self,raw):
        if not self.eligible(raw):return False
        u=self.session;req=request(u,raw)
        ticket=uuid4().hex
        self.pending=(ticket,deepcopy(req))
        u._model_inflight=True
        u._issued_search=None
        def work():
            try:
                reply=self.provider(deepcopy(req))
                if isinstance(reply,str):reply=LocalModelReply(reply)
                if not isinstance(reply,LocalModelReply):
                    from native_business_provider import NativeBusinessReply,verified_reply
                    if not isinstance(reply,NativeBusinessReply) or not verified_reply(req,reply.text,reply.receipt):
                        raise ValueError('invalid_reply')
                self.results.put((ticket,reply,None))
            except Exception as exc:
                self.results.put((ticket,None,type(exc).__name__))
        self.worker=Thread(target=work,daemon=True)
        self.worker.start()
        return True

    def cancel(self):
        # Invalidate the business request immediately. This does not claim to
        # terminate a provider request already on the wire.
        self.pending=None
        self.session._model_inflight=False
        self.session._issued_search=None

    def close(self):
        self.cancel();self.closed=True

    def poll(self):
        try:ticket,reply,error=self.results.get_nowait()
        except Empty:return None
        self.worker=None
        if self.closed or not self.pending or ticket!=self.pending[0]:
            return 'discarded'
        _,req=self.pending;self.pending=None
        u=self.session;u._model_inflight=False
        if u.withdrawn or req!=request(u,req['text']):
            return 'discarded_stale'
        before=(u.s.version,len(u.raw),u.withdrawn)
        if error is None:
            method=u.offer_followup if req.get('question_binding') else u.offer_revision if u.s.active else u.offer
            status=method(req,reply.text,source=reply.source,receipt=getattr(reply,'receipt',None))
            if status in ('pending_confirmation','pending_semantic_confirmation','pending_batch_confirmation','accepted_followup_question','accepted_rule_fallback','accepted'):
                return status
        else:status='provider_error'
        # Never apply the same user action twice when the consumer has already
        # processed or retained it. Do not silently overwrite state.
        if before==(u.s.version,len(u.raw),u.withdrawn):
            u.submit(req['text'])
        u.route_status='offline_rule_fallback'
        u.notice='模型候选未通过或不可用，已回退本地处理；请核对需求。'
        return 'fallback:'+status
