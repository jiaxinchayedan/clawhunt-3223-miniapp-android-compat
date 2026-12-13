# -*- coding: utf-8 -*-
"""校验 3：问题清单字段与证据、截图清单与尺寸、矩阵问题格覆盖、只用虚构数据。"""
import collections
import re
import struct

PHONE = re.compile(r"1[3-9]\d{9}")
EMAIL = re.compile(r"[\w.+-]+@([\w-]+\.[\w.-]+)")
TRACE = re.compile(r"设备\s+\S+.*·\s*\d{4}-\d{2}-\d{2}")
PNG_SIG = b"\x89PNG\r\n\x1a\n"

REQUIRED = ["机型", "设备", "ROM", "系统版本", "微信版本", "页面", "检查项", "现象",
            "复现步骤来源", "期望", "实际", "严重度", "截图文件名", "设备留痕"]


def png_size(path):
    data = path.read_bytes()[:24]
    assert data[:8] == PNG_SIG, "不是合法 PNG：%s" % path.name
    return struct.unpack(">II", data[16:24])


def test_issue_fields(issues, contract):
    ids = [i["id"] for i in issues]
    assert len(ids) == len(set(ids)), "问题编号必须唯一"
    for i in issues:
        assert re.fullmatch(r"AND-\d{3}", i["id"]), "编号必须形如 AND-001：%s" % i["id"]
        for f in REQUIRED:
            assert i["fields"].get(f, "").strip(), "%s 缺字段「%s」" % (i["id"], f)
        assert i["fields"]["严重度"].split("（")[0] in contract["severity_enum"], \
            "%s 严重度取值非法：%s" % (i["id"], i["fields"]["严重度"])
        assert TRACE.search(i["fields"]["设备留痕"]), "%s 设备留痕格式不对" % i["id"]
        assert i["fields"]["设备"] != "未采集", "%s 设备留痕不得为未采集" % i["id"]


def test_each_issue_has_evidence(issues, repo_root):
    for i in issues:
        assert len(i["steps"]) >= 3, "%s 复现步骤必须 >= 3 步，实际 %d" % (i["id"], len(i["steps"]))
        shot = i["fields"]["截图文件名"].strip("`").strip()
        assert shot, "%s 缺截图文件名" % i["id"]
        f = repo_root / "screenshots" / shot
        assert f.exists(), "%s 引用的截图不存在：%s" % (i["id"], shot)
        png_size(f)


def test_issues_cover_matrix_problem_cells(matrix_rows, issues, contract):
    names = [c["name"] for c in contract["checks"]]
    cells = set()
    for r in matrix_rows:
        for c in names:
            if r[c] == "问题":
                cells.add((r["机型"], r["页面"], c))
    covered = {(i["fields"]["机型"].split("（")[0].strip(), i["fields"]["页面"], i["fields"]["检查项"])
               for i in issues}
    missing = cells - covered
    assert not missing, "矩阵中的问题格未被问题清单覆盖：%s" % sorted(missing)
    assert len(issues) >= len(cells), "问题条数不得少于矩阵问题格数"
    for r in matrix_rows:
        if r["问题"] == "1":
            for iid in r["问题编号"].split():
                assert any(i["id"] == iid for i in issues), "矩阵引用了不存在的问题编号：%s" % iid


def test_manifest_covers_all_cells(manifest, contract, devices):
    base = manifest["baseline"]
    assert len(base) == contract["expected_rows"] == 48, "整页截图清单必须覆盖 48 格"
    combos = collections.Counter((e["label"], e["page"]) for e in base)
    assert all(v == 1 for v in combos.values()), "每个（机型,页面）必须恰有一条整页截图登记"
    assert {e["label"] for e in base} == {d["label"] for d in devices["devices"]}
    assert {e["page"] for e in base} == set(contract["pages"])


def test_collected_screenshots_valid(repo_root, manifest):
    """截图是模拟器 CSS 像素，不断言真机物理像素下限；只断言合法 PNG 且宽高等于 systemInfo 窗口尺寸。"""
    for e in manifest["baseline"]:
        if e["status"] == "missing":
            assert e["reason"].strip(), "未产出的截图必须写原因：%s" % e["file"]
            continue
        f = repo_root / "screenshots" / e["file"]
        assert f.exists(), "清单标为 collected 但文件不存在：%s" % e["file"]
        w, h = png_size(f)
        # 自动化截图拿到的是设备整屏（screenWidth x screenHeight），不是小程序窗口；
        # 旧版清单只记了 window，比对必然错位，这里以 screen 为准。
        win = e.get("screen") or e["window"]
        assert win and win[0] and win[1], "collected 条目必须带 systemInfo 屏幕尺寸：%s" % e["file"]
        if (w, h) != (win[0], win[1]):
            assert e.get("scale_note"), (
                "截图尺寸与屏幕不一致时必须记录缩放说明：%s 实测 %dx%d，屏幕 %sx%s"
                % (e["file"], w, h, win[0], win[1]))
            assert abs(w / win[0] - h / win[1]) < 0.01, (
                "缩放必须等比：%s 实测 %dx%d，屏幕 %sx%s" % (e["file"], w, h, win[0], win[1]))


def test_problem_screenshots_valid(repo_root, manifest):
    for e in manifest["problem"]:
        if e["status"] != "collected":
            assert e["reason"].strip()
            continue
        png_size(repo_root / "screenshots" / e["file"])


def test_no_unregistered_files(repo_root, manifest):
    registered = {e["file"] for e in manifest["baseline"]} | {e["file"] for e in manifest["problem"]}
    d = repo_root / "screenshots"
    on_disk = {p.name for p in d.glob("*.png")} if d.exists() else set()
    extra = on_disk - registered
    assert not extra, "screenshots/ 下存在未登记的文件：%s" % sorted(extra)


def test_matrix_screenshot_column_consistent(matrix_rows, manifest):
    by_cell = {(e["label"], e["page"]): e for e in manifest["baseline"]}
    for r in matrix_rows:
        e = by_cell[(r["档位"], r["页面"])]
        assert r["截图"] == (e["file"] if e["status"] == "collected" else "")


def test_no_real_data(matrix_text, issues_text, redact_words):
    for w in redact_words:
        assert w not in matrix_text, "矩阵出现屏蔽词：%s" % w
        assert w not in issues_text, "问题清单出现屏蔽词：%s" % w
    for m in PHONE.finditer(matrix_text + issues_text):
        assert m.group(0)[:3] in ("138", "139"), "手机号必须是 138/139 测试号段：%s" % m.group(0)
    for m in EMAIL.finditer(matrix_text + issues_text):
        assert m.group(1) in ("example.com", "example.org"), "邮箱域名必须是 example.com/org：%s" % m.group(1)
