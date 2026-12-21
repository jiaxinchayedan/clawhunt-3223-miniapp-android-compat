# -*- coding: utf-8 -*-
"""真机口径的硬门槛校验函数。

所有函数返回「错误信息列表」（空列表 = 通过）。tests/test_*.py 与 tests/test_gate_selftest.py
共用同一套判据，保证「仓库里的门禁」和「自检里验证的门禁」是同一份实现。
"""
import collections
import csv
import datetime
import json
import pathlib
import re
import struct

PNG_SIG = b"\x89PNG\r\n\x1a\n"
PHONE = re.compile(r"1[3-9]\d{9}")
EMAIL = re.compile(r"[\w.+-]+@([\w-]+\.[\w.-]+)")
TRACE = re.compile(r"设备\s+\S+.*·\s*\d{4}-\d{2}-\d{2}")
SOURCE_RE = re.compile(r"^真机实测（.+，微信\s+.+）$")

ISSUE_HEAD = re.compile(r"^##\s+([A-Z]+-\d{3})\s+·\s+(.+?)\s+·\s+(.+?)\s+·\s+(.+?)\s*$")
FIELD = re.compile(r"^-\s*([^：:]+)[：:]\s*(.*)$")
STEP = re.compile(r"^\s{2,}(\d+)\.\s+(.*)$")


# ---------------------------------------------------------------- 基础工具

def png_size(path):
    try:
        head = pathlib.Path(path).read_bytes()[:24]
    except Exception:
        return None
    if head[:8] != PNG_SIG:
        return None
    return struct.unpack(">II", head[16:24])


def parse_issues(text):
    """把 issues.md 解析成 [{id, device_name, page, check, fields:{...}, steps:[...]}]。"""
    issues = []
    cur = None
    in_steps = False
    for line in text.splitlines():
        m = ISSUE_HEAD.match(line)
        if m:
            cur = {"id": m.group(1), "device_name": m.group(2), "page": m.group(3),
                   "check": m.group(4), "fields": {}, "steps": []}
            issues.append(cur)
            in_steps = False
            continue
        if cur is None:
            continue
        s = STEP.match(line)
        if s and in_steps:
            cur["steps"].append(s.group(2).strip())
            continue
        f = FIELD.match(line)
        if f:
            key = f.group(1).strip()
            if key == "复现步骤":
                in_steps = True
                continue
            in_steps = False
            cur["fields"][key] = f.group(2).strip()
    return issues


def check_names(cfg):
    return [c["name"] for c in cfg["checks"]]


def page_slug(cfg, page_name):
    for p in cfg["pages"]:
        if p["name"] == page_name:
            return p["slug"]
    return ""


def capability(cfg, slug, source_key):
    return bool(((cfg.get("capabilities") or {}).get(slug) or {}).get(source_key))


def note_segment(notes, name):
    for seg in (notes or "").split("；"):
        seg = seg.strip()
        if seg.startswith(name + "："):
            return seg[len(name) + 1:].strip()
    return ""


def derive_vendor(cfg, brand, model):
    if cfg.get("platform") != "android":
        return ""
    text = ("%s %s" % (brand or "", model or "")).lower()
    for vendor, keys in (cfg.get("vendor_brand_map") or {}).items():
        for key in keys:
            if str(key).lower() in text:
                return vendor
    return "未识别（brand=%s）" % (brand or "空")


def load_matrix_rows(root, cfg):
    path = pathlib.Path(root) / cfg["matrix_csv"]
    if not path.exists():
        return None
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------- 配置与契约

def v_config_contract(cfg, contract):
    errs = []
    if cfg["order_id"] != contract["order_id"]:
        errs.append("ingest_config 与 contract 的 order_id 不一致")
    if [p["name"] for p in cfg["pages"]] != list(contract["pages"]):
        errs.append("ingest_config 的 12 页顺序/名称必须与 contract.pages 一致")
    for p in cfg["pages"]:
        if contract["page_slug"].get(p["name"]) != p["slug"]:
            errs.append("slug 不一致：%s" % p["name"])
        if contract["page_map"].get(p["name"]) != p["path"]:
            errs.append("path 不一致：%s" % p["name"])
    if [c["name"] for c in cfg["checks"]] != [c["name"] for c in contract["checks"]]:
        errs.append("检查项列必须与 contract.checks 一致")
    if len(cfg["devices"]) != contract["expected_devices"]:
        errs.append("机型数必须等于 contract.expected_devices")
    if len(cfg["devices"]) * len(cfg["pages"]) != contract["expected_rows"]:
        errs.append("机型数 × 页面数必须等于 contract.expected_rows")
    caps = cfg.get("capabilities") or {}
    for p in cfg["pages"]:
        if p["slug"] not in caps:
            errs.append("能力表缺页面：%s（slug=%s）" % (p["name"], p["slug"]))
            continue
        for c in cfg["checks"]:
            if c["source_key"] not in caps[p["slug"]]:
                errs.append("能力表缺 %s / %s" % (p["name"], c["name"]))
        if "keyboard" not in caps[p["slug"]]:
            errs.append("能力表缺 %s / keyboard（用于与导出 has_input 交叉校验）" % p["name"])
    if "input_pages" in contract:
        want = {p["name"] for p in cfg["pages"] if capability(cfg, p["slug"], "keyboard")}
        if want != set(contract["input_pages"]):
            errs.append("contract.input_pages %s 与能力表的 keyboard 能力 %s 不一致"
                        % (sorted(contract["input_pages"]), sorted(want)))
    return errs


