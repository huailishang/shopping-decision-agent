# 同一窗口打印机联合验证｜2026-12-10

**已冻结，由执行者接手；当前仅本地授权。** [上轮独立裁定](../SHOPPING-DYNAMIC-E2E-20261209/REVIEW.md)为整体不通过、收益未定。先看[补充评估](READINESS_REVIEW.md)、[新合同](CONTRACT.md)、[验收计划](VALIDATION_PLAN.yaml)及[检查点](BASELINE.json)。本包没有新预约或实时授权。

## 尚未授权的独立事项（不得自行开启）

1. 是否批准本包的目标和上限。建议沿用既有 DSH → 魔搭 Qwen/Qwen3.8-Flash-Next，模型执行 8 次、独立评估 12 次，海纳好价 Pro 打印机查询各 1 次，普通 Chrome 详情执行 2 次、评估 1 次。失败计入，费用上限 0 元，禁止交易、提交推送及跨仓写入。只批准本地工作也可，未批准的外部项保持关闭。
2. 是否允许对已提交的 docs/03、docs/06、docs/07 三份文档做精确版本过渡。三份旧版与新版均已核对，批准范围仅限对应审计代码和测试。未决则保留工程 FAIL。
3. 真人试用前单独确认本人参与、记录范围和是否允许向指定供应商发送最少脱敏需求。冻结任务不等于同意传输个人内容。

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
