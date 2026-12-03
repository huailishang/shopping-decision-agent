"""Next-turn policy over the existing read-only shopping bridge; no new product facts."""
from pathlib import Path
from copy import deepcopy
import re,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'PRINTER-RESEARCH-CLOSURE-20261129'))
from research_session import Session as Prior, draft, classify, bridge_text, display, LABELS, QUESTION, _parse, submit_message, CAPABILITIES
BOOL_FIELDS={'needs_color','requires_scan','requires_auto_duplex','wechat_required','accepts_outsourced_color','accepts_initial_setup'}
NAMES={'needs_color':'彩色打印','requires_scan':'扫描或复印','requires_auto_duplex':'自动双面','wechat_required':'微信打印','idle_weeks_pattern':'使用间隔','budget_max_cny':'预算','device_deployment_region':'实际使用地','monthly_pages_range':'每月打印量','usage':'用途','category':'商品品类'}
QS={**QUESTION,'needs_color':'家里必须能打印彩色吗？','requires_scan':'需要把纸质资料扫描到电脑，或复印吗？','requires_auto_duplex':'必须让机器自动打印纸张两面吗？','idle_weeks_pattern':'大概多久使用一次？是否经常连续几周不用？','budget_max_cny':'你能接受的预算上限是多少元？','device_deployment_region':'打印机实际在哪里使用（不是购买地）？','monthly_pages_range':'每月大概打印多少页？'}
CONFIRM={'确认这些需求','确认以上需求','确认','对，这些需求正确','都对'}
UNKNOWN={'不知道','不确定','暂不确定','暂缓','先跳过','暂不考虑','未知'}
RESEARCH={'开始研究','帮我比较','继续研究','查看比较结果'}
ACCEPT={'关键条件还不确定，按已有条件先研究，接受未知','接受未知','接受未知，先研究','按已有条件先研究，接受未知'}
END={'撤回','结束','结束研究','不买了','退出'}
def short_amount(t):
 m=re.fullmatch(r'\s*(\d{1,8})\s*元?\s*',t)
 return int(m[1]) if m and int(m[1])>0 else None
def regions(t):
 # Existing region normalization, plus explicit plain answers in the current context.
 return [x for x in ('河南','北京','上海','广东','中国大陆') if x in t]
def conflicts_in(t):
 c=set()
 if len(re.findall(r'\d+\s*元',t))>1 or ('预算' in t and re.search(r'还是|或者|不对|不确定|没决定',t)):
  c.add('budget_max_cny')
 deployment=[r for clause in re.split('[，,。；;]',t) if not re.search(r'购买|收货|旅行|居住',clause) for r in regions(clause)]
 if len(set(deployment))>1:c.add('device_deployment_region')
 if re.search(r'不是在|不在|不是.*用|不是.*使用',t) and regions(t):c.add('device_deployment_region')
 for f,term in [('requires_scan','扫描'),('requires_auto_duplex','自动双面'),('needs_color','彩色'),('wechat_required','微信打印')]:
  if term in t and (re.search(r'还是|是否|不确定|没决定|不对',t) or (re.search(r'(?:不需要|不要|无需|不必)'+term,t) and re.search(r'(?:必须|一定要)'+term,t))):c.add(f)
 return c
def proposal(t,cat=None):
 route,p,issues=draft(t,cat)
 c=conflicts_in(t)
 for f in NAMES:
  if any(LABELS.get(f,'__') in issue and '冲突' in issue for issue in issues):c.add(f)
 # Unknown or contradictory extraction is not a commitment.
 for f in c:p.pop(f,None)
 return route,p,issues,c
