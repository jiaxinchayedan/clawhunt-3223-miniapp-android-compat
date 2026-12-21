#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""真机导出 JSON + 真机截图 → 兼容性矩阵 / 问题清单 / 截图清单 / 机型实测 / 低配机流畅度。

用法：
    python harness/ingest_device.py                 # 读 <repo>/raw，写 <repo>/matrix、issues、screenshots
    python harness/ingest_device.py --root <dir>    # 自检用：换一个工作根目录（tests/test_gate_selftest.py）

输入（全部来自真机，不接受任何模拟器产物）：
    raw/device-<label>.json   被测小程序「兼容自检」页在真机上导出的 JSON
    raw/issues-<label>.json   测试者手填的问题记录
    raw/screenshots/*.png     真机截图（文件名取自导出 JSON 的 screenshot 字段）

诚实优先：
  - 缺机型 / 缺页 / 缺检查项一律留空并写原因，绝不用模拟器数据或假数据补齐；
  - result=pending 原样写进矩阵单元格，交付前必须清零（pytest 会失败）；
  - 平台不符（例如 device.platform=devtools）的导出整台机型判为「非真机导出」，不产出任何判定；
  - 截图只登记真实存在的文件，screenshots/ 是 raw/screenshots/ 的副本。
"""
import argparse
import csv
import datetime
import json
import pathlib
import re
import shutil
import struct

RESULT_VALUES = ("通过", "问题", "n/a", "pending")
PNG_SIG = b"\x89PNG\r\n\x1a\n"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today():
    return datetime.datetime.now().strftime("%Y-%m-%d")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def png_size(path):
    try:
        head = path.read_bytes()[:24]
    except Exception:
        return None
    if head[:8] != PNG_SIG:
        return None
    return struct.unpack(">II", head[16:24])


def load_config(root):
    return read_json(root / "harness" / "ingest_config.json")


def derive_vendor(cfg, brand, model):
    """按导出 JSON 的 brand/model 归到订单要求的四档 vendor；认不出就写「未识别」让门禁失败。"""
    if cfg.get("platform") != "android":
        return ""
    text = ("%s %s" % (brand or "", model or "")).lower()
    for vendor, keys in (cfg.get("vendor_brand_map") or {}).items():
        for key in keys:
            if str(key).lower() in text:
                return vendor
    return "未识别（brand=%s）" % (brand or "空")


def load_export(root, cfg, label):
    rel = "%s/device-%s.json" % (cfg["raw_dir"], label)
    path = root / rel
    if not path.exists():
        return {"label": label, "status": "missing", "data": None,
                "reason": "未采集：%s 不存在（等待真机导出）" % rel}
    try:
        data = read_json(path)
    except Exception as exc:
        return {"label": label, "status": "missing", "data": None,
                "reason": "未采集：%s 不是合法 JSON（%s）" % (rel, exc)}
    problems = []
    if data.get("schema") != cfg["export_schema"]:
        problems.append("schema=%r 不是 %s" % (data.get("schema"), cfg["export_schema"]))
    if data.get("order_id") != cfg["order_id"]:
        problems.append("order_id=%r 与本单 %s 不符" % (data.get("order_id"), cfg["order_id"]))
    dev = data.get("device") or {}
    if str(dev.get("label") or "") != label:
        problems.append("device.label=%r 与文件名不符" % dev.get("label"))
    platform = str(dev.get("platform") or "").strip().lower()
    if platform != cfg["platform"]:
        problems.append("device.platform=%r 与本单平台 %s 不符（疑似非真机/模拟器导出）"
                        % (dev.get("platform"), cfg["platform"]))
    if not str(dev.get("model") or "").strip():
        problems.append("device.model 为空")
    if problems:
        return {"label": label, "status": "invalid", "data": data, "reason": "；".join(problems)}
    return {"label": label, "status": "ok", "data": data, "reason": ""}


def normalize_issue(cfg, dev, item, dev_block, exported_at, rel):
    severity_raw = str(item.get("severity") or "").strip()
    severity = (cfg.get("severity_map") or {}).get(severity_raw, severity_raw)
    date = exported_at[:10] if DATE_RE.match(exported_at or "") else today()
    return {
        "id": str(item.get("id") or "").strip(),
        "label": dev["label"],
        "device_name": dev["name"],
        "device": str(dev_block.get("model") or "").strip() or "未采集",
        "os": str(dev_block.get("system") or "").strip() or "未采集",
        "wechat": str(dev_block.get("wechat_version") or "").strip() or "未采集",
        "rom": str(dev_block.get("rom") or "").strip(),
        "page": str(item.get("page") or "").strip(),
        "slug": str(item.get("slug") or "").strip(),
        "check_item": str(item.get("check_item") or "").strip(),
        "severity": severity,
        "symptom": str(item.get("symptom") or "").strip(),
        "expected": str(item.get("expected") or "").strip(),
        "actual": str(item.get("actual") or "").strip(),
        "steps": [str(s).strip() for s in (item.get("steps") or []) if str(s).strip()],
        "screenshot": str(item.get("screenshot") or "").strip(),
        "date": date,
        "source_file": rel,
    }


def load_issues(root, cfg, exports, warns):
    out = []
    for dev in cfg["devices"]:
        label = dev["label"]
        rel = "%s/issues-%s.json" % (cfg["raw_dir"], label)
        path = root / rel
        if not path.exists():
            warns.append("缺少问题记录：%s（该机型即使无问题，也要写一个 issues=[] 的文件）" % rel)
            continue
        try:
            data = read_json(path)
        except Exception as exc:
            warns.append("%s 不是合法 JSON：%s" % (rel, exc))
            continue
        if data.get("schema") != cfg["issues_schema"]:
            warns.append("%s 的 schema 不是 %s" % (rel, cfg["issues_schema"]))
            continue
        if str(data.get("device_label") or "") != label:
            warns.append("%s 的 device_label=%r 与文件名不符" % (rel, data.get("device_label")))
            continue
        exp = exports[label]
        dev_block = (exp["data"] or {}).get("device") or {}
        exported_at = str((exp["data"] or {}).get("exported_at") or "")
        for item in data.get("issues") or []:
            if isinstance(item, dict):
                out.append(normalize_issue(cfg, dev, item, dev_block, exported_at, rel))
    return out


def build(root, cfg, exports, issues):
    rows = []
    baseline = []
    problem = []
    refs = set()
    issue_by_cell = {}
    for it in issues:
        issue_by_cell.setdefault((it["label"], it["page"]), []).append(it)
    raw_shots = root / cfg["raw_screenshot_dir"]

    for dev in cfg["devices"]:
        label = dev["label"]
        exp = exports[label]
        data = exp["data"] or {}
        dev_block = data.get("device") or {}
        model = str(dev_block.get("model") or "").strip()
        system = str(dev_block.get("system") or "").strip()
        wechat = str(dev_block.get("wechat_version") or "").strip()
        window = dev_block.get("window") or {}
        screen = dev_block.get("screen") or {}
        vendor = derive_vendor(cfg, dev_block.get("brand"), model)

        by_slug, by_name = {}, {}
        for entry in data.get("pages") or []:
            if not isinstance(entry, dict):
                continue
            if entry.get("slug"):
                by_slug[str(entry["slug"])] = entry
            if entry.get("page"):
                by_name[str(entry["page"])] = entry

        for page in cfg["pages"]:
            slug = page["slug"]
            name = page["name"]
            entry = by_slug.get(slug) or by_name.get(name)
            row = {"机型": dev["name"], "档位": label, "设备": model,
                   cfg["os_column"]: system, "微信版本": wechat, "页面": name}
            if cfg["platform"] == "android":
                row["vendor"] = vendor
                row["ROM"] = str(dev_block.get("rom") or "").strip() or cfg["rom_missing_text"]
            notes = []
            cells = {}

            if exp["status"] == "ok":
                row["数据来源"] = "真机实测（%s，微信 %s）" % (model, wechat)
            elif exp["status"] == "invalid":
                row["数据来源"] = "非真机导出（%s）" % exp["reason"]
                notes.append(exp["reason"])
            else:
                row["数据来源"] = ""
                notes.append(exp["reason"])

            if exp["status"] == "ok":
                if entry is None:
                    notes.append("未采集：导出 JSON 没有本页（slug=%s）" % slug)
                else:
                    checks = entry.get("checks") or {}
                    for chk in cfg["checks"]:
                        cname = chk["name"]
                        ckey = chk["source_key"]
                        cell = checks.get(ckey)
                        if not isinstance(cell, dict):
                            cells[cname] = ""
                            notes.append("%s：未采集：导出 JSON 缺少该检查项（key=%s）" % (cname, ckey))
                            continue
                        raw = cell.get("result")
                        value = (cfg.get("result_map") or {}).get(raw, raw)
                        detail = str(cell.get("detail") or "").strip()
                        if value not in RESULT_VALUES:
                            cells[cname] = ""
                            notes.append("%s：导出结果值非法：%r（允许 pass/fail/na/pending）" % (cname, raw))
                            continue
                        cells[cname] = value
                        if value == "pending":
                            notes.append("%s：真机尚未操作（pending）：%s" % (cname, detail or "导出未给出 detail"))
                        elif value == "n/a":
                            notes.append("%s：%s" % (cname, detail or "导出未给出 n/a 原因"))
                        else:
                            notes.append("%s：%s" % (cname, detail or "导出未给出 detail"))
                    notes.append("实测窗口 %sx%s，屏幕 %sx%s，pixelRatio=%s，字体档位 fontSizeSetting=%s（真机导出）"
                                 % (window.get("width"), window.get("height"),
                                    screen.get("width"), screen.get("height"),
                                    dev_block.get("pixel_ratio"), dev_block.get("font_size_setting")))
            for chk in cfg["checks"]:
                cells.setdefault(chk["name"], "")

            # 整页截图
            expected_name = cfg["baseline_shot_pattern"].format(label=label, slug=slug)
            shot_name = str((entry or {}).get("screenshot") or "").strip()
            shot_status = "missing"
            shot_reason = ""
            width = height = None
            if exp["status"] != "ok":
                shot_reason = exp["reason"]
            elif not shot_name:
                shot_reason = "导出 JSON 未给出 screenshot 字段（手册要求 %s）" % expected_name
            else:
                src = raw_shots / shot_name
                size = png_size(src) if src.exists() else None
                if not src.exists():
                    shot_reason = "截图文件不存在：%s/%s" % (cfg["raw_screenshot_dir"], shot_name)
                elif size is None:
                    shot_reason = "截图不是合法 PNG：%s/%s" % (cfg["raw_screenshot_dir"], shot_name)
                else:
                    shot_status = "collected"
                    width, height = size
                    refs.add(shot_name)
                    if shot_name != expected_name:
                        notes.append("整页截图命名不符：导出为 %s，手册要求 %s" % (shot_name, expected_name))
            if shot_status == "missing":
                notes.append("整页截图：%s" % shot_reason)
            baseline.append({
                "file": shot_name or expected_name,
                "expected_file": expected_name,
                "label": label, "page": name, "slug": slug, "kind": "整页",
                "status": shot_status, "reason": shot_reason,
                "width": width, "height": height,
                "window": [window.get("width"), window.get("height")],
                "screen": [screen.get("width"), screen.get("height")],
                "pixel_ratio": dev_block.get("pixel_ratio"),
                "source": cfg["screenshot_source"],
            })

            cell_issues = issue_by_cell.get((label, name), [])
            ids = [it["id"] for it in cell_issues if it["id"]]
            fail_cells = [chk["name"] for chk in cfg["checks"] if cells.get(chk["name"]) == "问题"]
            has_problem = bool(ids) or bool(fail_cells)
            for it in cell_issues:
                shot = it["screenshot"]
                src = raw_shots / shot if shot else None
                size = png_size(src) if (src is not None and src.exists()) else None
                if size is not None:
                    refs.add(shot)
                    status, reason = "collected", ""
                else:
                    status = "missing"
                    reason = ("问题截图不存在：%s/%s" % (cfg["raw_screenshot_dir"], shot)) if shot \
                        else "问题未附截图文件名"
                problem.append({
                    "file": shot, "label": label, "page": name, "slug": it["slug"],
                    "check": it["check_item"], "kind": "问题", "status": status, "reason": reason,
                    "width": size[0] if size else None, "height": size[1] if size else None,
                    "issue_id": it["id"], "source": cfg["screenshot_source"],
                })

            values = [cells.get(chk["name"], "") for chk in cfg["checks"]]
            if has_problem:
                verdict = "有问题"
            elif any(v == "" for v in values):
                verdict = "未采集"
            elif any(v in ("n/a", "pending") for v in values):
                verdict = "部分未判定"
            else:
                verdict = "通过"

            row.update(cells)
            row["notes"] = "；".join(notes)
            row["结论"] = verdict
            row["问题编号"] = " ".join(ids)
            row["问题"] = "1" if has_problem else "0"
            row["截图"] = shot_name if shot_status == "collected" else ""
            rows.append(row)

    return rows, baseline, problem, refs


def build_fluency(root, cfg, exports, refs, warns):
    fcfg = cfg.get("fluency")
    if not fcfg:
        return []
    low = [d for d in cfg["devices"] if d.get("low_end")][0]
    exp = exports[low["label"]]
    data = exp["data"] or {}
    dev_block = data.get("device") or {}
    exported_at = str(data.get("exported_at") or "")
    sampled_at = exported_at[:10] if DATE_RE.match(exported_at) else today()
    by_name = {str(e.get("page")): e for e in (data.get("pages") or []) if isinstance(e, dict)}
    raw_shots = root / cfg["raw_screenshot_dir"]
    records = []
    for page_name in fcfg["pages"]:
        page_cfg = [p for p in cfg["pages"] if p["name"] == page_name][0]
        entry = by_name.get(page_name)
        cell = ((entry or {}).get("checks") or {}).get(fcfg["source_key"])
        missing = []
        if exp["status"] != "ok":
            missing.append(exp["reason"])
        if not isinstance(cell, dict):
            missing.append("导出 JSON 缺少 %s 的 %s 检查项" % (page_name, fcfg["source_key"]))
            cell = {}
        fps = cell.get("fps")
        sample_ms = cell.get("sample_ms")
        dropped = cell.get("dropped_frames")
        shot = str(cell.get("perf_screenshot") or "").strip()
        if not shot:
            shot = fcfg["perf_shot_pattern"].format(label=low["label"], slug=page_cfg["slug"])
        src = raw_shots / shot
        size = png_size(src) if src.exists() else None
        if size is None:
            missing.append("性能截图不存在或不是合法 PNG：%s/%s" % (cfg["raw_screenshot_dir"], shot))
        else:
            refs.add(shot)
        if not (isinstance(fps, (int, float)) and fps > 0):
            missing.append("fps 未导出或为 0")
        if not (isinstance(sample_ms, (int, float)) and sample_ms > 0):
            missing.append("sample_ms 未导出或为 0")
        if not isinstance(dropped, int) or dropped < 0:
            missing.append("dropped_frames 未导出")
        records.append({
            "page": page_name,
            "avg_fps": fps,
            "dropped_frames": dropped,
            "frames": cell.get("frames"),
            "sample_seconds": round(sample_ms / 1000.0, 2) if isinstance(sample_ms, (int, float)) else None,
            "result": cell.get("result"),
            "device": low["name"],
            "device_model": str(dev_block.get("model") or "").strip() or "未采集",
            "device_serial": "",
            "sampled_at": sampled_at,
            "perf_screenshot": "%s/%s" % (cfg["screenshot_dir"], shot) if size is not None else "",
            "notes": str(cell.get("detail") or "").strip(),
            "status": "未采集" if missing else "collected",
            "missing_reason": "；".join(missing),
        })
    return records


def sync_screenshots(root, cfg, refs, warns):
    """把 raw/screenshots/ 里被引用的真机截图复制到 screenshots/；旧清单登记过但本次不再引用的文件清掉。"""
    src_dir = root / cfg["raw_screenshot_dir"]
    dst_dir = root / cfg["screenshot_dir"]
    dst_dir.mkdir(parents=True, exist_ok=True)
    old_registered = set()
    manifest_path = root / cfg["manifest"]
    if manifest_path.exists():
        try:
            old = read_json(manifest_path)
            for key in ("baseline", "problem", "perf"):
                for item in old.get(key) or []:
                    if item.get("file"):
                        old_registered.add(str(item["file"]))
        except Exception:
            pass
    copied = []
    for name in sorted(refs):
        src = src_dir / name
        if src.exists():
            shutil.copy2(src, dst_dir / name)
            copied.append(name)
    removed = []
    for path in sorted(dst_dir.glob("*.png")):
        if path.name not in refs and path.name in old_registered:
            path.unlink()
            removed.append(path.name)
    if removed:
        warns.append("已从 %s/ 清理上一轮登记但本次不再引用的截图：%s" % (cfg["screenshot_dir"], "、".join(removed)))
    return copied, removed


def columns(cfg):
    return cfg["head_columns"] + [c["name"] for c in cfg["checks"]] + cfg["tail_columns"]


def write_matrix(root, cfg, rows):
    cols = columns(cfg)
    csv_path = root / cfg["matrix_csv"]
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in cols})

    md_path = root / cfg["matrix_md"]
    lines = ["# %s 兼容性矩阵（真机实测）" % cfg["platform_title"], "",
             "- 生成时间：%s" % now(),
             "- 行数：%d（%d 机型 × %d 页面）" % (len(rows), len(cfg["devices"]), len(cfg["pages"])),
             "- 结果枚举：通过 / 问题 / n/a；n/a 必须在 notes 写原因；pending 表示真机上尚未操作，交付前必须清零",
             "- 数据来源：raw/device-<label>.json（被测小程序自检页在真机上导出）+ raw/screenshots/ 真机截图",
             ""]
    lines.append("| " + " | ".join(cols) + " |")
    lines.append("|" + "|".join(["---"] * len(cols)) + "|")
    for row in rows:
        cells = [str(row.get(k, "")).replace("|", "\\|").replace("\n", " ") for k in cols]
        lines.append("| " + " | ".join(cells) + " |")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_issues_md(root, cfg, issues):
    path = root / cfg["issues_md"]
    path.parent.mkdir(parents=True, exist_ok=True)
    out = ["# %s 兼容性问题清单（真机实测）" % cfg["platform_title"], "",
           "- 生成时间：%s" % now(),
           "- 问题条数：%d" % len(issues),
           "- 编号规则：%s-001 起递增（由测试者在 raw/issues-<label>.json 填写）" % cfg["issue_prefix"],
           "- 严重度枚举：%s" % " / ".join(cfg["severity_enum"]),
           "- 数据来源：真机实测（测试者人工判定），截图与复现步骤由测试者提供", ""]
    if not issues:
        out += ["## 本次真机实测未发现问题", "",
                "raw/issues-*.json 中没有问题条目。",
                "这不等于「全量通过」：矩阵中仍为 pending 或空白的单元格必须在真机上操作后重新导出。", ""]
    for it in issues:
        out.append("## %s · %s · %s · %s" % (it["id"], it["device_name"], it["page"], it["check_item"]))
        out.append("")
        out.append("- 机型：%s（档位 %s）" % (it["device_name"], it["label"]))
        out.append("- 档位：%s" % it["label"])
        out.append("- 设备：%s" % it["device"])
        if cfg["platform"] == "android":
            out.append("- ROM：%s" % (it["rom"] or cfg["rom_missing_text"]))
        out.append("- 系统版本：%s" % it["os"])
        out.append("- 微信版本：%s" % it["wechat"])
        out.append("- 页面：%s" % it["page"])
        out.append("- 检查项：%s" % it["check_item"])
        out.append("- 现象：%s" % it["symptom"])
        out.append("- 复现步骤：")
        for i, step in enumerate(it["steps"], 1):
            out.append("  %d. %s" % (i, step))
        out.append("- 复现步骤来源：%s（云真机采集时由脚本按实际操作日志生成；手工真机时由测试者手填）" % it["source_file"])
        out.append("- 期望：%s" % it["expected"])
        out.append("- 实际：%s" % it["actual"])
        out.append("- 严重度：%s" % it["severity"])
        out.append("- 判定性质：真机实测（测试者人工判定）")
        out.append("- 截图文件名：`%s`" % it["screenshot"])
        out.append("- 设备留痕：设备 %s · %s" % (it["device"], it["date"]))
        out.append("")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def write_manifest(root, cfg, baseline, problem, perf):
    data = {
        "schema": "clawhunt-compat-manifest/1",
        "generated_at": now(),
        "note": "status=collected 表示文件真实存在于 %s/（由 %s/ 复制）；status=missing 表示未提供并附原因。截图均为真机截图。"
                % (cfg["screenshot_dir"], cfg["raw_screenshot_dir"]),
        "baseline": baseline,
        "problem": problem,
        "perf": perf,
    }
    write_json(root / cfg["manifest"], data)


def write_devices(root, cfg, exports):
    devices = []
    for dev in cfg["devices"]:
        exp = exports[dev["label"]]
        data = exp["data"] or {}
        block = data.get("device") or {}
        measured = None
        reason = exp["reason"] if exp["status"] != "ok" else ""
        if exp["status"] == "ok":
            measured = {
                "model": block.get("model"),
                "brand": block.get("brand"),
                "platform": block.get("platform"),
                "system": block.get("system"),
                "wechat_version": block.get("wechat_version"),
                "SDKVersion": block.get("sdk_version"),
                "pixelRatio": block.get("pixel_ratio"),
                "window": block.get("window"),
                "screen": block.get("screen"),
                "safeArea": block.get("safe_area"),
                "font_size_setting": block.get("font_size_setting"),
                "font_size_scale_factor": block.get("font_size_scale_factor"),
                "collected_at": data.get("exported_at"),
                "source": cfg["measured_source"],
            }
        devices.append({
            "label": dev["label"],
            "name": dev["name"],
            "vendor": dev.get("vendor", ""),
            "low_end": bool(dev.get("low_end")),
            "nominal": dev.get("nominal", {}),
            "measured": measured,
            "measured_reason": reason,
        })
    write_json(root / cfg["devices_file"], {
        "schema": "clawhunt-compat-devices/1",
        "order_id": cfg["order_id"],
        "status": "已真机采集" if all(d["measured"] for d in devices) else cfg["devices_status"],
        "note": cfg["devices_note"],
        "devices": devices,
    })


def write_fluency(root, cfg, records):
    fcfg = cfg.get("fluency")
    if not fcfg:
        return
    low = [d for d in cfg["devices"] if d.get("low_end")][0]
    write_json(root / fcfg["file"], {
        "schema": "clawhunt-compat-fluency/1",
        "generated_at": now(),
        "low_end_device_label": low["label"],
        "note": "数据全部来自低配真机导出（raw/device-%s.json 的 fluency 检查项）与真机性能截图；不含任何模拟器样本。" % low["label"],
        "records": records,
    })


def ingest(root):
    root = pathlib.Path(root).resolve()
    cfg = load_config(root)
    warns = []
    exports = {}
    for dev in cfg["devices"]:
        exp = load_export(root, cfg, dev["label"])
        exports[dev["label"]] = exp
        if exp["status"] != "ok":
            warns.append("机型 %s：%s" % (dev["label"], exp["reason"]))
    issues = load_issues(root, cfg, exports, warns)
    rows, baseline, problem, refs = build(root, cfg, exports, issues)
    records = build_fluency(root, cfg, exports, refs, warns)
    perf = [{
        "file": pathlib.Path(r["perf_screenshot"]).name,
        "label": [d for d in cfg["devices"] if d.get("low_end")][0]["label"],
        "page": r["page"], "kind": "性能", "status": "collected" if r["perf_screenshot"] else "missing",
        "reason": "" if r["perf_screenshot"] else r["missing_reason"],
        "source": cfg["screenshot_source"],
    } for r in records if cfg.get("fluency")]
    copied, removed = sync_screenshots(root, cfg, refs, warns)
    write_matrix(root, cfg, rows)
    write_issues_md(root, cfg, issues)
    write_manifest(root, cfg, baseline, problem, perf)
    write_devices(root, cfg, exports)
    write_fluency(root, cfg, records)

    fail_cells = [(r["档位"], r["页面"]) for r in rows if r["问题"] == "1" and not r["问题编号"].strip()]
    if fail_cells:
        warns.append("以下行的矩阵格判为「问题」但 raw/issues-*.json 没有对应条目，必须补问题记录：%s"
                     % "、".join("%s/%s" % c for c in fail_cells))
    pending = [(r["档位"], r["页面"]) for r in rows if any(r.get(c["name"]) == "pending" for c in cfg["checks"])]
    if pending:
        warns.append("仍有 pending 单元格（真机尚未操作）：%d 行" % len(pending))
    return {
        "root": str(root),
        "rows": len(rows),
        "issues": len(issues),
        "baseline_collected": sum(1 for b in baseline if b["status"] == "collected"),
        "problem_collected": sum(1 for p in problem if p["status"] == "collected"),
        "copied_screenshots": len(copied),
        "removed_screenshots": len(removed),
        "fluency_records": len(records),
        "warnings": warns,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="真机导出 → 兼容矩阵 / 问题清单 / 截图清单")
    parser.add_argument("--root", default=None, help="工作根目录（默认仓库根目录）")
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root).resolve() if args.root else pathlib.Path(__file__).resolve().parents[1]
    summary = ingest(root)
    print("矩阵行数：%d；问题条数：%d；整页截图 collected=%d；问题截图 collected=%d；复制截图 %d 张"
          % (summary["rows"], summary["issues"], summary["baseline_collected"],
             summary["problem_collected"], summary["copied_screenshots"]))
    for warn in summary["warnings"]:
        print("[警告] %s" % warn)
    if not summary["warnings"]:
        print("全部机型均已真机导出。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
