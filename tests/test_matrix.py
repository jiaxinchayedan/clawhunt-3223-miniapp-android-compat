# -*- coding: utf-8 -*-
"""校验 1：矩阵（真机口径）。

判据：行数/机型/12 页/机型×页面各 1 行；取值集合不变且不得为 pending；
数据来源必须是真机实测；设备/系统版本/微信版本非空；能力页不允许 n/a；截图必须存在。
"""
from validators import (v_config_contract, v_matrix_capability, v_matrix_platform_rules,
                        v_matrix_screenshots, v_matrix_shape, v_matrix_source, v_matrix_values,
                        v_matrix_verdict)


def _assert_ok(name, errors):
    assert not errors, "%s 校验失败：\n- %s" % (name, "\n- ".join(errors))


def test_config_and_contract_agree(cfg, contract):
    _assert_ok("配置与契约", v_config_contract(cfg, contract))


def test_matrix_shape(matrix_rows, cfg, contract):
    _assert_ok("矩阵结构", v_matrix_shape(matrix_rows, cfg, contract))


def test_matrix_values_no_pending(matrix_rows, cfg, contract):
    _assert_ok("矩阵取值与 pending", v_matrix_values(matrix_rows, cfg, contract))


def test_matrix_source_is_real_device(matrix_rows, cfg):
    _assert_ok("矩阵数据来源与设备留痕", v_matrix_source(matrix_rows, cfg))


def test_matrix_capability(matrix_rows, cfg):
    _assert_ok("矩阵能力表", v_matrix_capability(matrix_rows, cfg))


def test_matrix_platform_rules(matrix_rows, cfg, contract, issues):
    _assert_ok("矩阵平台专项", v_matrix_platform_rules(matrix_rows, cfg, contract, issues))


def test_matrix_screenshots_exist(matrix_rows, cfg, repo_root):
    _assert_ok("矩阵截图列", v_matrix_screenshots(matrix_rows, cfg, repo_root))


def test_matrix_verdict_and_issue_ids(matrix_rows, cfg, contract, issues):
    _assert_ok("矩阵结论与问题编号", v_matrix_verdict(matrix_rows, cfg, contract, issues))
