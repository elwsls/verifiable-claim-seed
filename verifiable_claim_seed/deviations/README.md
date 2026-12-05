# deviations/ — 偏差账（仓级）

**偏差 ≠ 阴影。**

声明契约里的 `doubt` 是**阴影**：申报方**自陈**的未验/存疑/局限，**不依赖任何观测事件**，回答「我们不知道什么」。
**偏差**是**比对的**：一次**比对事件**里，某个声明/规则/工件**预期 X、真实给出 Y≠X**。它不问「世界不同意我们什么」，而是问「**为什么不一样**」，并用这个「为什么」**归因**。

`doubt` 记的是在场的不确定；本账记的是**与世界不一致的量**。互补——doubt 是影子，deviations 是影子随时间、随接触现实所发生的移动。

## 为什么要记偏差（不只是修掉）

- 把偏差当作**新世界形成的前期信号**——只要它**依真实场景需要**、且**能用具体情景差异解释清楚**（没有一模一样的两片叶子，没有一模一样的两个场景）。
- **微弱的偏差可能是对真实场景变化的微弱察觉**；**足够微弱偏差同方向持续累积，会发生量变→质变**。
- ⇒ 一次性「缺陷→修复」的记法**累积不出方向**；必须带 `direction` + `cause_hypothesis` + `attribution`，并在**证据分层**后看同向计数。

## 三层证据：事件 / 原因 / 趋势

三件事必须分开，否则会互相冒充：

| 层 | 字段 | 问什么 | 谁能进下一层 |
|:--|:--|:--|:--|
| 事件层 | `event_status` | 这次不一致**真的发生、可核**吗？ | 只有 `verified` 进趋势 |
| 原因层 | `cause_evidence` | 「为什么不一样」是**测出来的**还是**倒推的**？ | 只有 `discriminating_test` / `natural_experiment` 进「改规则」 |
| 趋势层 | `direction` + `window` + `root_cause` | 同向累积是**真趋势**还是**观察强度**？ | 需分母 + 同口径 + 独立根因 |

### 四态阶梯

| 状态 | 有比对事件 | 事件已核 | 原因有证据 | 记在哪 |
|:--|:--|:--|:--|:--|
| `doubt`（阴影） | 否 | — | — | 声明里的 `doubt[]` |
| `suspicion`（**待核偏差**） | 有疑点 | 否 | — | 本账，`event_status=unverified`；写明「补哪个比对才算核过」 |
| `deviation`（偏差） | 是 | 是 | 可无 | 本账，`event_status=verified`，进存在计数 |
| `attributed`（有证据的偏差） | 是 | 是 | 是 | 本账，`cause_evidence` 为区分性证据 |

- **事件未核 ⇒ 整体仍是阴影**。它进账的价值不是计数，而是写明**升级条件**。
- **事件已核、原因只是猜 ⇒ 是偏差，但原因那一半仍是阴影**。它应诚实带着 `cause_evidence=posthoc` 出场，**不能**被算进「rule-lag 攒够 ⇒ 改规则」。
- 「无法验证的猜测」与「已核但归因靠猜」都把阴影带了回来：前者整体，后者只在原因层。

## 归因：用「为什么不一样」判**哪边该动**

历史偏差不是拿来认错的，是拿来**归因**的。看到 `预期 X ↔ 实测 Y≠X`，问「**为什么不一样**」，答案只落两种之一：

| `attribution` | 意味着 | 该调哪边 |
|:--|:--|:--|
| `rule-lag` | **世界变了，旧规则没跟随** | 调**规则/声明**（甚至推翻重建） |
| `execution-flaw` | **世界没变、当前规则没问题，是本次执行的问题** | 调**执行**（规则不动） |
| `undetermined` | 归因未定（证据不够分边） | 先补比对，再定 |

**分辨这两者，才决定了是主动改变还是被动改变**——`rule-lag` 攒够了就**主动改规则**（等被现实逼着改＝被动，更吃亏）；`execution-flaw` 则**只修执行**，别误伤规则。⇒ **主动改变优于被动改变**。

`attribution` 是**结论**；它值多少，取决于 `cause_evidence`：

| `cause_evidence` | 是什么 | 进「改规则」计数？ |
|:--|:--|:--|
| `discriminating_test` | 先写预测，再只动一侧（改规则不动世界 / 固定规则重放） | 能 |
| `natural_experiment` | 外部恰好只变了一侧（世界变、规则没变，或反之） | 能 |
| `posthoc` | 从「最后改在哪边」倒推 | 不能，只能作假设 |
| `none` | 没有原因证据 | 不能 |

在线 A/B 是**多样本平均处理效应**，本账是**单例诊断**：借「控制 + 干预 + 预先预测」的逻辑，不借 p 值/显著性话术。

## 处置权：归承担后果的人

**归因不是裁决。** `attribution` 只是**待裁结论**——它说「看起来是哪边该动」，不说「已经决定这么动」。

