# 冻结验收计划｜PRINTER-HAINA-LIVE-CLOSURE-20261202
执行/评估证据独立目录，保留失败及退出码。以原生 Windows Conda agent、全量 base 执行。前包证据不覆盖。状态 PASS/FAIL/BLOCKED/NOT_RUN；未运行不计PASS。
| AC | 检查 | 通过标准 |
|---|---|---|
|01|去敏账户核查及逐笔计量/权限账|有效免费余额/硬限及用途支持每次调用；0费用；无凭证泄露|
|02|两个固定型号真实查询|各有结果，至少1条准确整机可从合法原始证据独立复核；分母、拒绝理由、采集时间可核；成功无匹配=FAIL|
|03|同需求同版关闭/开启源对照|真实可核候选0→≥1，具体商品核查动作新增≥1；普通窗口真实展示，非模拟；无展示许可=BLOCKED|
|04|最小反例及实际控件|采集时间非法/未来/过期、缺来源、配件混型号、彩色强约束、内部解析禁止展示、额度不明拒绝、改需求/取消/退出后迟到响应拒绝，宽窄窗正常控件及来源视图；独立换述/排列3组全过；不得展示合成|
|05|回归与证据|本包专项及既有8/8、6/6、12/12、20/20；实质接入交付后全量692/692或无新增失败并独立定位既有环境错误；仅缺件且无产品变更时不重跑全量|
|06|严格报价|至少1条同原生SKU新鲜同地区完整到手价满足全部硬条件；供应商价、历史价、模拟报价不计数|
固定 V01 继承前包 FIXED：黑白、月0–50页、河南使用/河南周口鹿邑县收货、1000元整机到手、不需扫描/自动双面/微信打印非必须。对照必须相同确认版本、同一程序。评估者抽核至少1接纳和1实际拒绝（若无拒绝则分母+独立反例）；实际报价在有效期独立复核。账号不可核只验证最小接缝，不声称真实成功。
## 明确命令
在仓库根目录：
- agent: python -B -X utf8 -m unittest discover -s handoffs/evaluator_executor/PRINTER-HAINA-LIVE-CLOSURE-20261202 -p test_live_closure.py -v （执行者实现该专项文件，对应AC04）
- agent: python -B -X utf8 handoffs/evaluator_executor/PRINTER-LIVE-CANDIDATE-20261201/test_live_candidate.py
- agent: python -B -X utf8 handoffs/evaluator_executor/PRINTER-END-TO-END-DECISION-20261129/CHECK_E2E.py journeys
- agent: python -B -X utf8 handoffs/evaluator_executor/PRINTER-END-TO-END-DECISION-20261129/CHECK_DECISION.py
- agent: python -B -X utf8 -m unittest discover -s handoffs/evaluator_executor/PRINTER-RETAIL-EVIDENCE-20261201 -p test_retail_evidence.py -q
- base: python -B -X utf8 handoffs/evaluator_executor/PRINTER-END-TO-END-DECISION-20261129/FULL_REGRESSION.py
实际联网入口及窗口控件命令由执行者随实现明确记录；必须由评估者在不同目录独立重现；人工来源核验不能由自报状态代替。现仓没有 scripts/validate_workflow.py 或 run_validation.py，沿用上一独立包 Markdown 验收及哈希冻结，不声称标准v2.2 L2/L3已运行。
