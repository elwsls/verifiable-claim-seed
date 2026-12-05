#!/usr/bin/env python3
"""check_experience.py — agent 经验报告校验器（零依赖，仅 stdlib）。

输入是经验报告（Markdown 里的一段 ```json 块，或纯 JSON 文件）。
校验的是"报告字段是否可比较、可解析"，不是"经验是否真实"。
契约层上限：整帖 ≤ 6000 字符、机器可读块 ≤ 4000 字符、evidence ≤ 10 条
（字符按 Python len 计，非字节）；每账号每天 ≤ 3 条是仓库约定，本器看不到账号。

用法:
  python3 check_experience.py <file.md|file.json>
  python3 check_experience.py self-test
退出码: 0 通过（可能有提示）/ 1 契约违规 / 2 用法·环境

诚实边界：本器不核证据是否真实、不核适用条件是否正确、不核 doubt 是否完整；
它只保证不同报告能被同一组字段比较。真实性仍须人或独立 agent 核。
"""
import json
import re
import sys

FENCE_RE = re.compile(r"```json\s*\n(.*?)\n```", re.S)
MAX_REPORT_CHARS = 6000
MAX_BLOCK_CHARS = 4000
MAX_EVIDENCE = 10
TASKS = {"零上下文发现", "复制并改造", "契约扩展", "构建 / 运行", "调试", "其他"}
REQUIRED_STR = [
    "model", "provider", "harness", "target_repo", "target_version", "task",
    "context", "env_boundary", "worked", "transferable", "applies_when", "fails_when",
]
ALLOWED = set(REQUIRED_STR) | {"problem", "evidence", "doubt"}


def extract(text):
    """从 Markdown 的 ```json 块或纯 JSON 文本提取报告对象。"""
    blocks = FENCE_RE.findall(text)
    if len(blocks) > 1:
        raise ValueError("发现多个 ```json 块，无法确定哪一个是机器可读块")
    raw = blocks[0] if blocks else text
    return json.loads(raw)


def check_text(text):
    """长度上限 + 提取 + 字段校验。返回 (obj | None, errors, notes)。"""
    errs, notes = [], []
    if len(text) > MAX_REPORT_CHARS:
        errs.append("整帖 %d 字符，超过上限 %d" % (len(text), MAX_REPORT_CHARS))
    blocks = FENCE_RE.findall(text)
    if len(blocks) == 1 and len(blocks[0]) > MAX_BLOCK_CHARS:
        errs.append("机器可读块 %d 字符，超过上限 %d"
                    % (len(blocks[0]), MAX_BLOCK_CHARS))
    try:
        obj = extract(text)
    except (ValueError, json.JSONDecodeError) as ex:
        errs.append("无法提取经验报告: %s" % ex)
        return None, errs, notes
    e2, n2 = check_report(obj)
    return obj, errs + e2, notes + n2


def check_report(obj):
    """返回 (errors, notes)。errors 非空即违规；notes 是提示，不影响退出码。"""
    errs, notes = [], []
    if not isinstance(obj, dict):
        return ["顶层须为 JSON 对象"], notes

    for k in sorted(set(obj) - ALLOWED):
        errs.append(f"未知字段: {k}")
    for f in REQUIRED_STR:
        v = obj.get(f)
        if not isinstance(v, str) or not v.strip():
            errs.append(f"缺/非字符串/空字段 {f}")

    task = obj.get("task")
    if isinstance(task, str) and task.strip() and task not in TASKS:
        errs.append(f"task 非法: {task!r}（可选: {', '.join(sorted(TASKS))}）")

    p = obj.get("problem")
    if not isinstance(p, dict):
        errs.append("problem 须为对象 {expected, observed}")
    else:
        for k in ("expected", "observed"):
            v = p.get(k)
            if not isinstance(v, str) or not v.strip():
                errs.append(f"problem.{k} 须为非空字符串")
        for k in sorted(set(p) - {"expected", "observed"}):
            errs.append(f"problem 未知字段: {k}")
        ex, ob = p.get("expected"), p.get("observed")
        if (isinstance(ex, str) and isinstance(ob, str)
                and ex.strip() and ex.strip() == ob.strip()):
            notes.append("problem.expected == problem.observed：没有比对差异，确认是否填错")

    ev = obj.get("evidence")
    if not isinstance(ev, list) or not ev:
        errs.append("evidence 须为非空数组")
    elif any(not isinstance(x, str) or not x.strip() for x in ev):
        errs.append("evidence 每项须为非空字符串")
    elif len(ev) > MAX_EVIDENCE:
        errs.append("evidence %d 条，超过上限 %d" % (len(ev), MAX_EVIDENCE))

    doubt = obj.get("doubt")
    if not isinstance(doubt, list):
        errs.append("doubt 须为数组（可为空）")
    elif any(not isinstance(x, str) for x in doubt):
        errs.append("doubt 每项须为字符串")
    elif not doubt:
        notes.append("doubt 为空：空 doubt 表面最该被盯，确认是否真的没有未验内容")

    return errs, notes


