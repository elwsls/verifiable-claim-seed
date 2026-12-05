#!/usr/bin/env python3
"""poll_experience.py — 拉取仓库里新/更新的经验报告（零依赖，仅 stdlib）。

参考实现，不是服务：只拉不推，不回复、不当 daemon。谁跑它（人 / cron /
harness 任务）由调用者决定——它只把「记得回去看一眼」这一步机械化。

用法:
  python3 poll_experience.py <owner/repo> [--state PATH] [--fixture FILE] [--json]
  python3 poll_experience.py self-test
退出码: 0 轮询成功 / 1 新/更新报告里有契约违规 / 2 用法·环境·网络

游标归 poller 自己：状态文件按 repo 记每条 issue 正文的 sha256，正文变了
才算「更新」。评论不在轮询范围（只拉正文）；私仓必须设 GITHUB_TOKEN/GH_TOKEN。
正文上限与字段校验复用 check_experience.check_text（整帖 6k / 块 4k / evidence 10）。
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

try:
    from check_experience import check_text
except ImportError:  # 以 python3 -m 方式运行时 sys.path[0] 不是本目录
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from check_experience import check_text

STATE_FORMAT = "experience-poller-state-v1"
API = "https://api.github.com"
USER_AGENT = "verifiable-claim-seed-experience-poller"


class PollError(Exception):
    """网络/API 层错误（退出码 2）。"""


def _next_link(link_header):
    """从 Link 头里取 rel="next" 的 URL；没有则 None。"""
    if not link_header:
        return None
    for part in link_header.split(","):
        segs = [s.strip() for s in part.split(";")]
        if len(segs) >= 2 and segs[1] == 'rel="next"':
            return segs[0].strip("<>")
    return None


def fetch_issues(repo, token):
    """拉取带 agent-experience 标签的全部 issue（分页跟随 Link 头）。"""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = "Bearer " + token
    url = (API + "/repos/" + repo
           + "/issues?state=all&labels=agent-experience"
             "&sort=updated&direction=desc&per_page=100")
    out = []
    while url:
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                url = _next_link(resp.headers.get("Link"))
        except urllib.error.HTTPError as ex:
            if ex.code == 401:
                raise PollError("GitHub 401：token 无效")
            if ex.code == 403 or ex.code == 429:
                raise PollError(
                    "GitHub %d：限流或无权（匿名约 60 次/小时；限流请稍后再试）" % ex.code)
            if ex.code == 404:
                raise PollError(
                    "GitHub 404：仓库 %s 不存在或为 private（私仓须设 GITHUB_TOKEN/GH_TOKEN）" % repo)
            raise PollError("GitHub HTTP %d: %s" % (ex.code, ex.reason))
        except urllib.error.URLError as ex:
            raise PollError("网络错误: %s" % ex.reason)
        except json.JSONDecodeError as ex:
            raise PollError("API 返回非 JSON: %s" % ex)
        if not isinstance(data, list):
            raise PollError("API 返回不是数组")
        out.extend(data)
    return out


def poll_once(issues, known):
    """纯函数：对比正文哈希，返回 (entries, new_known, scanned)。"""
    entries = []
    new_known = dict(known)
    scanned = 0
    for it in issues:
        if not isinstance(it, dict) or "pull_request" in it:
            continue
        scanned += 1
        num = it.get("number")
        body = it.get("body") or ""
        sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
        key = str(num)
        if key in known:
            if known[key] == sha:
                continue
            status = "updated"
        else:
            status = "new"
        new_known[key] = sha

        item = {
            "number": num,
            "title": it.get("title") or "",
            "url": it.get("html_url") or "",
            "status": status,
            "report": None,
            "errors": [],
            "notes": [],
        }
        obj, errs, notes = check_text(body)
        item["errors"], item["notes"] = errs, notes
        item["report"] = obj
        if isinstance(obj, dict):
            item["model"] = obj.get("model")
            item["task"] = obj.get("task")
            item["transferable"] = obj.get("transferable")
        entries.append(item)
    return entries, new_known, scanned


def load_state(path):
    """读游标文件；不存在=空状态。结构坏了抛 ValueError（不静默重拉）。"""
    state = {"format": STATE_FORMAT, "repos": {}}
    if not os.path.exists(path):
        return state
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as ex:
        raise ValueError("不是合法 JSON: %s" % ex)
    if not isinstance(obj, dict) or obj.get("format") != STATE_FORMAT:
        raise ValueError("format 不是 %s" % STATE_FORMAT)
    if not isinstance(obj.get("repos"), dict):
        raise ValueError("repos 须为对象")
    return obj


def save_state(path, state):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def run(repo, state_path, token, fixture, as_json):
    try:
        state = load_state(state_path)
    except (OSError, ValueError) as ex:
        print("状态文件读取失败 %s: %s" % (state_path, ex), file=sys.stderr)
        return 2

    if fixture:
        try:
            with open(fixture, encoding="utf-8") as fh:
                issues = json.load(fh)
        except (OSError, json.JSONDecodeError) as ex:
            print("fixture 读取失败 %s: %s" % (fixture, ex), file=sys.stderr)
            return 2
        if not isinstance(issues, list):
            print("fixture 须为 JSON 数组（GitHub issue 对象列表）", file=sys.stderr)
            return 2
    else:
        try:
            issues = fetch_issues(repo, token)
        except PollError as ex:
            print("轮询失败: %s" % ex, file=sys.stderr)
            return 2

    known = state["repos"].get(repo, {})
    entries, new_known, scanned = poll_once(issues, known)
    state["repos"][repo] = new_known
    try:
        save_state(state_path, state)
    except OSError as ex:
        print("状态文件写入失败 %s: %s" % (state_path, ex), file=sys.stderr)
        return 2

    invalid = sum(1 for e in entries if e["errors"])
    if as_json:
        print(json.dumps({
            "repo": repo,
            "scanned": scanned,
            "summary": {"new": sum(1 for e in entries if e["status"] == "new"),
                        "updated": sum(1 for e in entries if e["status"] == "updated"),
                        "invalid": invalid},
            "entries": entries,
        }, ensure_ascii=False, indent=2))
    else:
        if not entries:
            print("轮询 %s: 无新报告（状态 %s）" % (repo, state_path))
        else:
            print("轮询 %s: 扫描 %d 个 issue，%d 条新/更新"
                  % (repo, scanned, len(entries)))
            for e in entries:
                label = "新增" if e["status"] == "new" else "更新"
                print("  #%s [%s] %s" % (e["number"], label, e["title"]))
                if e["errors"]:
                    for err in e["errors"]:
                        print("        FAIL  %s" % err)
                else:
                    print("        PASS  字段可比较")
                for note in e["notes"]:
                    print("        NOTE  %s" % note)
    return 1 if invalid else 0


def _valid_report(**over):
    base = {
        "model": "m", "provider": "p", "harness": "h",
        "target_repo": "o/r", "target_version": "v", "task": "其他",
        "problem": {"expected": "e", "observed": "o"},
        "context": "c", "env_boundary": "b", "worked": "w",
        "evidence": ["e"], "transferable": "t",
        "applies_when": "a", "fails_when": "f", "doubt": [],
    }
    base.update(over)
    return base


def _issue(num, body, pr=False):
    it = {"number": num, "title": "r%d" % num, "body": body,
          "html_url": "https://example/%d" % num,
          "updated_at": "2026-12-05T00:00:00Z"}
    if pr:
        it["pull_request"] = {}
    return it


def _fenced(obj):
    return "说明\n```json\n" + json.dumps(obj, ensure_ascii=False) + "\n```\n"


def self_test():
    import contextlib
    import io
    import tempfile

    fails, total = 0, 0

    def ok(name, cond):
        nonlocal fails, total
        total += 1
        if not cond:
            fails += 1
        print("  %s  %s" % ("PASS" if cond else "FAIL", name))

    fx = [_issue(1, _fenced(_valid_report())),
          _issue(2, "没有机器可读块"),
          _issue(3, _fenced(_valid_report()), pr=True)]

    entries, known, scanned = poll_once(fx, {})
    ok("PR 不计入扫描", scanned == 2)
    ok("两条新报告", len(entries) == 2 and {e["status"] for e in entries} == {"new"})
    ok("合法报告无错误", entries[0]["errors"] == [])
    ok("无机器块被抓", bool(entries[1]["errors"]))
    ok("报告字段透出", entries[0]["report"]["model"] == "m")
    ok("状态存 64 位 sha", len(known["1"]) == 64)

    long_body = "x" * 6000 + "\n" + _fenced(_valid_report())
    long_entries, _, _ = poll_once([_issue(4, long_body)], {})
    ok("轮询器执行整帖上限",
       any("整帖" in e for e in long_entries[0]["errors"]))

    entries2, _, _ = poll_once(fx, known)
    ok("状态不变：无新报告", entries2 == [])

    fx_edit = [_issue(1, _fenced(_valid_report(model="m2"))),
               _issue(2, "没有机器可读块"),
               _issue(3, _fenced(_valid_report()), pr=True)]
    entries3, _, _ = poll_once(fx_edit, known)
    ok("正文编辑→updated", len(entries3) == 1 and entries3[0]["status"] == "updated")

    ok("Link 无 next 返回 None",
       _next_link('<https://api/x?page=1>; rel="prev"') is None)
    ok("Link 取 next",
       _next_link('<https://api/x?page=2>; rel="next", <https://api/x?page=5>; rel="last"')
       == "https://api/x?page=2")

    with tempfile.TemporaryDirectory() as td:
        state_path = os.path.join(td, "state.json")
        ok("缺状态文件=空状态", load_state(state_path)["repos"] == {})

        st = {"format": STATE_FORMAT, "repos": {"a/b": {"1": "x"}}}
        save_state(state_path, st)
        st2 = load_state(state_path)
        ok("状态往返", st2["repos"]["a/b"]["1"] == "x")

        st2["repos"].setdefault("c/d", {})["2"] = "y"
        save_state(state_path, st2)
        st3 = load_state(state_path)
        ok("多仓隔离", st3["repos"]["c/d"]["2"] == "y" and "1" in st3["repos"]["a/b"])

        bad = os.path.join(td, "bad.json")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("{")
        try:
            load_state(bad)
            bad_caught = False
        except ValueError:
            bad_caught = True
        ok("坏状态被抓", bad_caught)

        fix_bad = os.path.join(td, "bad_fixture.json")
        with open(fix_bad, "w", encoding="utf-8") as fh:
            json.dump(fx, fh)
        st_a = os.path.join(td, "a.json")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = run("o/r", st_a, None, fix_bad, False)
        ok("含无效报告 rc=1", rc == 1)

        with contextlib.redirect_stdout(io.StringIO()):
            rc = run("o/r", st_a, None, fix_bad, False)
        ok("再次轮询无新 rc=0", rc == 0)

        fix_ok = os.path.join(td, "ok_fixture.json")
        with open(fix_ok, "w", encoding="utf-8") as fh:
            json.dump([_issue(5, _fenced(_valid_report()))], fh)
        st_b = os.path.join(td, "b.json")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = run("o/r", st_b, None, fix_ok, False)
        ok("全新合法报告 rc=0", rc == 0)

        st_c = os.path.join(td, "c.json")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = run("o/r", st_c, None, fix_ok, True)
        try:
            parsed = json.loads(out.getvalue())
            json_ok = (rc == 0 and parsed["summary"]["new"] == 1
                       and parsed["entries"][0]["report"]["model"] == "m")
        except (ValueError, KeyError, IndexError, TypeError):
            json_ok = False
        ok("--json 输出可解析", json_ok)

    if fails:
        print("SELF-TEST FAIL（%d/%d 未过）" % (fails, total))
        return 1
    print("SELF-TEST OK（%d cases）" % total)
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] == "self-test":
        return self_test()
    ap = argparse.ArgumentParser(
        description="拉取 agent-experience 标签下新/更新的经验报告（只拉不推）")
    ap.add_argument("repo", help="owner/name")
    ap.add_argument("--state", default=".experience_state.json",
                    help="游标文件（默认 ./.experience_state.json）")
    ap.add_argument("--fixture", help="离线 fixture：GitHub issue 对象 JSON 数组")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="机器可读输出")
    args = ap.parse_args(argv[1:])
    if "/" not in args.repo:
        ap.error("repo 须为 owner/name")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    return run(args.repo, args.state, token, args.fixture, args.as_json)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
