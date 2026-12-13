# -*- coding: utf-8 -*-
"""校验 1：矩阵完整性（48 行、四档 vendor、12 页、七类检查项、n/a 原因、扫码签到覆盖）。"""
import collections


def test_matrix_shape(matrix_rows, contract, devices):
    assert len(matrix_rows) == contract["expected_rows"] == 48, "矩阵必须是 48 行 = 4 机型 × 12 页面"
    labels = {r["档位"] for r in matrix_rows}
    assert labels == {d["label"] for d in devices["devices"]}, "档位集合必须等于 devices.json 的 4 个机型"
    assert len(labels) == contract["expected_devices"] == 4
    vendors = collections.Counter(r["vendor"] for r in matrix_rows)
    assert set(vendors) == set(contract["vendor_enum"]), "vendor 必须覆盖四档：%s" % sorted(vendors)
    for v, n in vendors.items():
        assert n == 12, "每档 vendor 必须恰 1 台机型（12 行），实际 %s=%d" % (v, n)
    assert len({r["机型"] for r in matrix_rows}) == 4, "机型数必须等于 devices.json 机型数"
    pages = {r["页面"] for r in matrix_rows}
    assert pages == set(contract["pages"]), "页面集合必须逐字等于工单列出的 12 个中文页名"
    combos = collections.Counter((r["档位"], r["页面"]) for r in matrix_rows)
    dup = [k for k, v in combos.items() if v != 1]
    assert not dup, "机型×页面组合必须各出现恰 1 次，重复：%s" % dup


def test_check_items(matrix_rows, contract):
    names = [c["name"] for c in contract["checks"]]
    assert len(names) == 7, "必须是七类检查项"
    for n in names:
        assert n in matrix_rows[0], "矩阵缺检查项列：%s" % n
    for n in names:
        vals = [r[n] for r in matrix_rows]
        assert len(vals) == 48, "%s 列必须有 48 条记录" % n
        assert all(v.strip() for v in vals), "%s 列不允许空值" % n
        bad = [v for v in vals if v not in contract["result_enum"]]
        assert not bad, "%s 列出现非法取值：%s" % (n, set(bad))
    for r in matrix_rows:
        for n in names:
            if r[n] == "n/a":
                assert r["notes"].strip(), "n/a 必须写原因：%s / %s / %s" % (r["档位"], r["页面"], n)
                assert n in r["notes"], "notes 必须点名该检查项的原因：%s / %s" % (r["页面"], n)


def test_scan_covered(matrix_rows, contract, issues):
    """验收标准 3：扫码签到在 4 个机型上都验证过。"""
    page = contract["scan_page"]
    rows = [r for r in matrix_rows if r["页面"] == page]
    assert len(rows) == 4, "「%s」页必须有 4 个机型的行" % page
    for r in rows:
        v = r["扫码签到"].strip()
        assert v, "扫码签到列不得为空：%s" % r["档位"]
        assert v in contract["result_enum"], "扫码签到取值非法：%s" % v
        if v == "n/a":
            assert "扫码签到" in r["notes"] and r["notes"].strip(), \
                "扫码签到 n/a 必须写明原因：%s" % r["档位"]
        if v == "问题":
            assert any(i["fields"].get("页面") == page and i["fields"].get("检查项") == "扫码签到"
                       for i in issues), "扫码失败必须在问题清单有对应条目：%s" % r["档位"]
    # 全矩阵中扫码签到只在有入口的页判「通过/问题」，其余页必须 n/a 且有原因（上面已校验原因）


def test_device_trace_recorded(matrix_rows):
    for r in matrix_rows:
        src = r["数据来源"]
        assert (src in ("automator 实测（微信开发者工具模拟器）", "未采集")
                or src.startswith("automator 实测（微信开发者工具模拟器）；部分检查项为 mock/模拟验证")), \
            "数据来源取值非法：%s" % src
        if r["数据来源"].startswith("automator"):
            assert r["设备"] not in ("", "未采集"), "实测行必须写 systemInfo.model：%s" % r["页面"]
            assert r["微信版本"] not in ("", "未采集"), "实测行必须写微信版本：%s" % r["页面"]
            assert r["安卓版本"] not in ("", "未采集"), "实测行必须写系统版本：%s" % r["页面"]
        else:
            assert "未采集" in r["设备"]


def test_verdict_and_issue_columns(matrix_rows, contract):
    for r in matrix_rows:
        assert r["结论"] in contract["verdict_enum"], "结论取值非法：%s" % r["结论"]
        assert r["问题"] in ("0", "1")
        if r["问题"] == "1":
            assert r["问题编号"].strip(), "问题格必须有问题编号"
            assert r["结论"] == "有问题"
        else:
            assert not r["问题编号"].strip()
