# PRINTER-HAINA-LIVE-CLOSURE-20261202

## 本包新增

- haina_live.py：条件放行的 Haina MCP 真实接入、回包解析、型号绑定、专业研究合并和审计留存门禁。
- haina_live_gui.py：普通购物窗口；默认离线，账户回执缺失时真实查询按钮禁用。
- test_live_closure.py：本包专项测试。
- account_access_receipt.example.json：去敏人工账户回执模板。
- ACCOUNT_ACCESS_CHECKLIST.md：账户余额、计量、能力和用途人工核验清单。

## 执行命令

在仓库根目录、Windows 原生 Conda agent 环境运行：

    python -B -X utf8 -m unittest discover -s handoffs/evaluator_executor/PRINTER-HAINA-LIVE-CLOSURE-20261202 -p test_live_closure.py -v
    python -B -X utf8 handoffs/evaluator_executor/PRINTER-HAINA-LIVE-CLOSURE-20261202/haina_live.py
    python -B -X utf8 handoffs/evaluator_executor/PRINTER-HAINA-LIVE-CLOSURE-20261202/haina_live_gui.py

本机 UI 无网络冒烟（仅合成输入，不写入真人输入）：

    python -B -X utf8 handoffs/evaluator_executor/PRINTER-HAINA-LIVE-CLOSURE-20261202/haina_live_gui.py --smoke-dir handoffs/evaluator_executor/PRINTER-HAINA-LIVE-CLOSURE-20261202/evidence/executor/gui-smoke

## 真实调用规则

- 没有本包目录下的人工核验回执 account_access_receipt.json 时，haina_live.py 只报告 BLOCKED；不读取 data/private/haina.env，不发网络请求。
- 回执必须在 5 分钟内核实，并同时证明查询、解析、当前余量、最大计量、共享预留及零费用保障。
- 展示、审计留存、链接展示分别判断；缺少展示/留存许可时只允许内部解析，窗口不展示候选。
- 最多两次业务检索：Brother HL-L1238W、HP M232dw 各一次；无隐式重试。MCP 初始化和通知也计入最坏 4 个传输请求的额度预留。
- 供应商 SPU/SKU/商品 ID 不映射成京东/淘宝原生商品 ID；供应商报价不作为平台到手价。
- 不下单、不加购、不支付，不产生购买授权。
- 2026-12-02 负责人明确授权按额度充足假设进行一次例外实验，使用 owner_one_shot.py 显式入口（限当次时间窗、固定两型号、单次预占已消耗）。不生成假账户回执、不放宽常规路径、不留存商品明细或链接。实际计量、费用及AC01仍待核；该入口不得重复运行。实际证据见 REPORT.md 最新增量。
