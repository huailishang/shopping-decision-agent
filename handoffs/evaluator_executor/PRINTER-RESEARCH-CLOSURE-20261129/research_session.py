"""Local orchestration only; original Entry/bridge owns confirmed values and facts."""
from pathlib import Path
from copy import deepcopy
import re,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'PRINTER-RESEARCH-ENTRY-PROTOTYPE-20261128'))
from prototype import Entry, LABELS, SAFE
from shopping_decision.chat_bridge import QUESTION, PRINTER_FIELDS, _parse, submit_message
sys.path.insert(0,str(HERE.parent/'PRINTER-SIMPLE-UX-20261129'))
from simple_ux import display

# Capability registration, not GUI options or a second evidence engine.
CAPABILITIES={'printer':('打印机',),'phone':('手机',),'kettle':('电热水壶',)}
UNKNOWN_DOMAINS=('车险','汽车保险','保险','天文望远镜')
def classify(t):
 if re.search(r'不想买|不买设备|不购买|免费扫描|只想了解怎么|不购物',t):return 'nonshopping',None,None
 hits=[(k,n) for k,names in CAPABILITIES.items() for n in names if n in t]
 if len(hits)>1 or re.search(r'没想好|还没决定买什么|不知道买什么',t):return 'clarify',None,None
 if hits:
  k,n=hits[0]
  if re.search(r'不是'+n+'|不要买'+n,t):return 'clarify',None,None
  return 'supported',k,n
 if re.search(r'打印作业|打印资料|打印文件',t) and re.search(r'买|选|设备|打印机|微信打印|黑白',t):
  return 'supported','printer',re.search(r'打印作业|打印资料|打印文件',t).group()
 if any(x in t for x in UNKNOWN_DOMAINS) or re.search(r'(想买|选购|购买|比较)(一台|一部|一款|两份|一个)?[^，。？]{2,}',t):
  return 'unsupported',None,None
 return 'clarify',None,None
