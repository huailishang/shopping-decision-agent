from guided_session import Session
from CHECK_GUIDED import CASES
import json
rows=[]
def run(name,seq,check):
 s=Session()
 for t in seq:s.send(t)
 v=s.view();check(s,v);rows.append({'name':name,'trace':s.transcript,'last':v})
def a(s,v):assert 'needs_color' not in v['confirmed'] and v['proposed']['requires_scan']['value'] is False
run('other field is not current field',['想买打印机给孩子打印作业','确认这些需求','不需要扫描'],a)
base=[CASES[0][0],'确认这些需求','按已有条件先研究，接受未知']
def b(s,v):assert v['confirmed']['device_deployment_region']=='北京' and not v['result'] and not v['facts'] and '尚无' in s.sources()
run('region correction',base+['把地区改成北京'],b)
def c(s,v):assert v['answer'] and '微信' in v['answer'] and v['facts'] and not v['conflict_fields']
run('wechat followup',base+['是否支持微信打印？'],c)
def d(s,v):assert v['route']=='nonshopping' and not v['confirmed'] and not v['facts'] and not v['result']
run('nonshopping change',base+['我不想买设备，只想用手机扫描'],d)
def e(s,v):assert 'device_deployment_region' in v['conflict_fields'] and not v['facts'] and '使用地' in v['question']
run('multi-deployment conflict',['想买打印机，实际在河南使用，实际在北京使用，在上海购买','开始研究'],e)
def f(s,v):assert v['confirmed']['budget_max_cny']==500 and not v['conflict_fields'] and not v['facts']
run('budget resolve',['想买打印机，预算1000元','确认这些需求','预算1000元还是2000元','500元'],f)
def g(s,v):assert v['confirmed']['usage'].endswith('扫描纸质资料') and not v['facts'] and not v['result']
run('purpose change',base+['把用途改成扫描纸质资料'],g)
def h(s,v):assert v['confirmed']['category']=='phone' and 'needs_color' not in v['confirmed'] and not v['facts']
run('phone switch',base+['换成手机','确认这些需求'],h)
def i(s,v):assert v['confirmed']['category']=='kettle' and not v['facts']
run('kettle retained',['想买电热水壶','确认这些需求'],i)
def j(s,v):assert v['confirmed']['budget_max_cny']==1000 and 'device_deployment_region' in v['conflict_fields'] and not v['facts']
run('negative location',base+['不是在河南用','开始研究'],j)
print(json.dumps(rows,ensure_ascii=False));print('EDGE PASS',len(rows))
