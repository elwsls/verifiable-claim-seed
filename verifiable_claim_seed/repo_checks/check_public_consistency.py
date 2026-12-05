#!/usr/bin/env python3
"""公开仓一致性检查（仓级、零依赖、不进 wheel）。

三类不变量：
1. 公开仓不拖带内部上下文：文本文件不得出现内部路径前缀或本机绝对路径。
2. 版本号只有一个真相：pyproject / ai-catalog / server.json / __init__ / mcp_server 必须一致。
3. 文档里反引号标的仓内路径必须存在（相对仓库根、包根或所在文档目录解析）。

用法: python3 verifiable_claim_seed/repo_checks/check_public_consistency.py [repo_root]
退出码: 0 全过 / 1 发现不一致 / 2 用法·环境
"""
import json
import os
import re
import sys
import tempfile

CHECKER_NAME = "check_public_consistency.py"
SKIP_DIRS = {".git", "dist", "build", "__pycache__", ".pytest_cache", ".mypy_cache"}
TEXT_EXTS = {".md", ".txt", ".py", ".json", ".toml", ".yml", ".yaml", ".sh", ".html", ".csv", ".tle", ".patch", ".cfg", ".ini"}
MAX_SCAN_BYTES = 4 * 1024 * 1024

# 内部路径前缀——公开仓出现即违规。字符串拆开写，避免本文件自命中。
FORBIDDEN = ["03" + "项目", "01" + "卡片", "_冷" + "启动验证", "/" + "Users/"]

PATH_RE = re.compile(r"^[A-Za-z0-9_.][A-Za-z0-9_.\-/\[\]]*$")
BACKTICK_RE = re.compile(r"`([^`\n]+)`")
KNOWN_EXTS = {"md", "txt", "py", "json", "toml", "yml", "yaml", "sh", "html", "csv", "tle", "patch", "cfg", "ini"}
KNOWN_DIRS = {
    "verifiable_claim_seed", ".github", "docs", "examples",
    "claims", "data", "deviations", "experience", "repo_checks", "schema", "scripts",
}


def iter_text_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.endswith(".egg-info"))
        for name in sorted(filenames):
            if name == CHECKER_NAME:
                continue
            if os.path.splitext(name)[1].lower() not in TEXT_EXTS:
                continue
            path = os.path.join(dirpath, name)
            try:
                if os.path.getsize(path) > MAX_SCAN_BYTES:
                    continue
                with open(path, "r", encoding="utf-8", errors="replace") as fh:
                    yield path, fh.read()
            except OSError:
                continue


def check_forbidden(root):
    errors = []
    for path, text in iter_text_files(root):
        rel = os.path.relpath(path, root)
        for lineno, line in enumerate(text.splitlines(), 1):
            for marker in FORBIDDEN:
                if marker in line:
                    errors.append("%s:%d 含内部路径标记 %r" % (rel, lineno, marker))
    return errors


def _versions_from_json(text):
    out = []
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return out
    stack = [("", data)]
    while stack:
        prefix, node = stack.pop()
        if isinstance(node, dict):
            for key, val in node.items():
                where = prefix + "/" + key if prefix else key
                if key == "version" and isinstance(val, str):
                    out.append((where, val))
                else:
                    stack.append((where, val))
        elif isinstance(node, list):
            for i, val in enumerate(node):
                stack.append(("%s[%d]" % (prefix, i), val))
    return out


def collect_versions(root):
    found = []

    def add(source, text, pattern):
        m = re.search(pattern, text, re.M)
        if m:
            found.append((source, m.group(1)))
        else:
            found.append((source, None))

    for rel, pattern in (
        ("pyproject.toml", r'^version\s*=\s*"([^"]+)"'),
        ("verifiable_claim_seed/__init__.py", r'^__version__\s*=\s*"([^"]+)"'),
        ("verifiable_claim_seed/mcp_server.py", r'^VERSION\s*=\s*"([^"]+)"'),
    ):
        path = os.path.join(root, rel)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                add(rel, fh.read(), pattern)
        except OSError:
            found.append((rel, None))
    for rel in ("ai-catalog.json", "server.json"):
        path = os.path.join(root, rel)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                found.extend((rel + ":" + where, ver) for where, ver in _versions_from_json(fh.read()))
        except OSError:
            found.append((rel, None))
    return found


def check_versions(root):
    found = collect_versions(root)
    errors = ["%s 缺版本号" % source for source, ver in found if ver is None]
    present = [(source, ver) for source, ver in found if ver is not None]
    distinct = sorted({ver for _, ver in present})
    if len(distinct) > 1:
        detail = ", ".join("%s=%s" % (s, v) for s, v in present)
        errors.append("版本号不一致: " + detail)
    return errors, found


def is_path_candidate(token):
    if "/" not in token or not PATH_RE.match(token):
        return False
    if token.startswith("./") or token.startswith("/"):
        return False
    if token.endswith("/"):
        return True
    if token.split("/")[0] in KNOWN_DIRS:
        return True
    return any(token.endswith("." + ext) for ext in KNOWN_EXTS)


def path_exists(root, doc_path, token):
    bases = [root, os.path.join(root, "verifiable_claim_seed"), os.path.dirname(doc_path)]
    return any(os.path.exists(os.path.join(base, token)) for base in bases)


