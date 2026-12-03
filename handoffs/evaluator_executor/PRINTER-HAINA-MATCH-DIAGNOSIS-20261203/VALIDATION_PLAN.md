# 验收计划｜PRINTER-HAINA-MATCH-DIAGNOSIS-20261203
沿用独立Markdown/哈希冻结；当前仓库标准runner存在性未独立复核，不声称已运行L2/L3。执行者、评估者各独立证据目录。先验证 FREEZE.json 内所有路径哈希及HEAD；不一致停止并报告（CURRENT追加路由不在哈希内）。
|AC|实际检查与门禁|
|---|---|
|01|本机权限/额度事实与每笔请求台账；无凭证、无未证实费用；旧台账缺失照实记录|
|02|实际同响应全量诊断，返回=审查+未审，审查=接纳+拒绝；逐条原因合计；独立抽核至少1个实际拒绝/接纳（存在时），仅获准事实可留存；无权限BLOCKED|
|03|真实准确整机≥1，逐条可复核；无则FAIL，任何放宽硬条件FAIL|
|04|同确认版本0→≥1实际展示，真实来源及动作；取消/改需求/迟到、真假、配件/混型号/无来源反例；宽窄窗|
|05|专项、既有回归、实际证据路径及退出码，未运行不可PASS|
|06|原平台同地区SKU完整有效到手价≥1；供应商参考价不计|
## 命令（仓库根目录）
执行者新建 test_match_diagnosis.py，必须覆盖完整扫描、计数、旧新同响应、型号/配件/来源/过期、版本迟到、禁止展示和无权限不联网。以下命令使用 Windows agent Python；全量用base。保存 stdout/stderr/退出码；如agent不可用记录实际解释器。仅缺账户条件且无产品变更不重跑全量。
- python -B -X utf8 -m unittest discover -s handoffs/evaluator_executor/PRINTER-HAINA-MATCH-DIAGNOSIS-20261203 -p test_match_diagnosis.py -v
- python -B -X utf8 -m unittest discover -s handoffs/evaluator_executor/PRINTER-HAINA-LIVE-CLOSURE-20261202 -p test_live_closure.py -q
- python -B -X utf8 handoffs/evaluator_executor/PRINTER-LIVE-CANDIDATE-20261201/test_live_candidate.py
- python -B -X utf8 handoffs/evaluator_executor/PRINTER-END-TO-END-DECISION-20261129/CHECK_E2E.py journeys
- python -B -X utf8 handoffs/evaluator_executor/PRINTER-END-TO-END-DECISION-20261129/CHECK_DECISION.py
- python -B -X utf8 handoffs/evaluator_executor/PRINTER-END-TO-END-DECISION-20261129/FULL_REGRESSION.py
实际联网命令由执行者记录，默认离线；权限条件未满足不运行。评估者独立核真实证据及复跑，不复用自报。