# ---------------------------------------------------------------- 矩阵

def v_matrix_shape(rows, cfg, contract):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在：%s（先跑 python harness/ingest_device.py）" % cfg["matrix_csv"]]
    names = check_names(cfg)
    if len(rows) != contract["expected_rows"]:
        errs.append("矩阵必须是 %d 行（%d 机型 × 12 页面），实际 %d"
                    % (contract["expected_rows"], contract["expected_devices"], len(rows)))
    labels = {r.get("档位", "") for r in rows}
    want = {d["label"] for d in cfg["devices"]}
    if labels != want:
        errs.append("档位集合 %s 必须等于机型集合 %s" % (sorted(labels), sorted(want)))
    if len(labels) != contract["expected_devices"]:
        errs.append("机型数必须为 %d，实际 %d" % (contract["expected_devices"], len(labels)))
    pages = {r.get("页面", "") for r in rows}
    if pages != set(contract["pages"]):
        errs.append("页面集合必须逐字等于工单的 12 个中文页名，差异：%s"
                    % sorted(pages ^ set(contract["pages"])))
    combos = collections.Counter((r.get("档位"), r.get("页面")) for r in rows)
    dup = [k for k, v in combos.items() if v != 1]
    if dup:
        errs.append("机型×页面组合必须各出现恰 1 次，重复：%s" % dup)
    if rows:
        header = set(rows[0].keys())
        for col in cfg["head_columns"] + names + cfg["tail_columns"]:
            if col not in header:
                errs.append("矩阵缺列：%s" % col)
    if cfg["platform"] == "android" and rows:
        vendors = collections.Counter(r.get("vendor", "") for r in rows)
        if set(vendors) != set(contract["vendor_enum"]):
            errs.append("vendor 必须覆盖四档 %s，实际 %s" % (contract["vendor_enum"], sorted(vendors)))
        for v, n in vendors.items():
            if n != 12:
                errs.append("每档 vendor 必须恰 12 行，实际 %s=%d" % (v, n))
        if len({r.get("机型", "") for r in rows}) != contract["expected_devices"]:
            errs.append("机型名称数必须等于机型数")
    if cfg["platform"] == "ios":
        for n in ("安全区", "键盘遮挡"):
            if n not in names:
                errs.append("验收标准 2：「%s」必须有专门检查项列" % n)
    return errs


def v_matrix_values(rows, cfg, contract):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在"]
    names = check_names(cfg)
    pending = []
    for r in rows:
        tag = "%s / %s" % (r.get("档位"), r.get("页面"))
        for n in names:
            v = (r.get(n) or "").strip()
            if not v:
                errs.append("单元格为空（该机型/页面/检查项未采集）：%s / %s" % (tag, n))
            elif v == "pending":
                pending.append("%s / %s" % (tag, n))
            elif v not in contract["result_enum"]:
                errs.append("取值非法：%s / %s = %r（允许 %s）" % (tag, n, v, contract["result_enum"]))
        if not (r.get("notes") or "").strip():
            errs.append("notes 不得为空：%s" % tag)
    if pending:
        errs.append("以下单元格为 pending（真机上尚未操作，交付前必须全部操作并判定）：%s" % "；".join(pending))
    for r in rows:
        notes = r.get("notes") or ""
        for n in names:
            if (r.get(n) or "").strip() != "n/a":
                continue
            seg = note_segment(notes, n)
            if not seg:
                errs.append("n/a 必须在 notes 点名原因：%s / %s / %s" % (r.get("档位"), r.get("页面"), n))
            elif any(bad in seg for bad in ("未采集", "未给出", "pending")):
                errs.append("n/a 原因不得是占位说明：%s / %s / %s -> %s"
                            % (r.get("档位"), r.get("页面"), n, seg))
    return errs


def v_matrix_source(rows, cfg):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在"]
    bad_words = [w.lower() for w in (cfg.get("forbidden_words") or [])]
    for r in rows:
        tag = "%s / %s" % (r.get("档位"), r.get("页面"))
        src = (r.get("数据来源") or "").strip()
        if not src:
            errs.append("数据来源为空（该机型尚未真机导出）：%s" % tag)
        elif not SOURCE_RE.match(src):
            errs.append("数据来源必须形如「真机实测（机型，微信 版本）」：%s -> %r" % (tag, src))
        low_src = src.lower()
        low_notes = (r.get("notes") or "").lower()
        for w in bad_words:
            if w in low_src:
                errs.append("数据来源出现禁用词「%s」（模拟器/mock 结果不得进真机矩阵）：%s -> %r" % (w, tag, src))
            if w in low_notes:
                errs.append("notes 出现禁用词「%s」：%s" % (w, tag))
        for col in ("设备", cfg["os_column"], "微信版本"):
            v = (r.get(col) or "").strip()
            if not v or v == "未采集":
                errs.append("「%s」不得为空或未采集：%s" % (col, tag))
        os_v = (r.get(cfg["os_column"]) or "").strip()
        if os_v and not os_v.startswith(cfg["system_prefix"]):
            errs.append("系统版本应以 %s 开头：%s -> %r" % (cfg["system_prefix"], tag, os_v))
        wv = (r.get("微信版本") or "").strip()
        if wv in (cfg.get("forbidden_wechat_versions") or []):
            errs.append("微信版本 %s 是模拟器时代版本，订单要求微信最新版：%s" % (wv, tag))
        if cfg["platform"] == "android":
            rom = (r.get("ROM") or "").strip()
            if not rom or "未提供" in rom or "未采集" in rom:
                errs.append("ROM 必须在 raw/device-<label>.json 的 device.rom 补齐：%s -> %r" % (tag, rom))
    return errs


