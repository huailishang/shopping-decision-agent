from pathlib import Path
import hashlib,json,sys
p=Path(__file__).resolve().parent
root=Path.cwd()
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
freeze=p.parent/'review-v3/FREEZE.json'
assert sha(freeze)=='4c0b7d166921ebba9e57750b099f0e0233cbd57724d637001b08ad3a233a3eee'
old=json.loads(freeze.read_text('utf-8-sig'))
mismatch=[k for k,v in old['files'].items() if sha(root/k)!=v]
if mismatch:raise SystemExit('freeze changed: '+str(mismatch))
assert json.loads((p/'test-final.json').read_text('utf-8-sig'))['exitCode']==0
assert '35 passed' in json.loads((p/'test-final.json').read_text('utf-8-sig'))['stdout']
names=['research_v4.py','test_research_v4.py','test-first.json','test-final.json','static_coordination.py','static-coordination.json','peer-current.json','before-probes.txt','freeze-audit.txt','INTERFACE.md','REPORT.md','seal.py']
manifest={'status':'OFFLINE_DELTA_PASS_FORMAL_BLOCKED','review_freeze_sha256':sha(freeze),'files':{n:sha(p/n) for n in names},'tests':35,'external_calls':0,'formal_acceptance':False}
c=p/'CANDIDATE.json'
with c.open('x',encoding='utf8',newline='\n') as f:json.dump(manifest,f,indent=2,ensure_ascii=False);f.write('\n')
h=sha(c)
assert all(sha(p/n)==v for n,v in manifest['files'].items())
print('candidate',h,'files',len(names),'freeze',len(old['files']),'/',len(old['files']))
cur=root/'CURRENT.md'
assert sha(cur)=='b6a905580d7c291eeb38e94148eebaa7fd31764cec4892055d9554f4bc2d3771','CURRENT changed, do not append'
entry=f"""
## 2026-12-14 v4 四类反例修复｜执行者集中交付

Executor [执行报告](handoffs/SHOPPING-REVIEW-20261214/executor-v4/REPORT.md)、[三方接口](handoffs/SHOPPING-REVIEW-20261214/executor-v4/INTERFACE.md) 与 [候选清单](handoffs/SHOPPING-REVIEW-20261214/executor-v4/CANDIDATE.json) 已归档；候选 SHA256 {h}。观察锁39/39、原反例实跑、首次32/32及最终35/35；/3防降级、同操作时钟高水位、原号原包恢复、地区澄清离线通过。三方HEAD一致、个人已转N05且购物仅静态，真实宿主唯一注册、持久时钟/原号事务及最终发送待重锁。正式BLOCKED、原R2 FAIL不变；无真实外呼、交易、跨仓写或提交推送。下一角色独立评估者集中复核。
"""
with cur.open('ab') as f:f.write(entry.encode('utf8'))
print('CURRENT appended',sha(cur))
