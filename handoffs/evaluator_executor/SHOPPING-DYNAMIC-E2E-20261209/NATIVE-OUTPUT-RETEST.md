# DSH 原生输出上限复测（2026-12-09）
状态：TRANSPORT_PASS / PROPOSAL_SCHEMA_FAIL。负责人批准调整 DSH 配置并复测一次。全局 desktop/web 已为 131072，不改全局；本购物试验原生 DSH 叠加配置新增 native-output-limit.patch.yml，将指定千问 maxTokens 1024→4096，timeoutMs 15000→90000；native_repair02.py 验证实际组合值后调用。旧记录保持不变。
- 同一固定合成输入：想买打印机，预算一千块以内。
- ModelScope Qwen/Qwen3.8-Flash-Next，Windows 原生 DSH headless，托管凭证，无新供应商。一次请求钩子、零工具调用、原生退出0、turn_end=completed。输入781、输出3006、合计3787 Token，原1024上限截断问题已解决。
- 结构化 JSON 已返回，但严格 proposal validator 拒绝。实际正文解析确认：category value=打印机（内部类别应归一 printer）；budget_max_cny=1000，但 strength=preference（明确上限不可弱化）；next.dimension=needs_color，模型选项 value 为彩色必需/黑白即可/偶尔彩色等字符串，而当前校验器要求 bool。动态展示文案可保留，但语义值必须采用领域合同；第三选项的歧义不能自动定为硬条件。不得放宽校验或自动确认。上述类型错误足以解释本次拒绝，不声称其他字段都已验收。
- 证据：native-repair02-result.jsonl、native-repair02-reservation.jsonl、quota-ledger.jsonl、model-executor-budget.sqlite。累计执行预约3次，三笔旧阶段均保持BLOCKED；本次推理成功不等于业务候选通过。当前不再发起下一笔请求。配置、运行参数与提示词领域类型契约仍需集成到统一窗口。
- 仅使用合成输入；未发送真人信息，未输出凭证，未商品查询、未支付、未推送。DSH 在隔离临时 home 中生成了合成会话存档（临时清理因 Windows 文件占用未完全完成）；台账 raw_saved=false 指程序未额外保存原始响应，不代表 DSH 自身没有生成会话。不得把该原生合成会话当真人授权或永久证据；应在受控清理后仅保留许可内摘要。
