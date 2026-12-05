#!/usr/bin/env python3
"""check_deviations.py — 偏差账（deviations.jsonl）校验器 + 证据分层视图。零依赖（仅 stdlib）。

用法:
  python3 check_deviations.py            # 校验本目录的 deviations.jsonl + windows.jsonl
  python3 check_deviations.py --dir DIR  # 校验任意账本目录（同一契约复用到别的仓/内部账）
  python3 check_deviations.py self-test  # 内置用例自检
退出码: 0 通过 / 1 违规 / 2 用法·环境

三层分开，别让它们互相冒充：
  事件层 event_status ∈ {verified, unverified}——只有 verified 进趋势计数；
  原因层 cause_evidence ∈ {discriminating_test, natural_experiment, posthoc, none}——
          只有前两者进「rule-lag 攒够 ⇒ 改规则」；
  趋势层 同 direction × 同 rule_version（窗口）× verified × root_cause 互不相同 ≥ 阈值。
无分母（window=unknown）只报存在计数，不报趋势。
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.path.join(BASE, "deviations.jsonl")
WINDOWS = os.path.join(BASE, "windows.jsonl")

REQUIRED = ["id", "observed_at", "target", "target_kind", "expected", "observed",
            "comparison_event", "cause_hypothesis", "attribution", "direction",
            "magnitude", "stage", "status", "resolution", "ref"]
TARGET_KIND = {"doc", "gate", "schema", "claim", "contract", "rule", "data"}
# 归因：用"为什么不一样"判哪边该动——rule-lag=世界变/规则滞后(改规则) · execution-flaw=世界未变/本次执行问题(修执行)
ATTRIBUTION = {"rule-lag", "execution-flaw", "undetermined"}
MAGNITUDE = {"faint", "marked"}
STAGE = {"growing", "settled", "peak", "trough"}
STATUS = {"fixed", "pending", "accepted"}
# 证据分层
EVENT_STATUS = {"verified", "unverified"}
CAUSE_EVIDENCE = {"discriminating_test", "natural_experiment", "posthoc", "none"}
TREND_EVIDENCE = {"discriminating_test", "natural_experiment"}   # 能进「改规则」计数
# 处置：裁定权归承担后果的人。attribution 只是待裁结论，不是终局。
HANDOFF = {"not_handed", "pending_decision", "decided"}
ID_RE = re.compile(r"^DV-\d{8}-\d{3}$")
WINDOW_ID_RE = re.compile(r"^W-\d{8}-\d{3}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ACCUMULATION_SIGNAL = 3   # 同方向 × 同口径 × 独立根因 >= 3 条 ⇒ 报信号

# 保守默认：没声明，就不许冒充已核或有证据
DEFAULT_EVENT_STATUS = "unverified"
DEFAULT_CAUSE_EVIDENCE = "none"
DEFAULT_WINDOW = "unknown"


def check_line(obj):
    """校验单条（已解析为 dict）的字段与枚举，返回错误串列表（空＝通过）。"""
    errs = []
    for f in REQUIRED:
        if f not in obj or not isinstance(obj[f], str) or not obj[f].strip():
            errs.append(f"缺/非字符串/空字段 {f}")
    if errs:
        return errs
    if not ID_RE.match(obj["id"]):
        errs.append(f"id 格式非法（应 DV-YYYYMMDD-NNN）: {obj['id']}")
    if not DATE_RE.match(obj["observed_at"]):
        errs.append(f"observed_at 非 YYYY-MM-DD: {obj['observed_at']}")
    if obj["target_kind"] not in TARGET_KIND:
        errs.append(f"target_kind 非法: {obj['target_kind']}")
    if obj["attribution"] not in ATTRIBUTION:
        errs.append(f"attribution 非法: {obj['attribution']}")
    if obj["magnitude"] not in MAGNITUDE:
        errs.append(f"magnitude 非法: {obj['magnitude']}")
    if obj["stage"] not in STAGE:
        errs.append(f"stage 非法: {obj['stage']}")
    if obj["status"] not in STATUS:
        errs.append(f"status 非法: {obj['status']}")
    # 证据分层字段（可选，缺省走保守默认）
    if "event_status" in obj and obj["event_status"] not in EVENT_STATUS:
        errs.append(f"event_status 非法: {obj['event_status']}")
    if "cause_evidence" in obj and obj["cause_evidence"] not in CAUSE_EVIDENCE:
        errs.append(f"cause_evidence 非法: {obj['cause_evidence']}")
    if "root_cause" in obj and (not isinstance(obj["root_cause"], str) or not obj["root_cause"].strip()):
        errs.append("root_cause 须为非空字符串（聚类键）")
    if "window" in obj:
        w = obj["window"]
        if not isinstance(w, str) or (w != "unknown" and not WINDOW_ID_RE.match(w)):
            errs.append(f"window 须为 unknown 或窗口 id（W-YYYYMMDD-NNN）: {w!r}")
    ce = obj.get("cause_evidence", DEFAULT_CAUSE_EVIDENCE)
    es = obj.get("event_status", DEFAULT_EVENT_STATUS)
    if ce in TREND_EVIDENCE and es != "verified":
        errs.append(f"cause_evidence={ce} 要求 event_status=verified（区分性证据蕴含比对事件已核）")
    # 处置字段（可选；缺省＝未声明，不冒充「未交」）
    owner = obj.get("decision_owner")
    owner_ok = isinstance(owner, str) and bool(owner.strip())
    if "decision_owner" in obj and not owner_ok:
        errs.append("decision_owner 须为非空字符串（对此负责的人或角色）")
    if "handoff" in obj:
        h = obj["handoff"]
        if h not in HANDOFF:
            errs.append(f"handoff 非法: {h!r}")
        if h in {"pending_decision", "decided"} and not owner_ok:
            errs.append(f"handoff={h} 要求 decision_owner（裁定权须有归属）")
    if obj["status"] == "accepted" and obj.get("handoff") != "decided":
        errs.append("status=accepted 要求 handoff=decided（接受是人的处置，须留下裁定归属）")
    return errs


def collect(raw_lines, windows=None):
    """逐行解析+校验+填保守默认。

    返回 (entries, errs, defaulted)：errs=[(lineno,msg)]；defaulted=[(lineno,[字段])]。
    windows: 窗口 id -> 窗口 dict；条目引用不存在的窗口即违规。
    """
    windows = windows or {}
    entries, errs, seen, defaulted = [], [], {}, []
    for ln, line in enumerate(raw_lines, 1):
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError as ex:
            errs.append((ln, f"JSON 解析失败: {ex}"))
            continue
        if not isinstance(obj, dict):
            errs.append((ln, "非 JSON 对象"))
            continue
        line_errs = check_line(obj)
        if line_errs:
            errs.append((ln, "; ".join(line_errs)))
            continue
        if obj["id"] in seen:
            errs.append((ln, f"id 重复: {obj['id']}（首见第 {seen[obj['id']]} 行）"))
            continue
        if obj.get("window", "unknown") != "unknown" and obj["window"] not in windows:
            errs.append((ln, f"引用了不存在的窗口 id: {obj['window']}（windows.jsonl 无此条）"))
            continue
        seen[obj["id"]] = ln
        used = []
        if "event_status" not in obj:
            obj["event_status"] = DEFAULT_EVENT_STATUS
            used.append("event_status")
        if "cause_evidence" not in obj:
            obj["cause_evidence"] = DEFAULT_CAUSE_EVIDENCE
            used.append("cause_evidence")
        if "root_cause" not in obj:
            obj["root_cause"] = obj["id"]
            used.append("root_cause")
        if "window" not in obj:
            obj["window"] = DEFAULT_WINDOW
            used.append("window")
        if used:
            defaulted.append((ln, used))
        entries.append(obj)
    return entries, errs, defaulted


def check_window(obj):
    """校验 windows.jsonl 单条，返回错误串（空＝通过）。"""
    errs = []
    if not isinstance(obj, dict):
        return "非 JSON 对象"
    for f in ("id", "rule_version"):
        if f not in obj or not isinstance(obj[f], str) or not obj[f].strip():
            errs.append(f"缺/非字符串/空字段 {f}")
    if obj.get("id") and not WINDOW_ID_RE.match(obj["id"]):
        errs.append(f"id 格式非法（应 W-YYYYMMDD-NNN）: {obj['id']}")
    n = obj.get("comparison_events")
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        errs.append(f"comparison_events 须为 >=1 的整数: {n!r}")
    for f in ("start", "end"):
        if f in obj and (not isinstance(obj[f], str) or not DATE_RE.match(obj[f])):
            errs.append(f"{f} 非 YYYY-MM-DD: {obj.get(f)!r}")
    if "note" in obj and not isinstance(obj["note"], str):
        errs.append("note 须为字符串")
    return "; ".join(errs)


def parse_windows(raw_lines):
    """解析 windows.jsonl 行，返回 (windows, errs)。windows: id -> dict。"""
    wins, errs = {}, []
    for ln, line in enumerate(raw_lines, 1):
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError as ex:
            errs.append((ln, f"JSON 解析失败: {ex}"))
            continue
        msg = check_window(obj)
        if msg:
            errs.append((ln, msg))
            continue
        if obj["id"] in wins:
            errs.append((ln, f"窗口 id 重复: {obj['id']}"))
            continue
        wins[obj["id"]] = obj
    return wins, errs


def load_windows(path):
    """读取可选 windows.jsonl；不存在返回 ({}, [])。"""
    if not os.path.exists(path):
        return {}, []
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.readlines()
    except OSError as ex:
        return {}, [(0, f"无法读取 {os.path.basename(path)}: {ex}")]
    return parse_windows(raw)


def rule_version_of(e, windows):
    w = e["window"]
    if w == "unknown":
        return "unknown"
    return windows.get(w, {}).get("rule_version", "<missing>")


def summarize(entries, windows):
    """分层计数：存在计数 / 四态 / 证据 / 归因 / 改规则 / 比率。纯函数，便于自检。"""
    by_dir = {}
    for e in entries:
        by_dir.setdefault(e["direction"], []).append(e)

    dir_rows = []
    for d, es in by_dir.items():
        ver = [e for e in es if e["event_status"] == "verified"]
        rv_roots = {}
        for e in ver:
            rv_roots.setdefault(rule_version_of(e, windows), set()).add(e["root_cause"])
        signal_windows = sorted(rv for rv, roots in rv_roots.items()
                                if rv != "unknown" and len(roots) >= ACCUMULATION_SIGNAL)
        dir_rows.append({
            "direction": d,
            "total": len(es),
            "verified": len(ver),
            "unverified": len(es) - len(ver),
            "root_causes": len({e["root_cause"] for e in ver}),
            "window_unknown": all(rule_version_of(e, windows) == "unknown" for e in es),
            "signal_windows": signal_windows,
        })
    dir_rows.sort(key=lambda r: (-r["total"], r["direction"]))

    suspicion = sum(1 for e in entries if e["event_status"] == "unverified")
    attributed = sum(1 for e in entries
                     if e["event_status"] == "verified" and e["cause_evidence"] in TREND_EVIDENCE)
    deviation = len(entries) - suspicion - attributed

    evidence, attribution, handoff = {}, {}, {}
    for e in entries:
        evidence[e["cause_evidence"]] = evidence.get(e["cause_evidence"], 0) + 1
        attribution[e["attribution"]] = attribution.get(e["attribution"], 0) + 1
        h = e.get("handoff", "not_stated")
        handoff[h] = handoff.get(h, 0) + 1

    # 「rule-lag 攒够 ⇒ 改规则」：只数 verified × 区分性证据 × 同口径独立根因
    rule_groups = {}
    for e in entries:
        if (e["attribution"] == "rule-lag" and e["event_status"] == "verified"
                and e["cause_evidence"] in TREND_EVIDENCE):
            rv = rule_version_of(e, windows)
            if rv != "unknown":
                rule_groups.setdefault((e["direction"], rv), set()).add(e["root_cause"])
    rule_signals = sorted((d, rv, len(roots)) for (d, rv), roots in rule_groups.items()
                          if len(roots) >= ACCUMULATION_SIGNAL)
    rule_lag_eligible = sum(1 for e in entries
                            if e["attribution"] == "rule-lag"
                            and e["event_status"] == "verified"
                            and e["cause_evidence"] in TREND_EVIDENCE)

    # 比率：每个窗口的独立偏差 / 比对事件；零偏差窗口也打印（0/N）
    win_rows = []
    for wid, w in sorted(windows.items()):
        roots = {e["root_cause"] for e in entries
                 if e["window"] == wid and e["event_status"] == "verified"}
        n = w["comparison_events"]
        win_rows.append({"id": wid, "rule_version": w["rule_version"],
                         "events": n, "independent": len(roots),
                         "rate": len(roots) / n})

    return {
        "dir_rows": dir_rows,
        "states": {"suspicion": suspicion, "deviation": deviation, "attributed": attributed},
        "evidence": evidence,
        "attribution": attribution,
        "handoff": handoff,
        "rule_lag_eligible": rule_lag_eligible,
        "rule_signals": rule_signals,
        "win_rows": win_rows,
        "unknown_count": sum(1 for e in entries if e["window"] == "unknown"),
    }


def render(summary):
    print("\n存在计数（direction → 条数；仅 verified 计入 · 同根因只算一次）:")
    if not summary["dir_rows"]:
        print("  （无）")
    for r in summary["dir_rows"]:
        print(f"  {r['direction']}: {r['total']} 条 "
              f"(verified {r['verified']} / unverified {r['unverified']})"
              f" · 独立根因 {r['root_causes']}")
        if r["window_unknown"]:
            print("    ← 仅计数、非趋势（无分母或口径未标）")
        if r["signal_windows"]:
            print(f"    ← 质变信号（同向 × 同口径 × 独立根因 ≥ {ACCUMULATION_SIGNAL}）："
                  f"{', '.join(r['signal_windows'])}")

    st = summary["states"]
    print("\n四态阶梯（doubt 在声明契约的 doubt[]，不入本账）:")
    print(f"  待核偏差 suspicion（事件未核）: {st['suspicion']}")
    print(f"  偏差 deviation（已核，原因 posthoc/none）: {st['deviation']}")
    print(f"  有证据的偏差 attributed（已核 + 区分性证据）: {st['attributed']}")

    print("\n原因证据（cause_evidence → 条数；仅前两级进「改规则」）:")
    if summary["evidence"]:
        for k in sorted(summary["evidence"], key=lambda x: (-summary["evidence"][x], x)):
            print(f"  {k}: {summary['evidence'][k]}")
    else:
        print("  （无）")

    print("\n归因（attribution → 条数）:")
    if summary["attribution"]:
        for k in sorted(summary["attribution"], key=lambda x: (-summary["attribution"][x], x)):
            print(f"  {k}: {summary['attribution'][k]}")
    else:
        print("  （无）")
    print(f"可计入「rule-lag 攒够 ⇒ 改规则」的条目: {summary['rule_lag_eligible']}")
    print("\n处置（裁定权归承担后果的人；attribution 只是待裁结论，不是终局）:")
    h = summary["handoff"]
    print(f"  未声明: {h.get('not_stated', 0)} · 未交 not_handed: {h.get('not_handed', 0)}"
          f" · 已交待决 pending_decision: {h.get('pending_decision', 0)}"
          f" · 人已决 decided: {h.get('decided', 0)}")
    if summary["rule_signals"]:
        for d, rv, k in summary["rule_signals"]:
            print(f"  ← 改规则信号：{d} × {rv}（独立根因 {k}，均有区分性证据）")
    else:
        print("  （无改规则信号）")

    print("\n比率（独立偏差 / 比对事件；这是密度，可 >1）:")
    if not summary["win_rows"]:
        print("  （无已标窗口 ⇒ 仅计数、非趋势；缺分母）")
    else:
        for r in summary["win_rows"]:
            print(f"  {r['id']} ({r['rule_version']}, N={r['events']}): "
                  f"{r['independent']} / {r['events']} = {r['rate']:.3f}")
        print("  提示：同一 rule_version 至少两个窗口才可谈方向；单窗口只作横截面。")


def run(path, windows_path=WINDOWS):
    wins, werrs = load_windows(windows_path)
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.readlines()
    except OSError as ex:
        print(f"无法读取 {path}: {ex}", file=sys.stderr)
        return 2
    entries, errs, defaulted = collect(raw, wins)
    print(f"偏差账 {os.path.basename(path)}: {len(entries)} 条有效, {len(errs)} 行违规"
          f" · 窗口 {len(wins)} 个")
    for ln, msg in werrs:
        print(f"  {os.path.basename(windows_path)} 行 {ln}: {msg}")
    for ln, msg in errs:
        print(f"  {os.path.basename(path)} 行 {ln}: {msg}")
    if defaulted:
        fields = sorted({f for _, fs in defaulted for f in fs})
        print(f"  NOTE  {len(defaulted)} 条缺证据分层字段，按保守默认处理（{', '.join(fields)}）")
    render(summarize(entries, wins))
    return 1 if (errs or werrs) else 0


def _valid(**over):
    base = {"id": "DV-20260101-001", "observed_at": "2026-01-01", "target": "t",
            "target_kind": "gate", "expected": "x", "observed": "y",
            "comparison_event": "e", "cause_hypothesis": "c",
            "attribution": "rule-lag", "direction": "d",
            "magnitude": "faint", "stage": "settled", "status": "fixed",
            "resolution": "r", "ref": "f"}
    base.update(over)
    return base


def _entry(eid="DV-20260101-001", **over):
    base = _valid(id=eid, event_status="verified", cause_evidence="posthoc",
                  root_cause=eid, window="unknown")
    base.update(over)
    return base


def _win(wid="W-20260101-001", rv="r1", n=10):
    return {"id": wid, "rule_version": rv, "comparison_events": n}


def self_test():
    fails, total = 0, 0

    def ok(name, cond):
        nonlocal fails, total
        total += 1
        if not cond:
            fails += 1
        print(f"  {'PASS' if cond else 'FAIL'}  {name}")

    # 单条校验
    ok("合法旧条目（15 字段）", not check_line(_valid()))
    ok("合法新条目（含证据分层）", not check_line(_entry(root_cause="rc")))
    ok("缺 cause_hypothesis", bool(check_line(_valid(cause_hypothesis=""))))
    ok("id 格式错", bool(check_line(_valid(id="D-1"))))
    ok("observed_at 格式错", bool(check_line(_valid(observed_at="2026/01/01"))))
    ok("target_kind 非法", bool(check_line(_valid(target_kind="misc"))))
    ok("attribution 非法", bool(check_line(_valid(attribution="blame-world"))))
    ok("magnitude 非法", bool(check_line(_valid(magnitude="huge"))))
    ok("stage 非法", bool(check_line(_valid(stage="flying"))))
    ok("status 非法", bool(check_line(_valid(status="maybe"))))
    ok("非字符串字段", bool(check_line(_valid(direction=7))))
    ok("event_status 非法", bool(check_line(_entry(event_status="probably"))))
    ok("cause_evidence 非法", bool(check_line(_entry(cause_evidence="vibes"))))
    ok("root_cause 空", bool(check_line(_entry(root_cause=""))))
    ok("window 非 unknown / 非窗口 id", bool(check_line(_entry(window="W-1"))))
    ok("区分性证据 + 未核事件", bool(check_line(_entry(event_status="unverified",
                                                    cause_evidence="discriminating_test"))))
    ok("posthoc + 未核事件（允许）",
       not check_line(_entry(event_status="unverified", cause_evidence="posthoc")))
    # 处置字段
    ok("decided + contract owner 合法",
       not check_line(_entry(status="accepted", handoff="decided", decision_owner="contract-owner")))
    ok("handoff 非法", bool(check_line(_entry(handoff="done", decision_owner="o"))))
    ok("pending_decision 缺 decision_owner 被抓",
       bool(check_line(_entry(handoff="pending_decision"))))
    ok("accepted 未标 decided 被抓", bool(check_line(_valid(status="accepted"))))
    ok("decision_owner 空串被抓", bool(check_line(_entry(decision_owner=" "))))
    ok("老条目无处置字段仍合法", not check_line(_valid()))

    # 行级 collect
    l1 = json.dumps(_entry())
    ents, errs, dfd = collect([l1])
    ok("collect 单条有效", len(ents) == 1 and not errs and not dfd)
    ents, errs, _ = collect([l1, l1])
    ok("重复 id 被抓", len(ents) == 1 and len(errs) == 1)
    ents, errs, _ = collect([l1, "{ 不是 json"])
    ok("坏 JSON 被抓", len(ents) == 1 and len(errs) == 1)
    ents, errs, _ = collect([l1, "", json.dumps(_entry("DV-20260101-002"))])
    ok("空行被跳过", len(ents) == 2 and not errs)
    ents, errs, dfd = collect([json.dumps(_valid())])
    e0 = ents[0] if ents else {}
    ok("缺新字段填保守默认",
       not errs and e0.get("event_status") == "unverified"
       and e0.get("cause_evidence") == "none"
       and e0.get("root_cause") == e0.get("id")
       and e0.get("window") == "unknown" and len(dfd) == 1)
    ents, errs, _ = collect([json.dumps(_entry(window="W-20990101-001"))], {})
    ok("引用不存在的窗口被抓", not ents and len(errs) == 1)
    wins = {"W-20260101-001": _win()}
    ents, errs, _ = collect([json.dumps(_entry(window="W-20260101-001"))], wins)
    ok("引用存在的窗口通过", len(ents) == 1 and not errs)

    # windows.jsonl
    w1, werr = parse_windows([json.dumps(_win())])
    ok("窗口单条有效", list(w1) == ["W-20260101-001"] and not werr)
    _, werr = parse_windows([json.dumps(_win(n=0))])
    ok("comparison_events=0 被抓", len(werr) == 1)
    _, werr = parse_windows([json.dumps(_win()), json.dumps(_win())])
    ok("窗口 id 重复被抓", len(werr) == 1)
    _, werr = parse_windows([json.dumps({**_win(), "start": "2026/01/01"})])
    ok("窗口日期格式错被抓", len(werr) == 1)

    # 分层计数
    wins = {"W-20260101-001": _win()}
    three = [_entry(f"DV-2026010{i}-00{i}", direction="same", root_cause=f"rc{i}",
                    window="W-20260101-001") for i in (1, 2, 3)]
    s = summarize(three, wins)
    ok("同向 × 同口径 × 独立根因 3 ⇒ 质变信号",
       s["dir_rows"][0]["signal_windows"] == ["r1"])
    same_rc = [_entry(f"DV-2026010{i}-00{i}", direction="same", root_cause="rc",
                      window="W-20260101-001") for i in (1, 2, 3)]
    s = summarize(same_rc, wins)
    ok("同根因不冒充 3 次同向", not s["dir_rows"][0]["signal_windows"]
       and s["dir_rows"][0]["root_causes"] == 1)
    unver = [_entry(f"DV-2026010{i}-00{i}", direction="same", root_cause=f"rc{i}",
                    window="W-20260101-001", event_status="unverified",
                    cause_evidence="none") for i in (1, 2, 3)]
    s = summarize(unver, wins)
    ok("未核事件不进趋势", not s["dir_rows"][0]["signal_windows"]
       and s["states"]["suspicion"] == 3)
    unknown = [_entry(f"DV-2026010{i}-00{i}", direction="same", root_cause=f"rc{i}",
                      window="unknown") for i in (1, 2, 3)]
    s = summarize(unknown, wins)
    ok("无分母不报趋势", not s["dir_rows"][0]["signal_windows"]
       and s["unknown_count"] == 3)
    eligible = [_entry(f"DV-2026010{i}-00{i}", direction="same", root_cause=f"rc{i}",
                       window="W-20260101-001", attribution="rule-lag",
                       cause_evidence="discriminating_test") for i in (1, 2, 3)]
    s = summarize(eligible, wins)
    ok("区分性证据 ⇒ 改规则信号",
       s["rule_lag_eligible"] == 3 and s["rule_signals"] == [("same", "r1", 3)])
    posthoc = [_entry(f"DV-2026010{i}-00{i}", direction="same", root_cause=f"rc{i}",
                      window="W-20260101-001", attribution="rule-lag",
                      cause_evidence="posthoc") for i in (1, 2, 3)]
    s = summarize(posthoc, wins)
    ok("posthoc 不进改规则计数",
       s["rule_lag_eligible"] == 0 and not s["rule_signals"])
    s = summarize([_entry("DV-20260101-001", handoff="decided", decision_owner="o"),
                   _entry("DV-20260101-002", handoff="pending_decision", decision_owner="o"),
                   _entry("DV-20260101-003")], wins)
    ok("处置状态计数（未声明单列，不冒充未交）",
       s["handoff"] == {"decided": 1, "pending_decision": 1, "not_stated": 1})

    # 比率（含零偏差窗口）
    wins2 = {"W-20260101-001": _win(n=10), "W-20260102-001": _win("W-20260102-001", "r1", 4)}
    ratio_es = [_entry("DV-20260101-001", window="W-20260101-001", root_cause="a"),
                _entry("DV-20260102-001", window="W-20260101-001", root_cause="b")]
    s = summarize(ratio_es, wins2)
    rows = {r["id"]: r for r in s["win_rows"]}
    ok("比率 = 独立偏差 / 比对事件", abs(rows["W-20260101-001"]["rate"] - 0.2) < 1e-9)
    ok("零偏差窗口也报 0/N", rows["W-20260102-001"]["independent"] == 0
       and rows["W-20260102-001"]["rate"] == 0.0)

    # --dir：同一契约用到别的账本目录（内部账复用，不 fork checker）
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "windows.jsonl"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps(_win()) + "\n")
        with open(os.path.join(td, "deviations.jsonl"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps(_entry(window="W-20260101-001")) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = main(["check_deviations.py", "--dir", td])
        ok("--dir 校验别的账本目录", rc == 0)

    if fails:
        print(f"SELF-TEST FAIL（{fails}/{total} 未过）")
        return 1
    print(f"SELF-TEST OK（{total} cases）")
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] == "self-test":
        return self_test()
    if len(argv) > 1:
        if len(argv) == 3 and argv[1] == "--dir":
            base = os.path.abspath(argv[2])
            return run(os.path.join(base, "deviations.jsonl"),
                       os.path.join(base, "windows.jsonl"))
        print(f"未知参数: {' '.join(argv[1:])}"
              f"（用法: check_deviations.py [--dir DIR | self-test]）", file=sys.stderr)
        return 2
    return run(LEDGER)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