同一个预期外结果，可能是世界变了的**生存信号**（该改规则），也可能是执行事故的**毁灭信号**（该止损）——系统内部判不了自己正处在哪一边。**风险与收益对称 ⇒ 裁定权归承担后果的人**：谁拿这个决定的上行，谁就背它的下行。

因此：

- **AI 把偏差整理到「可判断」，人把它推进到「已决定」。** AI 可做机械核验（比对是否真发生、可复现）、保留原始 `expected` / `observed` / `comparison_event` / 证据层、枚举处置选项；**不替人拍板**。
- **两条通道都保留**：自动修与上交。是否允许自动修、哪些类偏差可自动修，由对此负责的人决定；AI 不预设授权边界，未获授权一律上交。
- **原封不动**：交上去的是预期／实际／比对事件／证据到哪一层／还有哪些不确定，不是「我认为这是 rule-lag，已按此修改」。
- **接受的偏差也要记录**：人决定「接受」是一种处置，不能因为没改代码就当作没发生。

| 字段 | 取值 | 缺省 | 义 |
|:--|:--|:--|:--|
| `decision_owner` | 非空字符串 | 未声明 | 对此负责的人或角色（公开账写角色名，不写内部人名） |
| `handoff` | `not_handed`（未交）/ `pending_decision`（已交待决）/ `decided`（人已决） | 未声明 | 偏差的处置状态 |

校验规则：

- `handoff=pending_decision|decided` 必须带 `decision_owner`——裁定权须有归属。
- `status=accepted` 必须 `handoff=decided`——接受是人的处置，须留下裁定归属。
- **缺省＝未声明，不冒充「未交」**：没写不等于没交；校验器把「未声明」单列计数。
- `resolution` 由人填写或确认；机器只能核其在场，不能核其作者是谁。

## 趋势需要分母：计数 ≠ 趋势

账里只有偏差（分子），没有「一共发生多少次比对」（分母）时，记录越勤、条数越多——看起来像趋势，其实是**观察强度**在涨。因此：

- **一次比对事件** ＝ 一次**独立**的 gate run / 冷启动样本 / 复现。**同一次 run 的多条发现，分母只算一次。**
- 分母记在 `windows.jsonl`（每个窗口一行：`rule_version` + `comparison_events`），偏差条目的 `window` 引用窗口 `id`。**窗口即使零偏差也应记录**；否则比率会被选择偏差抬高。
- `window=unknown` 的条目（无分母）**只能作存在证据**，永不触发趋势/质变信号。
- **独立根因**：同一根因的多条发现只算一次（`root_cause` 作为聚类键）。一个 bug 触发三处，不是 3 次同向。

**信号规则**（`check_deviations.py` 执行）：

1. **质变信号** ＝ 同 `direction` × 同 `rule_version`（跨该版本的窗口）下，`event_status=verified` 且 `root_cause` **互不相同**的条目 ≥ 3。
2. **改规则信号** ＝ 上述条件再加 `attribution=rule-lag` 且 `cause_evidence ∈ {discriminating_test, natural_experiment}`；`posthoc` / `none` 不参与。
3. **无分母时只打印计数**，并明确标注「仅计数、非趋势」；有窗口时打印**独立偏差 / 比对事件**的比率（这是密度，可 >1，表示每次事件平均暴露的独立偏差数）。
4. 只有两个方向的 3 连同向，偶然概率就有 1/8——**没有零模型的阈值不是判据**；阈值只当提示。

## 契约（`deviations.jsonl`，每行一条 JSON）

| 字段 | 义 |
|:--|:--|
| `id` | `DV-YYYYMMDD-NNN` |
| `observed_at` | 观察到偏差的日期（`YYYY-MM-DD`） |
| `target` | 偏差所对的工件/规则 |
| `target_kind` | `doc` / `gate` / `schema` / `claim` / `contract` / `rule` / `data` |
| `expected` | 声明/文档/契约**预期**的行为或值 |
| `observed` | 真实给出的行为或值 |
| `comparison_event` | 构成这次比对的事件（跑门禁 / 冷启动 / 实测 / 复现） |
| `cause_hypothesis` | **为什么不一样**（原因假设，不是结论） |
| `attribution` | **归因结论**：`rule-lag`（世界变/规则滞后 ⇒ 改规则）/ `execution-flaw`（世界未变/本次执行问题 ⇒ 修执行）/ `undetermined` |
| `direction` | 同向分组键（**多条同 direction ＝ 累积候选**） |
| `magnitude` | `faint`（微弱）/ `marked`（显著） |
| `stage` | `growing` / `settled` / `peak` / `trough`（偏差自身的走向相位） |
| `status` | `fixed` / `pending` / `accepted` |
| `resolution` | 处置（如已修，怎么修的）；**由人填写或确认** |
| `ref` | 证据（**本仓公开工件**：commit sha / 门禁用例名 / 公开路径） |
| `decision_owner` | （可选）对此负责的人或角色；见「处置权：归承担后果的人」 |
| `handoff` | （可选）`not_handed` / `pending_decision` / `decided` |

