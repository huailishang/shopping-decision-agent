from pathlib import Path
import hashlib,json
p=Path(__file__).resolve().parent
root=Path.cwd()
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
def read(x):return json.loads(x.read_text('utf-8-sig'))
f=p.parent/'review-v4/FREEZE.json'
assert sha(f)=='1b4816a058b26cf10b21bd3d83fd23d9c6c99c9cde135d97eed5216be373a1b1'
assert all(sha(root/n)==v for n,v in read(f)['files'].items())
cur=root/'CURRENT.md'
assert sha(cur)=='7d812bb3dcf4913d441bef25efb679d07e66c02d4f3490b238b05292dd5addd1'
t=json.loads(read(p/'test-final.json')['stdout'])
assert t['exitCode']==0 and t['plugin_autoload_disabled'] and '61 passed' in t['stdout']
def ids(s):return {x.split('::',1)[1].split(' PASSED')[0] for x in s.splitlines() if ' PASSED [' in x}
old=ids((p.parent/'review-v4/suite.txt').read_text('utf-8-sig'))
new=ids(t['stdout'])
assert len(old)==35 and len(new)==61 and old<=new
o=json.loads(read(p/'import-final.json')['stdout'])
assert len(o['observed_shopping_imports_only'])==68 and all(sha(root/n)==v for n,v in o['observed_shopping_imports_only'].items())
prior=read(p.parent/'review-v4/HANDOFF.json')
handoff={**prior,**o,'hub':'N05 PARTIAL_STOP_FOR_EVALUATOR; shared dynamic path paused','source_pins':{'review-v4/FREEZE.json':sha(f),'executor-v4/CANDIDATE.json':sha(p.parent/'executor-v4/CANDIDATE.json')},'old_registration':prior['registration'],'future_cases_not_run':prior['future_cases_not_run']}
with (p/'HANDOFF.json').open('x',encoding='utf8') as out:json.dump(handoff,out,ensure_ascii=False,indent=2)
names=['research_v5.py','test_research_v5.py','before-audit.py.json','before-probes.py.json','test-run.json','run_frozen_suite.py','test-final.json','observe_imports.py','import-observation.json','import-final.json','peer-current.json','REPORT.md','HANDOFF.json','seal.py']
c=p/'CANDIDATE.json'
with c.open('x',encoding='utf8') as out:json.dump({'status':'OFFLINE_DELTA_PASS_FORMAL_BLOCKED','review_freeze_sha256':sha(f),'registration':o['registration'],'tests':61,'previous_ids':35,'new_ids':26,'files':{n:sha(p/n) for n in names},'external_calls':0,'formal_acceptance':False},out,ensure_ascii=False,indent=2)
h=sha(c)
assert all(sha(p/n)==v for n,v in read(c)['files'].items())
with cur.open('ab') as out:out.write(f"""
## 2026-12-14 v5 两项边界修复｜执行者集中交付

Executor [执行报告](handoffs/SHOPPING-REVIEW-20261214/executor-v5/REPORT.md)、[静态交接](handoffs/SHOPPING-REVIEW-20261214/executor-v5/HANDOFF.json)及[候选锁](handoffs/SHOPPING-REVIEW-20261214/executor-v5/CANDIDATE.json) SHA256 {h}。观察锁13/13，原反例复现；原35+新增26=61/61，禁插件复跑通过；澄清前完整校验及撤权/时限复核、两轮严格整数及键集。/3能力升级/2及新实现pin，旧票拒绝迁移；静态导入68文件，未证明生产完整依赖。个人N05共同动态路径暂停，正式BLOCKED及R2 FAIL不变。真实外呼/扣账/交易/跨仓写/提交推送0。下一角色独立评估者集中复核，不继续扩大隔离套件。
""".encode('utf8'))
print('sealed',h,'files',len(names),'old ids',len(old),'new total',len(new),'CURRENT',sha(cur))
