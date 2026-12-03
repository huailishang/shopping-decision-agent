"""Version-bound read-only decision orchestration. Existing research and quote gates remain authoritative."""
from pathlib import Path
from copy import deepcopy
from datetime import datetime, timezone
import sys,re,json,argparse
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parents[2]))
sys.path.insert(0,str(H.parent/'PRINTER-GUIDED-DIALOGUE-20261129'))
from guided_session import Session as Guided, NAMES, QS, display
from shopping_decision.retail import assess_quote, TARGETS
from shopping_decision.listing_identity import _has_exact_anchor

MODELS={'HL-L1238W':'Brother HL-L1238W','M232dw':'HP M232dw'}
HARD={'needs_color':'color','requires_scan':'scan','requires_auto_duplex':'auto_duplex','wechat_required':'wechat_miniprogram'}
HUMAN={**NAMES,'delivery_region':'收货地','budget_scope':'预算口径','wechat_workflow':'微信打印方式'}
def human(k):return HUMAN.get(k,k)
def decide_with_evidence(confirmed,evidence,now=None):
    now=now or datetime.now(timezone.utc)
    simulated=evidence.get('mode')=='synthetic'
    d={'version':evidence.get('version',0),'status':'none','candidates':[],'preferred':None,'alternative':None,'next_actions':[],'simulated':simulated,'transactions_enabled':False}
    if evidence.get('conflicts'):
        d.update(status='blocked',next_actions=['先解决互相冲突的需求，再重新研究。']);return d
    if confirmed.get('category')!='printer':return d
    for row in evidence.get('listings',[]):
        mid=row.get('model_id')
        if mid not in MODELS:continue
        q=row.get('quote')
        gate=assess_quote(q,model_id=mid,delivery_region=confirmed.get('delivery_region'),budget_scope=confirmed.get('budget_scope'),budget_max_cny=confirmed.get('budget_max_cny'),now=now)
        failed=list(row.get('hard_failed',[]));unknown=list(row.get('hard_unknown',[]))
        for k in HARD:
            if k not in confirmed or (confirmed[k] is True and k not in row.get('hard_met',[])):unknown.append(k)
        if confirmed.get('budget_max_cny') is None or not confirmed.get('delivery_region') or confirmed.get('budget_scope')!='device_delivered':unknown.append('到手预算/收货地')
        if confirmed.get('wechat_required') is True and not confirmed.get('wechat_workflow'):unknown.append('微信使用方式')
        verified=(row.get('identity_verified') is True and row.get('all_hard_requirements_verified') is True and not failed and not unknown and gate['status']=='verified_within_budget' and (simulated or row.get('source_kind')=='direct_platform_page') and isinstance(q,dict) and q.get('source_url')==row.get('source_url'))
        status='verified' if verified else 'excluded' if failed or gate['status']=='verified_over_budget' else 'needs_verification'
        reasons=list(row.get('reasons',[]))
        if failed:reasons.append('不满足：'+'、'.join(map(human,failed)))
        if unknown:reasons.append('尚需确认或取证：'+'、'.join(map(human,dict.fromkeys(unknown))))
        if not row.get('identity_verified'):reasons.append('实际所售型号及配置尚未核实')
        if not verified:reasons.append('缺少同地区有效到手价/库存/完整销售证据' if gate['status']!='verified_over_budget' else '到手价超过预算')
        x={'model_id':mid,'status':status,'reasons':reasons or ['已通过硬条件及报价核查'],'evidence_ids':list(row.get('evidence_ids',[])),'quote':deepcopy(q) if verified else None,'quote_gate':gate}
        if row.get('source_url'):x['product_url']=row['source_url']
        d['candidates'].append(x)
    valid=[x for x in d['candidates'] if x['status']=='verified']
    if valid:
        valid.sort(key=lambda x:x['quote_gate']['delivered_total_minor'])
        d.update(status='verified_recommendation',preferred=valid[0]['model_id'],alternative=valid[1]['model_id'] if len(valid)>1 else None,next_actions=['按已核验的到手价比较；耗材及维护成本未知时不作耐用排名。','购买前重新核实报价有效期；此处不下单。'])
    else:
        d.update(status='conditional' if d['candidates'] else 'blocked',next_actions=['未形成购买推荐。先核实同型号商品详情、实际销售配置和收货地区。','请打开待核商品页面，或粘贴公开商品详情链接及型号；核实到手总价、库存、运费和必要配件。搜索页不能代替商品。'])
        if any(confirmed.get(k) is True for k in ('requires_scan','requires_auto_duplex')):d['next_actions'].insert(1,'有扫描或自动双面需求时，依据现有厂家资料优先核查 HP M232dw；并非可买结论。')
    return d

