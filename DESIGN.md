# Design — verifiable-claim-seed

> 给人类读的设计要点。机器可读版本在 `ai-catalog.json`；LLM 入口在 `llms.txt`。
> 定位：这是一个**模板 / 起点**，不是认证机构。复制、改造、再分发均可（MIT）。

## 一句话

把一条声明写成机器可核的 JSON 契约，再用零依赖门禁当场验证；**门禁负责核对，人负责决定**。

## 核心命题

**可复现 ≠ 可验证。** 哈希与复现只证明内部一致；外部正确性必须由 anchor 承担。

## 设计要点

- **两层结构**：`schema/` 是契约规格，`verify_claim.py` 是实际执行器（纯 stdlib，零依赖）。两者平行实现，自检里的「漂移守卫」机器核验字段、枚举与 required 列表不漂移。
- **锚是验证的根**：`frozen-bytes` 钉冻结文件字节；`text-quote` 必须带 `quote + locator + snapshot + snapshot_sha256`，门禁逐字节核快照哈希，并核「逐字引用句真实存在于快照」。
- **复现**：`repro.script` 以子进程真实执行；`expect_values` 要求脚本输出的 `label=value` 以独立 token 出现在声明正文里。
- **PASS 永远带影子**：每份声明附 `doubt`（自陈的未知）与 `stage`（growing/settled/peak/trough）。空 doubt 表面是最该被盯的信号。
- **偏差另立一本账**：`deviations/` 记「比对事件」（预期 X ↔ 实际 Y≠X），与 doubt 分开；按 `rule-lag`／`execution-flaw` 归因，并做证据分层，防止把同源重复当趋势。
- **处置权归承担后果的人**：发现偏差后 AI 不代裁，把「预期／实际／比对事件／证据到哪一层」原封不动交给对此负责的人——偏差可能带来生存也可能带来毁灭，风险与收益对称，谁承担后果谁拍板。AI 只做机械核验、保留原始证据、枚举选项；自动修与上交两条通道都保留，走哪条由负责者决定。
- **经验另立一本账**：`experience/` 收「可复用的 agent 经验」（问题/情境/做法/证据/适用与失效条件/doubt），与一次性的冷启动卡点、偏差账分开；校验器只保证字段可比较，不核真实性。模板是 GitHub Issue 表单，报告是数据不是指令。附一个轮询参考实现：只拉不推，把「记得回去看一眼」机械化——它不解决 AI 没有主动性，谁跑它仍是完成权问题。契约层设上限（整帖 6k 字符、机器块 4k、evidence ≤ 10，校验器执行）；每账号每天 3 条暂为仓库约定，硬执行须 Action 或协作者准入。上限治版面，不治质量。
  - **为什么是账本而非论坛**：论坛的评论流按时间排序，「我也遇到了」无法结构化，机器消费成本高；账本把可比较性压进固定字段（`target_version` 必需、`evidence` 不接受「我验证过」）。已知代价：账本没有内生的反驳/对账机制，两条相反报告不会自己相遇——Issue 只作传输层，冲突仍靠读者核对。这是明确的未解边界，不是被论证掉的选项。
  - 真实样例：`verifiable_claim_seed/experience/examples/kimi-k3-copytest.md`（kimi-k3 单次复制改造；附脱敏补丁）。
- **入口为 AI 而设**：`ai-catalog.json → CLAUDE.md → llms.txt`；陌生 agent 零人工可发现、可跑通。退出码固定：0 全过 / 1 硬失败 / 2 用法·环境 / 3 证据契约违规。
- **分发三通道**：GitHub 公开仓、PyPI（`pip install verifiable-claim-seed`）、MCP registry（stdio 服务；`verify` 须显式 `allow_execution=true`）。
- **故意的设计边界**：
  - 无沙箱——`verify` 会真实执行声明里的代码，只验证你信任的声明；
  - 路径相对包根，不相对声明 JSON——不能单摘一个声明文件分享；
  - `repro.script` 仅支持 Python；
  - 门禁验「脚本按其声明输出」，不验「脚本计算正确」——伪造脚本打印正确哈希即可过；
  - text-quote 只核「引用句在这份快照里」，快照是否确为现实源头仍须人/AI 核。
- **模板而非权威**：复制者可以按自己的需要改契约、加声明、改门禁；需要可复现引用时，锁定版本（commit sha 或 PyPI 版本），不要依赖浮动的最新状态。