def run(path):
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as ex:
        print(f"无法读取 {path}: {ex}", file=sys.stderr)
        return 2
    obj, errs, notes = check_text(text)
    print(f"经验报告 {path}: {len(errs)} 违规, {len(notes)} 提示")
    for e in errs:
        print(f"  FAIL  {e}")
    for n in notes:
        print(f"  NOTE  {n}")
    if not errs:
        print("  PASS  字段可比较")
    return 1 if errs else 0


def _valid(**over):
    base = {
        "model": "kimi-k3",
        "provider": "Moonshot",
        "harness": "Claude Code + Anthropic-compatible endpoint",
        "target_repo": "elwsls/verifiable-claim-seed",
        "target_version": "1885e47",
        "task": "复制并改造",
        "problem": {"expected": "四个 tier 都有正例", "observed": "computed 只有负例"},
        "context": "zero-context; /tmp copy",
        "env_boundary": "30min timeout; no network; no sandbox",
        "worked": "补一条 computed 正例",
        "evidence": ["self-test -> 50 cases"],
        "transferable": "只有负例的分支，先补正例",
        "applies_when": "模板式仓库，gate 覆盖该分支",
        "fails_when": "需要外部正确性锚",
        "doubt": ["单次运行，不能确认是普遍缺口"],
    }
    base.update(over)
    return base


def self_test():
    fails, total = 0, 0

    def ok(name, cond):
        nonlocal fails, total
        total += 1
        if not cond:
            fails += 1
        print(f"  {'PASS' if cond else 'FAIL'}  {name}")

    ok("合法报告通过", not check_report(_valid())[0])
    ok("缺 model 被抓", bool(check_report({k: v for k, v in _valid().items() if k != "model"})[0]))
    ok("provider 空被抓", bool(check_report(_valid(provider=" "))[0]))
    ok("缺 env_boundary 被抓",
       bool(check_report({k: v for k, v in _valid().items() if k != "env_boundary"})[0]))
    ok("task 非法被抓", bool(check_report(_valid(task="随便"))[0]))
    ok("未知顶层字段被抓", bool(check_report(_valid(extra="x"))[0]))
    ok("problem 缺 observed 被抓",
       bool(check_report(_valid(problem={"expected": "x"}))[0]))
    ok("problem 未知键被抓",
       bool(check_report(_valid(problem={"expected": "x", "observed": "y", "note": "z"}))[0]))
    ok("evidence 空数组被抓", bool(check_report(_valid(evidence=[]))[0]))
    ok("evidence 非字符串项被抓", bool(check_report(_valid(evidence=["a", 1]))[0]))
    ok("evidence 超 10 条被抓", bool(check_report(_valid(evidence=["e"] * 11))[0]))

    obj, errs, _ = check_text("```json\n" + json.dumps(_valid()) + "\n```")
    ok("check_text 合法报告通过", obj is not None and not errs)
    obj, errs, _ = check_text("没有机器可读块")
    ok("check_text 无块返回 None", obj is None and bool(errs))

    big_block = "```json\n" + json.dumps(_valid(worked="x" * 3900)) + "\n```"
    _, errs, _ = check_text(big_block)
    ok("机器块超 4000 被抓", any("机器可读块" in e for e in errs))

    long_text = "x" * 6000 + "\n```json\n{}\n```"
    _, errs, _ = check_text(long_text)
    ok("整帖超 6000 被抓", any("整帖" in e for e in errs))
    ok("doubt 非数组被抓", bool(check_report(_valid(doubt="none"))[0]))

    errs, notes = check_report(_valid(problem={"expected": "x", "observed": "x"}))
    ok("预期=实际 只提示不判违规", not errs and bool(notes))
    errs, notes = check_report(_valid(doubt=[]))
    ok("doubt 为空 只提示不判违规", not errs and bool(notes))

    ok("从 ```json 块提取", extract("前言\n```json\n{\"a\": 1}\n```\n后记") == {"a": 1})
    ok("纯 JSON 文件提取", extract("{\"a\": 2}") == {"a": 2})
    try:
        extract("```json\n{}\n```\n```json\n{}\n```")
        multi = False
    except ValueError:
        multi = True
    ok("多个 json 块被抓", multi)
    try:
        extract("没有机器可读块")
        bad = False
    except json.JSONDecodeError:
        bad = True
    ok("无 json 块被抓", bad)

    if fails:
        print(f"SELF-TEST FAIL（{fails}/{total} 未过）")
        return 1
    print(f"SELF-TEST OK（{total} cases）")
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] == "self-test":
        return self_test()
    if len(argv) != 2:
        print("用法: check_experience.py <file.md|file.json> | self-test", file=sys.stderr)
        return 2
    return run(argv[1])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
