"""把云测（MiniTest）结果包整理成采集管线的 raw/ 输入。

用法：
  python tmp/postprocess_minitest.py <plan_id> <extracted_dir> <repo_root> [--dry]

做三件事：
  1. 从 running.log 里重组导出 JSON（EXPORT[i/n] 分段）→ raw/device-<label>.json
  2. 把该设备目录下的真机 PNG 截图复制到 raw/screenshots/
  3. 按判为 fail 的单元格生成 raw/issues-<label>.json（复现步骤取自真实操作日志）
另外把 CMP 操作日志存成 raw/run-log-<label>.txt，采集来源存成 raw/collection-<label>.json。
"""
import argparse
import json
import re
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image

PAGE_NAMES = {
    "home": "首页", "resources": "资源大厅", "map": "资源地图", "publish": "发布供需",
    "events": "活动瀑布流", "event-detail": "活动详情与报名", "ticket": "电子票",
    "feed": "会员动态", "academy": "学院", "mine": "我的", "verify": "认证", "steward": "管家对话",
}
CHECK_NAMES = {
    3225: {"safe_area": "安全区", "keyboard": "键盘遮挡", "pull_down": "下拉刷新",
            "map_gesture": "地图手势", "share_card": "分享卡片"},
    3223: {"font_scale": "字体缩放", "fullscreen_gesture": "全面屏手势冲突", "back_behavior": "返回键行为",
            "map_load": "地图加载", "upload": "图片上传与压缩", "scan_code": "扫码签到",
            "subscribe_msg": "订阅消息授权弹窗"},
}
EVIDENCE = {"keyboard": "键盘-01", "share_card": "分享-01", "scan_code": "扫码-01",
            "subscribe_msg": "订阅-01", "upload": "上传-01", "fluency": "性能"}
EXPECTED = {
    "safe_area": "页面内容不被状态栏 / 灵动岛 / Home 条遮挡，底部留痕栏在安全区内",
    "keyboard": "输入框聚焦后完整可见，不被系统键盘遮挡",
    "pull_down": "页面顶部下拉触发刷新，列表重排",
    "map_gesture": "地图可单指拖动、双指缩放，手势不被系统返回手势抢占",
    "map_load": "地图瓦片渲染完成（bindupdated 触发）",
    "share_card": "点分享按钮弹出转发面板，卡片标题 / 封面 / 路径完整",
    "font_scale": "微信字体放大后页面无横向溢出，布局正常",
    "back_behavior": "按系统返回键回退到上一页（栈底页退出小程序）",
    "fullscreen_gesture": "页面内横向滑动不被系统全面屏手势抢占，留痕栏在底部安全区内",
    "upload": "选图成功并完成压缩",
    "scan_code": "wx.scanCode 成功识别签到码并写入签到状态",
    "subscribe_msg": "wx.requestSubscribeMessage 弹出授权弹窗并返回 accept",
    "fluency": "帧率不低于 30fps",
}
ACTION = {
    "safe_area": "读取 wx.getWindowInfo().safeArea 与页面根节点矩形",
    "keyboard": "原生点击输入框弹出系统键盘，读取 wx.onKeyboardHeightChange 的真实高度",
    "pull_down": "在页面顶部做真实下拉拖拽",
    "map_gesture": "在地图上做真实单指拖动（iOS 另做双指缩放）",
    "map_load": "等待地图渲染完成事件",
    "share_card": "原生点击页面内分享按钮；没唤起面板就开右上角「···」→「转发给朋友」，在联系人选择页尝试选择联系人并发送（没有可选联系人时如实记录）",
    "font_scale": "在微信「我 → 设置 → 界面与显示 → 字体大小」把滑块拖到最大并点「完成」，在重启提示里点「确定」后重跑",
    "back_behavior": "原生按下系统返回键",
    "fullscreen_gesture": "在页面底部横向手势测试条上做真实横向滑动",
    "upload": "原生点击上传按钮，在系统选图页选图并确认",
    "scan_code": "把签到码存入相册后，原生点击扫码签到，在扫码页从相册选图识别",
    "subscribe_msg": "原生点击订阅消息授权按钮，在授权弹窗点允许",
    "fluency": "点「重新测一次帧率」，采样期间做真实上下滑动",
}
SEVERITY = {"safe_area": "high", "keyboard": "medium", "scan_code": "high", "subscribe_msg": "medium",
            "upload": "medium", "back_behavior": "medium", "font_scale": "medium", "map_load": "medium",
            "map_gesture": "medium", "share_card": "low", "pull_down": "low",
            "fullscreen_gesture": "medium", "fluency": "low"}

LOG_RE = re.compile(r"^\[[A-Z] \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} .*?\] (.*)$")


