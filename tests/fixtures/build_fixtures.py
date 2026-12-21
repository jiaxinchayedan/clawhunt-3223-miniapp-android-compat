#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 tests/fixtures/ 下的**构造假数据**（只用于验证门禁本身，绝不是真机结果）。

用法：python tests/fixtures/build_fixtures.py

场景：
  pass             字段齐全、判定全 pass、无问题      → 门禁必须全部通过
  fail_with_issue  一格 fail + 一条完整问题记录        → 门禁必须全部通过（证明门禁不是一律拒绝）
  pending          若干单元格仍为 pending               → 门禁必须拦下
  simulator        device.platform=devtools、微信 8.0.5 → 门禁必须拦下
  missing          只给第一台机型的导出                 → 门禁必须拦下

能力表不在本脚本里写死：每格 pass / na 取自 harness/ingest_config.json 的 capabilities
（流畅度另取安卓的 fluency 配置），所以能力表更新后重跑本脚本即可。
iOS 机型故意不写 device.rom：用于验证管线对「iOS 导出没有 rom 字段」不报错（安卓必须非空）。

这些文件不会被 ingest_device.py 读取（它只读 raw/），也不会进入交付矩阵。
"""
import copy
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).resolve().parent
CFG = json.loads((ROOT / "harness" / "ingest_config.json").read_text(encoding="utf-8"))

DEVICE_TABLE = {
    "se": {"model": "iPhone SE (3rd generation)", "brand": "Apple", "system": "iOS 17.4",
           "wechat_version": "8.0.55", "sdk_version": "3.5.8", "pixel_ratio": 2,
           "window": {"width": 375, "height": 554}, "screen": {"width": 375, "height": 667},
           "safe_area": {"top": 20, "left": 0, "right": 375, "bottom": 667, "width": 375, "height": 647},
           "font_size_setting": 16, "font_size_scale_factor": 1.0},
    "13": {"model": "iPhone 13", "brand": "Apple", "system": "iOS 17.6",
           "wechat_version": "8.0.55", "sdk_version": "3.5.8", "pixel_ratio": 3,
           "window": {"width": 390, "height": 671}, "screen": {"width": 390, "height": 844},
           "safe_area": {"top": 47, "left": 0, "right": 390, "bottom": 810, "width": 390, "height": 763},
           "font_size_setting": 16, "font_size_scale_factor": 1.0},
    "15pm": {"model": "iPhone 15 Pro Max", "brand": "Apple", "system": "iOS 18.1",
             "wechat_version": "8.0.55", "sdk_version": "3.5.8", "pixel_ratio": 3,
             "window": {"width": 430, "height": 752}, "screen": {"width": 430, "height": 932},
             "safe_area": {"top": 59, "left": 0, "right": 430, "bottom": 898, "width": 430, "height": 839},
             "font_size_setting": 16, "font_size_scale_factor": 1.0},
    "mi": {"model": "2211133C", "brand": "Xiaomi", "system": "Android 13", "rom": "MIUI 14.0.5",
           "wechat_version": "8.0.55", "sdk_version": "3.5.8", "pixel_ratio": 3,
           "window": {"width": 360, "height": 654}, "screen": {"width": 360, "height": 780},
           "safe_area": {"top": 24, "left": 0, "right": 360, "bottom": 780, "width": 360, "height": 756},
           "font_size_setting": 16, "font_size_scale_factor": 1.0},
    "hw": {"model": "REA-AN00", "brand": "HONOR", "system": "Android 12", "rom": "MagicOS 7.0",
           "wechat_version": "8.0.55", "sdk_version": "3.5.8", "pixel_ratio": 3,
           "window": {"width": 360, "height": 654}, "screen": {"width": 360, "height": 780},
           "safe_area": {"top": 24, "left": 0, "right": 360, "bottom": 780, "width": 360, "height": 756},
           "font_size_setting": 16, "font_size_scale_factor": 1.0},
    "ov": {"model": "PHK110", "brand": "OPPO", "system": "Android 13", "rom": "ColorOS 13.1",
           "wechat_version": "8.0.55", "sdk_version": "3.5.8", "pixel_ratio": 3,
           "window": {"width": 360, "height": 674}, "screen": {"width": 360, "height": 800},
           "safe_area": {"top": 24, "left": 0, "right": 360, "bottom": 800, "width": 360, "height": 776},
           "font_size_setting": 16, "font_size_scale_factor": 1.0},
    "sam": {"model": "SM-A145F", "brand": "samsung", "system": "Android 13", "rom": "One UI Core 5.1",
            "wechat_version": "8.0.55", "sdk_version": "3.5.8", "pixel_ratio": 2,
            "window": {"width": 360, "height": 674}, "screen": {"width": 360, "height": 800},
            "safe_area": {"top": 24, "left": 0, "right": 360, "bottom": 800, "width": 360, "height": 776},
            "font_size_setting": 16, "font_size_scale_factor": 1.0},
}

NA_REASON = {
    "safe_area": "本页 safeArea 数据由系统统一给出，本单不做单独判定",
    "keyboard": "本页没有输入框，键盘遮挡检查不适用",
    "pull_down": "本页未启用下拉刷新，下拉刷新检查不适用",
    "map_gesture": "本页没有 map 组件，地图手势检查不适用",
    "map_load": "本页没有 map 组件，地图加载检查不适用",
    "share_card": "本页未实现转发卡片，分享卡片检查不适用",
    "font_scale": "本页不涉及独立字体缩放判定",
    "back_behavior": "本页是 tabBar 栈底页（stack_depth=1），系统返回键直接退出小程序，无返回目标",
    "fullscreen_gesture": "本页不涉及全面屏手势冲突判定",
    "upload": "本页没有图片上传入口，图片上传与压缩检查不适用",
    "scan_code": "本页没有扫码签到入口，扫码检查不适用",
    "subscribe_msg": "本页没有订阅消息授权入口，订阅消息检查不适用",
    "fluency": "本页不在低配机流畅度记录范围",
}


def applicable(key, page, dev):
    if key == "fluency":
        fcfg = CFG.get("fluency")
        return bool(fcfg) and bool(dev.get("low_end")) and page["name"] in fcfg["pages"]
    caps = (CFG.get("capabilities") or {}).get(page["slug"]) or {}
    return bool(caps.get(key))


def make_cell(key, ok, page, dev):
    if not ok:
        cell = {"result": "na", "detail": NA_REASON[key]}
        if key == "keyboard":
            cell.update({"input_rect": None, "has_input": False, "keyboard_height": 0})
        if key == "back_behavior":
            cell["stack_depth"] = 1
        if key == "pull_down":
            cell["refresh_count"] = 0
        if key == "map_gesture":
            cell["region_change_count"] = 0
        if key == "share_card":
            cell.update({"share_title": "", "share_invoked": False})
        if key == "font_scale":
            cell["font_size"] = 0
        if key == "upload":
            cell.update({"original_bytes": 0, "compressed_bytes": 0})
        if key == "scan_code":
            cell.update({"raw_result": "", "err_msg": ""})
        if key == "subscribe_msg":
            cell.update({"template_id": "", "status": ""})
        if key == "fluency":
            cell.update({"fps": 0, "frames": 0, "sample_ms": 0, "dropped_frames": 0})
        if key == "safe_area":
            cell["insets"] = {"top": 0, "bottom": 0, "left": 0, "right": 0}
        return cell

    if key == "safe_area":
        insets = {"top": 20, "bottom": 0, "left": 0, "right": 0}
        return {"result": "pass",
                "detail": "真机 safeArea insets top=%d bottom=%d，页面根节点未越入状态栏，底部留白正常"
                          % (insets["top"], insets["bottom"]),
                "insets": insets}
    if key == "keyboard":
        return {"result": "pass",
                "detail": "真机点击输入框弹出系统键盘，高度=336，输入框 bottom=180，未被遮挡",
                "input_rect": {"top": 120, "bottom": 180, "left": 16, "right": 359, "width": 343, "height": 60},
                "has_input": True, "keyboard_height": 336}
    if key == "pull_down":
        return {"result": "pass",
                "detail": "真机下拉触发 onPullDownRefresh，refresh_count=1，列表已重排",
                "refresh_count": 1}
    if key == "map_gesture":
        return {"result": "pass",
                "detail": "真机双指缩放与单指拖动均生效，region_change_count=3",
                "region_change_count": 3}
    if key == "map_load":
        return {"result": "pass",
                "detail": "真机地图瓦片加载完成，渲染尺寸=351x240，标记点可见"}
    if key == "share_card":
        return {"result": "pass",
                "detail": "真机右上角转发卡片标题与封面正常，share_invoked=true",
                "share_title": "活动转发卡片", "share_invoked": True}
    if key == "font_scale":
        return {"result": "pass",
                "detail": "系统字体最大档与标准档分别实测，文字未溢出未截断；导出时 fontSizeSetting=16",
                "font_size": 16}
    if key == "back_behavior":
        return {"result": "pass",
                "detail": "真机按系统返回键回到上一页，stack_depth=2，无白屏无卡死",
                "stack_depth": 2}
    if key == "fullscreen_gesture":
        return {"result": "pass",
                "detail": "真机开启全面屏手势后侧滑返回与页面滚动无冲突"}
    if key == "upload":
        return {"result": "pass",
                "detail": "真机选图并压缩成功，original_bytes=2048000，compressed_bytes=512000",
                "original_bytes": 2048000, "compressed_bytes": 512000}
    if key == "scan_code":
        return {"result": "pass",
                "detail": "真机摄像头扫码成功，raw_result=CHK-DEMO-0001，签到状态已写入",
                "raw_result": "CHK-DEMO-0001", "err_msg": ""}
    if key == "subscribe_msg":
        return {"result": "pass",
                "detail": "真机授权弹窗可唤起并选择允许，status=accept",
                "template_id": "TMPL-DEMO-0001", "status": "accept"}
    if key == "fluency":
        return {"result": "pass",
                "detail": "低配真机滑动 12 秒采样，fps=58，dropped_frames=12",
                "fps": 58, "frames": 696, "sample_ms": 12000, "dropped_frames": 12,
                "perf_screenshot": CFG["fluency"]["perf_shot_pattern"].format(
                    label=dev["label"], slug=page["slug"])}
    raise KeyError(key)


def build_device_block(dev):
    block = {"label": dev["label"]}
    block.update(copy.deepcopy(DEVICE_TABLE[dev["label"]]))
    block["platform"] = CFG["platform"]
    return block


def build_export(dev):
    pages = []
    for page in CFG["pages"]:
        checks = {}
        for key in CFG["export_check_keys"]:
            checks[key] = make_cell(key, applicable(key, page, dev), page, dev)
        pages.append({
            "page": page["name"], "slug": page["slug"], "path": page["path"],
            "checks": checks,
            "screenshot": CFG["baseline_shot_pattern"].format(label=dev["label"], slug=page["slug"]),
        })
    return {
        "schema": CFG["export_schema"],
        "order_id": CFG["order_id"],
        "exported_at": "2026-12-20T10:00:00+08:00",
        "device": build_device_block(dev),
        "pages": pages,
    }


def build_issues(dev, issues=None):
    return {"schema": CFG["issues_schema"], "order_id": CFG["order_id"],
            "device_label": dev["label"], "issues": issues or []}


def write_scenario(name, exports, issues_by_label):
    target = OUT / name
    target.mkdir(parents=True, exist_ok=True)
    for old in target.glob("*.json"):
        old.unlink()
    for label, data in exports.items():
        (target / ("device-%s.json" % label)).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for label, data in issues_by_label.items():
        (target / ("issues-%s.json" % label)).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def find_page(slug):
    return [p for p in CFG["pages"] if p["slug"] == slug][0]


def first_capable(dev, key):
    for page in CFG["pages"]:
        if applicable(key, page, dev):
            return page
    return None


def main():
    devices = CFG["devices"]
    base_exports = {d["label"]: build_export(d) for d in devices}
    base_issues = {d["label"]: build_issues(d) for d in devices}

    # 1) pass：全部 pass / 无问题
    write_scenario("pass", base_exports, base_issues)

    # 2) fail_with_issue：第一台机型的一个能力格 fail，并配一条完整问题记录
    dev0 = devices[0]
    check0 = CFG["checks"][0]
    page0 = first_capable(dev0, check0["source_key"])
    exports = copy.deepcopy(base_exports)
    issues = copy.deepcopy(base_issues)
    entry = [p for p in exports[dev0["label"]]["pages"] if p["slug"] == page0["slug"]][0]
    cell = entry["checks"][check0["source_key"]]
    cell["result"] = "fail"
    cell["detail"] = "真机实测未通过：%s" % cell["detail"]
    issue_id = "%s-001" % CFG["issue_prefix"]
    issues[dev0["label"]]["issues"] = [{
        "id": issue_id,
        "page": page0["name"],
        "slug": page0["slug"],
        "check_item": check0["name"],
        "severity": "medium",
        "symptom": "真机上「%s」出现可见缺陷" % check0["name"],
        "expected": "按检查项定义不应出现该问题",
        "actual": "真机实测与期望不符，详见截图",
        "steps": ["在真机上打开「%s」页" % page0["name"],
                  "按手册执行「%s」对应的手势或点击" % check0["name"],
                  "观察实际表现并与期望对比"],
        "screenshot": "%s-%s-%s-01.png" % (dev0["label"], page0["slug"], check0["key"]),
    }]
    write_scenario("fail_with_issue", exports, issues)

    # 3) pending：矩阵用到的检查项里挑两格保持 pending（必须落在矩阵列上，门禁才看得到）
    exports = copy.deepcopy(base_exports)
    pending_pages = []
    for chk in CFG["checks"]:
        key = chk["source_key"]
        if len(pending_pages) >= 2:
            break
        page = first_capable(dev0, key)
        if page is None:
            continue
        entry = [p for p in exports[dev0["label"]]["pages"] if p["slug"] == page["slug"]][0]
        entry["checks"][key]["result"] = "pending"
        entry["checks"][key]["detail"] = "真机上还没操作这一项"
        pending_pages.append("%s/%s" % (page["name"], chk["name"]))
    write_scenario("pending", exports, copy.deepcopy(base_issues))

    # 4) simulator：平台与版本都是模拟器口径，detail 里带「模拟器」「mock」
    exports = copy.deepcopy(base_exports)
    for label, data in exports.items():
        block = data["device"]
        block["platform"] = "devtools"
        block["model"] = "%s 自定义" % block["model"]
        block["system"] = "iOS 10.0.1" if CFG["platform"] == "ios" else "Android 5.0"
        block["wechat_version"] = "8.0.5"
        for entry in data["pages"]:
            for key, cell in entry["checks"].items():
                if cell["result"] == "pass":
                    cell["detail"] = "模拟器验证（mock 注入）：" + cell["detail"]
    write_scenario("simulator", exports, copy.deepcopy(base_issues))

    # 5) missing：只给第一台机型
    first = devices[0]["label"]
    write_scenario("missing", {first: base_exports[first]}, {first: base_issues[first]})

    print("已生成场景：pass / fail_with_issue / pending / simulator / missing -> %s" % OUT)


if __name__ == "__main__":
    main()
