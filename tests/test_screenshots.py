# -*- coding: utf-8 -*-
"""校验 3：真机截图清单（由 raw/screenshots/ 生成）。

判据：清单覆盖全部机型×页面；collected 的文件真实存在、是合法 PNG、尺寸不小于导出窗口
（真机截图是物理像素，模拟器时代的 CSS 像素截图会被这条拦下）；缺失必须写原因；
screenshots/ 下不得有未登记的文件；矩阵截图列与清单一致。
"""
from validators import v_manifest, v_matrix_manifest_consistent


def _assert_ok(name, errors):
    assert not errors, "%s 校验失败：\n- %s" % (name, "\n- ".join(errors))


def test_manifest(manifest, cfg, contract, repo_root):
    _assert_ok("截图清单", v_manifest(manifest, cfg, contract, repo_root))


def test_matrix_screenshot_column_consistent(matrix_rows, manifest):
    _assert_ok("矩阵与截图清单一致", v_matrix_manifest_consistent(matrix_rows, manifest))
