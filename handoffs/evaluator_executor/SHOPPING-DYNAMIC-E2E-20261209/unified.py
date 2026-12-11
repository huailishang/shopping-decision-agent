"""One blank-entry offline integration candidate. Existing Local/Session owns demands.
No provider transport, receipt attestation, real recommendation or cross-repo writes."""
from pathlib import Path
from copy import deepcopy
import sys,re,json,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'PRINTER-CLARIFICATION-LOCAL-20261208'))
from local_clarification import Local, answer_event, RULES, REQUIRED
from shopping_decision.model_adapter import canonical
from research_dynamic import assess,query_terms,discovery_query_terms

DIGITS=dict(zip('零一二三四五六七八九',range(10)))
DIGITS['两']=2
UNITS={'十':10,'百':100,'千':1000,'万':10000}
NUM=r'[0-9]+|[零一二两三四五六七八九十百千万]+'
def amount(t):
    if t.isascii() and t.isdigit():return int(t)
    if not re.fullmatch(r'[零一二两三四五六七八九十百千万]+',t):return None
    # Reject abbreviated colloquial forms such as 一千五 rather than guess 1005/1500.
    if re.search(r'[百千万][一二两三四五六七八九]$',t):return None
    if re.fullmatch(r'[零一二两三四五六七八九]+',t):
        return int(''.join(str(DIGITS[c]) for c in t))
    total=section=n=0; last=10000
    for c in t:
        if c in DIGITS:n=DIGITS[c];continue
        u=UNITS[c]
        if u==10000:
            section+=n
            if section<=0:return None
            total+=section*u;section=n=0;last=10000
        elif u<last:
            section+=(n or (1 if u==10 and section==0 else 0))*u;n=0;last=u
        else:return None
    return total+section+n

BUDGET=re.compile(r'预算(?:控制在|不超过|上限(?:为|是)?|最多|改成|改为|调整到|是|为)?\s*('+NUM+r')\s*(?:元|块钱|块)?\s*(?:以内|以下)?(?=$|[，。；,;！!\s]|到手)')
def budget_ambiguous(raw,answer=False):
    clauses=[c for c in re.split(r'[，。；,;！!]',raw) if '预算' in c]
    if not clauses and answer:clauses=[raw]
    return len(clauses)>1 or any(re.search(r'左右|大约|大概|差不多|可能|不确定|或者|还是|\d+\s*[-~到至]\s*\d+',c) for c in clauses)
def budget_normalize(raw,answer=False):
    """Exact bounded budget only. Preserve ambiguity, original spans and scope."""
    if budget_ambiguous(raw,answer):
        return raw,None
    matches=list(BUDGET.finditer(raw))
    if answer and not matches:
        m=re.fullmatch(r'\s*('+NUM+r')\s*(?:元|块钱|块)?\s*(?:以内|以下)?\s*',raw)
        if m:
            n=amount(m[1])
            if type(n) is int and 0<n<=10000000:return str(n)+'元',(n,raw)
        return raw,None
    if len(matches)!=1:return raw,None
    m=matches[0];n=amount(m[1])
    if type(n) is not int or not 0<n<=10000000:return raw,None
    prefix='预算改成' if re.search(r'改成|改为|调整',m[0]) else '预算'
    return raw[:m.start()]+prefix+str(n)+'元'+raw[m.end():],(n,m[0])

def digest(x):return hashlib.sha256(canonical(x).encode('utf8')).hexdigest()
def search_plan(v):
    """Current demand -> query strategy, NOT a search or sales evidence."""
    c=v['confirmed']
    if not v['active'] or v['phase']!='result' or v['proposed'] or v['conflict_fields'] or c.get('category')!='printer':
        return None
    if any(k not in c or c[k] is None for k in REQUIRED):return None
    terms=query_terms(c)
    research=assess(c)
    plan=dict(version=v['version'],query=' '.join(terms),confirmed=deepcopy(c),
        basis_ids=sorted({i for row in v['decision']['research'] for i in row.get('fact_ids',[])}),
        research_dimensions=research,unknown_fields=list(v['unknown_fields']),source='haina_discount_search_pro',
        stage='search_plan_only',actual_queries=0,reason='按当次已确认功能生成检索词；专业资料与实时报价分别核验',
        stop='授权、额度、同次见证或合法展示条件缺失则不查询；无合格项停止',
        missing_sale_fields=[k for k in ('budget_max_cny','budget_scope','delivery_region') if not c.get(k)])
    plan['digest']=digest(plan)
    return plan

