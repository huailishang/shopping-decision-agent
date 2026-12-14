# 万邦认证单次试用｜2026-12-14

负责人确认凭据录入，提醒免费额度有限。两指定引用原生 --check exit0 ALREADY_CONFIGURED。限定本轮1次真实商品请求、不自动重试、不充值、不购买。官方 https://open.onebound.cn/help/api/jd.item_get.html 与 https://open.onebound.cn/help/api/sys.readme.html 核验；免费额度为试用而非已证实长期免费，账户实际额度、余额和计费未独立核实。仅固定HTTPS官方主机，凭据本机解析，不打印URL/响应原文，禁止重定向。

- onebound_single_detail.cjs 4项合成断言PASS；2026-12-14T03:19:01.550Z 单次jd/item_get，合成测试选择奔图P2206W历史公开京东商品ID 100007243127（来源 https://www.zhizhizhi.com/n/ctnbx ，非实时在售证明）。HTTP200，业务4003，item=false，无SKU及参数。错误原因摘要匹配auth_or_access，但官方4003定义参数错误，不能据此认定凭据无效；实际原因未完全确定。
- 事后对照官方请求示例发现漏传domain_type=jd，另存 onebound_single_detail_corrected.cjs 修复，4断言通过。没有再次真实调用；参数遗漏可能是原因，不宣称已解决。保留首轮脚本与失败证据。官方业务0000/2000可能计费，4003表中为忽略，不能代替账单核实。
- 万邦暂列有限试用/付费候选，不作免费主源，不接生产。优先核实账号实际试用额度、是否自动扣费、接口许可，再决定单次纠正请求；若后续成功，仍须区分SKU规格、缓存价格、地区库存。官方说明详情中SKU价格并非逐SKU真实价格。
- 已有海纳为主，源头淘及香折联盟为补充候选；继续筛选长期免费且合法只读商品源，优先淘客易文档/额度核验；不以批量注册规避额度。原R2冻结FAIL不变，未提交推送、未交易。
