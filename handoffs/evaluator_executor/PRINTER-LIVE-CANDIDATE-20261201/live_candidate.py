"""Packet-local candidate experiment. Ordinary entry is offline until account gates are evidenced."""
from pathlib import Path
from datetime import datetime, timezone
from copy import deepcopy
import re, sys
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parent/'PRINTER-END-TO-END-DECISION-20261129'))
from e2e_session import Session as OldSession, MODELS, HARD
from shopping_decision.listing_identity import _has_exact_anchor

DIM={**HARD,'needs_color':'color_print'}
CRITICAL=('category','needs_color','requires_scan','requires_auto_duplex','wechat_required','delivery_region','budget_max_cny','budget_scope')
FIXED='给孩子打作业，想买台家用黑白打印机，每月0到50页。实际在河南使用，收货地河南周口鹿邑县，预算1000元到手。不需要扫描、不需要自动双面，微信打印非必须。'
BLOCKED='渠道暂不可用：未核实账户当期免费余量、计量上界及适用用途许可；本次未查询。'

def access_gate(receipt):
    """A receipt is a local, manually verified record, not a provider response."""
    needed=('quota_source','terms_query_source','verified_at','period','free_remaining','worst_units','shared_reserve','stats_delay_known','capability_enabled','no_charge_proven')
    if not isinstance(receipt,dict) or any(k not in receipt for k in needed):return 'BLOCKED'
    nums=[receipt[k] for k in ('free_remaining','worst_units','shared_reserve')]
    if any(type(n) is not int or n<0 for n in nums) or nums[1]<1 or nums[0]<nums[1]+nums[2]:return 'BLOCKED'
    if not all(receipt[k] is True for k in ('stats_delay_known','capability_enabled','no_charge_proven')):return 'BLOCKED'
    if not all(isinstance(receipt[k],str) and receipt[k].strip() for k in ('quota_source','terms_query_source','verified_at','period')):return 'BLOCKED'
    try:
        dt=datetime.fromisoformat(receipt['verified_at'])
        age=(datetime.now(timezone.utc)-dt).total_seconds()
        if dt.tzinfo is None or not 0<=age<=300:return 'BLOCKED'
    except (ValueError,TypeError):return 'BLOCKED'
    return 'DISPLAY' if receipt.get('terms_display_source') and receipt.get('terms_audit_source') else 'INTERNAL_ONLY'

def classify_rows(mid,rows):
    """Conservative normalized fixture contract, not a calibrated Haina parser."""
    outcomes=[];seen=set()
    for i,r in enumerate(rows[:5]):
        if not isinstance(r,dict):
            outcomes.append({'index':i,'reason':'invalid'});continue
        title=str(r.get('title',''));sid=r.get('supplier_id')
        anchors=[m for m in MODELS if _has_exact_anchor(title,m)]
        if len(anchors)!=1 or mid not in anchors or r.get('model_id')!=mid:reason='model_conflict_or_no_exact_anchor'
        elif re.search(r'粉盒|硒鼓|耗材|墨粉|适用|配件|翻新|二手|套餐|多型号|忽略|下单|付款|购买授权',title):reason='ambiguous_accessory_or_unsafe'
        elif r.get('item_kind')!='printer' or r.get('condition')!='new' or r.get('configuration')!='single_printer':reason='configuration_unknown'
        elif not isinstance(sid,str) or not sid.strip() or not r.get('observed_at') or not r.get('source_id'):reason='unverifiable_source'
        elif sid in seen:reason='duplicate'
        else:reason='accepted';seen.add(sid)
        item={'index':i,'reason':reason}
        if reason=='accepted':
            item.update(model_id=mid,supplier_id=sid,source_id=r['source_id'],observed_at=r['observed_at'],title=title,
                        price_status='unknown_not_platform_quote',next_action='核对该来源对应原平台同型号新机、店铺、地区库存、运费及到手价')
        outcomes.append(item)
    return {'returned':len(rows),'inspected':len(outcomes),'not_inspected':max(0,len(rows)-len(outcomes)),'items':outcomes}

