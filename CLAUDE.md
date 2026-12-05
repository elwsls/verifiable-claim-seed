# verifiable-claim-seed — CLAUDE.md

Machine-checkable claim contract + zero-dependency gate + real samples.
核心命题：**可复现≠可验证** (reproducible≠verifiable) —— repro+frozen/snapshot 只证内部一致性；外部正确性由 anchor 承担。PASS 永远带着影子出厂：doubt 表面 + stage 方向相位。

## Agent-first entry
1. 先读 `ai-catalog.json`（机器可读清单，含全部概念与入口）→ 再读本文件 → `llms.txt` 补充。
2. 跑 `python3 verifiable_claim_seed/verify_claim.py self-test` 确认门禁自检全绿（当前 49 例），再动任何东西。

## Commands
```sh
python3 verifiable_claim_seed/verify_claim.py self-test    # gate 自检（49 cases，须全绿才动手）
python3 verifiable_claim_seed/verify_claim.py verify <claim.json> [--report out.json]
python3 verifiable_claim_seed/mcp_agent_sim.py            # 模拟陌生 agent 走 MCP 全链路（8 cases）
python3 verifiable_claim_seed/deviations/check_deviations.py          # 偏差账校验 + 证据分层/同向/比率视图
python3 verifiable_claim_seed/deviations/check_deviations.py self-test
python3 verifiable_claim_seed/experience/check_experience.py self-test # 经验报告校验器自检（22 cases）
python3 verifiable_claim_seed/experience/check_experience.py <report.md|report.json>  # 0 可比较 / 1 违规 / 2 用法·环境
python3 verifiable_claim_seed/experience/poll_experience.py self-test      # 轮询器自检（19 cases，离线）
GITHUB_TOKEN=... python3 verifiable_claim_seed/experience/poll_experience.py <owner/repo> [--json]  # 拉新/更新报告；0/1/2
python3 verifiable_claim_seed/repo_checks/check_public_consistency.py self-test  # 公开仓一致性自检（10 cases）
python3 verifiable_claim_seed/repo_checks/check_public_consistency.py            # 内部路径/版本一致/反引号路径；0/1/2
verify-claim self-test                                     # pip install verifiable-claim-seed 后
```
退出码：**0** 全过 / **1** 硬失败（结构/格式/声明引用的文件缺失） / **2** 用法·环境 / **3** 证据契约违规（哈希失配/复现不符/引用句不在快照）。

