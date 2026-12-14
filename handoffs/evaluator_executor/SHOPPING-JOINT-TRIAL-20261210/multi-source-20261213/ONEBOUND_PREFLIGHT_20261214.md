# 万邦 OneBound 免费测试前置｜2026-12-14

负责人已注册，授权测试。官方京东接入文档 https://open.onebound.cn/help/api/jd.readme.html 明示公开 test_api_key、secret 留空；本机按官方固定示例商品ID调用 HTTPS jd/item_get 一次，HTTP200，业务错误4005（Key或密钥错误、无权访问），无商品字段或SKU；不能认定服务不可用或用户账号无效。未使用真实凭据、未付费、未保存原始响应。

官方 jd.item_get 文档说明返回skus等字段，但SKU价格可能只是当前请求商品ID价格，不能直接作逐规格实时价格；后续需验证 item_search、item_get、item_sku。公开测试与正式付费接口分开，账号免费余额、有效期、接口权限、数据条款待核。

DSH复用既有录入工具，在 docs/local 新建 enroll-onebound-key.py/.cjs、enroll-onebound-secret.py/.cjs；Python AST与Node语法通过，两个原生引用 ONEBOUND_API_KEY、ONEBOUND_API_SECRET 的 --check 均 NOT_CONFIGURED/exit2。负责人本机隐藏录入，仅限可撤销试用凭据，明文存储与强隔离尚未验收。未访问其他凭据。原R2正式FAIL不变，未提交推送。
