# 接手入口｜打印机澄清本地对照

状态 `FROZEN_EXECUTOR`。下一角色为执行者。先读 [CURRENT.md](../../../CURRENT.md)、[AGENTS.md](../../../AGENTS.md)、[合同](CONTRACT.md)、[公开用例](CASES.yaml)、[验收计划](VALIDATION_PLAN.yaml)及[上一轮架构评估](../SHOPPING-LLM-DYNAMIC-CLARIFICATION-20261208/REVIEW.md)。在仓库根目录用 Windows 原生 PowerShell 跑开工核验。

```powershell
$packet = 'handoffs/evaluator_executor/PRINTER-CLARIFICATION-LOCAL-20261208'
$manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath "$packet/FREEZE.json" | ConvertFrom-Json
$head = (git rev-parse HEAD).Trim()
if ($head -ne $manifest.baseline_head) {
    throw "提交基线已变化：$head。先核对提交差异并由评估者确认新基线。"
}
$files = @($manifest.sha256.PSObject.Properties)
foreach ($file in $files) {
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.Name -ErrorAction Stop).Hash
    if ($actual -ne $file.Value) { throw "冻结文件不匹配：$($file.Name)" }
}
Write-Output "冻结核验 $($files.Count)/$($files.Count) $head"
```

按合同 P01–P05 连续执行。先用公开用例跑旧 `Session`，保存基线，再以同一需求状态接入最小规则和合成提问回放。全部可本地开始。开发只新增本包文件，交付入口、回放结果和统一 `REPORT.md`，收口重跑冻结核验。独立留出由评估者在执行候选锁定后单独出题，执行阶段只使用公开用例。

上一轮全量测试受历史审计影响，见[真人试用独立评估](../PRINTER-USER-DECISION-TRIAL-20261208/REVIEW.md)。完整记录本轮全量结果和已有失败差异。允许交付局部对照和复现证据，完整工程通过仍须全量通过。
