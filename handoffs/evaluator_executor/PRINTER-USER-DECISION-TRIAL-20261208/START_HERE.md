# 接手入口｜打印机真人选购试用

状态 `FROZEN_CONDITIONAL_EXECUTOR`，下一角色为执行者。先读仓库 [CURRENT.md](../../../CURRENT.md) 和 [AGENTS.md](../../../AGENTS.md)，再读本包 [合同](CONTRACT.md)、[验收计划](VALIDATION_PLAN.yaml)、[冻结清单](FREEZE.json) 及[前包独立评估](../PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206/REVIEW.md)。从仓库根目录用 PowerShell 验证基线与冻结文件。

```powershell
$packet = 'handoffs/evaluator_executor/PRINTER-USER-DECISION-TRIAL-20261208'
$manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath "$packet/FREEZE.json" | ConvertFrom-Json
$head = (git rev-parse HEAD).Trim()
if ($head -ne $manifest.baseline_head) {
    git merge-base --is-ancestor $manifest.baseline_head $head
    if ($LASTEXITCODE -ne 0) { throw '当前提交不继承冻结基线' }
    $changed = @(git diff --name-only $manifest.baseline_head $head)
    if ($LASTEXITCODE -ne 0) { throw '无法比较当前提交和冻结基线' }
    $outside = @($changed | Where-Object {
        $_ -ne 'CURRENT.md' -and $_ -ne $manifest.previous_review_path -and
        -not $_.StartsWith("$packet/", [System.StringComparison]::Ordinal)
    })
    if ($outside.Count) { throw "基线外的提交差异：$($outside -join ', ')" }
}
$files = @($manifest.sha256.PSObject.Properties)
foreach ($file in $files) {
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.Name -ErrorAction Stop).Hash
    if ($actual -ne $file.Value) { throw "冻结文件不匹配：$($file.Name)" }
}
Write-Output "冻结核验 $($files.Count)/$($files.Count) $head"
```

按 P01–P05 连续执行，统一写本包 `REPORT.md`。优先用 Windows 原生 Conda `agent`。用户自然输入走前包 `source_strategy_window.py`。确有兼容的当前京东详情页时，按[前包试用说明](../PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206/USER_RETEST.md)运行 `provisional_chrome_window.py --interactive`，只评估查看动作。已有入口无法串起真人输入和合法详情时，按 P03 做最小接线，再用同一需求复测。

真人或页面不可用时，完成能做的离线部分，记录对应验收缺口。正式来源条件不齐时继续真人只读试用与回归。既往查询预约均不可复用，本包默认无新增 API 授权。保留已有未提交成果，执行者的代码与报告只新增到本包目录。