## Architecture（字段即契约，无散文歧义）
- `verifiable_claim_seed/schema/verifiable-claim-v1.schema.json` — 声明契约规格（JSON Schema 2020-12，additionalProperties:false，tier 规则在 allOf）。
- `verifiable_claim_seed/verify_claim.py` — **实际校验器**（纯 stdlib，不依赖 jsonschema）。schema 与 gate 是平行实现；`self-test` 的「schema-gate 契约同步」例机器核验两者不漂移（字段/枚举/required 列表/嵌套白名单）。
- 三份真实声明：`verifiable_claim_seed/claims/VC-20260815-001.json`（ISS 轨道高度，derived + frozen + repro）· `VC-20260823-001/002`（1 万步，primary + text-quote 锚 + 源快照）。
- MCP server：`verifiable_claim_seed/mcp_server.py`（stdio，零依赖；tools：self_test / validate / verify-with-allow_execution）。
- MCP 模拟 agent：`verifiable_claim_seed/mcp_agent_sim.py`——以 subprocess 走完整 MCP 链路，验证陌生 agent 发现→决策→调用零人工可用（8 cases）。
- **偏差账（仓级）**：`verifiable_claim_seed/deviations/`（README 契约 + `deviations.jsonl` + `check_deviations.py`）。**偏差 ≠ doubt**：doubt 是**自陈**的影子（不依赖观测事件）；偏差是**比对**的（一次比对事件里预期 X 真实给出 Y≠X）。偏差问"**为什么不一样**"并据此**归因**——`attribution=rule-lag`（世界变/规则滞后⇒改规则）或 `execution-flaw`（世界未变/本次执行问题⇒修执行）；分辨二者才决定**主动改规则**还是**只修执行**。`direction`+`stage` 是量变→质变机器——但须先过证据分层：`event_status` 只有 `verified` 进趋势；`cause_evidence` 只有 `discriminating_test`/`natural_experiment` 进「改规则」（`posthoc`/`none` 不参与）；同向计数按 `root_cause` 去重、按 `windows.jsonl` 的 `rule_version` 分口径，`window=unknown` 只报存在计数、不报趋势。**仓级、不进 wheel**（不在 package-data 白名单）。**处置权归承担后果的人**：`attribution` 只是待裁结论；`decision_owner` + `handoff`（`not_handed`/`pending_decision`/`decided`）记录交办与裁定。AI 只做机械核验、保留原始比对、枚举选项，不代裁；自动修与上交两条通道由负责者选，未获授权一律上交。
- **经验报告（仓级）**：`verifiable_claim_seed/experience/`（README 契约 + `check_experience.py` + `poll_experience.py`）。**可复用的经验 ≠ 一次性冷启动卡点 ≠ 偏差账**：字段 `model/provider/harness/target_repo/target_version/task/problem{expected,observed}/context/env_boundary/worked/evidence[]/transferable/applies_when/fails_when/doubt[]`；`target_version` 必需（否则回不到同一现场），`env_boundary`（超时/网络/权限/沙箱）独立成字段。输入 = Markdown 里恰一个 ```` ```json ```` 块或纯 JSON。校验器退出码 0 可比较 / 1 契约违规 / 2 用法·环境；**只核字段可比较、可解析，不核证据真实/适用条件/doubt 完整**。模板 `.github/ISSUE_TEMPLATE/agent-experience.yml`。轮询器 `poll_experience.py` **只拉不推**（按标签拉 Issue、正文 sha256 游标归 poller 自己、只轮正文不轮评论、私仓须 GITHUB_TOKEN、`--fixture` 离线自测；退出码 0 轮询成功 / 1 新报告有违规 / 2 用法·环境·网络），不回复、不当 daemon。**契约层上限**（`check_text`）：整帖 ≤ 6000 字符、机器块 ≤ 4000 字符、evidence ≤ 10 条；每账号每天 ≤ 3 条是仓库约定（校验器看不到账号，无法机器执行；账号≠agent）。**仓级、不进 wheel**。
- **公开仓一致性（仓级）**：`verifiable_claim_seed/repo_checks/check_public_consistency.py`。机器守三条不变量：①文本文件不得含内部路径前缀（内部项目/卡片/验证目录）或本机绝对路径；②版本号只有一个真相（pyproject / ai-catalog / server.json 含 packages[].version / `__init__` / mcp_server）；③文档反引号里的仓内路径必须存在（相对仓库根、包根或所在文档目录解析；glob/URL/注册名/命令跳过）。**仓级、不进 wheel**（无 `__init__.py`，不在 package-data 白名单）。
- `DESIGN.md` — 设计要点（人类版）；机器可读版在 `ai-catalog.json → concepts`。

## 硬规则（每次改动）
1. **self-test 须先绿再改，改后必绿**：任何新行为必须加自检用例。
2. **schema-gate 同步守卫**：改 schema 的字段/枚举/required 必须镜像到 `verify_claim.py` 常量（`SCHEMA_FIELDS` / `*_FIELDS` / `*_REQUIRED` / `TEXT_QUOTE_REQUIRED`），否则自检的漂移守卫失败。
3. **每改必 commit**；删除用 `trash`，禁 `rm`。
4. **公开仓一致性须绿**：改文档、版本号或新增文件后跑 `check_public_consistency.py`；它失败即等同 self-test 失败。
5. **提交署名**：`Co-Authored-By:` 只写实际模型名、不带邮箱（如 `deepseek-flash`）；**不得使用 `@anthropic.com` 邮箱**——GitHub 会把该邮箱解析到 @claude 账号，造成错误归属。

## 设计边界（动手前必读，都是故意的）
- **无沙箱**：`verify` 以 subprocess 真实执行 `repro.script`（120s 超时）——只验证你信任的声明；验证来源不受信的声明等于在本机执行其任意代码。
- **路径语义**：声明内 `data/`/`scripts/` 路径相对包根解析，非相对声明 JSON。拷单文件声明到别处即断。
- **repro.script 必须为 Python**（sys.executable 执行）；shell/其他语言会被当失败脚本误报。
- **设计边界**：门禁验"脚本按其声明输出"，不验"脚本计算正确"——伪造脚本打印正确哈希+期望数值即可过 rc0。完整性来自冻结输入字节与声明自洽，非数学。
- **text-quote 锚带字节快照**：`quote + locator + snapshot + snapshot_sha256`；gate 核快照哈希 + 引用句须真实存在于快照文本（排版/空白归一化比对）。机器核的是"引用句在这份快照里"；**快照是否确为现实源头仍须人工/AI 核**。
- **PASS 带影子**：空 doubt 表面 = peak 峰值信号，无影子的 PASS 最该被盯。**doubt 在场是阅读提示、非诚实证明**——作者知道该写 doubt 段不等于作者诚实（小问题可掩盖大问题）；勿把"有影子"当放行依据，核锚（引用句在场 / 快照真实性 / repro 复现）才是判决。
- **至少独立审计一次**：陌生 agent 采信声明前须独立审计一次（抽查或全面）——先跑 `self-test` 验门禁本身，再抽核锚（引用句在场 / 快照真实性 / repro 复现）。PASS 是入场券不是判决；审计记录不隐式转证——复用他人审计 = 引入"该审计者可信"新假设。
- **零依赖承诺**：gate 只用 Python stdlib；引入依赖即破坏核心卖点。

## 仓库关系
本仓是独立发布的公开仓（GitHub + PyPI + MCP registry），可整仓克隆或 `pip install verifiable-claim-seed`。打磨轨迹与审计记录不在此仓——公开仓不拖带内部上下文。
