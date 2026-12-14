# 不强制跨平台去重｜独立商品研究候选执行报告 2026-12-14

负责人明确批准不强求跨平台商品去重，按四层商品模型与可选关系路线继续。更新目标：各来源商品独立进入专业研究，关系识别仅为辅助，不因无法识别同款阻塞研究。正式R2冻结FAIL及原销售配置、报价门禁保持不变。

## 本轮实际建设
- 新增 independent_product_research.py，复用 multi_source_candidate.normalized/route、product_compare.load_official_catalog/compare_products、research_router.plan_research、retail.assess_quote；不新建运行框架，不改原冻结模块。research_input 在限定打印机品牌范围从标题抽取品牌声明，混合品牌保留未知；仅完整型号及品牌匹配、非配件/歧义候选可引用目录，仍不是所选SKU验证。
- independent_research 每条来源记录独立保留、独立核对需求/资料/报价；同型号跨平台也不合并；重复记录引用拒绝而非静默去重；配件标记排除但保留审计；旧目录超过30天，规格命中降为当前待核；缺型号不阻塞其他候选；所有价格、库存、购买批准保持未知/拒绝。
- relation 为可选候选关系，GTIN校验位与长度规则、品牌、型号/厂商编号、版本、套餐、必要属性差异；同GTIN属性冲突、同MPN不同GTIN、配件、异品牌、歧义拒绝。五类关系正例在 synthetic_test 合同分支演练，真实候选分支最多related_variant/unknown_or_conflict，绝不根据自述字段晋升真实同款或功能等价；所有模式merge_allowed/price_comparable/purchase_allowed=false。功能等价合同目前限定同品牌、明确布尔特征，跨品牌由独立研究路线比较，不声称通用品类解决。没有独立审查过的真实GTIN/MPN绑定，不引入全量映射库。没有核实供应商留存许可，本轮不采集新数据。

## 实际验证
Conda agent Python：test_independent_product_research.py + test_joint_live_candidate.py + test_multi_source_candidate.py + 两个结构化API测试 + tests/test_product_compare_p0.py，95/95 PASS（1.21秒），非全仓测试。正负样本包含异名同条码、同号冲突、套餐、功能等价、配件、品牌冲突、过期规格、重复引用、跨平台独立保留与不购买；关系正例是合成合同验证，不是外部真实商品认证。

independent-research-replay-20261214.json 实际读取上一轮真实回执及厂商历史目录。33条搜索记录、7条整机候选（兄弟3/惠普4）按新政策全部保留；2对PDD同商品ID候选仅作辅助关联。没有原始逐行记录，回放只验证汇总政策，不声称真实逐行研究已执行。原始目录2026-11-04，40天；兄弟HL-L1238W历史黑白/微信事实有记录，当前降未知；惠普M232dw不在该目录中，待厂家资料复核，不能用108w等相似型号替代。0真实跨电商平台同款/功能等价、0精确SKU及0授权实时报价，未批准购买。

## 下一步
不再将跨平台去重或SKU跨源匹配设为专业研究的前置条件。优先：P01 在授权数据使用范围内取得现有搜索候选的最小行级证据并独立研究；P02 按需求复核厂商规格、耗材成本及独立测评，缺项明确；P03 每个销售链接独立核验平台选中配置、地区报价、库存及售后，不依赖跨平台同款；P04 复用已有DSH原生调用门禁和交互入口，模型负责研究任务选择与推荐解释，确定性约束保留；P05 人工试用、集中独立评估。若同款证据充分可标记但不强行合并。真实购买闭环仍未完成。未新增API/模型请求、未消耗万邦、未交易、未提交推送。