def v_matrix_capability(rows, cfg):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在"]
    for r in rows:
        slug = page_slug(cfg, r.get("页面"))
        if not slug:
            errs.append("矩阵出现能力表之外的页面：%r" % r.get("页面"))
            continue
        for chk in cfg["checks"]:
            name, key = chk["name"], chk["source_key"]
            v = (r.get(name) or "").strip()
            if capability(cfg, slug, key) and v not in ("通过", "问题"):
                errs.append("该页具备「%s」能力，必须给出 pass/fail 判定（不允许 n/a/空/pending）：%s / %s -> %r"
                            % (name, r.get("档位"), r.get("页面"), v))
    return errs


def v_matrix_platform_rules(rows, cfg, contract, issues):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在"]
    names = check_names(cfg)
    if cfg["platform"] == "ios":
        for n in ("安全区", "键盘遮挡", "下拉刷新", "地图手势", "分享卡片"):
            if n not in names:
                errs.append("iOS 订单要求的检查项列缺失：%s" % n)
        for r in rows:
            slug = page_slug(cfg, r.get("页面"))
            for chk in cfg["checks"]:
                if chk["source_key"] not in ("pull_down", "map_gesture", "share_card"):
                    continue
                if capability(cfg, slug, chk["source_key"]):
                    v = (r.get(chk["name"]) or "").strip()
                    if v not in ("通过", "问题"):
                        errs.append("iOS：该页具备「%s」，必须有 pass/fail 判定：%s / %s -> %r"
                                    % (chk["name"], r.get("档位"), r.get("页面"), v))
    else:
        for n in ("字体缩放", "全面屏手势冲突", "返回键行为", "地图加载", "图片上传与压缩", "扫码签到", "订阅消息授权弹窗"):
            if n not in names:
                errs.append("安卓订单要求的检查项列缺失：%s" % n)
        for r in rows:
            slug = page_slug(cfg, r.get("页面"))
            for chk in cfg["checks"]:
                if capability(cfg, slug, chk["source_key"]):
                    v = (r.get(chk["name"]) or "").strip()
                    if v not in ("通过", "问题"):
                        errs.append("安卓：该页具备「%s」，必须有 pass/fail 判定：%s / %s -> %r"
                                    % (chk["name"], r.get("档位"), r.get("页面"), v))
        scan_page = contract["scan_page"]
        scan_rows = [r for r in rows if r.get("页面") == scan_page]
        if len(scan_rows) != contract["expected_devices"]:
            errs.append("「%s」页必须有 %d 个机型的行，实际 %d"
                        % (scan_page, contract["expected_devices"], len(scan_rows)))
        for r in scan_rows:
            v = (r.get("扫码签到") or "").strip()
            if v not in ("通过", "问题"):
                errs.append("验收标准 3：扫码签到必须在每个机型上真实判定：「%s」/ %s -> %r"
                            % (scan_page, r.get("档位"), v))
            elif v == "问题":
                if not any(i["fields"].get("页面") == scan_page and i["fields"].get("检查项") == "扫码签到"
                           for i in issues):
                    errs.append("扫码签到判为问题但问题清单没有对应条目：%s" % r.get("档位"))
    return errs


def v_matrix_screenshots(rows, cfg, root):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在"]
    for r in rows:
        shot = (r.get("截图") or "").strip()
        if not shot:
            errs.append("该行没有整页截图（真机截图缺失）：%s / %s" % (r.get("档位"), r.get("页面")))
            continue
        f = pathlib.Path(root) / cfg["screenshot_dir"] / shot
        if not f.exists():
            errs.append("矩阵引用的截图不存在：%s" % f)
        elif png_size(f) is None:
            errs.append("矩阵引用的截图不是合法 PNG：%s" % f)
    return errs


def v_matrix_verdict(rows, cfg, contract, issues):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在"]
    known = {i["id"] for i in issues}
    for r in rows:
        tag = "%s / %s" % (r.get("档位"), r.get("页面"))
        verdict = (r.get("结论") or "").strip()
        if verdict not in contract["verdict_enum"]:
            errs.append("结论取值非法：%s -> %r" % (tag, verdict))
        flag = (r.get("问题") or "").strip()
        if flag not in ("0", "1"):
            errs.append("「问题」列只能是 0/1：%s -> %r" % (tag, flag))
            continue
        ids = (r.get("问题编号") or "").split()
        if flag == "1":
            if not ids:
                errs.append("判为有问题的行必须有问题编号（raw/issues-*.json 里补条目）：%s" % tag)
            if verdict != "有问题":
                errs.append("问题=1 时结论必须为「有问题」：%s -> %r" % (tag, verdict))
        else:
            if ids:
                errs.append("问题=0 的行不应有问题编号：%s -> %r" % (tag, ids))
            if any((r.get(c["name"]) or "").strip() == "问题" for c in cfg["checks"]):
                errs.append("存在「问题」单元格但问题列写 0：%s" % tag)
        for iid in ids:
            if iid not in known:
                errs.append("矩阵引用了问题清单里不存在的编号：%s / %s" % (tag, iid))
    return errs


