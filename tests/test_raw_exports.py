# -*- coding: utf-8 -*-
"""校验 4：真机导出 JSON 与机型实测信息。

判据：每台机型都有 raw/device-<label>.json；schema/order_id/平台正确；12 页齐全且页名/slug/路径一致；
13 个检查项齐全、取值合法；矩阵用到的检查项不得为 pending、能力页不得为 na；
截图命名与文件存在；raw/issues-*.json 字段齐全、步骤 >= 3、截图存在；
devices.json 的 measured 全部来自导出 JSON。
"""
from validators import v_devices, v_raw_exports


def _assert_ok(name, errors):
    assert not errors, "%s 校验失败：\n- %s" % (name, "\n- ".join(errors))


def test_raw_device_exports(cfg, contract, repo_root):
    _assert_ok("原始导出 JSON", v_raw_exports(repo_root, cfg, contract))


def test_devices_measured_from_export(cfg, devices, repo_root):
    _assert_ok("机型实测信息", v_devices(devices, cfg, repo_root))