class Session(Guided):
    def __init__(self,provider=None):
        super().__init__();self.provider=provider;self._ev=None;self._ev_version=-1;self.extra={};self.extra_proposed={};self.delta=''
    def _invalidate_result(self):
        super()._invalidate_result();self._ev=None;self._ev_version=-1
    def _begin(self,t):
        self.extra={};self.extra_proposed={};super()._begin(t)
        # Interpret the purpose as a question to clarify, not a confirmed feature.
        if re.search(r'收据|票据|纸质',t) and re.search(r'文件|电脑|电子',t):
            self.proposed.setdefault('requires_scan',{'value':True,'source':t,'kind':'用途推断，待确认'})
        if re.search(r'闲着|闲置|长期不用|几个月不用',t):
            self.proposed.setdefault('idle_weeks_pattern',{'value':'often_long','source':t,'kind':'使用情况，待确认'})
        m=re.search(r'(?:收货地(?:是|为)?|收货)[:：]?\s*(河南(?:省)?周口(?:市)?鹿邑县|河南|北京|上海|广东)',t)
        if m:self.extra_proposed['delivery_region']=m[1]
        if re.search(r'到手(?:整机)?预算|预算.*到手',t):self.extra_proposed['budget_scope']='device_delivered'
    def _confirm_all(self):
        super()._confirm_all()
        if not self.conflicts and not self.proposed and self._c().get('category'):
            self.extra.update(self.extra_proposed);self.extra_proposed={}
    def _keys(self):
        keys=super()._keys()
        if self._c().get('category')=='printer':
            # Only ask these explicit sale conditions after the ordinary usage questions.
            keys+=['delivery_region','budget_scope']
        return keys
    def _c(self):
        return {**super()._c(),**self.extra}
    def _value(self,f,t):
        if f=='delivery_region':
            m=re.fullmatch(r'(?:收货地(?:是|为|改成|改为)?[:：]?)?\s*(河南(?:省)?周口(?:市)?鹿邑县|河南|北京|上海|广东)',t)
            if m:return m[1]
            raise ValueError('请确认收货省市县')
        if f=='budget_scope':
            if t in ('到手整机','到手价','整机到手价','到手整机预算','包含运费的整机'):return 'device_delivered'
            raise ValueError('请明确预算是否含整机到手费用')
        return super()._value(f,t)
    def _commit(self,f,v,raw):
        if f in ('delivery_region','budget_scope'):
            self.extra[f]=v;self.unknown.discard(f);self.conflicts.discard(f);self._invalidate_result()
        else:super()._commit(f,v,raw)
    def _mark_unknown(self,f,raw):
        if f in ('delivery_region','budget_scope'):
            self.extra.pop(f,None);self.unknown.add(f);self._invalidate_result()
        else:super()._mark_unknown(f,raw)
    def send(self,raw):
        before=deepcopy(self._c());t=raw.strip();was_researched=self.researched
        if self.researched and self.provider and 'https://' in t and not re.search(r'付款|下单|购买授权',t):
            url=re.search(r'https://item\.jd\.com/[0-9]{6,20}\.html(?![?/#0-9A-Za-z])',t)
            mids=[mid for mid in MODELS if _has_exact_anchor(t,mid)]
            if url and len(mids)==1 and self.provider.add_target(mids[0],url.group()):
                self._ev_version=-1;self.notice='已接收公开商品链接，重新核查销售身份及报价。'
            else:
                self.notice='请提供不含个人参数的京东公开商品详情链接及准确型号；不会访问其他地址。';return
        elif self.active and re.match(r'^(?:把)?收货地(?:改成|改为)',t):
            try:self._commit('delivery_region',self._value('delivery_region',t.removeprefix('把')),t)
            except ValueError:self.conflicts.add('delivery_region');self._invalidate_result()
        else:super().send(raw)
        if not self.active:self.extra={};self.extra_proposed={}
        after=self._c()
        changes=[NAMES.get(k,{'delivery_region':'收货地','budget_scope':'预算口径'}.get(k,k))+'：'+display(v) for k,v in after.items() if k!='usage' and before.get(k)!=v]
        self.delta='；'.join(changes)
        if self.active and self.route=='supported' and not self.proposed and not self.conflicts and not self._missing() and not self.researched and not was_researched:self._research()
        if self.researched and self._ev_version!=self.version:
            v=super().view()
            rows=[]
            for mid,name in MODELS.items():
                facts=[f for f in v.get('facts',[]) if f.get('candidate_id')==name]
                if not facts:continue
                met=[];unknown=[];failed=[]
                for k,dim in HARD.items():
                    if k not in after:unknown.append(k)
                    elif after[k] is False:met.append(k)
                    else:
                        f=next((f for f in facts if f.get('dimension')==dim),{})
                        if f.get('status')=='met':met.append(k)
                        elif f.get('status') in ('not_met','failed'):failed.append(k)
                        else:unknown.append(k)
                rows.append({'model_id':mid,'source_kind':'model_research','identity_verified':False,'quote':None,'hard_met':met,'hard_unknown':unknown,'hard_failed':failed,'all_hard_requirements_verified':not unknown and not failed,'evidence_ids':list(dict.fromkeys(i for f in facts for i in f.get('supporting_fact_ids',[]))),'reasons':['厂家资料支持的型号研究，不等于销售商品证据']})
            if self.provider and rows:
                for r in self.provider(after):
                    base=next((b for b in rows if b['model_id']==r['model_id']),None)
                    if base:base.update(r)
            self._ev={'mode':'live','version':self.version,'listings':rows};self._ev_version=self.version
    def view(self):
        v=super().view();v['confirmed']=self._c()
        if self.extra_proposed:v['proposed'].update({k:{'value':val,'source':'明确输入','kind':'待确认'} for k,val in self.extra_proposed.items()})
        if v['field']=='delivery_region':v['question']='商品实际收货到哪个省市县？（不是打印机使用地）'
        if v['field']=='budget_scope':v['question']='预算是否为含运费和必要配件的整机到手价？可回答“到手整机”。'
        ev=self._ev if self._ev_version==self.version and v['phase']=='result' else {'version':self.version,'listings':[],'conflicts':v['conflict_fields']}
        v['decision']=decide_with_evidence(v['confirmed'],ev)
        if v['phase']!='result' and not v['conflict_fields']:v['decision'].update(status='none',candidates=[],next_actions=[])
        v['delta']=self.delta
        return v
    def summary(self):
        v=self.view()
        if v['proposed']:return '待确认：'+'；'.join(human(k)+'：'+('整机到手价' if k=='budget_scope' and x['value']=='device_delivered' else display(x['value'])) for k,x in v['proposed'].items() if k!='usage')+'\n'+v['question']
        c=v['confirmed']
        focus=[]
        if 'budget_max_cny' in c:focus.append('预算 '+str(c['budget_max_cny'])+' 元')
        if 'needs_color' in c:focus.append('需彩色' if c['needs_color'] else '黑白即可')
        if 'monthly_pages_range' in c:focus.append('每月 '+str(c['monthly_pages_range'][0])+'–'+str(c['monthly_pages_range'][-1])+' 页')
        if c.get('device_deployment_region'):focus.append('使用地 '+c['device_deployment_region'])
        if c.get('delivery_region'):focus.append('收货地 '+c['delivery_region'])
        return '\n'.join(x for x in [('当前已确认：'+'；'.join(focus)) if focus else '',self.notice,('本轮变化：'+self.delta+'。影响：重新核查适用型号与费用。') if self.delta else '',v['question']] if x)

def main():
    p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--role',choices=['executor','evaluator'],default='executor');a=p.parse_args()
    if a.live:
        from public_discovery import PublicDiscovery
        provider=PublicDiscovery(a.role)
        s=Session(provider)
        for t in ('想买家用打印机，黑白，每月0到50页，实际在河南使用，预算1000元到手，收货地河南周口鹿邑县，不需要扫描，不需要自动双面，微信打印非必须','确认这些需求','接受未知，先研究'):s.send(t)
        v=s.view();provider.receipt(v)
        print(json.dumps({'confirmed':v['confirmed'],'decision':v['decision'],'attempt_count':len(provider.attempts)},ensure_ascii=False))
        return 0 if v['decision']['status']=='verified_recommendation' else 1
    return 0
if __name__=='__main__':sys.exit(main())