def v_matrix_manifest_consistent(rows, manifest):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在"]
    by_cell = {(e.get("label"), e.get("page")): e for e in (manifest.get("baseline") or [])}
    for r in rows:
        e = by_cell.get((r.get("档位"), r.get("页面")))
        if e is None:
            errs.append("截图清单缺该格：%s / %s" % (r.get("档位"), r.get("页面")))
            continue
        want = e.get("file") if e.get("status") == "collected" else ""
        if (r.get("截图") or "") != (want or ""):
            errs.append("矩阵截图列与清单不一致：%s / %s（矩阵 %r，清单 %r）"
                        % (r.get("档位"), r.get("页面"), r.get("截图"), want))
    return errs


# ---------------------------------------------------------------- 问题清单

def v_issue_fields(issues, cfg, contract):
    errs = []
    ids = [i["id"] for i in issues]
    if len(ids) != len(set(ids)):
        errs.append("问题编号必须唯一")
    required = ["机型", "档位", "设备", "系统版本", "微信版本", "页面", "检查项", "现象",
                "复现步骤来源", "期望", "实际", "严重度", "截图文件名", "设备留痕"]
    if cfg["platform"] == "android":
        required.insert(3, "ROM")
    pattern = r"%s-\d{3}" % cfg["issue_prefix"]
    for i in issues:
        if not re.fullmatch(pattern, i["id"]):
            errs.append("编号必须形如 %s-001：%s" % (cfg["issue_prefix"], i["id"]))
        for f in required:
            if not i["fields"].get(f, "").strip():
                errs.append("%s 缺字段「%s」" % (i["id"], f))
        sev = i["fields"].get("严重度", "").split("（")[0]
        if sev not in contract["severity_enum"]:
            errs.append("%s 严重度取值非法：%s" % (i["id"], i["fields"].get("严重度")))
        if not TRACE.search(i["fields"].get("设备留痕", "")):
            errs.append("%s 设备留痕格式不对：%s" % (i["id"], i["fields"].get("设备留痕")))
        if i["fields"].get("设备", "") in ("", "未采集"):
            errs.append("%s 设备留痕不得为未采集" % i["id"])
        if i["fields"].get("系统版本", "") in ("", "未采集"):
            errs.append("%s 系统版本不得为未采集" % i["id"])
        if i["fields"].get("微信版本", "") in ("", "未采集"):
            errs.append("%s 微信版本不得为未采集" % i["id"])
    return errs


def v_issue_evidence(issues, cfg, root):
    errs = []
    for i in issues:
        if len(i["steps"]) < 3:
            errs.append("%s 复现步骤必须 >= 3 步，实际 %d（买家验收标准 3）" % (i["id"], len(i["steps"])))
        shot = i["fields"].get("截图文件名", "").strip("`").strip()
        if not shot:
            errs.append("%s 缺截图文件名" % i["id"])
            continue
        f = pathlib.Path(root) / cfg["screenshot_dir"] / shot
        if not f.exists():
            errs.append("%s 引用的截图不存在：%s" % (i["id"], f))
        elif png_size(f) is None:
            errs.append("%s 引用的截图不是合法 PNG：%s" % (i["id"], f))
    return errs


def v_issues_cover_matrix(rows, cfg, issues):
    errs = []
    if rows is None:
        return ["矩阵 CSV 不存在"]
    extra = set(cfg.get("issue_check_items_extra") or [])
    names = check_names(cfg)
    by_cell = {(r.get("档位"), r.get("页面")): r for r in rows}
    covered = set()
    for i in issues:
        label = i["fields"].get("档位", "")
        page = i["fields"].get("页面", "")
        item = i["fields"].get("检查项", "")
        covered.add((label, page, item))
        if item in extra:
            continue
        if item not in names:
            errs.append("%s 的检查项「%s」不在矩阵检查项里（可用：%s，或 %s）"
                        % (i["id"], item, names, sorted(extra)))
            continue
        row = by_cell.get((label, page))
        if row is None:
            errs.append("%s 指向矩阵里不存在的机型/页面：%s / %s" % (i["id"], label, page))
            continue
        if (row.get(item) or "").strip() != "问题":
            errs.append("%s 记录了「%s」问题，但矩阵该格是 %r（导出 JSON 与问题记录必须一致）"
                        % (i["id"], item, row.get(item)))
    for r in rows:
        for n in names:
            if (r.get(n) or "").strip() == "问题":
                key = (r.get("档位"), r.get("页面"), n)
                if key not in covered:
                    errs.append("矩阵中的问题格未被问题清单覆盖：%s / %s / %s"
                                % (r.get("档位"), r.get("页面"), n))
    return errs


def v_no_real_data(matrix_text, issues_text, redact_words):
    errs = []
    text = matrix_text + issues_text
    for w in redact_words:
        if w in matrix_text:
            errs.append("矩阵出现屏蔽词：%s" % w)
        if w in issues_text:
            errs.append("问题清单出现屏蔽词：%s" % w)
    for m in PHONE.finditer(text):
        if m.group(0)[:3] not in ("138", "139"):
            errs.append("手机号必须是 138/139 测试号段：%s" % m.group(0))
    for m in EMAIL.finditer(text):
        if m.group(1) not in ("example.com", "example.org"):
            errs.append("邮箱域名必须是 example.com/org：%s" % m.group(0))
    return errs


