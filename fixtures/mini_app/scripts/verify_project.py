# -*- coding: utf-8 -*-
"""被测小程序工程静态校验：逐项打印 PASS / FAIL，任一失败退出码非 0。

用法：
    python scripts/verify_project.py
    python scripts/verify_project.py --other <另一个仓库的 fixtures/mini_app 目录>
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

PAGES = [
    ("首页", "home", "pages/home/index"),
    ("资源大厅", "resources", "pages/resources/index"),
    ("资源地图", "map", "pages/map/index"),
    ("发布供需", "publish", "pages/publish/index"),
    ("活动瀑布流", "events", "pages/events/index"),
    ("活动详情与报名", "event-detail", "pages/event-detail/index"),
    ("电子票", "ticket", "pages/ticket/index"),
    ("会员动态", "feed", "pages/feed/index"),
    ("学院", "academy", "pages/academy/index"),
    ("我的", "mine", "pages/mine/index"),
    ("认证", "verify", "pages/verify/index"),
    ("管家对话", "steward", "pages/steward/index"),
]

SELFCHECK = ("自检汇总", "selfcheck", "pages/selfcheck/index")

REQUIRED_FILES = [
    "app.ts",
    "app.json",
    "app.wxss",
    "project.config.json",
    "sitemap.json",
    "tsconfig.json",
    "package.json",
    "package-lock.json",
    "README.md",
    ".gitignore",
    "assets/checkin-qr.png",
]

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    line = ("PASS  " if ok else "FAIL  ") + name
    if detail:
        line += "  -> " + detail
    print(line)


def read_text(path):
    return path.read_text(encoding="utf-8")


def source_files(base):
    out = []
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        if "node_modules" in p.parts or "miniprogram_npm" in p.parts:
            continue
        if p.name == "package-lock.json":
            continue
        if p.suffix in (".ts", ".wxml", ".wxss", ".json"):
            out.append(p)
    return out


def tree_hashes(base):
    out = {}
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        if "node_modules" in p.parts or "miniprogram_npm" in p.parts:
            continue
        rel = str(p.relative_to(base)).replace("\\", "/")
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--other", default=None, help="另一个仓库的 fixtures/mini_app 目录，用于逐文件哈希比对")
    args = ap.parse_args()

    for rel in REQUIRED_FILES:
        check("工程文件存在: " + rel, (ROOT / rel).exists())

    for name, slug, route in PAGES:
        missing = [ext for ext in (".ts", ".wxml", ".wxss", ".json") if not (ROOT / (route + ext)).exists()]
        check("页面四件套齐全: %s (%s)" % (name, route), not missing, "缺 " + ", ".join(missing) if missing else "")

    js_pages = [str(p.relative_to(ROOT)) for p in (ROOT / "pages").rglob("*.js")]
    check("pages/ 下没有任何 .js", not js_pages, "; ".join(js_pages))

    js_all = [
        str(p.relative_to(ROOT))
        for p in ROOT.rglob("*.js")
        if "node_modules" not in p.parts and "miniprogram_npm" not in p.parts
    ]
    check("工程内没有任何 .js 源文件", not js_all, "; ".join(js_all))

    for name, slug, route in PAGES + [SELFCHECK]:
        jpath = ROOT / (route + ".json")
        wpath = ROOT / (route + ".wxml")
        if not (jpath.exists() and wpath.exists()):
            check("TDesign 组件声明并使用: %s" % name, False, "缺页面文件")
            continue
        data = json.loads(read_text(jpath))
        using = data.get("usingComponents") or {}
        tds = [k for k, v in using.items() if isinstance(v, str) and v.startswith("tdesign-miniprogram/")]
        wxml = read_text(wpath)
        used = [k for k in tds if re.search(r"<" + re.escape(k) + r"[\s/>]", wxml)]
        check(
            "TDesign 组件声明并使用: %s" % name,
            bool(used),
            "声明 %d 个，wxml 实际使用: %s" % (len(tds), ", ".join(used) if used else "无"),
        )

    app = json.loads(read_text(ROOT / "app.json"))
    pages = app.get("pages") or []
    need = [r for _, _, r in PAGES] + [SELFCHECK[2]]
    missing = [r for r in need if r not in pages]
    check("app.json pages 覆盖 12 页 + selfcheck", not missing, "缺: " + ", ".join(missing) if missing else "")

    tab_paths = [t.get("pagePath") for t in (app.get("tabBar") or {}).get("list", [])]
    check(
        "app.json tabBar 为 首页 / 资源大厅 / 我的",
        tab_paths == ["pages/home/index", "pages/resources/index", "pages/mine/index"],
        str(tab_paths),
    )

    tsconfig = json.loads(read_text(ROOT / "tsconfig.json"))
    check(
        "tsconfig.json 存在且未禁止产出（noEmit 不为 true）",
        tsconfig.get("compilerOptions", {}).get("noEmit") is not True,
    )
    pcfg = json.loads(read_text(ROOT / "project.config.json"))
    plugins = (pcfg.get("setting") or {}).get("useCompilerPlugins") or []
    check(
        "project.config.json 启用 TypeScript 编译插件",
        "typescript" in plugins,
        json.dumps(plugins, ensure_ascii=False),
    )

    pkg = json.loads(read_text(ROOT / "package.json"))
    deps = pkg.get("dependencies") or {}
    dev = pkg.get("devDependencies") or {}
    scripts = pkg.get("scripts") or {}
    check("package.json 依赖 tdesign-miniprogram", "tdesign-miniprogram" in deps, json.dumps(deps, ensure_ascii=False))
    check(
        "package.json devDependencies 含 miniprogram-api-typings 与 typescript",
        "miniprogram-api-typings" in dev and "typescript" in dev,
        json.dumps(dev, ensure_ascii=False),
    )
    check("package.json 含 typecheck 脚本", "typecheck" in scripts, json.dumps(scripts, ensure_ascii=False))

    check("assets/checkin-qr.png 存在", (ROOT / "assets" / "checkin-qr.png").exists())

    missing_run = [route for _, _, route in PAGES if "runChecks" not in read_text(ROOT / (route + ".ts"))]
    check("12 页都实现 runChecks()", not missing_run, "; ".join(missing_run))

    # 漏掉 <import> 时 <template is="compat-panel"> 不会渲染：页面没有横向手势测试条，
    # 截图里也没有机型 / 微信版本留痕栏（地图页曾出过这个问题）。
    missing_panel = []
    for _, _, route in PAGES:
        wxml = read_text(ROOT / (route + ".wxml"))
        if '<import src="../../common/compat-panel.wxml"/>' not in wxml or '<template is="compat-panel"' not in wxml:
            missing_panel.append(route)
    check("12 页都引入并渲染自检面板（手势测试条 + 机型留痕栏）", not missing_panel, "; ".join(missing_panel))

    srcs = source_files(ROOT)
    bad_mock = [str(p.relative_to(ROOT)) for p in srcs if "mockWxMethod" in read_text(p)]
    check("默认代码路径没有 mockWxMethod 注入", not bad_mock, "; ".join(bad_mock))

    url_hits = []
    for p in srcs:
        if p.name == "sitemap.json":
            continue
        for m in re.finditer(r"https?://[^\s\"'<>)]+", read_text(p)):
            url_hits.append("%s: %s" % (p.relative_to(ROOT), m.group(0)))
    check("源码中没有外网 URL（不请求任何外网）", not url_hits, "; ".join(url_hits))

    if args.other:
        other = pathlib.Path(args.other)
        if not other.exists():
            check("另一仓库目录存在: " + str(other), False)
        else:
            mine = tree_hashes(ROOT)
            theirs = tree_hashes(other)
            only_mine = sorted(set(mine) - set(theirs))
            only_theirs = sorted(set(theirs) - set(mine))
            diff = sorted(k for k in set(mine) & set(theirs) if mine[k] != theirs[k])
            ok = not (only_mine or only_theirs or diff)
            if ok:
                detail = "逐文件 SHA-256 一致，共 %d 个文件" % len(mine)
            else:
                detail = "仅本仓: %s；仅对方: %s；内容不同: %s" % (only_mine, only_theirs, diff)
            check("两个仓库 fixtures/mini_app 逐文件哈希一致", ok, detail)

    failed = [n for n, ok, _ in RESULTS if not ok]
    print("")
    print("合计 %d 项，失败 %d 项" % (len(RESULTS), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
