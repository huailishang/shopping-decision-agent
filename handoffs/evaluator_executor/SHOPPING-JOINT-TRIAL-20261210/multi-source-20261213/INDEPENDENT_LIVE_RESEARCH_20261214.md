# 真实商品独立研究续办｜2026-12-14

负责人继续推进，沿用不强制去重原则。原正式R2冻结FAIL不变。执行者使用固定合成型号、已接入只读接口、无个人数据、无充值/交易/转链、无新框架。仅香折联盟PDD两次查询，未消耗海纳、源头淘、淘客易、万邦、Shopme或模型额度；账户实际结算未独立核验。

## 厂商资料刷新与专业研究
- 新建 manufacturer_candidate_20261214.json，独立候选目录，不覆盖原11月4日目录；采用中国区官方公开网页及搜索索引中可核证据，记录2026-12-14查阅日期，不宣称独立评测。兄弟 https://www.brother.cn/printer/prt/hl-l1238w 明确黑白激光、20页/分钟、无线/微信、TN118约1500页(ISO19752)、DR118约10000页(每次作业1页)、鼓粉分离、标称一年保修。微信另见 https://support.brother.com/g/s/id/htmldoc/printer/cv_hll1230w/sch/html/GUID-849C5AB7-8304-49CC-90D6-7FE8C315EBBB_1.html 。扫描按单打印机型处理，自动双面未获充分官方直接证据留unknown。JD消费决策中心 https://dir.jd.com/guide/jd-geo-guide-yuan-cheng-ji-guang-da-yin-ji-v1 称手动双面、参考价860，非实时价，不写入已核报价。
- HP https://www.hp.com/cn-zh/printers/laserjet-200-series/product-2.html 与 https://www.hp.com/cn-zh/printers/home-laser-printers.html 核 M232dw 扫描复印、无线、微信、自动双面、29页/分钟；中国惠普商城 https://www.hpstore.cn/hp-laserjet-m232dw-9yf97a.html 搜索索引明确黑白激光、9YF97A，商城全文此次无法打开，不能认定在售报价或实时价格。HP耗材支持页 https://support.hp.com/cn-zh/document/ish_12078174-12476634-16 搜索索引有地区差异，全文未打开；精确中国区M232dw耗材编号/页数仍待核，不以其他型号或地区替换。两机真实耗材采购价、随机耗材、耐用性独立评测均未证实，故不生成单页或多年精确成本。厂商标称事实不证明平台选中SKU。

## 真实逐行消费
- 仅在候选 independent_product_research.py 增加可选catalog_path，默认旧行为不变；新 independent_live_research.py 复用 joint_live_capture.cjs、route、exact_candidate、research_input、independent_research、原compare_products及assess_quote。通过一次性reservation限定香折PDD两次固定搜索，检查HTTP、业务200、来源/endpoint/时间回执后在本机内存逐行适配，不存原始响应、原始商品ID/标题/链接/价格或凭据，不强制去重。最小派生结果可审查，但不能从摘要独立重算原始响应真实性；供应商完整留存许可仍待核。
- 2026-12-14 07:28:12.535Z/07:28:15.097Z 两次HTTP200、业务200；兄弟10条、惠普3条，总13行；8条未通过严格整机/型号规则（不统称配件），5条实际通过新目录逐行研究（兄弟3、惠普2）。五条均在型号候选层面命中黑白及微信要求；所有报价未知、0 verified live quote、购买拒绝。无跨平台匹配前提。保存 independent-live-reservation-20261214.json 与 independent-live-receipt-20261214.json（两次响应SHA、派生候选及catalog SHA）。
- 新增8项专项测试、原95项回归，共103/103通过，1.27秒，非全仓测试。测试覆盖无回执/业务失败拒绝、型号和配件排除、同型号多记录保留、目录过期降级、真实回执断言。实际回执断言并非独立外部核验。

## DSH接入边界及下一步
读取现有 native_business_provider.py 确认其正式原生发送门禁为exact_synthetic_request、限额/授权/清理约束，现有 short_prompt 是需求澄清JSON合同，不是研究与推荐合同。本轮实际使用既有DSH原生凭据宿主，未启动生产Worker、未调用大模型，未改变既有审批/额度DB或扩大现有模型合同。下一步复用同一发送出口，通过新研究任务合同及原门禁受控验证，输出有来源的优缺点和候选核查优先级；结合每个独立商品具体销售配置/地区报价与耗材成本，不能拿厂商事实或供应商字段替代结算价。真实逐行研究已推进；专业独立测评、成本、真实销售SKU及区域报价、正式DSH交互和人工试用仍缺。未提交推送。