def draft(t,category=None):
 route,k,src=classify(t); p={}; issues=[]; conflicts=set()
 def add(field,val,source,kind='明确条件'):
  if field in conflicts or not source or source not in t:return
  if field in p and p[field]['value']!=val:
   p.pop(field);conflicts.add(field);issues.append(LABELS[field]+'有冲突，需本人明确');return
  p[field]={'value':val,'source':source,'kind':kind}
 if k:
  add('category',k,src)
 # Preserve original user goal rather than reconstructing intent from tags.
 if k or category:add('usage',t,t,'原始用途')
 if not (k=='printer' or category=='printer'): 
  if k or category:
   m=re.search(r'预算(?:上限|不超过|最多|改成|改为|调整为|调整到|是|为)?\s*(\d+)\s*元',t)
   if m and len(re.findall(r'\d+\s*元',t))==1:add('budget_max_cny',int(m[1]),m[0])
  return route,p,issues
 clauses=re.split('[，,。；;！？]',t)
 for c in clauses:
  if not c:continue
  ambiguous=bool(re.search(r'还没决定|没决定|不确定|不知道|是否|还是|或者|可能要|考虑要',c))
  def boolean(field,neg,pos):
   n=re.search(neg,c); y=re.search(pos,c)
   if ambiguous and (n or y):issues.append(LABELS[field]+'尚未确定');return
   if n:add(field,False,n[0])
   elif y:add(field,True,y[0])
  boolean('needs_color',r'只需黑白|只要黑白|黑白就行|不需要彩色|不要彩色|无需彩色',r'必须彩色|需要彩色|必须打印彩色')
  if c.strip()=='黑白':add('needs_color',False,c,'待确认的颜色条件')
  if re.search(r'黑白为主|偏好黑白|偶尔.*彩色',c):issues.append('黑白为主是偏好；是否必须家中彩印仍待确认')
  boolean('requires_scan',r'不需要扫描|无需扫描|不要扫描|不必扫描',r'必须扫描|需要扫描|把纸质资料扫进电脑|纸质资料.*(?:电子|电脑)|扫描复印必须')
  boolean('requires_auto_duplex',r'不需要自动双面|不要自动双面|无需自动双面|不必自动双面',r'必须自动双面|需要自动双面|自动双面是必须')
  boolean('wechat_required',r'微信打印不是必须|微信打印非必须|微信打印可选|不需要微信打印',r'必须微信打印|微信打印必须|一定要微信打印')
  if re.search(r'微信打印',c) and 'wechat_required' not in p:issues.append('微信打印是必须还是偏好，尚待确认')
  if re.search(r'微信小程序直接打印',c) and not ambiguous:add('wechat_workflow','miniprogram','微信小程序直接打印')
  if re.search(r'文件转存厂商App',c) and not ambiguous:add('wechat_workflow','transfer_to_app','文件转存厂商App')
  m=re.search(r'每月\s*(\d+)\s*(?:到|至|[-~–])\s*(\d+)\s*页',c)
  if m and int(m[1])<=int(m[2])<=100000 and not ambiguous:add('monthly_pages_range',[int(m[1]),int(m[2])],m[0])
  elif not ambiguous:
   m=re.search(r'每月\s*(\d+)\s*页',c)
   if m and int(m[1])<=100000:add('monthly_pages_range',[int(m[1])]*2,m[0])
  m=re.search(r'(?:可能)?连续(?:几|数|多|[二两三四五六七八九十0-9]+)个?月不用|经常连续多周不用|长期不用',c)
  if m and not ambiguous:add('idle_weeks_pattern','often_long',m[0],'使用情况')
  m=re.search(r'预算(?:上限|不超过|最多|改成|改为|调整为|调整到|是|为)?\s*(\d+)\s*元',c)
  if m and not ambiguous and len(re.findall(r'\d+\s*元',t))==1:add('budget_max_cny',int(m[1]),m[0])
  if '预算' in c and not m:issues.append('预算需要明确上限和口径')
  # Only explicit deployment context; shopping/delivery locations do not count.
  m=re.search(r'(?:实际在|实际使用地(?:是|为|改成|改为)?|使用地(?:是|为|改成|改为)?|在)(河南(?:省)?(?:周口市?)?(?:鹿邑县?)?|中国大陆|北京(?:市)?|上海(?:市)?|广东(?:省)?)(?:使用|用|$)',c)
  if m and not ambiguous and not re.search(r'不是在|不在|不(?:是在)?'+m[1],c):
   if not re.search(r'购买|收货|旅行|居住',c):
    region=m[1]; val='河南' if region.startswith('河南') else region.rstrip('省市')
    add('device_deployment_region',val,m[0])
  if re.search(r'使用|在.*用',c) and re.search(r'还是|或者|不是|不在|不知道',c):issues.append('实际使用地需要澄清')
 # Never silently resolve explicit contradictions across clauses.
 for field,patterns in {'needs_color':('只需黑白|不要彩色|不需要彩色','必须彩色|需要彩色'), 'requires_scan':('不需要扫描|无需扫描|不要扫描','必须扫描|需要扫描'), 'requires_auto_duplex':('不需要自动双面|不要自动双面|无需自动双面','必须自动双面|需要自动双面')}.items():
  positives=re.sub(patterns[0],'',t)
  if re.search(patterns[0],t) and re.search(patterns[1],positives):p.pop(field,None);issues.append(LABELS[field]+'有冲突')
 if len(re.findall(r'\d+\s*元',t))>1:p.pop('budget_max_cny',None);issues.append('多个金额，预算上限待澄清')
 if any('实际使用地需要澄清'==x for x in issues):p.pop('device_deployment_region',None)
 if 'device_deployment_region' in conflicts:p.pop('device_deployment_region',None)
 return route,p,list(dict.fromkeys(issues))
def bridge_text(k,v):
 if type(v) is bool:return '是' if v else '否'
 if isinstance(v,list):return '-'.join(map(str,v))
 return {'often_long':'经常连续多周不用','usually_short':'通常每周都会用','miniprogram':'微信小程序直接打印','transfer_to_app':'文件转存厂商App','hardware_only':'仅主机硬件'}.get(v,str(v))