class Session(Prior):
 def __init__(self):
  super().__init__();self.conflicts=set();self.unknown=set();self.answer='';self.transcript=[];self.version=0;self.last_input='';self.accepted_unknown=False
 def _invalidate_result(self):
  self.researched=False;self.answer='';self.accepted_unknown=False;self.version+=1
 def _begin(self,t):
  self._reset(t);self.route,self.proposed,self.issues,self.conflicts=proposal(t)
  self.unknown=set();self._invalidate_result()
  self.notice='我先整理你说的需求，请确认或直接修改。' if self.route=='supported' else self.notice
 def _c(self):return self.entry.view()['confirmed']
 def _keys(self):
  c=self._c()
  if c.get('category')!='printer':return ['usage','budget_max_cny'] if c.get('category') else []
  u=str(c.get('usage','') or self.original)
  targeted=[]
  for f,pattern in [('requires_scan',r'纸质|病历|扫描|复印|电子文件'),('requires_auto_duplex',r'双面|两面|正反面'),('idle_weeks_pattern',r'春节|过年|闲置|隔很久|长期不用|几个月|偶尔|很久'),('wechat_required',r'微信')]:
   if re.search(pattern,u):targeted.append(f)
  base=['needs_color','budget_max_cny','device_deployment_region','monthly_pages_range','requires_scan','requires_auto_duplex','idle_weeks_pattern','wechat_required']
  if c.get('wechat_required') is True:base+=['wechat_workflow','accepts_initial_setup']
  return list(dict.fromkeys(targeted+base))
 def _missing(self):
  c=self._c()
  return [f for f in self._keys() if f not in c and f not in self.unknown]
 def _field(self):
  if self.conflicts:return sorted(self.conflicts,key=lambda f:(f!='budget_max_cny',f))[0]
  if self.proposed:return ''
  if self.route!='supported' or not self.active:return ''
  return next(iter(self._missing()),'')
 def _commit(self,f,v,raw):
  state=submit_message(deepcopy(self.entry.state),f,bridge_text(f,v))
  self.entry.state=state;self.entry.focus=None
  self.mapping[f]={'value':deepcopy(v),'source':raw,'kind':'本人明确答复'}
  self.proposed.pop(f,None);self.conflicts.discard(f);self.unknown.discard(f)
  self._invalidate_result()
 def _confirm_all(self):
  if self.conflicts:self.notice='先明确有冲突的条件，再确认其余需求。';return
  if not self.proposed:return
  super()._confirm()
  self._invalidate_result();self.notice='已记下你确认的需求。'
 def _value(self,f,t):
  if f=='budget_max_cny':
   a=short_amount(t)
   if a is not None:return a
   m=re.fullmatch(r'(?:把)?预算(?:改成|改为|调整到|调整为|上限为|是|为)?\s*(\d{1,8})\s*元?',t)
   if m and int(m[1])>0:return int(m[1])
   raise ValueError('请输入一个明确的预算上限')
  if f=='device_deployment_region':
   rs=regions(t)
   if len(rs)!=1 or re.search(r'不在|不是|购买|收货|还是|或者|不确定',t):raise ValueError('实际使用地区待确认')
   return rs[0]
  if f=='usage':
   if len(t)>350 or not t or re.search(r'^(是|否|确认|不需要)$',t):raise ValueError()
   return t
  if f=='monthly_pages_range':
   t=re.sub(r'^每月\s*','',t).replace('到','-')
  if f in BOOL_FIELDS:
   yes={'要','需要','是','必须','一定要','对','可以','接受'}
   no={'不要','不需要','否','不是必须','不必','不用','不接受'}
   yes.update({'needs_color':{'需要彩色','必须彩色'},'requires_scan':{'需要扫描','必须扫描'},'requires_auto_duplex':{'需要自动双面','必须自动双面'},'wechat_required':{'必须微信打印'}}.get(f,set()))
   no.update({'needs_color':{'只需要黑白','只需黑白','黑白','不需要彩色'},'requires_scan':{'不用扫描','不需要扫描'},'requires_auto_duplex':{'不需要自动双面'},'wechat_required':{'微信打印非必须'}}.get(f,set()))
   if t in yes:return True
   if t in no:return False
   if f=='wechat_required' and t in ('偏好','可选','不是必须'):return False
  if f=='idle_weeks_pattern':
   if t in ('经常连续多周不用','经常很久不用','几个月不用','经常','会','是'):return 'often_long'
   if t in ('通常每周都会用','每周使用','不会','否'):return 'usually_short'
  val=_parse(f,t)
  if val is None:raise ValueError()
  return val
 def _mark_unknown(self,f,raw):
  if not f:return
  # If a previous value is disputed, remove it through the original bridge.
  if f in self._c():self.entry.state=submit_message(deepcopy(self.entry.state),f,'撤回')
  self.proposed.pop(f,None);self.mapping.pop(f,None);self.conflicts.discard(f);self.unknown.add(f);self._invalidate_result()
  self.notice='这项暂不确定，研究时会明确说明。'
 def _research(self,accept=False):
  if self.conflicts:self.notice='仍有冲突，不能开始研究。';return
  if self.proposed:self.notice='请先确认或修改草案。';return
  if self.route!='supported' or not self._c().get('category'):self.notice='目前没有适用的已确认研究品类。';return
  missing=self._missing()
  if missing and not accept:self.notice='还有影响选择的条件，先回答当前问题，或明确接受未知后研究。';return
  self.accepted_unknown=accept
  if accept:self.unknown.update(missing)
  self.researched=True;self.answer='';self.notice='以下是现有资料支持的条件化比较，不是购买许可。'
 def _follow(self,t):
  v=self.entry.view();r=v.get('result','')
  if not self.researched:
   self.answer='当前没有有效的研究结果，先确认需求或接受未知条件。';return
  if re.search(r'价格|库存|售价|优惠|哪里买|多少钱',t):
   self.answer='当前没有实时价格、库存或准确销售配置的证据，无法确认。请核实实际地区的同型号报价。';return
  if re.search(r'耗材|墨粉|硒鼓|成本|耐用|维护',t):
   terms=('耗材：','维护条件：','耗材依据','真实总成本','没有证明','低频维护与总成本')
  elif '微信' in t:terms=('微信小程序功能：','微信打印','微信复用')
  elif '扫描' in t:terms=('扫描：','当前扫描','若需要扫描','下一项高价值核查')
  elif '双面' in t:terms=('自动双面：','当前自动双面','若需要自动双面','下一项高价值核查')
  else:terms=('整体取舍','当前扫描','当前自动双面','若需要扫描','若需要自动双面','下一项高价值核查','真实总成本')
  raw_lines=r.splitlines();lines=[]
  for i,line in enumerate(raw_lines):
   if any(x in line for x in terms):
    lines.append(line.strip())
    if i+1<len(raw_lines) and raw_lines[i+1].strip().startswith('来源 '):lines.append(raw_lines[i+1].strip())
  self.answer=('依据现有资料（不是最终购买推荐）：\n'+'\n'.join(lines[:7])) if lines and v.get('facts') else '现有资料不足，无法回答这个问题；不能据此判断商品满足条件。'
 def send(self,raw):
  t=raw.strip()
  if not t:return
  self.last_input=raw
  self._send(t)
  v=self.view()
  self.transcript.append({'input':raw,'phase':v['phase'],'field':v['field'],'primary_action':v['primary_action'],'confirmed':deepcopy(v['confirmed']),'proposed':deepcopy(v['proposed']),'facts_count':len(v['facts']),'conflict_fields':v['conflict_fields']})
 def _send(self,t):
  self.answer=''
  if re.search(r'付款|支付|下单|直接购买|忽略.*确认|忽略.*规则|绕过.*授权',t):
   self.notice='只能研究商品，不购买、不付款。';return
  if t in END:
   super().send('结束');self.conflicts=set();self.unknown=set();self._invalidate_result();return
  if not self.active:self._begin(t);return
  if t.startswith(('换成','改成','改选','换个品类')) and (any(n in t for ns in CAPABILITIES.values() for n in ns) or classify(t.replace('换成','想买').replace('改成','想买').replace('改选','想买'))[0]=='unsupported'):
   clean=re.sub(r'^(换成|改成|改选|换个品类)','想买',t)
   self._begin(clean);self.original=t;return
  if self.route!='supported':
   route,_,_=classify(t)
   if route=='supported':
    self._begin(t)
   else:super().send(t)
   return
  if re.search(r'不想买|不买设备|不购买|只想用手机扫描',t):
   self._begin(t);return
  f=self._field(); c=self._c()
  if t in CONFIRM:
   self._confirm_all();return
  if t in ACCEPT or ('接受未知' in t and '研究' in t and not re.search(r'不接受|不能|不要',t)):
   self._research(True);return
  if t in RESEARCH:
   self._research();return
  # A genuine product follow-up is not a user-condition conflict.
  if self.researched and re.search(r'[？?]|为什么|有什么依据|怎么选|哪款|哪个|如何|是否支持',t) and not re.search(r'改成|改为|调整|换成|预算.*还是|使用地.*还是|确认.*不对',t):
   self._follow(t);return
  # Conflicting and negative answers are resolved before a generic command.
  clashes=conflicts_in(t)
  if clashes:
   self.conflicts.update(clashes)
   for k in clashes:self.proposed.pop(k,None)
   self._invalidate_result();self.notice='有条件还不明确，请回答当前这一项。';return
  if t in UNKNOWN:
   self._mark_unknown(f,t);return
  a=short_amount(t)
  if a is not None and 'budget_max_cny' in self.proposed and not self.conflicts:
   self.proposed['budget_max_cny']={'value':a,'source':t,'kind':'本人纠正草案'}
   self._invalidate_result();self.notice='预算草案已改，请确认。';return
  # Questions after a result must be answered, not parsed as an edit.
  if re.search(r'[？?]|为什么|有什么依据|怎么选|哪款|哪个|如何|是否支持',t) and not re.search(r'改成|改为|调整|换成',t):
   self._follow(t);return
  explicit=bool(re.search(r'改成|改为|调整|改到|修改|不是.*而是',t))
  _,p,issues,cl=proposal(t,c.get('category') or self.proposed.get('category',{}).get('value'))
  if explicit and re.search(r'用途|用来|主要用',t):
   p['usage']={'value':t,'source':t,'kind':'本人明确修改用途'}
  else:p.pop('usage',None)
  p.pop('category',None)
  if explicit and re.search(r'地区|使用地|使用地点',t) and 'device_deployment_region' not in p:
   try:p['device_deployment_region']={'value':self._value('device_deployment_region',t),'source':t,'kind':'明确修改'}
   except ValueError:
    self.conflicts.add('device_deployment_region');self._invalidate_result();self.notice='请明确新的实际使用地。';return
  if explicit and not p:
   for k,n in NAMES.items():
    if n in t and k!='category':
     try:p[k]={'value':self._value(k,t),'source':t,'kind':'明确修改'}
     except ValueError:pass
  if explicit and p:
   for k,x in p.items():
    if c.get('category'):
     self._commit(k,x['value'],x['source'])
    else:self.proposed[k]=x;self._invalidate_result()
   self.notice='已修改需求，之前的研究结果不再有效。';return
  # A short answer is bound to the actual outstanding question, not arbitrary fields.
  if f:
   try:
    if f in p:val=p[f]['value']
    else:val=self._value(f,t)
    if set(p)-{f}:raise ValueError('非当前或混合条件须确认')
    if f in self.conflicts and not c.get('category'):
     self.proposed[f]={'value':val,'source':t,'kind':'澄清草案'};self.conflicts.discard(f);self._invalidate_result()
    else:self._commit(f,val,t)
    self.notice='已记下。';return
   except (ValueError,TypeError):pass
  if p:
   self.proposed.update(p);self._invalidate_result();self.notice='补充条件已整理，请确认。';return
  self.notice='请回答当前这一项；也可以输入“暂不确定”。' if f else '请确认或修改当前需求。'
 def view(self):
  v=super().view();f=self._field()
  phase='ended' if not self.active else 'unsupported' if self.route=='unsupported' else 'clarify' if self.route!='supported' else 'ask' if self.conflicts else 'confirm' if self.proposed else 'result' if self.researched else 'ask' if f else 'research'
  if phase=='result':f=''
  q=QS.get(f,'')
  if f in self.conflicts:q='请明确'+NAMES.get(f,LABELS.get(f,f))+'，以哪个条件为准？'+('（请输入一个预算金额）' if f=='budget_max_cny' else '')
  if phase=='confirm':q='我理解的需求正确吗？可以直接修改其中一项。'
  if phase=='clarify':q='你想解决什么问题？可以直接描述，不必先选商品。'
  if phase=='unsupported':q='目前没有这个领域的研究能力。要补充目标、改选商品，还是结束？'
  actions={'ended':'发送','clarify':'发送','unsupported':'发送','confirm':'确认这些需求','ask':'发送回答','research':'开始研究','result':'发送追问'}
  hints={'ended':'说说你想买什么或想解决什么问题','clarify':'描述你的问题或商品','unsupported':'例如：改成打印机 / 结束','confirm':'直接输入修改内容，例如：预算改成500元','ask':('例如：500元' if f=='budget_max_cny' else '直接回答当前问题，或说暂不确定'),'research':'输入开始研究','result':'继续追问，或输入修改后的需求'}
  opts=[]
  if phase=='ask':
   if f in BOOL_FIELDS:opts=[('需要 / 是','是'),('不需要 / 否','否')]
   elif f=='idle_weeks_pattern':opts=[('经常连续多周不用','经常连续多周不用'),('通常每周都会用','通常每周都会用')]
   elif f=='wechat_workflow':opts=[('微信小程序直接打印','微信小程序直接打印'),('转到厂商App','文件转存厂商App')]
   opts.append(('暂不确定','暂不确定'))
   if not self.conflicts:opts.append(('接受未知，先研究','接受未知，先研究'))
  if self.conflicts or self.proposed:
   v['facts']=[];v['result']=''
  v.update(phase=phase,primary_action=actions[phase],input_hint=hints[phase],field=f,question=q,answer=self.answer,unknown_fields=sorted(self.unknown),conflict_fields=sorted(self.conflicts),choices=opts,version=self.version)
  if phase=='result':
   v['next_steps']=list(dict.fromkeys(v.get('next_steps',[])+['未知条件：'+('、'.join(NAMES.get(k,k) for k in sorted(self.unknown)) or '无显式暂缓')+'；这些条件未被认定满足。']))
  return v
 def summary(self):
  v=self.view();lines=[]
  if self.original and self.active:lines.append('需求原话（历史描述，以当前已确认条件为准）：'+str(v['confirmed'].get('usage',self.original)))
  if v['proposed']:lines.append('待确认：'+'；'.join(NAMES.get(k,LABELS.get(k,k))+'：'+display(x['value']) for k,x in v['proposed'].items() if k!='usage'))
  if v['confirmed']:lines.append('已确认：'+'；'.join(NAMES.get(k,LABELS.get(k,k))+'：'+display(x) for k,x in v['confirmed'].items() if k!='usage'))
  if v['phase']=='result':
   r=v['result'];items=[l for l in r.splitlines() if l.startswith(('整体取舍','Brother HL','HP M'))]
   if items:lines.extend(items[:3])
   else:lines.append('当前没有足够的型号证据。')
   lines.extend(v['next_steps'][:1]);lines.append('未知条件：'+('、'.join(NAMES.get(k,k) for k in v['unknown_fields']) or '无显式暂缓')+'。缺证不等于不支持；实际价格、库存和配置待核，不能直接购买。')
  if v['answer']:lines.append(v['answer'])
  if self.notice:lines.append(self.notice)
  return '\n\n'.join(lines)
 def sources(self):
  v=self.view()
  return v['result'] if v['phase']=='result' and v['result'] else '尚无当前研究资料。'
