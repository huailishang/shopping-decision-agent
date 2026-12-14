# 打印机联合独立评估 · 2026-12-14

**裁定为局部通过，正式准入继续阻断。** 可冻结执行范围和观察版本。购物 R2 FAIL、个人 N04 仅合成、意图 R9 本机试用候选均不晋级。评估者只写购物仓。下一角色 Executor 依 [执行包](EXECUTE.md) 分支推进，锁见 [FREEZE.json](FREEZE.json)。本次没有外呼、订单、费用操作或真人参与。

## 核验结果

- 购物 [当前入口](../../CURRENT.md) 的 12-14 追加材料晚于 [主报告](../evaluator_executor/SHOPPING-JOINT-TRIAL-20261210/REPORT.md) 和多源初报。以 [接线报告](../evaluator_executor/SHOPPING-JOINT-TRIAL-20261210/multi-source-20261213/INTENT_RESEARCH_INTEGRATION_20261214.md) 及其原件逐项核对。候选 SHA256 为 79a717415c66583fb5e0b78d9f49b849591324ae5511b409dc6a261ffb7a33b6。购物 19、意图只读 4 全部一致。原清单漏掉四个多源旧测试、结构化套件、搜索回执及 R8 隔离购物依赖，不能作为部署锁。
- Windows Python 3.12.3 / pytest 9.0.3，按报告描述重建 8 文件，独立复跑 [127/127](tests.txt)，再按用例 ID 复跑一致。独立实时回执 8、逐行研究 27、交接 24、联合来源 7、能力路由 36、结构化 7+6、商品比较 12。两仓夹具另起进程重放，JSON 与归档逐值相同。只证明本地合成链及回放。R2 早期 692 失败记录之后已有 executor-r2-vp01.log 的 697 OK，不能沿用旧失败数，也不能以历史通过替代当前全量。本轮未重跑正式组，executor-r2-vp04.log 仍 INCOMPLETE。
- [个人入口](../../../personal-agent-hub/CURRENT.md)、[报告](../../../personal-agent-hub/handoffs/evaluator_executor/P0-PERSONAL-JOINT-01/REPORT.md) 与 [N04](../../../personal-agent-hub/handoffs/evaluator_executor/P0-PERSONAL-JOINT-01/review-n03-20261214/EXECUTE.md) 对读。冻结 77/77、购物观察 3/3。N03 的 21/21、6/6 属影子确认与回查，未复跑。跨 PID 等待中丢 Worker、partial 未确认回执续接、唯一写者与共享安全仍按 N04 补。开发余量 0，L2 0/2、L3 0/1 均未开轮。
- [意图入口](../../../intent-demand-lab/CURRENT.md) 与 [R9 报告](../../../intent-demand-lab/handoffs/INTENT-R9-USER-VALUE-20261208/REPORT.md) 对读。基线 5/5、候选 33/33。R9 仍接 R8 的 isolated-shopping，vertical.load_original 校验旧原型与导入路径。R9 配对可作基线，不能证明新版联合效果。真人 0。

## 真实来源能支持的结论

以下路径相对 handoffs/evaluator_executor/SHOPPING-JOINT-TRIAL-20261210。用 [check.py](check.py) 核预约计划、次数、时间顺序、摘要格式及唯一性、状态、加总和降级。响应正文未留存，不能用回执中的 SHA 自证原文、逐行重算过滤、独立确认供应商真实性或计费。未重新联网验证。

| 原件 | 可复核范围 | 不能推导 |
|---|---|---|
| multi-source-20261213/joint-live-receipt-20261214.json | 香折 PDD 与源头淘各两次，HTTP 200，香折业务 200，源头淘记录候选行，未记同类业务码。10+10+3+10=33，整机线索 3+0+2+2=7，两对同商品候选 | 独立 SKU 数、跨平台同款、可比价或库存 |
| 同目录 independent-live-receipt-20261214.json | 另两次香折 HTTP/业务 200，13 行剔除 8，兄弟 3、惠普 2。目录摘要一致。两批各有独立预约，不能相加作去重样本 | 5 款不同设备、与合成工单同次搜索、预算满足。已核报价 0 |
| reports 下 11-14 两个海纳 param 原件（仓根）及 structured-api-20261212/live-continuation.json | 两条历史引用 SHA、时间和状态相符。12-12 参数、SKU 两次 HTTP 200，4 条销售线索，原生数字 SKU 0 | 当前商品配置、收货地区库存、到手总价 |
| CAPABILITY_RECHECK_20261214.md 等追加报告 | 香折详情标题不一致，源头淘详情业务未确认，淘客易打印机零命中，Shopme 嵌套数未知，万邦不在本次路由。此行只采报告 | 不给生产许可。厂商宣称、独立评测、用户评论和促销必须分列 |

## 架构与风险

分工合理。个人端统一派工、授权与采纳，意图端保管本人选择，购物端处理专业差异，支付端另收订单意图。逐行研究可先行，避免错误合并。跨源比较仍需配置和证据可比，重复铺货不能充当独立支持票。主要阻塞在权威与结果之间的绑定。

1. **优先堵住回执越界。** vertical.py 的 receive_result 在事务中重读权限，按 research_id 和 result_id 去重，原号异载拒绝。独立 [反例](probe.py) 在临时库中实测，合法本地调用者多带 payment_handoff_allowed=true 被接受且保存，同代换结果号可用不同内容覆盖 current，撤回后重放被拒。仅证实合成接口容许这些载荷，没有支付能力或实际交易。不同操作可合法更新，缺的是原派工与新操作的可验证关联。
2. **回传内容断开。** intent_research_joint_fixture.py 只传四项确认和从固定句式提取的预算，扫描、双面、无线等未全投影。request 允许独立预算，不能独自证明本人确认。返回只用 binding、型号引用和合成文字组装结果，未核权威请求与完整证据摘要。读前有效不能替代读后、交付及采纳时再核，已在途撤回与重启重复扣账未证。
3. **接口同名不兼容。** window.py 第 14、102–108 行接收三参数回调并替换 transient_leads，研究可在实时扫描后运行，详情仅离线。research(req,topics) 返回研究对象，不能直接挂载。窗口旧 baaddb15… 到 2c400622…，个人观察锁已看见新版，但未许可加载。旧 9/9 无法继承。研究代码固定 12-14 和目录，validate_model_plan 与实际 research 路由分离，独立实时脚本还固定预算和需求，无法证明动态决策。
4. **模型出口未闭合。** native_business_provider.py 第 71、111、283 行限制 exact_synthetic_request 及澄清提示。12-10 联合目录 native-business-results.jsonl 四笔 8–11 的退出码 1/0/1/1，计量 0/2374/0/0，工具 0。主报告记成功回复遇 ValueError 后回退，不能据此认定研究成功。凭据宿主、原生模型返回、业务接纳和真实用户收益为四件事。个人额度和购物旧预约不能合并或续用。独立评测与耗材成本路由仍空。
