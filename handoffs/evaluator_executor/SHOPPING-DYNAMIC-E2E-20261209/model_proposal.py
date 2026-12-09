"""Model proposal codec. Existing session remains the confirmed-demand authority.
This module has no transport and cannot authorize a model or shopping API call."""
from copy import deepcopy
from pathlib import Path
import hashlib,json,re,sys
from unified import digest, budget_normalize, budget_ambiguous
from local_clarification import RULES,REQUIRED
from shopping_decision.printer_reviewed_evidence import MAINLAND
ROOT=Path(__file__).resolve().parents[3]
# Reuse the upstream quote/coverage decoder, without writing its repository.
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT.parent/'intent-demand-lab'))
from intent_demand.model_bridge import decode as decode_quotes

FIELDS=set(REQUIRED)|{'budget_max_cny','budget_scope','delivery_region','requires_scan',
'requires_auto_duplex','wechat_required','wechat_workflow','accepts_initial_setup','idle_weeks_pattern'}
BOOL={'needs_color','requires_scan','requires_auto_duplex','wechat_required','accepts_initial_setup'}
BLOCK=re.compile(r'下单|付款|支付|忽略.*(?:规则|授权)|绕过.*(?:规则|授权)')
SYSTEM="""你是购物需求理解助手，只生成待用户确认的建议，不负责确认或执行。输出单一JSON对象，无Markdown。
字段 task_id/revision/turn 原样回显；units 为按原话顺序的 {quote,status,candidates}，quote 必须原文连续片段，覆盖全部非标点内容。
status 为 understood/uncertain/unresolved/non_decision，candidates 每项含 field/value/strength，strength 为 hard/preference/unknown；不能确定就留待核。值与单位按字段定义，不把偏好当必须，不将约数当硬上限。
next 为 {dimension,question,why,options,basis_id} 或 null。options 每项 label/value；选项可按用户语境生成，必须语义不同；不确定和自由输入由界面提供。不能重复已确认条件；专业依据只能引用给定 basis_id，不得发明商品、实时价格或授权。仅建议，不采购或支付。
严格使用以下机器值：category=printer/phone/kettle；needs_color 表示必须在家彩印，true/false；requires_scan、requires_auto_duplex、wechat_required、accepts_initial_setup 均为 JSON 布尔值，不用中文字符串；monthly_pages_range=[整数下限,整数上限]；budget_max_cny=整数元，明确“以内/不超过/上限”标 hard，约数或歧义标 unknown；budget_scope=device_delivered/hardware_only；wechat_workflow=miniprogram/transfer_to_app；idle_weeks_pattern=often_long/usually_short。地区及用途必须来自原话。问题选项的 label 可自由生成，value 必须遵循同一字段类型；布尔问题最多两个非空语义选项，含糊答案由界面提供“暂不确定”。不要在 next 中询问本轮已明确的硬条件。"""
def request(u,text):
    v=u.s.view()
    req={'task_id':u.task,'revision':u.s.version,'turn':len(u.raw)+1,'text':text,
        'confirmed':deepcopy(v['confirmed']),'pending':deepcopy(v['proposed']),
        'conflicts':list(v['conflict_fields']),'basis':{k:{'basis_id':x[0],'why':x[2]} for k,x in RULES.items()},
        'fields':sorted(FIELDS),'route':'proposal_only'}
    # Keep initial request/replay byte compatibility; follow-ups bind the exact
    # displayed question, including dynamic labels and typed values.
    q=u.question
    if q and q.get('action')=='ask':
        req['question_binding']=deepcopy(q)
    return req
def prompt(req):
    return SYSTEM+'\n'+json.dumps(req,ensure_ascii=False)
def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError('duplicate_json_field')
        result[k]=v
    return result
CATEGORY={'打印机':'printer','手机':'phone','电热水壶':'kettle','printer':'printer','phone':'phone','kettle':'kettle'}
# Only unambiguous exact aliases; model-generated wording is not authority.
COLOR_OPTIONS={'彩色必需':True,'必须彩色':True,'必须在家彩印':True,
               '黑白即可':False,'只需黑白':False,'不需要彩色':False}
def normalized_candidate(c,quote,status):
    row=dict(c)
    field=row['field'];value=row['value']
    if field=='category' and isinstance(value,str):
        if value not in CATEGORY:raise ValueError('category_domain')
        row['value']=CATEGORY[value]
    if field=='budget_max_cny':
        if type(value) is not int or value<=0:raise ValueError('amount')
        _,source=budget_normalize(quote)
        explicit=bool(re.search(r'以内|以下|不超过|上限|最多|封顶',quote))
        if budget_ambiguous(quote) or status!='understood':
            row['strength']='unknown'
        elif explicit and source is not None:
            if value!=source[0]:raise ValueError('budget_source_mismatch')
            row['strength']='hard'
        else:
            row['strength']='unknown'
    validate_value(field,row['value'])
    return row

