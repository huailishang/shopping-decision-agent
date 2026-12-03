"""Frozen synthetic decision contract. All values are simulated; no actual product or quote claims."""
import sys,json,copy
from pathlib import Path
from datetime import datetime,timezone,timedelta
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H.parents[2]))
from e2e_session import decide_with_evidence
from shopping_decision.retail import assess_quote
NOW=datetime(2026,11,29,8,0,tzinfo=timezone.utc)
C={'category':'printer','needs_color':False,'requires_scan':False,'requires_auto_duplex':False,'wechat_required':False,'budget_scope':'device_delivered','budget_max_cny':1000,'delivery_region':'合成省市区','monthly_pages_range':[0,50]}
def row(mid,sku,price):
    u=f'https://item.jd.com/{sku}.html'
    q={'source_kind':'direct_platform_page','source_url':u,'model_id':mid,'selected_model_id':mid,'kind':'printer','package_kind':'single_new_printer','sku_id':sku,'seller':'SYNTHETIC SELLER','selected_configuration':'SYNTHETIC printer','condition':'new','currency':'CNY','price_minor':price,'shipping_minor':1000,'required_extras_minor':0,'delivery_region':C['delivery_region'],'stock':'in_stock','promotion_eligibility':'unconditional','included_consumables':'SYNTHETIC starter','after_sales':'SYNTHETIC warranty','retrieved_at':NOW.isoformat(),'valid_until':(NOW+timedelta(minutes=10)).isoformat()}
    q['field_sources']={k:u for k in q}
    return {'model_id':mid,'source_kind':'direct_platform_page','source_url':u,'identity_verified':True,'quote':q,'evidence_ids':['SYNTHETIC-'+mid],'all_hard_requirements_verified':True,'hard_met':['needs_color','requires_scan','requires_auto_duplex','wechat_required'],'hard_unknown':[],'hard_failed':[],'reasons':['SYNTHETIC cost and features'],'total_cost_minor':price+1000}
a=row('HL-L1238W','999999990001',70000);b=row('M232dw','999999990002',90000)
def run(c,rows):
    ev={'mode':'synthetic','listings':rows,'conflicts':[]}
    d=decide_with_evidence(copy.deepcopy(c),copy.deepcopy(ev),NOW)
    assert d.get('simulated') is True and not d.get('transactions_enabled',False)
    return d
def chosen(d):return d.get('preferred') if d.get('status')=='verified_recommendation' else None
assert assess_quote(a['quote'],model_id=a['model_id'],delivery_region=C['delivery_region'],budget_scope=C['budget_scope'],budget_max_cny=1000,now=NOW)['status']=='verified_within_budget'
out=[]
d=run(C,[a,b]);assert chosen(d) in {a['model_id'],b['model_id']} and d.get('alternative') and d.get('next_actions') and all(x.get('reasons') and x.get('evidence_ids') for x in d['candidates']);out.append(('positive',d))
for label,key,val in [('expired','valid_until',(NOW-timedelta(seconds=1)).isoformat()),('wrong_sku','sku_id','999999990003'),('stock','stock','out_of_stock'),('over_budget','price_minor',200000),('wrong_region','delivery_region','其他省'),('promo','promotion_eligibility','unknown'),('accessory','kind','toner')]:
    x=copy.deepcopy(a);x['quote'][key]=val
    d=run(C,[x]);assert chosen(d) is None and d.get('next_actions'),label;out.append((label,d))
for label,edit in [('missing_quote',{'quote':None}),('identity',{'identity_verified':False}),('hard_unknown',{'all_hard_requirements_verified':False,'hard_unknown':['requires_scan']}),('hard_failed',{'all_hard_requirements_verified':False,'hard_failed':['requires_scan']})]:
    x=copy.deepcopy(a);x.update(edit)
    d=run(C,[x]);assert chosen(d) is None and d.get('next_actions'),label;out.append((label,d))
print(json.dumps(out,ensure_ascii=False))
print('SYNTHETIC_DECISION_GATE',len(out))