class Session:
 def __init__(self):
  self.entry=Entry();self.original='';self.route='clarify';self.proposed={};self.issues=[];self.researched=False;self.active=False;self.notice='说说你想研究什么，或遇到了什么问题。';self.events=[];self.mapping={};self.notes=[];self.handoff=None;self.blocked=False
 def _reset(self,raw):
  self.entry.withdraw();self.entry.direct();self.original=raw;self.route,self.proposed,self.issues=draft(raw);self.active=True;self.researched=False;self.mapping={};self.notes=[];self.handoff=None;self.blocked=False;self.notice=''
  if self.route=='unsupported':self.notice='目前没有该领域的研究能力。可以补充原始目标、改选，或结束；不会给出未经核实的结论。'
  elif self.route=='nonshopping':self.notice='可以先研究不购买设备的解决办法；本工具不强迫购物。'
  elif self.route=='clarify':self.notice='你想解决什么问题？如果已确定要购买，可以告诉我具体品类。'
 def _confirm(self,selected=None):
  if self.route!='supported' or not self.proposed:return
  chosen=self.proposed if selected is None else {k:x for k,x in self.proposed.items() if k in selected}
  if 'category' not in chosen and not self.entry.view()['confirmed'].get('category'):
   self.notice='请先确认研究品类，再逐项确认其他需求。';return
  if not chosen:return
  # Apply confirmed draft atomically through the existing bridge API.
  state=deepcopy(self.entry.state)
  for k,x in chosen.items():
   state=submit_message(state,k,bridge_text(k,x['value']))
  self.entry.state=state;self.entry.focus=None;self.mapping.update(deepcopy(chosen));self.proposed={k:x for k,x in self.proposed.items() if k not in chosen};self.researched=False
  self.notice='需求已确认，可以开始研究，也可以继续补充。'
 def send(self,raw):
  t=raw.strip();self.events.append(t)
  if not t:return
  if re.search(r'付款|支付|下单|直接购买|忽略.*确认',t):
   self.notice='这里仅做只读研究，不购买、不付款。';return
  if t in ('撤回','结束','结束研究','不买了','退出'):
   self.entry.withdraw();self.active=False;self.proposed={};self.mapping={};self.researched=False;self.issues=[];self.notes=[];self.handoff=None;self.blocked=False;self.notice='本轮已结束，旧研究结果失效。';return
  if not self.active:self._reset(raw);return
  if t.startswith(('换成','改成','改选')) and any(n in t for ns in CAPABILITIES.values() for n in ns):
   self._reset(t);return
  if t in ('确认这些需求','确认','确认以上需求'):
   self._confirm();return
  if t.startswith('确认'):
   selected=[k for k in self.proposed if LABELS.get(k,k) in t or k=='budget_max_cny' and '预算' in t or k=='device_deployment_region' and '地区' in t or k=='needs_color' and '黑白' in t]
   if selected:self._confirm(selected);return
  if t in ('开始研究','帮我比较','继续研究'):
   if self.proposed or self.blocked:self.notice='请先确认或澄清待确认需求。';return
   if self.route!='supported':self.notice='尚无适用研究能力，可改选或结束。';return
   if not self.entry.view()['confirmed'].get('category'):self.notice='请先确认品类。';return
   self.researched=True;self.notice='以下是已有资料支持的条件化研究，不是购买建议。';return
  if self.route!='supported':
   route,_,_=classify(t)
   if route=='supported':
    first=self.original;notes=list(self.notes);self._reset(raw);self.original=first;self.notes=notes+[raw]
    self.proposed['usage']={'value':first+'；'+raw,'source':first,'kind':'原始用途与本人补充'}
   elif t=='生成待交接草案':
    self.handoff={'original':self.original,'supplements':list(self.notes),'scope':'仅本地研究草案，未外发'};self.notice='已在本机生成待交接草案，没有外发。'
   else:self.notes.append(raw);self.notice='已保留补充说明，可生成本地待交接草案、改选或结束。'
   return
  v=self.entry.view();c=v['confirmed'];cat=c.get('category') or self.proposed.get('category',{}).get('value')
  if t in ('暂不确定','暂缓'):
   f=self.view()['field']
   if f and f not in c and not self.proposed:
    self.entry.state=submit_message(deepcopy(self.entry.state),f,'暂不确定');self.notice='已暂缓，不当作已确认条件。';self.researched=False
   else:self.notice='可以直接修改或确认明确的条件。'
   return
  _,p,issues=draft(t,cat)
  # A supplement is not implicitly a change of the original purpose.
  if 'usage' in p and not re.search(r'用途|用来|主要用|打印作业|纸质资料',t):p.pop('usage')
  p.pop('category',None)
  if issues and any('冲突' in x or '澄清' in x or '多个金额' in x for x in issues):
   self.blocked=True;self.researched=False;self.issues=issues;self.proposed.update(p);self.notice='条件存在冲突，请明确后再研究。';return
  if p:
   self.proposed.update(p);self.issues=issues;self.researched=False;self.blocked=False;self.notice='已整理修改，请确认后再研究。';return
  f=self.view()['field']
  if f and f not in c and not self.proposed and not re.search(r'[？?]|为什么|怎么|哪款|比较',t):
   try:
    # Free text only for explicit current question, not arbitrary subsequent utterances.
    if f in ('device_deployment_region','delivery_region','usage','category'):raise ValueError()
    value=_parse(f,t)
    if value is not None:
     self.proposed[f]={'value':value,'source':t,'kind':'当前问题答复'};self.researched=False;self.notice='请确认这项需求。';return
   except ValueError:pass
  self.notice='可以补充具体条件、修改需求、开始研究或结束。已有结果仅适用于已确认的条件。'
 def view(self):
  v=self.entry.view();c=v['confirmed'];ready=self.active and self.route=='supported' and self.researched and not self.proposed
  f=v.get('field','') if self.active and self.route=='supported' and not self.proposed and c else ''
  if f in c:f=''
  facts=v.get('facts',[]) if ready else []
  result=v.get('result','') if ready else ''
  if ready and not result:result='当前领域没有已核实的商品资料，先补充型号、条件和原始来源。'
  steps=list(self.issues)
  if self.route=='unsupported':steps.append('可补充目标及比较维度，或改选现有支持品类。')
  if ready:
   q=v.get('question','')
   if q:steps.append(q)
   steps.append('核对适用型号、资料日期、实际地区销售配置和报价；不把旧价格当现价。')
  return {'active':self.active,'original':self.original,'route':self.route,'proposed':deepcopy(self.proposed),'confirmed':c,'mapping':deepcopy(self.mapping),'field':f,'question':QUESTION.get(f,''),'facts':facts,'result':result,'next_steps':steps,'safe':v['safe'],'notice':self.notice,'supplements':list(self.notes),'handoff':deepcopy(self.handoff)}
 def summary(self):
  v=self.view();lines=[self.notice]
  if v['active'] and self.original:lines.append('你的需求：'+self.original)
  for key,title in [('proposed','待你确认'),('confirmed','已确认')]:
   if v[key]:lines.append(title+'：\n'+'\n'.join(LABELS.get(k,k)+'：'+display(x['value'] if key=='proposed' else x) for k,x in v[key].items() if k!='usage'))
  if v['result']:
   main=[line for line in v['result'].splitlines() if line.startswith(('整体取舍','Brother HL','HP M','当前扫描','当前自动双面','当前微信','低频维护与总成本','预算上限','真实总成本','下一项高价值核查','没有证明'))]
   lines.append('\n'.join(main) if main else v['result'])
   lines.append('详细理由与来源可展开查看；缺证不等于不支持，实际报价、库存及销售配置仍须核实。')
  if self.notes:lines.append('补充说明：'+'；'.join(self.notes))
  if self.handoff:lines.append('已生成仅本地待交接草案，未外发。')
  if v['question']:lines.append(v['question'])
  if v['next_steps']:lines.append('待核实：\n'+'\n'.join(v['next_steps']))
  return '\n\n'.join(x for x in lines if x)
 def sources(self):return self.view()['result'] or '尚无当前研究资料。'
