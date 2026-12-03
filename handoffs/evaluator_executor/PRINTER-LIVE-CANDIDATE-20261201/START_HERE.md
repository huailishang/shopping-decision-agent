# 执行入口｜打印机真实候选决策

1. 读根目录 `CURRENT.md`、本目录 [TASK.md](TASK.md)、[BASELINE_REVIEW.md](BASELINE_REVIEW.md)、[CONTRACT.md](CONTRACT.md)、[VALIDATION_PLAN.md](VALIDATION_PLAN.md) 和 `FREEZE.json`。该任务有独立范围，旧 11 月 29 日 `CHECK_SCOPE.py` 不适用于新增的 12 月任务。保留旧检查器和失败记录。
2. 在仓库根目录核验冻结文件和主要基线输入。若个别基线文件漂移，记录确切差异与其影响，继续被证明不受影响的检查。冻结合同自身发生变化时先恢复可核验输入。

```powershell
$packet = 'handoffs/evaluator_executor/PRINTER-LIVE-CANDIDATE-20261201'
$frozen = Get-Content -Raw -Encoding UTF8 "$packet/FREEZE.json" | ConvertFrom-Json
foreach ($entry in $frozen.sha256.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath $entry.Name -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "Frozen input drift: $($entry.Name)"
    }
}
git rev-parse HEAD
git status --short
```

3. 用 Windows Conda `agent`。开工记本地含时区时间与唯一运行目录，先核定海纳放行条件，再按合同一路做完。额度或用途受阻时，记录缺项，按合同继续可行分支。按相同输入做前后比较。旧范围无授权写入。
4. 下列现有脚本供复查原基线。全量用 Windows 原生 Conda `base` 与 UTF-8。历史回放只读，旧窗口证据、真实收据和评估者留出保留原归属。

```powershell
conda activate agent
$prior = 'handoffs/evaluator_executor/PRINTER-END-TO-END-DECISION-20261129'
python -B -X utf8 handoffs/evaluator_executor/PRINTER-HAINA-RECOMMEND-20261201/historical_replay.py
python -B -X utf8 "$prior/CHECK_E2E.py" journeys
python -B -X utf8 "$prior/CHECK_DECISION.py"
python -B -X utf8 -m unittest discover -s handoffs/evaluator_executor/PRINTER-RETAIL-EVIDENCE-20261201 -p test_retail_evidence.py -q
conda activate base
python -B -X utf8 "$prior/FULL_REGRESSION.py"
```

如果 Codex 终端的全量出现 `missing config value GIT_CONFIG_VALUE_0`，先记录原命令失败。可在正常 Windows 终端复跑全量，或在 Conda `base` 用以下复跑方式。它仅将 Python 当前的完整环境显式传给测试发起的本地 `git show` / `git rev-parse`，保留原配置和原断言。报告时记录所用命令和两次结果。

```powershell
$env:PYTHONPATH = "$PWD;$PWD/tests"
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONDONTWRITEBYTECODE = '1'
@'
import os
import subprocess
import unittest
from unittest.mock import patch

original = subprocess.check_output

def preserve_child_environment(args, **kwargs):
    if isinstance(args, list) and args[:2] in (['git', 'show'], ['git', 'rev-parse']):
        kwargs.setdefault('env', os.environ.copy())
    return original(args, **kwargs)

with patch.object(subprocess, 'check_output', preserve_child_environment):
    unittest.main(module=None, argv=['unittest', 'discover', '-s', 'tests', '-q'])
'@ | python -B -X utf8 -
```

5. 按验收计划统一交 `REPORT.md`。保护冻结基线并保留首次失败，报告后续复跑。评估者检查运行入口、可核对的来源证据和迟到结果保护，最后提交 `REVIEW.md`。
