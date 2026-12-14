# 三方接口静态协调｜候选 /3（不是准入或跨仓改动）
## 责任
- personal-agent-hub dd55842：最新 CURRENT 指向 N05，拒绝业务重锁；购物仅静态、L2/L3 禁止。原 N04 stage04-resume03 原号查询与 SA 消费分离、共享入口和最终 SDK 摘要已有局部合成证据，沿用，不另建主控、工单、SQLite 或计量账本。
- intent-demand-lab 334d05a：R8 为历史基线、R9 本地试用候选；意图唯一确认事务维护主体、五元 binding、条件来源、修订代次、选择和撤回；不得调用旧直连来处理新票。地区无效只返回 field/source_ref/target/status/question，意图确认后才签新投影，不回写既有票或自动编造地点。地区本轮仅语法与占位校验，地理真实性、平台配送粒度由后续上游确认。
- shopping-decision-agent 78aa38b：隔离 research_v4.Boundary，复用 v3 证据及时间截止、v2 请求白名单、consumer 路由、既有目录和报价门禁。唯一正式入口仍由 Hub 重锁，不能靠候选本身授权。
- organization-os：复用 dh_workflow_budget.py 及既有最终发送门禁。原审计锁覆盖文件摘要，本轮不接触实际余额、不预约、不增加数据库。已有末额竞争只读证据不重复执行。
## 协议及宿主接缝
| 版本 | 请求/回执 | 处理 |
|---|---|---|
| /1 | 旧 R8 合成候选 | 仅历史，不准处理 /3 |
| /2 | v2/v3 旧隔离 | 仅归档对照；拒绝 /3 请求与回执 |
| /3 | shopping-research-candidate/3 + shopping-research-receipt/3 | capability=time-bound-original-operation/1，双轮、请求、回执、计划及原号绑定实现摘要；登记不匹配、未知版本、降级拒绝 |
注册处必须独立钉住实际代码和完整依赖、解释器、运行时、唯一 factory、工具与权限；registration() 仅计算四个直接 Python 文件摘要，不能自签、自证实际装载或替代完整递归锁。禁止把宿主回调暴露给 worker/用户。
read_registry(): 权威已批准单一协议与实现摘要；read_current(): 当前权威完整投影；clock(): 可信 aware UTC 时间；observe_time(key,ts): 原宿主在现有事务中原子记忆跨进程高水位，无法确认返回非 True；lookup(key): 查询原操作不可变记录；claim_new(key): 原权威原子抢占新操作。key=(subject_ref,ticket_id,operation_id,request_digest)；前三项为唯一约束，摘要是异载拒绝条件而非新增主键。不得允许同一原号换摘要获得新预约。宿主需在采纳事务重验授权、登记、原票、原包摘要、来源截止、时钟高水位及操作状态；购物不自行写入。
恢复仅 committed 且原件完整返回原包；pending/unknown/缺件不重算、不再扣账；原证据过期拒绝，新的研究必须有新授权操作。撤回后零交付。原始事实保留，时间字段不删除。
## 准入缺件
1. 个人 N05 统一入口与正式版本重锁：真实工单映射、跨进程时钟高水位、原号持久查询/并发领取/采纳原子性；旧 R8 直达路径在真实宿主封闭。
2. 三方实际依赖递归清单、运行时、真实权限矩阵和回滚路径；当前静态 git 差异见 static-coordination.json、入口见 peer-current.json，非部署证据。
3. 真实最终发送绑定、免费额度、数据条款与逐请求许可；未授权的模型/商品调用为0。原合同双轮研究、多源、逐行核验、真实报价、同窗试用及两对自愿对照仍未验。
回滚只撤下候选注册、保持原件和已提交记录，不得用旧校验器接新票；未完成原操作继续查原号或待核，禁止盲重发。