def check_backticks(root):
    errors = []
    checked = 0
    for path, text in iter_text_files(root):
        if os.path.splitext(path)[1].lower() not in (".md", ".txt"):
            continue
        rel = os.path.relpath(path, root)
        for lineno, line in enumerate(text.splitlines(), 1):
            for token in BACKTICK_RE.findall(line):
                if not is_path_candidate(token):
                    continue
                checked += 1
                if not path_exists(root, path, token):
                    errors.append("%s:%d 反引号路径不存在: %s" % (rel, lineno, token))
    return errors, checked


def run(root):
    errors = []
    errors.extend(check_forbidden(root))
    ver_errors, versions = check_versions(root)
    errors.extend(ver_errors)
    path_errors, checked = check_backticks(root)
    errors.extend(path_errors)
    if errors:
        for err in errors:
            print("FAIL " + err)
        print("PUBLIC-CONSISTENCY FAIL（%d 项）" % len(errors))
        return 1
    vers = sorted({v for _, v in versions})
    print("PUBLIC-CONSISTENCY OK（版本 %s；%d 个版本源；%d 条反引号路径）"
          % ("/".join(vers), len(versions), checked))
    return 0


def self_test():
    cases = 0

    def ok(label, cond):
        nonlocal cases
        cases += 1
        if not cond:
            print("SELFTEST FAIL: " + label)
            raise AssertionError(label)

    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "verifiable_claim_seed", "experience"), exist_ok=True)
        files = {
            "pyproject.toml": '[project]\nversion = "1.2.3"\n',
            "ai-catalog.json": '{"version": "1.2.3"}',
            "server.json": '{"version": "1.2.3", "packages": [{"version": "1.2.3"}]}',
            "verifiable_claim_seed/__init__.py": '__version__ = "1.2.3"\n',
            "verifiable_claim_seed/mcp_server.py": 'VERSION = "1.2.3"\n',
        }
        for rel, content in files.items():
            with open(os.path.join(tmp, rel), "w", encoding="utf-8") as fh:
                fh.write(content)

        errs, found = check_versions(tmp)
        ok("版本一致无错", not errs)
        ok("收集到 6 个版本源", len(found) == 6)

        with open(os.path.join(tmp, "verifiable_claim_seed/mcp_server.py"), "w", encoding="utf-8") as fh:
            fh.write('VERSION = "1.2.4"\n')
        errs, _ = check_versions(tmp)
        ok("mcp_server 漂移被拦", any("不一致" in e for e in errs))

        with open(os.path.join(tmp, "verifiable_claim_seed/mcp_server.py"), "w", encoding="utf-8") as fh:
            fh.write('VERSION = "1.2.3"\n')
        with open(os.path.join(tmp, "server.json"), "w", encoding="utf-8") as fh:
            fh.write('{"version": "1.2.3", "packages": [{"version": "9.9.9"}]}')
        errs, _ = check_versions(tmp)
        ok("server packages 漂移被拦", any("不一致" in e for e in errs))

        with open(os.path.join(tmp, "server.json"), "w", encoding="utf-8") as fh:
            fh.write('{"version": "1.2.3", "packages": [{"version": "1.2.3"}]}')
        doc = os.path.join(tmp, "verifiable_claim_seed", "experience", "README.md")
        with open(doc, "w", encoding="utf-8") as fh:
            fh.write("样例 `examples/sample.md`，目录 `experience/`，glob `schema/*.json`，"
                     "注册名 `io.github.x/pkg`，命令 `python3 tool.py x`。\n")
        os.makedirs(os.path.join(tmp, "verifiable_claim_seed", "experience", "examples"))
        with open(os.path.join(tmp, "verifiable_claim_seed", "experience", "examples", "sample.md"), "w") as fh:
            fh.write("x\n")
        errs, checked = check_backticks(tmp)
        ok("存在的路径通过", not errs)
        ok("glob/命令/注册名被跳过（只查 2 条）", checked == 2)

        with open(doc, "a", encoding="utf-8") as fh:
            fh.write("死链 `verifiable_claim_seed/missing.md`。\n")
        errs, _ = check_backticks(tmp)
        ok("死链被拦", any("missing.md" in e for e in errs))

        with open(doc, "w", encoding="utf-8") as fh:
            fh.write("内部路径 `" + FORBIDDEN[0] + "/x.md`。\n")
        errs = check_forbidden(tmp)
        ok("内部路径前缀被拦", bool(errs))

        with open(os.path.join(tmp, "verifiable_claim_seed", "leak.py"), "w", encoding="utf-8") as fh:
            fh.write("PATH = '" + FORBIDDEN[3] + "someone/dev'\n")
        errs = check_forbidden(tmp)
        ok("本机绝对路径被拦", any("leak.py" in e for e in errs))

        with open(os.path.join(tmp, CHECKER_NAME), "w", encoding="utf-8") as fh:
            fh.write("MARKERS = " + repr(FORBIDDEN) + "\n")
        errs = check_forbidden(tmp)
        ok("检查器自身被跳过", not any(CHECKER_NAME in e for e in errs))

    print("REPO-CHECK SELF-TEST OK（%d cases）" % cases)
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] in ("self-test", "--self-test"):
        return self_test()
    if len(argv) > 2:
        print("用法: check_public_consistency.py [repo_root | self-test]", file=sys.stderr)
        return 2
    if len(argv) == 2:
        root = os.path.abspath(argv[1])
    else:
        here = os.path.dirname(os.path.abspath(__file__))
        root = os.path.dirname(os.path.dirname(here))
    if not os.path.isdir(root):
        print("仓库根不存在: " + root, file=sys.stderr)
        return 2
    return run(root)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
