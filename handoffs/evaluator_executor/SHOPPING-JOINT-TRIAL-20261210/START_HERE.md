# 同一窗口打印机联合验证｜2026-12-10

**R2 已冻结，由执行者集中续办。** 先读 [R2 独立评估](REVIEW_R2.md)、[负责人新增批准](OWNER_DECISION_20261211_1648.md)、FREEZE_AMENDMENT_R2.json、[原合同](CONTRACT.md)、[验收计划](VALIDATION_PLAN.yaml)。原工程门禁 FAIL，候选审计未通过。

已批零费模型执行8/评估12、海纳各1、Chrome详情执行2/评估1，三份文档精确过渡及四项原日期修复精确接入审计。不是实际请求许可；保留原供应商条款、免费计量、独立见证、请求级绑定和预约前置。真人及个人内容传输仍未批。不得重新申请已明确批准事项，不得扩大业务范围。

## 冻结与执行顺序

评估者已记录实际授权、复查两仓 HEAD 与摘要，冻结合同、计划、允许写路径、基线及独立留出协议，并将 CURRENT.md 切到执行者；详见 OWNER_AUTHORIZATION.json、FREEZE.json 和 FREEZE_BASELINE.json。**没有 FREEZE.json 或与路由不符，不能按此草案实施。** 旧合同和用过的预约不重开。[旧导航及历史 FAIL](CURRENT-before.md)保留。

执行者先做 P01 本地反例和普通窗口装配，再按 P02–P05 连续执行，统一 REPORT.md。P02–P04 中的实时动作需满足具体许可、计量、同意和见证条件。缺条件则做剩余本地工作并记录阻塞。输入文字、模型候选、已确认事实及购物授权必须分开。

以下命令从仓库根目录运行，**只在冻结和验收文件齐备后使用**。L2 检查执行者证据和公开对照，AC-08 的独立题面与评分只在候选锁后由评估者产生，L2 不得要求或伪造私有答案。L3 在接收不变快照后另存独立证据。校验脚本不能触发模型、业务或浏览器调用。

```powershell
$packet = 'handoffs/evaluator_executor/SHOPPING-JOINT-TRIAL-20261210'
$workflow = "$HOME/.codex/skills/evaluator-executor-workflow/scripts"
$python = 'D:/SoftWare/Anaconda/workspace/.conda/envs/agent/python.exe'
& $python "$workflow/run_validation.py" --repo . --plan "$packet/VALIDATION_PLAN.yaml" --out "$packet/evidence" --mode executor
& $python "$workflow/validate_workflow.py" --repo . --current CURRENT.md
# 评估者接收后单独运行
& $python "$workflow/run_validation.py" --repo . --plan "$packet/VALIDATION_PLAN.yaml" --out "$packet/evidence" --mode evaluator
```

本目录现有 evaluation-*、inspection、counterexamples、audit-*、revision、research-control、window-offline、old-holdout* 均为评估前包所得，不是本包执行结果。旧六例题面仅保存在本机。后续不得覆盖这些文件。