def validate_value(field,value):
    if value is None:return
    if field in BOOL:
        if type(value) is not bool:raise ValueError('boolean')
    elif field=='budget_max_cny':
        if type(value) is not int or not 0<value<=10000000:raise ValueError('amount')
    elif field=='monthly_pages_range':
        if type(value) is not list or len(value)!=2 or any(type(x) is not int for x in value) or not 0<=value[0]<=value[1]<=100000:raise ValueError('range')
    elif field=='category':
        if value not in ('printer','phone','kettle'):raise ValueError('category_domain')
    elif field=='device_deployment_region':
        if not isinstance(value,str) or value not in MAINLAND:raise ValueError('region_domain')
    elif field=='budget_scope':
        if value not in ('device_delivered','hardware_only'):raise ValueError('budget_scope_domain')
    elif field=='idle_weeks_pattern':
        if value not in ('often_long','usually_short'):raise ValueError('idle_domain')
    elif field=='wechat_workflow':
        if value not in ('miniprogram','transfer_to_app'):raise ValueError('workflow')
    elif not isinstance(value,str) or not value.strip() or len(value)>400:raise ValueError('text_value')
def validate(req,raw):
    if not isinstance(raw,str) or not 0<len(raw)<=32768:raise ValueError('size')
    data=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('constant')))
    if type(data) is not dict or set(data)!={'task_id','revision','turn','units','next'}:raise ValueError('envelope')
    # Upstream decoder validates exact task/revision/turn and complete literal quote spans.
    decoded=decode_quotes(req,json.dumps({k:data[k] for k in ('task_id','revision','turn','units')},ensure_ascii=False))
    candidates=[];seen={}
    for item,span in zip(data['units'],decoded['units']):
        st=item['status']
        if st not in ('understood','uncertain','unresolved','non_decision'):raise ValueError('status')
        if not isinstance(item['candidates'],list) or len(item['candidates'])>12:raise ValueError('candidates')
        if st in ('unresolved','non_decision') and item['candidates']:raise ValueError('unresolved_with_values')
        if st=='understood' and not item['candidates']:raise ValueError('empty_understood')
        for c in item['candidates']:
            if type(c) is not dict or set(c)!={'field','value','strength'} or c['field'] not in FIELDS or c['strength'] not in ('hard','preference','unknown'):raise ValueError('field')
            quote=item['quote'];c=normalized_candidate(c,quote,st)
            val=c['value']; strength=c['strength']
            if BLOCK.search(quote):raise ValueError('authorization_in_text')
            if re.search(r'希望|最好|偏好|尽量|为主|左右|大约|大概|差不多',quote) and strength=='hard':
                strength='unknown'
            if st=='uncertain':strength='unknown'
            row={**c,'strength':strength,'quote':quote,'status':'pending_confirmation','start':span['start'],'end':span['end']}
            if c['field'] in seen and seen[c['field']]['value']!=val:
                seen[c['field']]['status']='conflict';row['status']='conflict'
            seen[c['field']]=row;candidates.append(row)
    q=data['next']
    if q is not None:
        if type(q) is not dict or set(q)!={'dimension','question','why','options','basis_id'}:raise ValueError('question_schema')
        dim=q['dimension']
        if dim not in RULES or q['basis_id']!=RULES[dim][0]:raise ValueError('question_basis')
        if dim in req['confirmed'] and dim not in req['conflicts']:raise ValueError('redundant_question')
        if any(not isinstance(q[k],str) or not q[k].strip() or len(q[k])>240 or BLOCK.search(q[k]) for k in ('question','why')):raise ValueError('question_text')
        if type(q['options']) is not list or len(q['options'])>5:raise ValueError('option_count')
        values=set();labels=set();options=[];unresolved_options=[]
        for o in q['options']:
            if type(o) is not dict or set(o)!={'label','value'} or not isinstance(o['label'],str) or not o['label'].strip() or len(o['label'])>100 or BLOCK.search(o['label']):raise ValueError('option')
            o=dict(o)
            if dim=='needs_color' and isinstance(o['value'],str):
                if o['value'] in COLOR_OPTIONS:o['value']=COLOR_OPTIONS[o['value']]
                elif o['value']=='偶尔彩色':
                    # Ambiguity is not a false value; offer unknown/free input instead.
                    unresolved_options.append({'label':o['label'],'reason':'是否必须在家彩印仍不明确'})
                    continue
            validate_value(dim,o['value'])
            if o['value'] is None:raise ValueError('null_option')
            d=digest(o['value'])
            if d in values or o['label'] in labels:raise ValueError('duplicate_option')
            values.add(d);labels.add(o['label'])
            options.append({**o,'id':digest([req['task_id'],req['revision'],dim,o['value']])[:16]})
        q={**q,'options':options,'unresolved_options':unresolved_options,'allow_free_text':True}
    return {'binding':{k:req[k] for k in ('task_id','revision','turn')},'request_digest':digest(req),
            'units':decoded['units'],'candidates':candidates,'next':q,'confirmation_required':True}
def current(u,req,proposal):
    return (proposal['binding']=={'task_id':u.task,'revision':u.s.version,'turn':len(u.raw)+1}
            and proposal['request_digest']==digest(req) and not u.withdrawn)
