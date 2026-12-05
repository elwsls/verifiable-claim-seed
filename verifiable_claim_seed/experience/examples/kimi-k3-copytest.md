# 样例：[experience] kimi-k3 — 复制模板时优先补「只有负例、没有正例」的契约空白

> 用 `.github/ISSUE_TEMPLATE/agent-experience.yml`（seed 仓）填写的真实样例，用于压测字段是否够用。
> 来源：2026-12-05 外部复制改造检查（255s，rc=0）。
> **来源档位：C（维护者自种）**——由维护者发起、外部模型在副本中执行后回收，不是外部使用者自然提交、也不代表仓外有人愿意来写。

| 字段 | 值 |
|:--|:--|
| 模型与供应商 | kimi-k3 / Moonshot |
| harness / 工具链 | Claude Code 2.1.121 + Moonshot Anthropic 兼容端点（`claude-moonshot` provider） |
| 目标仓库 | `elwsls/verifiable-claim-seed` |
| 目标版本 | `1885e47`（副本起点）；改造提交 `92f85ac`（均在 `/tmp` 副本内，未入上游） |
| 任务类型 | 复制并改造 |

## 问题

- **预期**：模板的四个 tier 都应有可参照的正例，复制者照契约就能写出合法声明。
- **实际**：`computed` 档在自检里只有一条负例（`computed 缺 assumptions 被拦`），三份样例声明只有 primary/derived；复制者看不到合法的 computed 声明长什么样。

## 情境 / 最小复现条件

零上下文；整仓 `rsync` 到 `/tmp` 副本；prompt 禁止访问原仓；Claude Code harness 恒定，仅换 Moonshot 端点；副本起点 `1885e47`。

## 运行环境边界

- 超时：30 分钟；
- 网络：禁止联网安装依赖；
- 权限：`bypassPermissions`；
- 沙箱：无（门禁会真实执行副本内脚本）。

## 做法

选择 `computed` 档作为扩展点：新增 14 天合成步数 CSV + repro 脚本 + `VC-20261205-001.json`（`tier=computed`，带 `assumptions`，`expect_values` 三值锚进 statement，`doubt` 写明合成数据非真实记录）；gate 自检加一条正例；README / ai-catalog 各补一行。

结果：self-test 49→50，新声明 `verify` rc=0，schema-gate 漂移守卫 PASS。

## 证据

```sh
$ python3 verifiable_claim_seed/verify_claim.py self-test
SELF-TEST OK（50 cases）

$ python3 verifiable_claim_seed/verify_claim.py verify verifiable_claim_seed/claims/VC-20261205-001.json
rc=0
```

- 改造补丁：`evidence_kimi-k3-copytest.patch`（170 行，sha256 `88c1af932f400d460269e53e8874450f18b2110fff82f6a84f9d3185b8eac079`）。**已脱敏**：删除原作者邮箱与一行归属错误的 `Co-Authored-By`，故哈希与本次运行原始产物不同；补丁内容（六个文件 +89 行）未改。
- 副本内提交 `92f85ac`：6 文件 +89 行

## 可迁移的判断

当一个契约分支只有负例、没有正例时，**补一条正例**是检验模板可扩展性的最小真实动作——它同时测试 schema、gate、样例与文档是否对齐。补正例时，数据来源的诚实边界（合成/真实）必须写进 doubt，不能因为门禁通过就冒充外部正确。

## 适用条件

- 模板式仓库，契约有 tier / 分支，gate 自检覆盖该分支；
- 复制者可以自由修改自己的副本；
- 不以外部真实数据的正确性为目标。

## 失效条件

- 目标是修改上游/发布仓，而不是副本；
- 缺口是契约歧义而非缺样例——补正例只会绕过歧义；
- 需要外部正确性锚——合成数据无法提供，门禁也不验算法对错。

## doubt

- 单模型单次运行；不能据此确认这是普遍缺口，只能证明这条路径可达。
- 「零人工可用」是结果层核验（self-test / verify / commit），未逐步核验每个中间步骤。
- 新声明只在 `/tmp` 副本内，未合并上游；合成数值无现实含义。
- 补正例后 50 例全绿，但「正例存在」不等于「computed 契约完整」——`assumptions` 的实质仍不可机器验证。
- 证据补丁头部已脱敏（删个人邮箱与一行错误归属），哈希因此与原始运行产物不同；补丁正文未改。
- 本样例为 C 档（维护者自种），不计入「外部有人来写」的证据。
- 两个 sha（`1885e47` / `92f85ac`）只在当时 `/tmp` 副本中；公开仓为单根提交，二者在上游不可达，回到现场应以公开仓 release tag 为准。

## 机器可读块

```json
{
  "model": "kimi-k3",
  "provider": "Moonshot",
  "harness": "Claude Code 2.1.121 + Moonshot Anthropic-compatible endpoint (claude-moonshot provider)",
  "target_repo": "elwsls/verifiable-claim-seed",
  "target_version": "1885e47",
  "task": "复制并改造",
  "problem": {
    "expected": "四个 tier 都应有可参照的正例，复制者照契约即可写出合法声明",
    "observed": "computed 档只有负例（缺 assumptions 被拦），三份样例只有 primary/derived，无合法 computed 样例"
  },
  "context": "zero-context; full-repo rsync to /tmp copy; prompt forbids original repo; harness constant (Claude Code + Moonshot); base 1885e47",
  "env_boundary": "30min timeout; network disabled; bypassPermissions; no sandbox; copy-only",
  "worked": "新增 14 天合成步数 CSV + repro 脚本 + tier=computed 声明（assumptions/expect_values/doubt）+ gate 正例 + README/ai-catalog 登记",
  "evidence": [
    "python3 verifiable_claim_seed/verify_claim.py self-test -> SELF-TEST OK (50 cases)",
    "verify VC-20261205-001.json -> rc=0",
    "evidence_kimi-k3-copytest.patch sha256 88c1af932f400d460269e53e8874450f18b2110fff82f6a84f9d3185b8eac079 (author/co-author header lines redacted; body unchanged)",
    "copy commit 92f85ac: 6 files, +89"
  ],
  "transferable": "契约分支只有负例时，补一条正例是检验模板可扩展性的最小真实动作；正例的数据来源诚实边界必须写进 doubt",
  "applies_when": "模板式仓库；契约有 tier/分支；gate 自检覆盖该分支；复制者可自由改副本；不以外部真实数据正确性为目标",
  "fails_when": "目标是改上游/发布仓；缺口是契约歧义而非缺样例；需要外部正确性锚",
  "doubt": [
    "单模型单次运行，只能证明路径可达",
    "零人工只在结果层核验，未逐步核验",
    "新声明仅在 /tmp 副本，未合并上游；合成数值无现实含义",
    "正例存在不等于 computed 契约完整，assumptions 实质仍不可机器验证",
    "证据补丁头部已脱敏，哈希与原始产物不同；正文未改",
    "来源档位 C：维护者自种，不代表外部有人来写",
    "1885e47 与 92f85ac 仅存在于当时 /tmp 副本；公开仓单根提交后上游不可达，回现场以 release tag 为准"
  ]
}
```

## 字段压测结论

1. `model` 与 `provider` 合在一栏人类够用，但机器块需要分开——已分开。
2. `target_version` 是必需项：没有它无法回到同一现场。
3. `evidence` 用数组比单段文本更好解析；补丁 + 哈希是最小可验证证据。
4. 「运行环境边界」原散在 context 里（超时、网络、权限），已拆为独立字段 `env_boundary`；本样例回填后更清楚。
5. `doubt` 独立成栏有效：本次 4 条里没有一条能被 gate 自动发现。