def read_records(path):
    records = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = LOG_RE.match(line)
        if m:
            records.append(m.group(1))
        elif records:
            records[-1] += line
    return records


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def sniff(path):
    with open(path, "rb") as f:
        head = f.read(8)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if head[:3] == b"\xff\xd8\xff":
        return "jpeg"
    return None


def to_png(src, dst):
    """把真机截图（框架 capture 给的是物理分辨率 JPEG）转成合法 PNG，尺寸不变。"""
    im = Image.open(src).convert("RGB")
    im.save(dst, "PNG")
    return im.size


def process_device(d, repo, plan_id, dry, ios_repo=None):
    log = d / "running.log"
    if not log.exists():
        print("  跳过（无 running.log）：%s" % d.name)
        return None
    records = read_records(log)
    cmp_lines = [r for r in records if r.startswith("CMP ")]
    chunks = {}
    for r in records:
        m = re.match(r"EXPORT\[(\d+)/(\d+)\] (.*)$", r, re.S)
        if m:
            chunks[int(m.group(1))] = m.group(3)
    if not chunks:
        print("  跳过（无 EXPORT 段）：%s" % d.name)
        return None
    raw = "".join(chunks[i] for i in sorted(chunks))
    try:
        data = json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        print("  导出 JSON 解析失败：%s %r" % (d.name, exc))
        return None
    dev = data.get("device") or {}
    label = str(dev.get("label") or "")
    order = int(data.get("order_id") or 0)
    platform = str(dev.get("platform") or "")
    # 采集参数（订单号 / 机型档位 / ROM）若在小程序重启后丢了，按日志里开测时写入的值补齐
    dev_line = next((x for x in cmp_lines if x.startswith("CMP DEVICE ")), "")
    rom_line = next((x for x in cmp_lines if x.startswith("CMP ROM ")), "")
    m_label = re.search(r"label=(\S+)", dev_line)
    m_order = re.search(r"order=(\d+)", dev_line)
    m_rom = re.search(r"CMP ROM '(.*)'", rom_line)
    patched = []
    if not label and m_label:
        label = m_label.group(1)
        dev["label"] = label
        patched.append("label")
    if order not in (3223, 3225) and m_order:
        order = int(m_order.group(1))
        data["order_id"] = order
        patched.append("order_id")
    if not str(dev.get("rom") or "") and m_rom:
        dev["rom"] = m_rom.group(1)
        patched.append("rom")
    # 导出发生在恢复标准字号之前（为了被时长上限掐断时不丢数据），设备块里的 font_size_setting
    # 是放大后的值；机型信息按标准字号记，放大值保留在 font_size_setting_at_export
    fsp = data.get("font_scale_pass") or {}
    if fsp.get("baseline_font_size") is not None and dev.get("font_size_setting") != fsp.get("baseline_font_size"):
        dev["font_size_setting_at_export"] = dev.get("font_size_setting")
        dev["font_size_setting"] = fsp.get("baseline_font_size")
        patched.append("font_size_setting")
    if patched:
        print("  按日志补齐采集参数：%s" % ", ".join(patched))
    if not label or order not in (3223, 3225):
        print("  跳过（label/order 缺失）：%s" % d.name)
        return None
    if order == 3225 and ios_repo is not None:
        repo = ios_repo

    shots_dir = repo / "raw" / "screenshots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    copied, bad = [], []
    cands = {}
    for p in sorted(d.iterdir()):
        if not p.is_file() or not p.name.startswith(label + "-"):
            continue
        if p.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            continue
        if p.stat().st_size == 0:
            bad.append(p.name + "（0 字节）")
            continue
        base = p.stem
        hq = base.endswith("-hq")
        if hq:
            base = base[:-3]
        rank = 0 if hq else 1
        if base not in cands or rank < cands[base][0]:
            cands[base] = (rank, p)
    for base, (_rank, p) in sorted(cands.items()):
        kind = sniff(p)
        if kind is None:
            bad.append(p.name + "（未知格式）")
            continue
        dst = shots_dir / (base + ".png")
        if not dry:
            if kind == "png":
                shutil.copy2(p, dst)
            else:
                to_png(p, dst)
            size = png_size(dst)
        else:
            size = None
        copied.append((base + ".png", size))

    rec_dir = repo / "raw" / "recordings"
    recs = 0
    for p in sorted(d.iterdir()):
        if p.is_file() and p.suffix.lower() == ".mp4" and p.name.startswith(label + "-") and p.stat().st_size > 0:
            recs += 1
            if not dry:
                rec_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, rec_dir / p.name)

    missing = []
    for page in data.get("pages") or []:
        name = str(page.get("screenshot") or "")
        if not name or not (shots_dir / name).exists():
            missing.append(name or "%s-?" % page.get("slug"))

    # 低配机性能截图字段（管线要用）
    for page in data.get("pages") or []:
        slug = page.get("slug")
        cell = (page.get("checks") or {}).get("fluency") or {}
        perf = "%s-%s-性能.png" % (label, slug)
        if cell and (shots_dir / perf).exists():
            cell["perf_screenshot"] = perf

    issues = []
    seq = 1
    prefix = "AND" if order == 3223 else "IOS"
    # 问题编号在全仓库内唯一（门禁要求形如 IOS-001 且不重复）：接着其他机型已有的编号往后排
    for p in sorted((repo / "raw").glob("issues-*.json")):
        if p.name == "issues-%s.json" % label:
            continue
        try:
            for it in (json.loads(p.read_text(encoding="utf-8")).get("issues") or []):
                mm = re.match(r"^%s-(\d{3})$" % prefix, str(it.get("id") or ""))
                if mm:
                    seq = max(seq, int(mm.group(1)) + 1)
        except Exception:  # noqa: BLE001
            pass
    for page in data.get("pages") or []:
        slug = page.get("slug")
        pname = page.get("page") or PAGE_NAMES.get(slug, slug)
        for key, cell in (page.get("checks") or {}).items():
            if not isinstance(cell, dict) or cell.get("result") != "fail":
                continue
            ev = "%s-%s-%s.png" % (label, slug, EVIDENCE.get(key, ""))
            shot = ev if (shots_dir / ev).exists() else str(page.get("screenshot") or "")
            issues.append({
                "id": "%s-%03d" % (prefix, seq),
                "page": pname,
                "slug": slug,
                "check_item": CHECK_NAMES[order].get(key, "其他"),
                "severity": SEVERITY.get(key, "medium"),
                "symptom": str(cell.get("detail") or ""),
                "expected": EXPECTED.get(key, "按工单验收标准判定为通过"),
                "actual": str(cell.get("detail") or ""),
                "steps": [
                    "在 %s（%s，微信 %s）上打开被测小程序并进入「%s」页"
                    % (dev.get("model"), dev.get("system"), dev.get("wechat_version"), pname),
                    ACTION.get(key, "执行该项的真实操作"),
                    "点页面上的「兼容自检」，读取真实事件计数与数值",
                ],
                "screenshot": shot,
            })
            seq += 1

    pending = []
    for page in data.get("pages") or []:
        for key, cell in (page.get("checks") or {}).items():
            if isinstance(cell, dict) and cell.get("result") == "pending":
                pending.append("%s/%s" % (page.get("slug"), key))

    if not dry:
        (repo / "raw" / ("device-%s.json" % label)).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        (repo / "raw" / ("issues-%s.json" % label)).write_text(
            json.dumps({"schema": "clawhunt-compat-issues/1", "order_id": order,
                        "device_label": label, "issues": issues}, ensure_ascii=False, indent=2),
            encoding="utf-8")
        (repo / "raw" / ("run-log-%s.txt" % label)).write_text("\n".join(cmp_lines), encoding="utf-8")
        (repo / "raw" / ("collection-%s.json" % label)).write_text(
            json.dumps({"plan_id": plan_id, "device_dir": d.name, "platform": platform,
                        "model": dev.get("model"), "brand": dev.get("brand"),
                        "system": dev.get("system"), "wechat_version": dev.get("wechat_version"),
                        "rom": dev.get("rom"), "screenshots": len(copied)},
                       ensure_ascii=False, indent=2), encoding="utf-8")

    print("  %s  label=%s order=%s model=%s rom=%r 截图=%d 录屏=%d 非PNG=%d 缺整页=%d 问题=%d pending=%d"
          % (d.name[-28:], label, order, dev.get("model"), dev.get("rom"), len(copied), recs, len(bad),
             len(missing), len(issues), len(pending)))
    if bad:
        print("    非 PNG 文件：%s" % ", ".join(bad[:8]))
    if missing:
        print("    缺整页截图：%s" % ", ".join(missing[:12]))
    if pending:
        print("    仍 pending：%s" % ", ".join(pending[:40]))
    return {"label": label, "order": order, "platform": platform, "issues": len(issues),
            "pending": len(pending), "missing": len(missing)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan_id", type=int)
    ap.add_argument("extracted_dir")
    ap.add_argument("repo_root")
    ap.add_argument("--ios-repo", default="", help="iOS（订单 3225）设备写入的仓库根；缺省与 repo_root 相同")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    extracted = Path(args.extracted_dir)
    repo = Path(args.repo_root)
    results = []
    for d in sorted(extracted.glob("case_*device_*")):
        if d.is_dir():
            r = process_device(d, repo, args.plan_id, args.dry,
                               Path(args.ios_repo) if args.ios_repo else None)
            if r:
                results.append(r)
    print("处理完成：%d 台设备" % len(results))


if __name__ == "__main__":
    main()