**证据分层字段（可选；缺省走保守默认，老条目不必回填）**：

| 字段 | 取值 | 缺省 | 义 |
|:--|:--|:--|:--|
| `event_status` | `verified` / `unverified` | `unverified` | 事件层；只有 `verified` 进趋势 |
| `cause_evidence` | `discriminating_test` / `natural_experiment` / `posthoc` / `none` | `none` | 原因层；前两者才进「改规则」 |
| `root_cause` | 非空字符串（聚类键） | 取 `id`（各成独立簇） | 同根因只算一次 |
| `window` | `unknown` / `windows.jsonl` 的窗口 `id` | `unknown` | 比率的分母 |

保守默认的用意：**没声明，就不许冒充已核或有证据**。校验器会对缺省条目打印提示。

## 配套 `windows.jsonl`（可选；出现第一个有分母的窗口时创建）

```json
{"id": "W-20261025-001", "rule_version": "seed@<commit>", "comparison_events": 5, "start": "2026-08-23", "end": "2026-08-24", "note": "5 次独立冷启动 run"}
```

| 字段 | 义 |
|:--|:--|
| `id` | `W-YYYYMMDD-NNN` |
| `rule_version` | 被测规则/契约的版本（commit sha / schema 版本） |
| `comparison_events` | 该窗口内**独立**比对事件数（同一次 run 的多条发现只算一次）；须 ≥1 |
| `start` / `end` | 可选，窗口起止日期 |
| `note` | 可选，口径说明 |

引用不存在的窗口 `id` 会被判违规；`window=unknown` 不参与比率。

## 根因聚类是判断，不是机器可判

`root_cause` 是**聚类键**，同簇意味着「同一类机制」，不是同一处文件。同簇必须能用一个共同机制解释；聚类变更要在提交信息里留痕。

回填 5 条的聚类（公开理由）：

- `DV-20260823-001` 与 `003` 同簇 `single-source-violation`：同一事实存在多处副本（散文 vs 门禁实况 / schema vs gate 常量），缺单一真相源与同步守卫。
- `DV-20260823-002` 独立 `doc-ahead-of-impl`：文档承诺了从未实现的功能（一侧缺失，不是两份副本漂移）。
- `004` 独立 `cwd-relative-resolution`；`005` 独立 `tier-label-not-propagated`。

⇒ `doc-impl-drift` 的独立根因是 **2**，不是 3。旧版「同向 ≥3」报出的质变信号，正是**假信号**。

## 添加一条

1. 先判**事件层**：真的发生且可核吗？不可核 ⇒ `event_status=unverified`（待核偏差），写明升级条件。
2. 再判**原因层**：有区分性证据吗？没有就标 `posthoc` / `none`，不要写成 `rule-lag` 结论。
3. 填 `root_cause`（聚类键）与 `window`（有分母时先在 `windows.jsonl` 记窗口）。
4. 追加到 `deviations.jsonl`，跑 `python3 verifiable_claim_seed/deviations/check_deviations.py`。
5. **判处置**：需要人裁的，填 `decision_owner` 与 `handoff=pending_decision`；人已决定的，`handoff=decided`。未获授权不要替人改规则或改声明。
6. **公开自足**：`ref` 只引本仓公开工件（文件 / 自检用例名 / commit），**不引内部卡片或内部上下文**（本仓是公开仓，打磨轨迹与审计记录不在此仓）。

## 在别的账本目录上复用（`--dir`）

本 checker 是契约的实现，不绑定本仓的账本。任何一个目录只要放 `deviations.jsonl`（必需）和 `windows.jsonl`（可选），即可用同一份代码校验：

```sh
python3 verifiable_claim_seed/deviations/check_deviations.py --dir /path/to/other-ledger
```

「一次独立的比对事件」的具体单位由该账本自定（一次 gate run / 冷启动样本 / 复现 / 一次预注册评估批次），但必须满足两条：**同一次运行的多条发现只算一次**；**零偏差窗口也要记录**。`ref` 的可公开性随账本走——公开账只引公开工件，内部账可引内部工件，两本账不要混。

## 诚实边界

- 回填 5 条**没有分母**（当时未记录比对事件总数，事后无法重建）⇒ 只能作存在证据，**不能**支持比率或趋势陈述。
- 5 条的归因系「按改动落点倒推」的 `posthoc` ⇒ 不参与「改规则」计数。
- `root_cause` 聚类、`window` 切分、`comparison_events` 计数都是**判断**；不同人可能聚成不同簇/窗口。做判断要写理由。
- n 很小时趋势检验基本没有功效；即便有分母，前几十个事件也只能谈「方向提示」。
- 「积累 → 质变」本身是对世界的假设；账只提供有序记录与比率，不能证明世界已经质变。
- `decision_owner` / `handoff` 让**交办与裁定可见**，不能证明**裁定者真的是承担后果的那个人**，也不能证明 `resolution` 确由人撰写；这两件事是制度约束，不是机器可核事实。
