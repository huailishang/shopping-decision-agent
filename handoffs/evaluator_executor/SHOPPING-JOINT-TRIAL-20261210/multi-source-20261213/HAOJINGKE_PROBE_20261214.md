# 香折联盟真实只读测试｜2026-12-14

负责人已注册并授权测试。原R2冻结、正式FAIL不变。DSH HAOJINGKE_API_KEY --check exit0 ALREADY_CONFIGURED；只在本机固定程序解析该引用，HTTPS POST body传认证，不打印、不保存原始响应，不转链/交易/付费。官方文档 https://www.haojingke.com/open-api/jd 与 https://api-gw.haojingke.com/open-api/pdd 实际获取，公开说明免费；实际账单、长期留存许可、服务端权限仍未独立验收。

合成关键词：奔图 P2206W 激光打印机 整机。haojingke_readonly_probe.cjs 首轮03:05:24Z，5断言通过，京东goodslist HTTP200/业务1/0行；拼多多goodslist HTTP200/业务200/10行（可能整机9、未知1、配件0），goods_id、价格10/10、明确销售SKU0/10，返回券后价、店名、评论、goods_sign字段，total=1000为接口自报，非核实库存或商品数。

haojingke_readonly_followup.cjs 续测03:05:49Z，5断言通过；京东同样HTTP200/业务1，脱敏原因匹配未识别，不能确定为联盟授权问题；拼多多复测统计一致，使用goods_sign查询详情HTTP200/业务200，返回goods_id/goods_name/goods_desc/price/price_after字段；无已识别结构化专业参数、销售SKU、库存字段。续测sameId=false为脚本将PDD goods_sign请求误与不存在的args.goods_id比较，不构成商品不一致证据；同商品身份尚未核实。两轮共5次业务请求，无自动重试。未测淘宝认证接口、京东详情（无候选），不虚报成功。

对比：源头淘此前同关键词10行1可能整机9配件，香折联盟PDD两次各9/10可能整机（标题规则，非人工核验，重复不算独立样本）；海纳仍主源。香折联盟优先作为PDD商品发现补充候选；京东业务错误须核对账号联盟设置及当前接口，未要求负责人额外注册；下一步修PDD身份核验、检查实际规格及价格口径，再统一多源测试。未提交推送，无生产Worker开放、交易、正式验收。
