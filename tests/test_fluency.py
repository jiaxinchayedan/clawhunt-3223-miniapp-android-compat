# -*- coding: utf-8 -*-
"""校验 2：低配机流畅度记录（首页 + 活动瀑布流）。

记录为「未采集」时必须写明原因（模拟器无法代表低配真机性能）；
一旦在低配真机上采到数据，则要求字段齐全、数值合法、性能截图真实存在。
"""
import datetime
import json
import struct

import pytest

FIELDS = ["page", "avg_fps", "dropped_frames", "sample_seconds", "device",
          "device_serial", "sampled_at", "perf_screenshot", "notes"]


@pytest.fixture(scope="session")
def fluency(repo_root, contract):
    path = repo_root / contract["fluency"]
    assert path.exists(), "fluency.json 不存在：%s（先跑 harness/generate.py）" % path
    return json.loads(path.read_text(encoding="utf-8"))


def test_low_end_device_declared(devices):
    low = [d for d in devices["devices"] if d.get("low_end")]
    assert len(low) == 1, "devices.json 必须恰有 1 台低配机"
    assert low[0]["vendor"] == "samsung"


def test_lowend_fluency(fluency, devices, repo_root, contract):
    records = fluency["records"]
    assert len(records) == 2, "必须恰 2 条记录（首页、活动瀑布流）"
    assert {r["page"] for r in records} == {"首页", "活动瀑布流"}
    low = [d for d in devices["devices"] if d.get("low_end")][0]
    for r in records:
        for f in FIELDS:
            assert f in r, "记录缺字段 %s：%s" % (f, r.get("page"))
        assert r["device"] == low["name"], "device 必须是 devices.json 的低配机"
        assert r["status"] in ("collected", "未采集")
        if r["status"] == "未采集":
            assert r["notes"].strip(), "未采集必须写原因：%s" % r["page"]
            continue
        assert r["avg_fps"] and r["avg_fps"] > 0, "avg_fps 必须 > 0"
        assert r["sample_seconds"] and r["sample_seconds"] >= 10, "sample_seconds 必须 >= 10"
        datetime.datetime.strptime(r["sampled_at"], "%Y-%m-%d")
        shot = repo_root / r["perf_screenshot"]
        assert shot.exists(), "perf_screenshot 不存在：%s" % r["perf_screenshot"]
        assert shot.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "perf_screenshot 不是合法 PNG"
        if r["avg_fps"] < 30:
            assert r["notes"].strip(), "avg_fps < 30 时 notes 必须写明现象"
        # 模拟器样本只能作参考，不得冒充低配真机数据
        sim = r.get("simulator_sample")
        if sim:
            assert sim["device"] != low["name"], "模拟器样本不得记为低配真机"
            assert sim["note"].strip(), "模拟器样本必须写明来源限制"
            assert sim["avg_fps"] > 0