# ---------------------------------------------------------------- 截图清单

def v_manifest(manifest, cfg, contract, root):
    errs = []
    root = pathlib.Path(root)
    base = manifest.get("baseline") or []
    if len(base) != contract["expected_rows"]:
        errs.append("整页截图清单必须覆盖 %d 格，实际 %d" % (contract["expected_rows"], len(base)))
    combos = collections.Counter((e.get("label"), e.get("page")) for e in base)
    dup = [k for k, v in combos.items() if v != 1]
    if dup:
        errs.append("每个（机型,页面）必须恰有一条整页截图登记，重复：%s" % dup)
    if {e.get("label") for e in base} != {d["label"] for d in cfg["devices"]}:
        errs.append("截图清单的机型集合与配置不一致")
    if {e.get("page") for e in base} != set(contract["pages"]):
        errs.append("截图清单的页面集合与工单 12 页不一致")
    shot_dir = root / cfg["screenshot_dir"]
    for e in base:
        if e.get("status") == "collected":
            f = shot_dir / (e.get("file") or "")
            if not f.exists():
                errs.append("清单标为 collected 但文件不存在：%s" % f)
                continue
            size = png_size(f)
            if size is None:
                errs.append("截图不是合法 PNG：%s" % f)
                continue
            win = e.get("window") or [None, None]
            if not win or not win[0] or not win[1]:
                errs.append("collected 条目必须带导出窗口尺寸：%s" % e.get("file"))
            elif size[0] < win[0] or size[1] < win[1]:
                errs.append("截图尺寸 %dx%d 小于导出窗口 %sx%s（疑似 CSS 像素/模拟器截图）：%s"
                            % (size[0], size[1], win[0], win[1], e.get("file")))
            if e.get("expected_file") and e.get("file") != e.get("expected_file"):
                errs.append("整页截图命名必须为 %s，实际 %s" % (e.get("expected_file"), e.get("file")))
        elif e.get("status") == "missing":
            if not (e.get("reason") or "").strip():
                errs.append("未产出的截图必须写原因：%s" % e.get("file"))
        else:
            errs.append("status 取值非法：%s / %s" % (e.get("file"), e.get("status")))
    for key in ("problem", "perf"):
        for e in manifest.get(key) or []:
            if e.get("status") == "collected":
                f = shot_dir / (e.get("file") or "")
                if not f.exists():
                    errs.append("%s 截图不存在：%s" % (key, f))
                elif png_size(f) is None:
                    errs.append("%s 截图不是合法 PNG：%s" % (key, f))
            elif not (e.get("reason") or "").strip():
                errs.append("%s 条目缺原因：%s" % (key, e.get("file")))
    registered = {e.get("file") for k in ("baseline", "problem", "perf")
                  for e in (manifest.get(k) or []) if e.get("file")}
    on_disk = {p.name for p in shot_dir.glob("*.png")} if shot_dir.exists() else set()
    extra = on_disk - registered
    if extra:
        errs.append("%s/ 下存在未登记的文件：%s" % (cfg["screenshot_dir"], sorted(extra)))
    return errs


# ---------------------------------------------------------------- 低配机流畅度

def v_fluency(fluency, cfg, root):
    errs = []
    fcfg = cfg.get("fluency")
    if not fcfg:
        return errs
    root = pathlib.Path(root)
    low = [d for d in cfg["devices"] if d.get("low_end")][0]
    records = fluency.get("records") or []
    if len(records) != len(fcfg["pages"]):
        errs.append("流畅度记录必须恰 %d 条（%s），实际 %d"
                    % (len(fcfg["pages"]), "、".join(fcfg["pages"]), len(records)))
    if {r.get("page") for r in records} != set(fcfg["pages"]):
        errs.append("流畅度记录必须覆盖：%s" % "、".join(fcfg["pages"]))
    if fluency.get("low_end_device_label") != low["label"]:
        errs.append("low_end_device_label 必须是 %s" % low["label"])
    for r in records:
        page = r.get("page")
        if r.get("status") != "collected":
            errs.append("验收标准 2：低配机流畅度记录必须非空：%s 当前 status=%s（%s）"
                        % (page, r.get("status"), r.get("missing_reason")))
            continue
        if r.get("device") != low["name"]:
            errs.append("流畅度记录的 device 必须是低配机「%s」，实际 %r" % (low["name"], r.get("device")))
        if not (r.get("avg_fps") or 0) > 0:
            errs.append("%s 的 avg_fps 必须 > 0" % page)
        if not (r.get("sample_seconds") or 0) >= 10:
            errs.append("%s 的 sample_seconds 必须 >= 10 秒（导出 sample_ms 需 >= 10000）" % page)
        if not isinstance(r.get("dropped_frames"), int) or r.get("dropped_frames") < 0:
            errs.append("%s 的 dropped_frames 必须是非负整数" % page)
        if r.get("result") not in ("pass", "fail"):
            errs.append("%s 的流畅度检查项必须是 pass/fail 判定，实际 %r" % (page, r.get("result")))
        try:
            datetime.datetime.strptime(r.get("sampled_at", ""), "%Y-%m-%d")
        except Exception:
            errs.append("%s 的 sampled_at 必须是 YYYY-MM-DD" % page)
        shot = r.get("perf_screenshot") or ""
        if not shot:
            errs.append("%s 缺 perf_screenshot" % page)
        else:
            f = root / shot
            if not f.exists():
                errs.append("perf_screenshot 不存在：%s" % f)
            elif png_size(f) is None:
                errs.append("perf_screenshot 不是合法 PNG：%s" % f)
        if (r.get("avg_fps") or 0) < 30 and not (r.get("notes") or "").strip():
            errs.append("%s 的 avg_fps < 30 时 notes 必须写明现象" % page)
    return errs