class Unified(Local):
    def __init__(self):
        super().__init__(None)
        self.query_mode='constraint_query'
        self.route_status='offline_rule_fallback; auto_model_blocked_preflight'
        self.notice='从空白需求开始；当前没有真实模型或商品查询。'
    def submit(self,raw):
        raw=raw.strip()
        if not raw:return 'empty'
        q=deepcopy(self.question)
        norm,source=budget_normalize(raw,answer=bool(q and q.get('dimension')=='budget_max_cny'))
        if q and q['action']=='ask' and raw not in ('结束','撤回','先不买') and not re.search(r'改成|改为|调整|撤回|不想买|不购买|不买了|先不买',raw):
            oid=next((o['id'] for o in q['options'] if o['label']==raw),None)
            if oid is None and raw in ('不知道','不确定','暂不确定'):oid='unknown'
            result=self.answer(answer_event(q,option=oid) if oid else answer_event(q,text=norm))
            if result=='accepted':
                self.raw.append(raw)
                if source and 'budget_max_cny' in self.s.mapping:self.s.mapping['budget_max_cny']['source']=raw
                self.notice='已记录本轮回答。'
                return result
            self.notice='当前回答未能可靠识别，请确认语义或补充；原话保留。'
            self.raw.append(raw)
            self.pending.append({'turn':len(self.raw),'source':raw,'fields':[q['dimension']],'status':'pending_confirmation'})
            return result
        old_active=self.s.active
        before=deepcopy(self.s.view()['proposed'])
        confirming=raw in ('确认这些需求','确认以上需求','确认','对，这些需求正确','都对')
        # Any new content after research must suspend the old decision before
        # interpretation. Acknowledgement alone cannot reinstate old evidence.
        if self.s.view()['phase']=='result' and not confirming:
            self.s._invalidate_result()
            self._issued_search=None
        self.natural(norm)
        if confirming and before:
            v=self.s.view()
            if not v['proposed'] and not v['conflict_fields'] and all(
                    v['confirmed'].get(k)==r['value'] for k,r in before.items()):
                for note in self.pending:
                    if (note['turn']==len(self.raw) and note['fields']==['usage_or_goal']
                            and note['source']==raw and note['status']=='pending_confirmation'):
                        note['status']='confirmed'
        if self.raw:self.raw[-1]=raw
        if not old_active and self.s.active:self.s.original=raw
        k='budget_max_cny'
        if budget_ambiguous(raw):
            self.s.proposed.pop(k,None)
            self.s.extra_proposed.pop(k,None)
            if k in self.s._c():self.s._mark_unknown(k,raw)
            self.s._invalidate_result()
            self.pending.append({'turn':len(self.raw),'source':raw,'fields':[k],'status':'pending_confirmation'})
        if source:
            if self.s.active and re.search(r'预算(?:改成|改为|调整到)',raw) and k not in self.s._c():
                self.s.proposed[k]={'value':source[0],'source':raw,'kind':'本人修改，待确认'}
            if k in self.s.proposed:self.s.proposed[k]['source']=raw
            if k in self.s.mapping:self.s.mapping[k]['source']=raw
        self.notice=self.s.notice or '已处理；未确认内容请核对。'
        return 'submitted'
    def choose(self,q,oid):
        result=self.answer(answer_event(q,option=oid))
        self.notice='已记录本轮回答。' if result=='accepted' else '该选项已失效或不能确认。'
        return result
    def plan(self):
        if self.withdrawn:return None
        # Local pending/ambiguity must not silently become live search.
        p=search_plan(self.s.view())
        if p is not None:
            p.pop('digest')
            if self.query_mode=='category_discovery':
                p['query']=' '.join(discovery_query_terms(p['confirmed']))
                p['query_mode']='category_discovery'
                p['reason']='先按商品词发现线索，预算及功能硬约束保留供后续证据核查，不从标题或搜索词推断已满足。'
            p['pending_confirmation_count']=sum(x['status']=='pending_confirmation' for x in self.pending)
            p['digest']=digest(p)
        return p
