# 人工试用与实际证据入口（执行者）

在项目根目录 Windows CMD：
```bat
D:\SoftWare\Anaconda\workspace\.conda\envs\agent\python.exe -B -X utf8 handoffs\evaluator_executor\PRINTER-PURCHASE-LINK-CLOSURE-20261205\purchase_window.py
```
输入：给孩子打作业，想买台家用黑白打印机，每月0到50页。实际在河南使用，收货地河南周口鹿邑县，预算1000元到手。不需要扫描、不需要自动双面，微信打印非必须。
确认需求，然后开始研究（接受未知）。当前无实际海纳链接证据，购买按钮禁用；可修改预算并看需求重算。此入口为实际本地窗口，不代表已有真实商品。

## 授权观察接入
只在适用查询/提供链接、显示及本机证据留存/审计权限成立时，由实际执行者或获准观察者核实一条真实海纳记录及正常商城详情，记录来源凭据与页面证据；当前没有该实际记录。不要让普通用户填几个字段冒充观察者，禁止自动登录、加购、绕验证码、擅自调用API或保存不许可的数据。若许可仅独立见证不留存，需要另行评估如何在原运行会话内交接，本文件消费器不支持该模式。

本机私有 evidence/executor/private/ 放获准的实际记录与页面证据（不同文件，各计算SHA256），evidence/executor/approved-observation.json 是观察者经过实际验证后才建立的记录，默认不存在；两路径均已忽略Git。不提供假真实示例。字段契约见 purchase_link.validate_receipt：authorization（query_or_owner_link_allowed、display_allowed、audit_allowed、reference），observer_role、observer_reference、demand_sha256（使用现有确认需求 view 和 demand_digest），source_record（source、platform、record_id、session_id、url、model_id、title、observed_at、proof），page_observation（同record_id/session_id、redirect_chain、hop_ips、final_url、original_url_sha256、method、state、item_kind、condition、configuration、model_id、title、specification、seller、observed_at、proof）。proof 为相对于 evidence/executor 的 private/ 文件路径及 sha256；不要保存凭证。时间使用带时区ISO时间。具体枚举见代码。首个切片仅JD、可信精确域，所有实际观察跳转需确认公网与销售详情；无实际同一记录/页面证据或授权，不建文件。文件内容的真实性需实际观察和独立核查，哈希仅校验完整性。
在同一实际需求打开窗口，消费观察证据，查看商品来源与核验日期，用户主动打开原始链接并实际观察商品一致性；用户查看时链接可能变化。到手价格、库存、运费、优惠另外核对，不要求已购买。评估者复核实际观察证据及点击后页面，不以专项合成数据或普通窗口smoke替代真实验证。