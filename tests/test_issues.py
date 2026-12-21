# -*- coding: utf-8 -*-
"""校验 2：问题清单（由 raw/issues-*.json 生成）。

判据：字段齐全、编号唯一、严重度合法、设备留痕非空、每条问题有截图与 >= 3 步复现步骤，
并且与矩阵的问题格互相覆盖。
"""
from validators import v_issue_evidence, v_issue_fields, v_issues_cover_matrix, v_no_real_data


def _assert_ok(name, errors):
    assert not errors, "%s 校验失败：\n- %s" % (name, "\n- ".join(errors))


def test_issue_fields(issues, cfg, contract):
    _assert_ok("问题清单字段", v_issue_fields(issues, cfg, contract))


def test_each_issue_has_evidence(issues, cfg, repo_root):
    _assert_ok("问题清单证据", v_issue_evidence(issues, cfg, repo_root))


def test_issues_cover_matrix_problem_cells(matrix_rows, cfg, issues):
    _assert_ok("问题清单与矩阵互覆盖", v_issues_cover_matrix(matrix_rows, cfg, issues))


def test_no_real_data(matrix_text, issues_text, redact_words):
    _assert_ok("虚构数据", v_no_real_data(matrix_text, issues_text, redact_words))
