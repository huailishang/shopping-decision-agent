# 多商品源只读实测｜2026-12-13
负责人允许继续免费只读测试；登录、注册、获取Key由负责人自行操作。不使用真人需求、账号信息，不下单、转链、付费或安装插件。本轮沿用12月12日调研计划，不改R2冻结或旧预约。

## 实际运行
- probe.py（09:46:52 UTC）：源头淘MCP HTTP200，server yuantoutao-agentmall 0.2.0；Shopme MCP HTTP200，server shopme 0.1.0；淘客易及好京客文档HTTP200。此前源头淘文档curl DNS timeout，后续恢复。两服务协议2025-03-26。
- list_tools.py：两者initialize/list成功。源头淘20工具，search_goods/get_goods_detail明确演示数据，不准作为真商品；shelf_search/shelf_item精选库、cps_smart_search(live=0)只读，后者live=1才扩展平台查询。Shopme 7工具，搜索/详情可列举。
- search_probe.py（09:47:51 UTC）：源头淘 shelf_search，合成关键词奔图 P2206W，HTTP200，total=33，取5项；有platform、item_id、price_final、shop_type等，价格单位尚未核定；Shopme search_products，同型号，HTTP200，status=success但candidate_count=product_count=0、match_target_verified=false。不能视作有商品。
- detail_probe.py（09:48:43 UTC）：源头淘 cps_smart_search, live=0, page_size=10, 合成奔图P2206W激光打印机。HTTP200，local=600，tb/pdd/jd实时覆盖均0，qc_gap=true；前10条均被本地保守标题规则判为耗材/配件或兼容品（非人工逐条核实），10/10带item_id、10/10有price字段，0/10明确sku_id，0个可能整机；故未调用shelf_item。详情契约需platform(tb/jd/pdd)+item_id，商品ID不等于销售SKU。
- 业务工具共3次（源头淘2次精选库、Shopme1次搜索）；没有发起认证API、实时平台扇出、详情/交易或海纳重复调用。源头淘文档称精选库不消耗平台额度；实际账单未独立核验。不保存供应商原始响应、链接、凭证；脚本输出结构摘要，未经数据条款复核不做持续采集。

## P01—P05
P01 部分完成：免Key搜索可用，整机详情待验证。P02 待负责人源头淘控制台 https://yuantoutao.com/console 邮箱注册/创建Agent；免费Key公开资料称可解锁三平台实时搜索及交易，必须限制到只读；实际额度/条款/权限待核。P03 香折联盟 https://www.haojingke.com/index.php/auth/login ，文档 https://www.haojingke.com/open-api/jd ，个人中心申请Key，部分功能需京东联盟ID及应用密钥；淘客易 https://www.tky.com/openapi/ ，https://www.tky.com/openapi/docs ，实名认证后申请Token。均只核文档，认证调用未做。P04 匿名连接/搜索可调用但本样本0结果，不再盲重试。P05 阻塞：无明确同销售SKU、地区库存、到手价、同SKU交叉证据；海纳仍为主源。源头淘暂作候选，不接入生产、不凭价格字段给报价；优先验证免费Key实时整机查询，再决定其他注册需求。原R2 FAIL不变。
本次无提交推送，未更改旧冻结。