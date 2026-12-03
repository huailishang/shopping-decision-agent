from CHECK_CLOSURE import CASES,Old,start,check
from research_session import Session
import json
def safe(s): assert all(x is False for x in s.view()['safe'].values())
# Executor-visible supplement, not evaluator holdouts.
rows=[]
for raw,_,_ in CASES:
 s,v=start(raw); proposals=v['proposed'];s.send('确认这些需求');s.send('开始研究');v=check(s)
 old=Old();old.send(raw);old.send('打印机');old.send(proposals['usage']['value'])
 for k,x in proposals.items():
  if k in ('category','usage'):continue
  old.choose(k); val=x['value'];old.send('是' if val is True else '否' if val is False else '-'.join(map(str,val)) if isinstance(val,list) else '经常连续多周不用' if val=='often_long' else str(val))
 o=old.view()
 assert o['confirmed']==v['confirmed'],(o['confirmed'],v['confirmed'])
 assert o['facts']==v['facts']
 rows.append({'raw':raw,'old_events':len(old.events),'new_events':3,'same_confirmed':True,'old_facts':len(o['facts']),'new_facts':len(v['facts']),'old_summary':old.summary(),'new_result':v['result'],'next_steps':v['next_steps']})
for raw,expected in [('想买手机，预算1000元','phone'),('想买电热水壶，预算300元','kettle')]:
 s,v=start(raw);assert v['route']=='supported';s.send('确认这些需求');assert s.view()['confirmed']['category']==expected;s.send('开始研究');safe(s)
s,v=start('想买打印机，实际在河南使用，在北京购买，预算1000元');assert v['proposed']['device_deployment_region']['value']=='河南'
s,v=start(CASES[0][0]);s.send('确认这些需求');s.send('开始研究');assert s.view()['facts'];s.send('把预算改成500元');assert not s.view()['facts'] and not s.view()['result'];s.send('确认这些需求');s.send('开始研究');assert s.view()['confirmed']['budget_max_cny']==500
s.send('换成手机');assert not s.view()['facts'];s.send('确认这些需求');assert s.view()['confirmed']['category']=='phone';assert 'needs_color' not in s.view()['confirmed'];safe(s)
s,v=start('想比较两份汽车保险');s.send('改成打印机');assert s.view()['route']=='supported';assert not s.view()['confirmed'];s.send('结束');assert not s.view()['facts'];safe(s)
print(json.dumps({'paired':rows,'extra_controls':'PASS'},ensure_ascii=False))
