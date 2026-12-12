# 结构化商品 API 优先｜2026-12-12 执行者集中交付
状态：功能候选实验结束，正式 AC 仍 FAIL，建议集中独立评估（不是 P01—P05 全通过）。不改变 R2 冻结、旧预约及旧结果。
## P01 能力清点
官方 https://ai.zhidemai.com/ 公开 API/MCP/A2A，https://ai.zhidemai.com/haina-platform/discount_search_pro 公开好价接口。2026-11-14 本机账户 tools/list HTTP200，10 个工具：product_search_pro、discount_search、image_search、content_graph_search、product_basic_search、product_parameter_search、product_comment_search、product_sku_search、content_search、universal_content_search。来源 reports/haina_mcp_tool_catalog_20261114.json；当前账户未重新 tools/list，不能把历史可见说成今天全部可用。商品搜索及好价已真实成功；图搜/内容/知识图谱仅历史可见而非本次调用。旧开放平台 https://openapi.zhidemai.com/ 还有商品/品牌/店铺/规格/优惠/排行等能力，但不同产品及账号权限，不默认现有 Key 通用。
## P02 真调用
复用 reports/haina_mcp_tool_catalog_probe_20261114.py 的本机 Key 和 HTTP/MCP 运输、旧解析函数。不再搜索。2026-12-12T13:53Z 一次 MCP 初始化200、通知202，针对新型号奔图 P2206W 实际 basic/parameter/sku 各一次，HTTP200/业务0，各返回2个实体，分别3816/3975/26924字节；SKU 路径含 spu_id、sku_id、sku_axes.版本型号、sku_prop、union_spec、spec_detail、final_price、mall/shop等字段。三次业务、五次传输，无重试/模型/浏览器/交易。实际全部实体被第一版匹配条件拒绝（0接纳）；原因之一已复现：旧 extract_model_tokens('Pantum P2206W')=[]，其范围仅部分兄弟/惠普。返回实体的具体名称与品牌未存，不能证明修复后原响应必然接纳。保留执行版本 structured_trial.executed.py、live-result.json、reservation.json；已修复候选 adapter 复用动态发现 model_clues，拒绝错误品牌、多型号、青春版；使用合成回归，不重复消耗额度。当前原始商品内容未存，无法重放本次实际字段值。
## P03 价格/优惠/库存
历史 reports/haina_probe_20261114_hp_full.json 有 page_price、price、promotional_info、price_tags、union_spec；历史 HP SKU detail 有 final_price 859.3/859.1 等来源数字，但存在 M232dw/M232dwc 变体、内部32字符 ID，不能等价京东平台 SKU；兄弟 HL-L1238W 历史 SKU 返回两商品且无 SPU/SKU ID。12-12 好价派生快照含 digital_price/page_price/price，P2206W 严格品牌型号匹配的待核整机线索存在3个500—1000区间字段（不是3个商品或当前价）。SKU 原始响应本次含 final_price 路径，但值未被接纳；区域库存、运费、优惠适用性、总价、准确平台SKU仍未知。京东官方 https://jos.jd.com/jdunion 公布 jd.union.open.goods.query（商品与优惠券）、jd.union.open.goods.promotiongoodsinfo.query（按SKU查推广品及价格物流）；仓库已实现 shopping_decision/jd_union_official.py 且24项测试通过，尚无本机已证实授权/凭证及现行网关准入，不请求、不把推广价当到手价，库存另查平台授权来源。
## P04 接线
任务局部 structured_trial.py 使用既有海纳解析器的纯函数、现有 dynamic_discovery.model_clues/route_product_research、compare_dialogue/compare_products、retail.assess_quote。海纳参数属于来源候选，不替代厂商事实；海纳内部 ID、售价线索不晋升销售身份或报价；无购买批准。旧正式 haina_mcp_ingest 的真实导入门禁和 retail 的直接平台来源契约未改。本次不新建商品比较器，不新建浏览器解析。候选仍固定 P2206W/原打印机场景，未接入默认生产窗口；原参数详细值未成功入现有比较器，尚未完成通用化。下一步在许可/额度满足时用正确匹配器采集最小规范化参数与版本证据，避免只存计数；复用统一研究任务接口，并为权威 API 报价制定来源契约（不得将 API 伪装成 direct_platform_page）。
## P05 无浏览器验证
真实历史好价搜索（20行、2行有P2206W型号词）→当前真实 MCP 三次返回→厂商既存P2206W资料→现有专业比较（黑白需求符合）→现有核价门禁→暂不推荐购买。运行 exit0，原始三次均未接纳，现有比较仅消费既存厂商事实。修复后实际离线 replay-result.json 将历史同型号价格线索计入研究优先级，得到3个500—1000数字区间、within_budget=null、live_price=null、0购买推荐、0浏览器/交易。历史搜索并非本次同一实时搜索会话，未完整绑定平台 SKU；属于真实数据+离线工程候选混合验证，不是正式全实时端到端。测试新候选6/6、原 MCP16/16、京东24/24、核价27/27、研究11/11，合计84/84（专项，不是全库回归）。证据 test-*.log。
## 用量、证据、交接
沿用负责人12-11免费额度足够且不重复核查的事实确认及本次只读授权；未独立查询当前计费，实际最终结算未知，不能声称已证明零费用。没有充值、主动付费操作、交易、原始商品内容/凭证留存。仅有响应摘要、HTTP/字段结构、请求预约和最小派生证据。正式冻结条件、原候选锁和历史台账不改；未提交推送。评估者重点审查：1. API优先路线与正式门禁的精确修订；2. 模型匹配及变体反例，补足字段值的合法最小留存；3. 京东联盟/其他平台授权源的真实SKU、区域库存、优惠和到手价；4. 同一实时会话中结构化字段消费而非仅回放，接入生产窗口。旧真实验收仍未通过。

## 2026-12-12 API优先续办｜真实结构化字段消费

负责人22:00续办。见 [续办执行报告](handoffs/evaluator_executor/SHOPPING-JOINT-TRIAL-20261210/structured-api-20261212/CONTINUATION_REPORT.md)。实际参数与SKU各一次成功，2+2个实体接纳，14条参数、4项规范化参数与厂商资料一致、15条在售记录、4条整机研究候选（价格数值500—1000），0个可识别原生数字SKU。50项专项回归及真实派生回放一致性通过；0浏览器/交易/新商品搜索，费用结算未独立核实。P02修复实测通过；地区库存、真实到手价、生产窗口及正式实时闭环仍缺，原冻结FAIL不变。
