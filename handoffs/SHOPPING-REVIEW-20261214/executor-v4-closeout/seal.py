from pathlib import Path
import hashlib,json
p=Path(__file__).resolve().parent
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
root=Path.cwd()
cur=root/'CURRENT.md'
assert sha(cur)=='dcddf2aeaba8d2595741240127b59b14e19c2d2816c674ff9828612d25adf70f','CURRENT drift; stop'
parent=p.parent/'executor-v4/CANDIDATE.json'
assert sha(parent)=='81d8f9a595d343468ebefd0659e6697f0600c220b369bee854c333ac34c1f2d0'
assert json.loads((p/'replay-run.json').read_text('utf-8-sig'))['exitCode']==0
c=p/'CANDIDATE.json'
with c.open('x',encoding='utf8') as f:
    json.dump({'parent_candidate_sha256':sha(parent),'status':'OFFLINE_CLOSEOUT_PENDING_EVALUATOR_FORMAL_BLOCKED','files':{n:sha(p/n) for n in ('closeout.py','replay-run.json','REPORT.md','seal.py')},'new_external_calls':0},f,indent=2)
h=sha(c)
with cur.open('ab') as f:f.write(f"""
## 2026-12-14 v4 执行包收口｜移交独立评估

Executor [收口报告](handoffs/SHOPPING-REVIEW-20261214/executor-v4-closeout/REPORT.md) 与 [补充锁](handoffs/SHOPPING-REVIEW-20261214/executor-v4-closeout/CANDIDATE.json) SHA256 {h}。v4原候选12/12；新增历史33/13行聚合与派生回放、6项合成报价拒绝，exit0；已通过35项不重复测试。现授权内购物离线工作收口，完整真实联合合同尚未完成；个人N05仍拒绝业务重锁。下一角色独立评估者集中验收并协调准入；原R2 FAIL不变，VP未运行，外呼/扣账/交易/提交推送均0。
""".encode('utf8'))
print('sealed',h,'current',sha(cur))