# ---------------------------------------------------------------- 原始导出

def v_raw_exports(root, cfg, contract):
    errs = []
    root = pathlib.Path(root)
    shot_dir = root / cfg["raw_screenshot_dir"]
    allowed_items = set(check_names(cfg)) | set(cfg.get("issue_check_items_extra") or [])
    page_names = [p["name"] for p in cfg["pages"]]
    for dev in cfg["devices"]:
        label = dev["label"]
        rel = "%s/device-%s.json" % (cfg["raw_dir"], label)
        path = root / rel
        if not path.exists():
            errs.append("缺少真机导出：%s（该机型尚未在真机上导出 JSON）" % rel)
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errs.append("%s 不是合法 JSON：%s" % (rel, exc))
            continue
        if data.get("schema") != cfg["export_schema"]:
            errs.append("%s 的 schema 必须是 %s" % (rel, cfg["export_schema"]))
        if data.get("order_id") != cfg["order_id"]:
            errs.append("%s 的 order_id 必须是 %s" % (rel, cfg["order_id"]))
        if not str(data.get("exported_at") or "").strip():
            errs.append("%s 缺 exported_at" % rel)
        block = data.get("device") or {}
        for field in ("label", "model", "brand", "platform", "system", "wechat_version", "sdk_version",
                      "pixel_ratio", "window", "screen", "safe_area", "font_size_setting",
                      "font_size_scale_factor"):
            if block.get(field) in (None, "", {}):
                errs.append("%s 的 device.%s 缺失" % (rel, field))
        if str(block.get("label") or "") != label:
            errs.append("%s 的 device.label 必须是 %s" % (rel, label))
        if str(block.get("platform") or "").strip().lower() != cfg["platform"]:
            errs.append("%s 的 device.platform 必须是 %s（真机导出）" % (rel, cfg["platform"]))
        if cfg["platform"] == "ios" and "iphone" not in str(block.get("model") or "").lower():
            errs.append("%s 的 device.model 应为 iPhone 真机型号，实际 %r" % (rel, block.get("model")))
        if cfg["platform"] == "android":
            vendor = derive_vendor(cfg, block.get("brand"), block.get("model"))
            if vendor != dev["vendor"]:
                errs.append("%s 的机型 vendor=%s 与该档位要求的 %s 不符（brand=%r）"
                            % (rel, vendor, dev["vendor"], block.get("brand")))
            if not str(block.get("rom") or "").strip():
                errs.append("%s 缺 device.rom（设置→关于手机里的系统版本，矩阵 ROM 列要用）" % rel)
        if str(block.get("wechat_version") or "") in (cfg.get("forbidden_wechat_versions") or []):
            errs.append("%s 的微信版本 %s 是模拟器时代版本，订单要求微信最新版"
                        % (rel, block.get("wechat_version")))

        pages = data.get("pages") or []
        by_slug = {str(p.get("slug")): p for p in pages if isinstance(p, dict)}
        for page in cfg["pages"]:
            slug = page["slug"]
            entry = by_slug.get(slug)
            if entry is None:
                errs.append("%s 缺少页面：%s（slug=%s）" % (rel, page["name"], slug))
                continue
            if str(entry.get("page") or "") != page["name"]:
                errs.append("%s / %s 的 page 字段必须是「%s」" % (rel, slug, page["name"]))
            if str(entry.get("path") or "") != page["path"]:
                errs.append("%s / %s 的 path 字段必须是 %s" % (rel, slug, page["path"]))
            checks = entry.get("checks") or {}
            for key in cfg["export_check_keys"]:
                cell = checks.get(key)
                if not isinstance(cell, dict):
                    errs.append("%s / %s 缺少检查项 %s" % (rel, slug, key))
                    continue
                res = cell.get("result")
                if res not in ("pass", "fail", "na", "pending"):
                    errs.append("%s / %s / %s 的 result 非法：%r" % (rel, slug, key, res))
                if res == "na" and not str(cell.get("detail") or "").strip():
                    errs.append("%s / %s / %s 为 na 但没有写 detail 原因" % (rel, slug, key))
            for chk in cfg["checks"]:
                key, name = chk["source_key"], chk["name"]
                cell = checks.get(key) or {}
                res = cell.get("result")
                if res == "pending":
                    errs.append("%s / %s / %s（%s）仍为 pending：真机上还没操作"
                                % (rel, slug, key, name))
                if capability(cfg, slug, key) and res not in ("pass", "fail"):
                    errs.append("%s / %s 的「%s」在本页适用，必须在真机上判定为 pass/fail（当前 %r）"
                                % (rel, slug, name, res))
            kb = checks.get("keyboard") or {}
            if "has_input" in kb and bool(kb.get("has_input")) != capability(cfg, slug, "keyboard"):
                errs.append("%s / %s 的 keyboard.has_input=%r 与能力表 keyboard=%r 不一致，"
                            "请更新 harness/ingest_config.json 的 capabilities"
                            % (rel, slug, kb.get("has_input"), capability(cfg, slug, "keyboard")))
            shot = str(entry.get("screenshot") or "").strip()
            expected = cfg["baseline_shot_pattern"].format(label=label, slug=slug)
            if not shot:
                errs.append("%s / %s 缺 screenshot 字段（应为 %s）" % (rel, slug, expected))
            elif shot != expected:
                errs.append("%s / %s 的截图命名应为 %s，实际 %s" % (rel, slug, expected, shot))
            elif not (shot_dir / shot).exists():
                errs.append("真机截图不存在：%s/%s" % (cfg["raw_screenshot_dir"], shot))
            elif png_size(shot_dir / shot) is None:
                errs.append("真机截图不是合法 PNG：%s/%s" % (cfg["raw_screenshot_dir"], shot))

        if cfg.get("fluency") and dev.get("low_end"):
            for page_name in cfg["fluency"]["pages"]:
                slug = page_slug(cfg, page_name)
                cell = ((by_slug.get(slug) or {}).get("checks") or {}).get(cfg["fluency"]["source_key"]) or {}
                if cell.get("result") not in ("pass", "fail"):
                    errs.append("%s / %s 的流畅度必须判定为 pass/fail（当前 %r）"
                                % (rel, page_name, cell.get("result")))
                if not (cell.get("fps") or 0) > 0:
                    errs.append("%s / %s 的 fluency.fps 必须 > 0" % (rel, page_name))
                if not (cell.get("sample_ms") or 0) > 0:
                    errs.append("%s / %s 的 fluency.sample_ms 必须 > 0" % (rel, page_name))
                if not isinstance(cell.get("dropped_frames"), int) or cell.get("dropped_frames") < 0:
                    errs.append("%s / %s 的 fluency.dropped_frames 必须是非负整数" % (rel, page_name))

        irel = "%s/issues-%s.json" % (cfg["raw_dir"], label)
        ipath = root / irel
        if not ipath.exists():
            errs.append("缺少问题记录：%s（该机型即使无问题，也要写一个 issues=[] 的文件）" % irel)
            continue
        try:
            idata = json.loads(ipath.read_text(encoding="utf-8"))
        except Exception as exc:
            errs.append("%s 不是合法 JSON：%s" % (irel, exc))
            continue
        if idata.get("schema") != cfg["issues_schema"]:
            errs.append("%s 的 schema 必须是 %s" % (irel, cfg["issues_schema"]))
        if str(idata.get("device_label") or "") != label:
            errs.append("%s 的 device_label 必须是 %s" % (irel, label))
        for item in idata.get("issues") or []:
            iid = str(item.get("id") or "").strip()
            if not re.fullmatch(r"%s-\d{3}" % cfg["issue_prefix"], iid):
                errs.append("%s 的问题编号必须形如 %s-001：%r" % (irel, cfg["issue_prefix"], iid))
            page = str(item.get("page") or "").strip()
            if page not in page_names:
                errs.append("%s / %s 的 page 不在 12 页里：%r" % (irel, iid, page))
            elif str(item.get("slug") or "").strip() not in ("", page_slug(cfg, page)):
                errs.append("%s / %s 的 slug 与页面不符" % (irel, iid))
            if str(item.get("check_item") or "").strip() not in allowed_items:
                errs.append("%s / %s 的 check_item 必须是矩阵检查项之一（%s）或 %s"
                            % (irel, iid, check_names(cfg), sorted(cfg.get("issue_check_items_extra") or [])))
            if str(item.get("severity") or "").strip() not in (cfg.get("severity_map") or {}):
                errs.append("%s / %s 的 severity 非法：%r（允许 %s）"
                            % (irel, iid, item.get("severity"), sorted((cfg.get("severity_map") or {}).keys())))
            for field in ("symptom", "expected", "actual"):
                if not str(item.get(field) or "").strip():
                    errs.append("%s / %s 缺 %s" % (irel, iid, field))
            steps = [s for s in (item.get("steps") or []) if str(s).strip()]
            if len(steps) < 3:
                errs.append("%s / %s 复现步骤必须 >= 3 步（买家验收标准 3）" % (irel, iid))
            shot = str(item.get("screenshot") or "").strip()
            if not shot:
                errs.append("%s / %s 缺截图文件名" % (irel, iid))
            elif not (shot_dir / shot).exists():
                errs.append("问题截图不存在：%s/%s" % (cfg["raw_screenshot_dir"], shot))
            elif png_size(shot_dir / shot) is None:
                errs.append("问题截图不是合法 PNG：%s/%s" % (cfg["raw_screenshot_dir"], shot))
    return errs


