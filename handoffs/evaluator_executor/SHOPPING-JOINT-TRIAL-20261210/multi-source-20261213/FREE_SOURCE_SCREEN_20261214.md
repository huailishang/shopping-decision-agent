# 长期免费商品数据源筛选｜2026-12-14

执行者续办；免费优先、禁止购买/充值、禁止绕限额、原R2冻结FAIL不变。

## 淘客易：优先候选
- 官方 https://www.tky.com/openapi/ 和 https://www.tky.com/openapi/docs：免费试运行，默认10次/秒、20万次/日（北京时间重置，实际以控制台为准），最大50行/页；有效认证业务请求含参数错误计量。无需建应用，实名后取得独立Bearer Token，可重置。不能将试运行认定永久免费。
- goods列表/详情支持标题、类别、价格、优惠券、销量及活动有效期；本地库缓存最多30秒，不代表上游实时，goodsid为本地记录ID，itemid不是销售SKU。无实时验券、转链、订单支付。提供额度查询接口，后续先核额度再调用搜索及条件详情，不把文档示例作实测证据。
- 本机匿名GET https://www.tky.com/openapi/v1/goods?size=1 返回HTTP401/code401/data=null，认证门禁有效，未取得商品。DSH复用原生录入工具 docs/local/enroll-tky-token.py/.cjs，语法通过，TKY_API_TOKEN --check NOT_CONFIGURED exit2。待负责人自行实名及隐藏录入。凭据强隔离仍未验收。

## 其他候选
- 好单库 https://www.haodanku.com/openapi：基础免费宣传存在；增值协议 https://www.haodanku.com/openapi/api_protocol 明确扣费/扣量，测试100–1000次需联系管理员；具体搜索、SKU接口免费与否及复位额度未证实，暂不注册。
- 京品库 https://www.jingpinku.com/openapi/detail/id/13.do：京东关键词搜索，另有拼多多详情；appid、部分接口授权ID，长期免费额度未核实，候补。
- cn-shop-mcp https://pypi.org/project/cn-shop-mcp/：三家官方API适配器，非新增独立数据源，需要各平台凭据；后置，避免重复适配。淘宝官方收费标准 https://developer.alibaba.com/docs/doc.htm?articleId=104559&docType=1&treeId=23 有免费及收费类别，不能把全部API当免费。
- Shopme保留匿名辅助，历史同型号0结果；不重复盲调。万邦有限试用，真实单次4003，纠正脚本合成测试通过但未实调；暂缓。海纳主、香折联盟和源头淘补充，尚未完成统一同SKU核验。

下一步：淘客易实名后录入、核实际额度，执行只读搜索和条件详情；统一比较候选质量、规格、价格口径、来源、额度与条款。新增源不接生产Worker，不交易，不保存原始商品响应，不提交推送。