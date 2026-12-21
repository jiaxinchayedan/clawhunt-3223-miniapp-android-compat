# -*- coding: utf-8 -*-
"""校验 5：低配机流畅度（买家验收标准 2）。

判据：matrix/fluency.json 必须有首页与活动瀑布流两条记录，status 必须是 collected，
avg_fps > 0、sample_seconds >= 10、dropped_frames 为非负整数、perf_screenshot 真实存在。
"""
import json

from validators import v_fluency


def test_low_end_device_declared(cfg, devices):
    low_cfg = [d for d in cfg["devices"] if d.get("low_end")]
    low_dev = [d for d in devices["devices"] if d.get("low_end")]
    assert len(low_cfg) == 1 and len(low_dev) == 1, "必须恰有 1 台低配机"
    assert low_dev[0]["label"] == low_cfg[0]["label"] == "sam"
    assert low_dev[0]["vendor"] == "samsung", "低配机必须是三星档"


def test_lowend_fluency(fluency, cfg, repo_root):
    errors = v_fluency(fluency, cfg, repo_root)
    assert not errors, "低配机流畅度校验失败：\n- %s" % "\n- ".join(errors)
    assert "simulator_sample" not in json.dumps(fluency, ensure_ascii=False), \
        "流畅度记录里不得再带模拟器样本"
