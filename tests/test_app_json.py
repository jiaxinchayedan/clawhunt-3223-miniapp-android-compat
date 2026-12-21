# -*- coding: utf-8 -*-
"""校验 6：被测小程序工程声明 12 页，且真机自检契约（runChecks）仍在。

被测工程正在被重搭为 TDesign + TypeScript，这里只校验与本管线对接的最小契约：
app.json 声明的 12 个路由、每页有 wxml 与脚本（.js 或 .ts）、源码里仍能搜到 runChecks 与 12 个中文页名。
"""
import json
import os
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE_EXT = (".js", ".ts", ".wxml", ".json")


def _iter_sources(app_root):
    for path in app_root.rglob("*"):
        if not path.is_file() or path.suffix not in SOURCE_EXT:
            continue
        if "node_modules" in path.parts:
            continue
        yield path


def _check_app(app_root, contract):
    app_root = pathlib.Path(app_root)
    app_json = app_root / "app.json"
    assert app_json.exists(), "缺 app.json：%s" % app_json
    data = json.loads(app_json.read_text(encoding="utf-8"))
    pages = data.get("pages", [])
    want = set(contract["page_map"].values())
    missing = want - set(pages)
    assert not missing, "app.json 必须声明工单的 12 个页面，缺：%s" % sorted(missing)
    # 允许额外的工具页（例如「兼容自检」页 pages/selfcheck/index），只校验工单 12 页的文件齐全
    for p in sorted(want):
        wxml = app_root / (p + ".wxml")
        assert wxml.exists(), "缺页面 wxml：%s" % wxml
        scripts = [app_root / (p + ext) for ext in (".js", ".ts")]
        assert any(s.exists() for s in scripts), "缺页面脚本（.js 或 .ts）：%s" % p
    text = ""
    for path in _iter_sources(app_root):
        try:
            text += path.read_text(encoding="utf-8")
        except Exception:
            continue
    assert "runChecks" in text, "被测工程源码里找不到 runChecks()（真机自检页的对接点）"
    for name in contract["pages"]:
        assert name in text, "被测工程源码里找不到页名「%s」（导出 JSON 要按中文页名给 page 字段）" % name
    return data


def test_target_app_json_declares_12_pages(contract):
    app_root = os.environ.get("COMPAT_APP_ROOT") or contract["app_root"]
    path = ROOT / app_root
    if not path.exists():
        pytest.skip("被测小程序工程未就绪：%s（可用 COMPAT_APP_ROOT 指定）" % app_root)
    _check_app(path, contract)
