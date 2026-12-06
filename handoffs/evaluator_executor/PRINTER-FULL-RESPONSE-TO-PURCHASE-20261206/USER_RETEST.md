# 本机试用和验收入口
从仓库根目录运行（Windows原生Conda agent）。
- 专项：python handoffs/evaluator_executor/PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206/test_full_response.py
- 真实证据门禁：python handoffs/evaluator_executor/PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206/check_session_evidence.py（当前退出2，真实见证未接入）
- 原普通购物窗口：python handoffs/evaluator_executor/PRINTER-PURCHASE-LINK-CLOSURE-20261205/purchase_window.py
- 新适配器无网络窗口 smoke：python -c "import sys; sys.path.insert(0,'handoffs/evaluator_executor/PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206'); from session_consumer import LiveSession,Session,launch_window; launch_window(LiveSession(Session(test_mode=False),None),None,smoke=True)"
以上不会执行真实商品查询。没有新授权和独立见证，不执行实际购买链接验证；无真实证据时禁止正式推荐。

## 17:02续办
真实受控入口已经补齐为 run_session.py。直接执行该文件只显示阻塞，不发请求。供合法本机见证宿主调用 run_once(session, authorization, account, witness)：实际独立观察者的 preflight() 和观察回调必须真实可用，不能以固定返回True或执行者自报代替。账户证据必须在规定时效内刷新，权限按合同核对；入口为单次预留，实际请求失败也不自动重试。负责人本次授权证据见 evidence/executor/owner-authorization-preflight-20261206-1702.json。授权未消耗，但不得自动延长时效。当前没有实际独立见证宿主或正向验证证据。

## 21:32 普通购物窗口（无真实购买页时）
在当前包目录运行 Windows Conda agent Python 的 source_strategy_window.py，沿用原有需求确认及专业研究交互；无需海纳Key或联网，页面显示无已核商品时的手工搜索指引，购买按钮禁用。加 --smoke 可运行已通过的本机窗口检查。这个入口不做实时搜索，也不产生商品详情链接，不作为正向购买闭环证据。

## 21:46 新替代商品来源
好价检索Pro直达链接适配已离线通过，执行 executor_observation.py --discount-attempt discount-2146 在缺新授权时返回 BLOCKED_NEW_ENDPOINT_AUTHORIZATION_REQUIRED、退出2、无网络调用。不得创建虚构授权或重用旧预约；负责人明确批准新接口、免费额度依据及用途后使用新独立预约。此替代来源不作为原SKU同响应证明，最终详情页与用户操作需实际验证。

## 21:53 普通Chrome实际页面试用
保留本次OpenCLI普通Chrome会话中打开的京东详情页。在仓库根目录用Windows原生Conda agent执行 python handoffs/evaluator_executor/PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206/provisional_chrome_window.py --interactive 。它只读当前OpenCLI会话页面，复用普通购物窗口，用户可自行点击查看已观察的详情页，不调用海纳、不加购下单、不自动点击。当前页面若改变、缺少同型号主标题或单机规格，程序停止展示；若无原记录绑定或明确新机状态、地区报价，则显示待核，不属于正式推荐。已实际验证页面显示和按钮启用；真人点击尚未运行。
