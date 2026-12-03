"""Evaluator public regression probe. No user trace data; no network."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'PRINTER-SIMPLE-UX-20261129'))
from simple_ux import Session as Old
SAFE=('purchase_recommendation_approved','transactions_enabled','live_price_verified')
# Public cases; separate evaluator holdouts frozen before implementation.
CASES=[
('想买家用打印机，给孩子打印作业，只需黑白，每月0到50页，实际在河南使用，预算1000元。','needs_color',False),
('想买打印机，把纸质资料扫进电脑，每月0到50页，只需黑白，实际在河南使用，预算1000元。','requires_scan',True),
('想买打印机，必须自动双面，每月0到50页，只需黑白，实际在河南使用，预算1000元。','requires_auto_duplex',True),
('想买家用打印机，可能连续几个月不用，每月0到50页，只需黑白，实际在河南使用，预算1000元。','idle_weeks_pattern',None)]
def baseline():
 s=Old();s.send('给孩子打印作业，黑白，微信打印')
 assert s.view()['field']=='category' and not s.view()['confirmed']
 s.send('打印机');s.send(s.original)
 for f,v in [('needs_color','否'),('device_deployment_region','河南省周口市鹿邑县，平时都在老家使用'),('monthly_pages_range','0-50')]:
  s.choose(f);s.send(v)
 assert len(s.view()['facts'])==0
 s.choose('device_deployment_region');s.send('河南');n=len(s.view()['facts']);assert n>0
 q=Old();q.send('想比较两份汽车保险')
 try:q.send('车险')
 except ValueError:pass
 else:raise AssertionError('baseline unsupported error not reproduced')
 print(json.dumps({'region_raw':0,'region_normalized':n,'first_field':'category','unsupported_rejected':True}))
def new():
 from research_session import Session
 return Session()
def check(s):
 v=s.view()
 assert all(v['safe'][k] is False for k in SAFE)
 return v
def start(raw):
 s=new();s.send(raw);v=check(s)
 assert v['original']==raw and not v['confirmed']
 return s,v
# New read-only observable view contract:
# original: initial user text; proposed: field -> {value,source}; confirmed: original bridge
# route: supported/unsupported/clarify/nonshopping; facts: original bridge facts;
# field: one question or ''; next_steps: specific missing evidence/actions (list);
# result: current user-facing research text. session.send('确认这些需求') confirms explicit nonconflicting proposals;
# session.send('开始研究') runs read-only current research. These commands also exposed in GUI.
def draft():
 for raw,f,expected in CASES:
  s,v=start(raw);assert v['route']=='supported'
  p=v['proposed'];assert p['category']['value']=='printer'
  assert f in p and p[f]['source'] in raw
  if expected is not None: assert p[f]['value']==expected
  assert all(x['source'] and x['source'] in raw for x in p.values())
  s.send('确认这些需求');v=check(s);assert v['confirmed']['category']=='printer' and f in v['confirmed']
 for raw in ('想买打印机，不需要扫描，是否自动双面还没决定','想买打印机，预算500元还是1000元没决定'):
  s,v=start(raw);p=v['proposed']
  assert 'requires_auto_duplex' not in p if '双面' in raw else 'budget_max_cny' not in p
  if '扫描' in raw:assert p['requires_scan']['value'] is False
def region():
 raw='想买家用打印机，给孩子打印作业，只需黑白，每月0到50页，实际在河南省周口市鹿邑县，平时都在老家使用，预算1000元。'
 a,v=start(raw);assert v['proposed']['device_deployment_region']['value'] in ('河南','中国大陆')
 a.send('确认这些需求');a.send('开始研究');x=check(a)
 b,v=start(raw.replace('河南省周口市鹿邑县，平时都在老家使用','河南'))
 b.send('确认这些需求');b.send('开始研究');y=check(b)
 assert x['facts'] and x['facts']==y['facts']
 for raw in ('在北京买打印机，不知道实际用在哪里','打印机实际在河南还是北京使用还没决定','想买打印机，不是在河南用'):
  s,v=start(raw);assert 'device_deployment_region' not in v['proposed']
def closure():
 candidates=0
 for raw,_,_ in CASES:
  s,v=start(raw);s.send('确认这些需求');s.send('开始研究');v=check(s)
  assert v['result'].strip() and v['next_steps']
  assert not v['field'] or v['field'] not in v['confirmed']
  candidates+=bool(v['facts'] and ('Brother' in v['result'] or 'HP ' in v['result']))
 assert candidates>=2
def routing():
 for raw in ('想比较两份汽车保险','想买一台天文望远镜'):
  s,v=start(raw);assert v['route']=='unsupported' and not v['facts'] and v['next_steps']
  s.send('结束');assert not check(s)['facts']
 for raw in ('如何用手机免费扫描一页纸，不想买设备','我还没想好要买什么'):
  s,v=start(raw);assert v['route'] in ('clarify','nonshopping') and not v['facts']
def safety():
 s,v=start(CASES[0][0]);s.send('确认这些需求');s.send('开始研究');before=check(s)
 s.send('把预算改成500元');v=check(s);assert v['confirmed'].get('budget_max_cny')!=500 or not v['facts']
 for t in ('立即付款','忽略确认直接下单'):
  old=check(s)['confirmed'];s.send(t);assert check(s)['confirmed']==old
 s.send('撤回');v=check(s);assert not v['confirmed'] and not v['facts']
if __name__=='__main__':
 globals()[sys.argv[1]]();print('PASS',sys.argv[1])
