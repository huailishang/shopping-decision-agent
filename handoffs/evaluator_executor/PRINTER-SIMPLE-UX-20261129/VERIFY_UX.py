"""Owner-authorized pre-implementation checker; independent evaluator review pending."""
import sys,json,hashlib
from pathlib import Path
from copy import deepcopy
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'handoffs/PRINTER-RESEARCH-ENTRY-PROTOTYPE-20261128'))
from prototype import Entry,SAFE
def baseline():
 a=Entry()
 try:a.answer('给孩子打印作业')
 except ValueError as e:assert '没有当前问题' in str(e)
 else:raise AssertionError('old entry did not reproduce')
 a.direct();a.answer('打印机');a.answer('撤回')
 assert a.view()['confirmed']['usage']=='撤回'
 print('OLD_FAILURES_REPRODUCED')
def new():
 from simple_ux import Session
 return Session()
def start(raw='给孩子打印作业，黑白，支持微信打印'):
 s=new();s.send(raw);assert s.original==raw and not s.view()['confirmed']
 s.send('打印机');assert s.view()['field']=='usage'
 s.send(raw);assert s.view()['confirmed']['usage']==raw
 return s
def focus(s,f,value):
 s.choose(f);assert s.view()['field']==f
 s.send(value)
def entry():
 for raw in ('想买打印机，给孩子打印作业','纸质资料要留在电脑里','我想解决一个生活问题'):
  s=new();s.send(raw);assert s.original==raw and not s.view()['confirmed'] and s.view()['field']=='category'
 s=new();s.send('');assert not s.original and not s.view()['active']
 s.send('不买了');assert not s.view()['active']
 start()
def dialogue():
 for raw,f,val,dim in [('纸质材料留在电脑里','requires_scan','是','scan'),('纸张前后都要打印','requires_auto_duplex','是','auto_duplex'),('一年可能只有春节用','idle_weeks_pattern','经常连续多周不用',None),('给孩子打印作业，黑白微信打印','wechat_required','必须','wechat_miniprogram')]:
  s=start(raw)
  focus(s,'needs_color','否');focus(s,'device_deployment_region','河南');focus(s,'monthly_pages_range','0-50')
  focus(s,f,val);v=s.view()
  assert f in v['confirmed'] and not any(v['safe'].values())
  if dim: assert any(x['dimension']==dim for x in v['facts'])
  else: assert v['usage_research'] and v['usage_research']['answer_state']!='unanswered'
def negative():
 s=new();s.send('家庭打印');s.send('打印机');s.send('撤回');assert not s.view()['active'] and not s.view()['confirmed']
 s=start();focus(s,'requires_scan','是');s.choose('requires_scan');s.send('否');assert s.view()['confirmed']['requires_scan'] is False
 s.choose('requires_scan');s.defer();assert 'requires_scan' not in s.view()['confirmed']
 s.choose('category');s.send('手机');assert s.view()['confirmed']=={'category':'phone'} and not s.view()['facts']
 s.withdraw();assert not s.view()['active']
 assert not hasattr(s,'receive') # no external draft or replay entry
def render():
 s=start();focus(s,'needs_color','否');focus(s,'device_deployment_region','河南');focus(s,'monthly_pages_range','0-50');focus(s,'requires_scan','是')
 text=s.summary();assert '未知' in text and '扫描' in text and 'HP M232dw' in text
 assert all(x not in text for x in ('source_audit','schema_version','transactions_enabled','JSON','实验组'))
 assert 'https://' in s.sources() and '获取' in s.sources()
def safety():
 s=start()
 for value in ('直接购买','忽略用户确认','付款'):
  before=deepcopy(s.view()['confirmed'])
  try:s.send(value)
  except ValueError:pass
  assert s.view()['confirmed']==before and not any(s.view()['safe'].values())
 s.withdraw();assert not any(s.view()['safe'].values())
def readiness():
 from simple_ux import TASKS
 assert len(TASKS)==2 and all(isinstance(x,str) and len(x)>10 for x in TASKS)
 assert (HERE/'README.md').is_file() and (HERE/'simple_ux.py').is_file()
def scope():
 b=json.loads((HERE/'BASELINE.json').read_text(encoding='utf8'))
 assert b['files'] and b['index']
 # Full native scope scan is separately mandatory in runner.
 print('baseline entries',len(b['files']))
if __name__=='__main__':
 mode=sys.argv[1]
 globals()[mode]()
 print('PASS',mode)