def v_devices(devices, cfg, root):
    errs = []
    root = pathlib.Path(root)
    if devices.get("order_id") != cfg["order_id"]:
        errs.append("devices.json 的 order_id 与本单不符")
    by_label = {d.get("label"): d for d in (devices.get("devices") or [])}
    for dev in cfg["devices"]:
        d = by_label.get(dev["label"])
        if d is None:
            errs.append("devices.json 缺机型：%s" % dev["label"])
            continue
        if d.get("name") != dev["name"]:
            errs.append("devices.json 的 %s 名称必须是「%s」" % (dev["label"], dev["name"]))
        if not d.get("nominal"):
            errs.append("devices.json 的 %s 必须保留 nominal 标称值" % dev["label"])
        measured = d.get("measured")
        if not measured:
            errs.append("devices.json 的 %s 没有 measured（真机导出未采集）：%s"
                        % (dev["label"], d.get("measured_reason")))
            continue
        if measured.get("source") != cfg["measured_source"]:
            errs.append("devices.json 的 %s.measured.source 必须是「%s」" % (dev["label"], cfg["measured_source"]))
        for field in ("model", "brand", "system", "wechat_version", "SDKVersion", "pixelRatio",
                      "window", "screen", "safeArea", "font_size_setting", "collected_at"):
            if measured.get(field) in (None, "", {}):
                errs.append("devices.json 的 %s.measured 缺 %s" % (dev["label"], field))
        raw_path = root / cfg["raw_dir"] / ("device-%s.json" % dev["label"])
        if raw_path.exists():
            try:
                block = (json.loads(raw_path.read_text(encoding="utf-8")) or {}).get("device") or {}
            except Exception:
                block = {}
            for field, raw_field in (("model", "model"), ("wechat_version", "wechat_version"),
                                     ("system", "system"), ("SDKVersion", "sdk_version"),
                                     ("pixelRatio", "pixel_ratio")):
                if block.get(raw_field) is not None and measured.get(field) != block.get(raw_field):
                    errs.append("devices.json 的 %s.measured.%s 与导出 JSON 不一致" % (dev["label"], field))
    if cfg["platform"] == "android":
        low = [d for d in (devices.get("devices") or []) if d.get("low_end")]
        want = [d["label"] for d in cfg["devices"] if d.get("low_end")]
        if len(low) != 1 or low[0].get("label") not in want:
            errs.append("devices.json 必须恰有 1 台低配机（%s）" % want)
    return errs


