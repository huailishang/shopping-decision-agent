# 跨平台商品实体识别研究｜2026-12-14
负责人提出渠道异型号问题。本轮为公开资料研究及后续候选设计，不是实现、真实匹配验收或变更冻结。复用现有 model_identifiers、listing_identity、sale_configuration_evidence、retail、research_router 及 multi_source_candidate；不新建运行框架或固定全量型号映射库。

## 已核资料与反例
- GS1 https://support.gs1.org/support/solutions/articles/43000734469-what-kind-of-information-is-linked-to-the-gs1-identification-key- ：不同商品变体原则上不同GTIN；https://support.gs1.org/support/solutions/articles/43000734075/ ：公开核验服务最多30次/24小时。核验入口 https://www.gs1.org/services/verified-by-gs1/ ，至少可查编码责任主体，商品资料可缺；不将网页额度等同自动化免费API，不批量采集，先核条款。
- Google https://support.google.com/merchants/answer/160161/ 、https://support.google.com/merchants/answer/6324482 ：品牌+厂商MPN及GTIN有助跨商家商品识别，厂商套装用套装标识；平台SKU不是跨平台公共标识。相同条码/MPN若有来源冲突仍拒绝自动合并。
- HP 官方商城 https://www.hpstore.cn/hp-laserjet-m232dw-9yf97a.html 展示 M232dw 9YF97A 与含三年金牌服务 9YF97A-BN；同本体不等于同商业销售单元。
- HP 支持社区 https://h30471.www3.hp.com/t5/da-yin-ji-shi-yong-xiang-guan-wen-ti/da-yin-jiM232dwc-heM232dw-shen-me-qu-bie/td-p/1162461 ：2022-05-11 自述HP员工的支持工程师回复 M232dw/M232dwc 颜色不同、功能相同；仅功能近似/等价候选，非官方完整规格审查；支持站分别有型号页 https://support.hp.com/cn-zh/product/product-specs/model/34370726 和 https://support.hp.com/cn-zh/product/product-specs/hp-laserjet-mfp-m232-m237-printer-series/model/38099928 ，正文此次无法完整打开，未证明耗材、包装、地区、保修等完全一致。不得擅自建同一商品别名。
- 21世纪经济报道 https://m.21jingji.com/article/20240705/herald/47a8e4d7ff178cf511a2469d46605637.html ：渠道专供、不同型号及实际配置差异属于行业现象，不据此推断每个打印机渠道型号实际相同或不同。
- WDC Products https://webdatacommons.org/largescaleproductcorpus/wdc-products/ ：公开实体匹配基准，可借鉴正负样本、未见商品测试、准确率/召回率；评测数据和第三方代码许可证另核，不下载/安装/训练。

## 设计：区分四层对象与五类关系
1. 厂商标准产品型号及地区/版本（brand, official_model, manufacturer_part_number, market），家族只为召回。
2. 具体产品变体及销售单元（GTIN, MPN, color, package, condition, included_consumables, warranty）。裸机与延保/多件/耗材套餐分开。
3. 平台商品与选中SKU（platform, platform_item_id, platform_sku, selected_attributes, seller），供应商本地ID单独存放。相同PDD ID的两源仍仅商品候选，不证明具体选中配置。
4. 交易报价（price, currency, observed_at, valid_until, delivery_region, stock, shipping, subsidy/coupon conditions, seller_terms），沿用retail权威实时报价约束。
关系类型：exact_trade_item（已证同一商业销售单元）、same_base_product_different_offer（同本体不同套餐）、functional_equivalent（限定用户需求和已核参数的功能等价）、related_variant（同系列/相似）、unknown_or_conflict（缺证或冲突）。另记录不同实体拒绝原因。别名只能基于厂商明确映射或核实的全球标识；规格近似不能自动晋升，同系列或功能等价不作传递闭包。

## 规则与接线建议
- 大模型/向量检索/型号别名/图片仅召回或提出待核假设，不能覆盖硬冲突；优先查询厂家产品页、支持页、包装铭牌公开字段、官方商品编码；按需获取GTIN/MPN，校验GTIN长度/校验位、品牌及销售单元、来源及地区。不可把校验位正确当真实产品证明。
- 保留型号后缀、区域与套餐，不盲目删字；当GTIN/MPN缺失时，动态按品类提取关键技术属性。打印机查打印技术、色彩、单/多功能、双面、无线及微信、速度、耗材/鼓粉结构、随机耗材、地区/保修等；属性相同仅支持功能等价，不证明硬件/质量一致。关键差异或不确定时降级，不能生成同款最低价。
- 报价比较只在商业销售单元、选中配置、地区、条件可比且各报价经过原门禁后成立。功能等价品可独立列入备选，分别报价。数据源一致可能共享上游，不能当独立交叉证据。
- 扩展现有适配器候选层的关系输出，不放开冻结的真实销售身份/报价门禁；最小许可行证据含来源、时间、身份锚点、字段证据、反例、关系类型、适用范围；缺数据保留unknown。记录规则版本、厂商映射可撤回、不得持久化未获许可数据。
- 下一轮按 P01 字段覆盖/权威映射→P02 关系识别→P03 按需关键规格对比→P04 真实同平台/跨平台商品对与反例（异名同GTIN、同名不同GTIN、同本体不同套餐、异型号功能等价、配件、地区/颜色、缺证/冲突）→P05 既有DSH入口和独立评估。指标优先错误合并率、精确率、召回率及unknown率；未见型号独立评测，宁可不合并。当前2对惠普商品仍是同PDD ID候选，无真实跨平台同款、销售SKU或完整报价证据。

本轮只做公开资料核对和设计记录，不增加商品API、模型调用、付费、交易，不改代码、不提交推送，R2 FAIL不变。
