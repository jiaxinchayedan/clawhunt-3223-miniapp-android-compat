# -*- coding: utf-8 -*-
"""门禁自检：用 tests/fixtures/ 里的构造假数据验证「真机口径门禁」本身是对的。

  pass / fail_with_issue → 全部门禁必须通过；
  pending / simulator / missing → 门禁必须拦下，且错误信息点名对应原因。

这些是**构造的假数据**，只用于验证门禁逻辑，绝不是真机结果，也不会进入交付矩阵。
"""
import importlib.util
import json
import pathlib
import shutil
import struct
import zlib

import pytest

from validators import run_all

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"

SCENARIOS = [
    ("pass", True, None),
    ("fail_with_issue", True, None),
    ("pending", False, "pending"),
    ("simulator", False, "模拟器"),
    ("missing", False, "device-"),
]


def _load_ingest():
    spec = importlib.util.spec_from_file_location("ingest_device", ROOT / "harness" / "ingest_device.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_png(path, width, height):
    raw = b"".join(b"\x00" + bytes((200, 220, 255)) * width for _ in range(height))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 6))
           + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _prepare(tmp_path, scenario):
    root = tmp_path / scenario
    (root / "harness").mkdir(parents=True)
    (root / "matrix").mkdir(parents=True)
    shutil.copy2(ROOT / "harness" / "ingest_config.json", root / "harness" / "ingest_config.json")
    shutil.copy2(ROOT / "matrix" / "contract.json", root / "matrix" / "contract.json")
    shutil.copy2(ROOT / "matrix" / "redact_list.json", root / "matrix" / "redact_list.json")
    raw = root / "raw"
    raw.mkdir(parents=True)
    for path in sorted((FIXTURES / scenario).glob("*.json")):
        shutil.copy2(path, raw / path.name)
    shots = raw / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    # 按导出 JSON 引用的文件名合成占位 PNG（自检专用，不是真机截图）
    for path in sorted(raw.glob("device-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        block = data.get("device") or {}
        screen = block.get("screen") or {}
        ratio = block.get("pixel_ratio") or 1
        width = int((screen.get("width") or 375) * ratio)
        height = int((screen.get("height") or 667) * ratio)
        for entry in data.get("pages") or []:
            name = (entry or {}).get("screenshot")
            if name:
                _make_png(shots / name, width, height)
            cell = ((entry or {}).get("checks") or {}).get("fluency") or {}
            perf = cell.get("perf_screenshot")
            if perf:
                _make_png(shots / perf, width, height)
    for path in sorted(raw.glob("issues-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for item in data.get("issues") or []:
            name = (item or {}).get("screenshot")
            if name:
                _make_png(shots / name, 800, 600)
    return root


@pytest.mark.parametrize("scenario,expect_ok,keyword", SCENARIOS)
def test_gate_behaviour(tmp_path, scenario, expect_ok, keyword):
    root = _prepare(tmp_path, scenario)
    _load_ingest().ingest(root)
    cfg = json.loads((root / "harness" / "ingest_config.json").read_text(encoding="utf-8"))
    contract = json.loads((root / "matrix" / "contract.json").read_text(encoding="utf-8"))
    redact = json.loads((root / "matrix" / "redact_list.json").read_text(encoding="utf-8"))["words"]
    results = run_all(root, cfg, contract, redact)
    errors = ["[%s] %s" % (name, e) for name, errs in results for e in errs]
    if expect_ok:
        assert not errors, "构造的完整假数据应当通过全部门禁，实际报错：\n- %s" % "\n- ".join(errors)
    else:
        assert errors, "场景 %s 应当被门禁拦下，但没有任何错误" % scenario
        assert any(keyword in e for e in errors), \
            "场景 %s 的错误信息里应当出现「%s」：\n- %s" % (scenario, keyword, "\n- ".join(errors))