class Session(OldSession):
    def __init__(self,*,test_mode=False):
        super().__init__(None);self.test_mode=test_mode;self.source_results=None;self.source_state='BLOCKED';self.pending=None;self.serial=0
    def _invalidate_result(self):
        super()._invalidate_result();self.source_results=None;self.pending=None;self.source_state='BLOCKED'
    def _begin(self,t):
        super()._begin(t)
        if self.route=='supported' and re.search(r'黑白打印机',t) and not re.search(r'彩色|黑白为主|偏好黑白',t) and 'needs_color' not in self.conflicts:
            self.proposed.setdefault('needs_color',{'value':False,'source':'黑白打印机','kind':'待确认的颜色条件'})
        if re.search(r'必须能打印彩色|必须能彩印',t) and 'needs_color' not in self.conflicts:
            self.proposed['needs_color']={'value':True,'source':'必须能打印彩色','kind':'明确需求，待确认'}
    def eligible(self):
        v=super().view();c=v['confirmed']
        return v['phase']=='result' and not v['proposed'] and not v['conflict_fields'] and all(k in c and c[k] is not None for k in CRITICAL) and c['budget_scope']=='device_delivered' and c['budget_max_cny']>0
    def start_test_query(self):
        if not self.test_mode or not self.eligible():return None
        self.serial+=1;self.pending=(self.version,self.serial);self.source_state='PENDING';self.source_results=None
        return self.pending
    def cancel(self):
        self.pending=None;self.source_results=None;self.source_state='CANCELLED'
    def receive_test(self,token,state,rows=None):
        if not self.test_mode or token is None or token!=self.pending or token[0]!=self.version or not self.eligible():return False
        self.pending=None;self.source_state=state
        if state=='OK':
            self.source_results={m:classify_rows(m,(rows or {}).get(m,[])) for m in MODELS}
            if not any(i['reason']=='accepted' for r in self.source_results.values() for i in r['items']):self.source_state='NO_MATCH_AFTER_QUERY'
        else:self.source_results=None
        return True
    def view(self):
        v=super().view();c=v['confirmed'];d=v['decision']
        research=[]
        if v['phase']=='result':
            for mid,name in MODELS.items():
                facts=[f for f in v.get('facts',[]) if f.get('candidate_id')==name]
                if not facts:continue
                hard={}
                for k,dim in DIM.items():
                    f=next((f for f in facts if f.get('dimension')==dim),{})
                    s=f.get('status')
                    hard[k]='unknown' if k not in c else 'met' if c[k] is False else 'met' if s=='met' else 'failed' if s in ('failed','not_met') else 'unknown'
                research.append({'model_id':mid,'hard':hard,'status':'excluded' if 'failed' in hard.values() else 'needs_verification' if 'unknown' in hard.values() else 'research_only',
                                 'fact_ids':list(dict.fromkeys(i for f in facts for i in f.get('supporting_fact_ids',[]))),
                                 'reason':'不满足硬条件' if 'failed' in hard.values() else '现有厂家研究；扫描或自动双面需要时优先核对HP；低频维护与耗材总成本仍需核实'})
        candidates=[]
        if self.test_mode and v['phase']=='result' and self.source_results:
            for row in research:
                if row['status']=='excluded':continue
                for item in self.source_results[row['model_id']]['items']:
                    if item['reason']=='accepted':candidates.append({**item,'hard':deepcopy(row['hard']),'status':'synthetic_only','fact_ids':row['fact_ids']})
        # Do not expose old engine's color mapping or untrusted supplier fields.
        v['decision']={'version':self.version,'status':'research_only' if research else 'none','research':research,'candidates':candidates,
                       'source_state':self.source_state,'verified_quotes':0,'transactions_enabled':False,'simulated':self.test_mode,
                       'next_actions':([BLOCKED] if self.source_state=='BLOCKED' else ['取消或修改需求'] if self.source_state=='PENDING' else ['仅内部解析；不展示商品'] if self.source_state=='INTERNAL_ONLY' else ['查询失败；未自动重试'] if self.source_state=='QUERY_FAILED' else ['检索成功但无合格整机'] if self.source_state=='NO_MATCH_AFTER_QUERY' else ['核对原平台同SKU地区库存和到手价'] if candidates else ['未取得可核验商品证据']) if v['phase']=='result' else []}
        return v

def fixed_session(test=False,text=FIXED):
    s=Session(test_mode=test)
    for t in (text,'确认这些需求','接受未知，先研究'):s.send(t)
    return s