# ---------------------------------------------------------------- 汇总

def load_artifacts(root, cfg):
    root = pathlib.Path(root)
    art = {"root": root}
    art["rows"] = load_matrix_rows(root, cfg)
    mpath = root / cfg["manifest"]
    art["manifest"] = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else None
    ipath = root / cfg["issues_md"]
    art["issues_text"] = ipath.read_text(encoding="utf-8") if ipath.exists() else ""
    art["issues"] = parse_issues(art["issues_text"])
    mcsv = root / cfg["matrix_csv"]
    art["matrix_text"] = mcsv.read_text(encoding="utf-8-sig") if mcsv.exists() else ""
    dpath = root / cfg["devices_file"]
    art["devices"] = json.loads(dpath.read_text(encoding="utf-8")) if dpath.exists() else None
    fcfg = cfg.get("fluency")
    if fcfg:
        fpath = root / fcfg["file"]
        art["fluency"] = json.loads(fpath.read_text(encoding="utf-8")) if fpath.exists() else None
    else:
        art["fluency"] = None
    return art


def run_all(root, cfg, contract, redact_words):
    """跑完所有门禁，返回 [(校验名, 错误列表)]。"""
    art = load_artifacts(root, cfg)
    results = []
    results.append(("配置与契约", v_config_contract(cfg, contract)))
    rows = art["rows"]
    issues = art["issues"]
    results.append(("矩阵结构", v_matrix_shape(rows, cfg, contract)))
    results.append(("矩阵取值与 pending", v_matrix_values(rows, cfg, contract)))
    results.append(("矩阵数据来源与设备留痕", v_matrix_source(rows, cfg)))
    results.append(("矩阵能力表", v_matrix_capability(rows, cfg)))
    results.append(("矩阵平台专项", v_matrix_platform_rules(rows, cfg, contract, issues)))
    results.append(("矩阵截图列", v_matrix_screenshots(rows, cfg, root)))
    results.append(("矩阵结论与问题编号", v_matrix_verdict(rows, cfg, contract, issues)))
    results.append(("问题清单字段", v_issue_fields(issues, cfg, contract)))
    results.append(("问题清单证据", v_issue_evidence(issues, cfg, root)))
    results.append(("问题清单与矩阵互覆盖", v_issues_cover_matrix(rows, cfg, issues)))
    results.append(("虚构数据", v_no_real_data(art["matrix_text"], art["issues_text"], redact_words)))
    if art["manifest"] is None:
        results.append(("截图清单", ["截图清单不存在：%s" % cfg["manifest"]]))
    else:
        results.append(("截图清单", v_manifest(art["manifest"], cfg, contract, root)))
        results.append(("矩阵与截图清单一致", v_matrix_manifest_consistent(rows, art["manifest"])))
    if cfg.get("fluency"):
        if art["fluency"] is None:
            results.append(("低配机流畅度", ["fluency.json 不存在：%s" % cfg["fluency"]["file"]]))
        else:
            results.append(("低配机流畅度", v_fluency(art["fluency"], cfg, root)))
    if art["devices"] is None:
        results.append(("机型实测信息", ["devices.json 不存在：%s" % cfg["devices_file"]]))
    else:
        results.append(("机型实测信息", v_devices(art["devices"], cfg, root)))
    results.append(("原始导出 JSON", v_raw_exports(root, cfg, contract)))
    return results
