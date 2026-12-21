# -*- coding: utf-8 -*-
"""真机兼容采集用例（云测 MiniTest / Minium）。

每台真机跑一遍：

  标准字号一轮：12 页逐页真实交互（键盘 / 下拉 / 地图 / 分享 / 扫码 / 订阅 / 上传 / 流畅度 /
  横向手势条）→ 点「兼容自检」→ 物理分辨率整页截图 → 安卓非 tabBar 页按真实系统返回键；
  安卓再跑放大字号一轮：改微信字体大小 → 重启小程序 → 12 页自检 + 截图 → 恢复字号；
  最后导出 clawhunt-compat-device-export/1 的 JSON（按 EXPORT[i/n] 分段写进日志）。

两个云端约束决定了这里的写法：
  1. 云端每次重启小程序都会先删掉它（delete_before_launch），本地存储一并清空。
     所以自检结果由脚本侧累计（self.saved / self.font），导出时合并，不依赖存储跨重启保留；
     采集参数与字体基线在每次重启后由脚本回填。
  2. 云端直接调原生 PNG 截图会写成 0 字节，统一用框架 capture（物理分辨率 JPEG），
     安卓再补一张 quality=95 的高质量 JPEG；后处理时统一转 PNG。

所有原生操作都走真实设备（adb / WDA），没有任何 mock 注入；每一步都有日志，失败不静默。
"""
import json
import os
import re
import time

import minium

PAGES = [
    dict(slug="home", path="/pages/home/index", tab=True, input="#home-search", pull=True, fluency=True),
    dict(slug="resources", path="/pages/resources/index", tab=True, input="#res-search"),
    dict(slug="map", path="/pages/map/index", map=True),
    dict(slug="publish", path="/pages/publish/index", input="#pub-desc"),
    dict(slug="events", path="/pages/events/index", pull=True, fluency=True),
    dict(slug="event-detail", path="/pages/event-detail/index", input="#ed-contact",
         share="分享活动", subscribe="订阅消息授权"),
    dict(slug="ticket", path="/pages/ticket/index", share="分享电子票", scan="扫码签到",
         save_qr="保存签到码到相册"),
    dict(slug="feed", path="/pages/feed/index", input="#feed-comment", pull=True, share="分享动态"),
    dict(slug="academy", path="/pages/academy/index"),
    dict(slug="mine", path="/pages/mine/index", tab=True),
    dict(slug="verify", path="/pages/verify/index", input="#vf-company",
         upload="上传执照（选图 + 压缩）", save_sample="保存示例图到相册"),
    dict(slug="steward", path="/pages/steward/index", input="#st-input"),
]

# 云端给每个测试账号预置的联系人（device_desire.first_contact_name）
FIRST_CONTACT = "yopotest1-1"
# iOS 测试账号里没有这个预置联系人（搜索无结果），用微信自带的文件传输助手
IOS_CONTACT = "文件传输助手"

# 工单只要求低配机测流畅度（首页 + 活动瀑布流，10 秒采样 + 录屏）。
# 正式跑的机型：三星 Galaxy A20s（SM-A207F，骁龙 450）。
LOW_END_MODELS = ("cph2015", "cph2269", "cph2325", "pcam10", "pcat10", "pcem00", "pdbm00", "pefm00", "pesm10", "pfvm10", "rmx2180", "rmx3042", "rmx3121", "rmx3261", "sm-a045m", "sm-a205f", "sm-a207f", "v1831a", "v1901a", "v1930a", "v2106a", "v2111a", "v2156a", "v2164ka", "v2166a", "v2168a")


def derive_label(model, brand, platform):
    m = (model or "").lower()
    b = (brand or "").lower()
    if platform == "ios":
        if "iphone se" in m:
            return "se"
        # 订单的「大屏与灵动岛」档要求 iPhone 15 Pro Max；云测机型池没有这台，用 iPhone 13 Pro Max 替代
        if "iphone 15 pro max" in m or "iphone 13 pro max" in m:
            return "15pm"
        if re.search(r"iphone 13(\b|<)", m) and "pro" not in m and "max" not in m:
            return "13"
        return "ios-" + re.sub(r"[^a-z0-9]+", "", m)[:12]
    if b in ("xiaomi", "redmi", "poco"):
        return "mi"
    if b in ("huawei", "honor"):
        return "hw"
    if b in ("oppo", "vivo", "oneplus", "realme"):
        return "ov"
    if b == "samsung":
        return "sam"
    return "and-" + re.sub(r"[^a-z0-9]+", "", (b or m or "dev"))[:12]


class TestCompat(minium.MiniTest):
    # ------------------------------------------------------------ 基础工具
    def log(self, msg):
        self.logger.info("CMP " + str(msg))

    def ev(self, fn, args=None):
        r = self.app.evaluate(fn, args or [], sync=True)
        return r.get("result", {}).get("result")

    def wait(self, fn, timeout=8.0, interval=0.4):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if fn():
                    return True
            except Exception:  # noqa: BLE001
                pass
            time.sleep(interval)
        return False

    def image_dir(self):
        d = getattr(self, "screen_dir", None)
        if d:
            return d
        p = self.capture("dirprobe")
        return os.path.dirname(p)

    def apply_compat(self, extra=None):
        cfg = dict(self.cfg)
        if extra:
            cfg.update(extra)
        self.ev("function(){return getApp().setCompat(arguments[0])}", [cfg])

    def relaunch(self):
        """重启小程序（云端会清本地存储），随后回填采集参数。"""
        self.relaunch_miniprogram()
        time.sleep(3.0)
        self.apply_compat()

    def safe_relaunch(self):
        """重启小程序；失败时先把微信拉回前台再重试一次。"""
        try:
            self.relaunch()
        except Exception as exc:  # noqa: BLE001
            self.log("relaunch ERR %r -> start_wechat + retry" % exc)
            try:
                self.native.start_wechat()
                time.sleep(10.0)
            except Exception as exc2:  # noqa: BLE001
                self.log("start_wechat ERR %r" % exc2)
            self.relaunch_miniprogram()
            time.sleep(3.0)
            self.apply_compat()

    # ------------------------------------------------------------ 坐标换算
    def webview_top(self):
        """小程序 webview 顶边到屏幕顶的距离，单位：安卓为物理像素，iOS 为点。"""
        if getattr(self, "_wv_top", None) is not None:
            return self._wv_top
        top = None
        try:
            if self.is_android:
                # 优先用原生控件树里占大半屏的 WebView 节点的顶边
                tree = self.native.get_source_tree()
                cands = []
                for node in tree.iter():
                    cls = node.attrib.get("class") or ""
                    if "WebView" not in cls:
                        continue
                    mm = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]",
                                  (node.attrib.get("bounds") or "").replace(" ", ""))
                    if not mm:
                        continue
                    l, t, r, b = [int(v) for v in mm.groups()]
                    if (b - t) < 300:
                        continue
                    cands.append((t, b - t, cls))
                capsule = self.native.webview_offset_y
                self.log("WEBVIEW candidates=%s capsule_bottom=%s" % (cands[:4], capsule))
                if cands:
                    cands.sort()
                    top = cands[0][0] / self.dpr
            else:
                off = self.native.webview_offset_y
                if off:
                    top = float(off) / self.dpr
        except Exception as exc:  # noqa: BLE001
            self.log("webview_offset_y ERR %r" % exc)
        if not top:
            sb = float(self.info.get("statusBarHeight") or 0)
            top = sb + 44.0
            self.log("webview_top fallback = %s" % top)
        self._wv_top = top
        return top

    def to_screen(self, x_css, y_css):
        top = self.webview_top()
        if self.is_android:
            return (x_css * self.dpr, (y_css + top) * self.dpr)
        return (x_css, y_css + top)

    @staticmethod
    def rect_of(el):
        """minium 的 clientRect 只有 left/top/width/height，这里补上 right/bottom。"""
        r = el.clientRect
        left = float(r["left"])
        top = float(r["top"])
        w = float(r["width"])
        h = float(r["height"])
        return {"left": left, "top": top, "width": w, "height": h, "right": left + w, "bottom": top + h}

    def norm_rect(self, rect):
        """把原生节点矩形归一到屏幕坐标（安卓 CSS px / iOS 点）。

        安卓节点给的是物理像素，iOS 个别节点也会给像素；超出屏幕范围的按物理像素除以 dpr。
        """
        x, y, w, h = rect
        if x + w > self.screen_w * 1.05 or y + h > self.screen_h * 1.05:
            return (x / self.dpr, y / self.dpr, w / self.dpr, h / self.dpr)
        return rect

    def tap_screen(self, x, y):
        """按屏幕坐标点击（安卓 CSS px / iOS 点）。"""
        if self.is_android:
            self.native.click_coordinate(int(x * self.dpr), int(y * self.dpr))
        else:
            self.native.click_coordinate(int(x), int(y))

    def el_center(self, el):
        r = self.rect_of(el)
        return self.to_screen(r["left"] + r["width"] / 2.0, r["top"] + r["height"] / 2.0)

    def ensure_visible(self, page, el, margin=20, bottom_margin=None, vis_h=None):
        bm = margin if bottom_margin is None else bottom_margin
        vh = self.win_h if vis_h is None else vis_h
        r = self.rect_of(el)
        if r["top"] >= margin and r["bottom"] <= vh - bm:
            return True
        target = el.offset["top"] - vh / 2.0 + r["height"] / 2.0
        try:
            page.scroll_to(max(0.0, target), 300)
        except Exception as exc:  # noqa: BLE001
            self.log("scroll_to ERR %r" % exc)
            return False
        time.sleep(0.7)
        return True

    def tap_el(self, page, el, tag=""):
        self.ensure_visible(page, el)
        x, y = self.el_center(el)
        self.log("TAP %s (%.0f, %.0f)" % (tag, x, y))
        self.native.click_coordinate(int(x), int(y))
        time.sleep(0.7)

    def find_button(self, page, text):
        els = page.get_elements("button", max_timeout=3) or []
        for e in els:
            try:
                t = (e.inner_text or "").strip()
            except Exception:  # noqa: BLE001
                t = ""
            if t == text or text in t:
                return e
        raise RuntimeError("button not found: %s" % text)

    def find_input(self, page, selector):
        anchor = page.get_element(selector, max_timeout=3)
        a = anchor.offset
        s = anchor.size
        cands = []
        for tag in ("input", "textarea"):
            for i in page.get_elements(tag, max_timeout=2) or []:
                try:
                    o = i.offset
                except Exception:  # noqa: BLE001
                    continue
                if (a["left"] - 12 <= o["left"] <= a["left"] + s["width"] + 12
                        and a["top"] - 12 <= o["top"] <= a["top"] + s["height"] + 12):
                    cands.append(i)
        if cands:
            return cands[0]
        return anchor

    # ------------------------------------------------------------ 原生动作
    def swipe(self, x1, y1, x2, y2, dur=0.35):
        if self.is_android:
            self.native.at.device.swipe(int(x1), int(y1), int(x2), int(y2), 10)
        else:
            self.native.app.swipe(int(x1), int(y1), int(x2), int(y2), dur)
        time.sleep(0.3)

    def drag(self, x1, y1, x2, y2):
        if self.is_android:
            self.native.at.device.drag(int(x1), int(y1), int(x2), int(y2), steps=14,
                                       first_sleep=300, last_sleep=500)
        else:
            self.native.app.session.drag(int(x1), int(y1), int(x2), int(y2), 0.9)
        time.sleep(1.0)

    def press_back(self):
        if self.is_android:
            self.native.at.adb.press_back()
            time.sleep(1.0)

    def hide_keyboard(self):
        try:
            if self.is_android:
                self.native.fold_keybroad()
            else:
                try:
                    self.app.call_wx_method("hideKeyboard")
                except Exception:  # noqa: BLE001
                    self.native.hide_keyboard()
        except Exception as exc:  # noqa: BLE001
            self.log("hide_keyboard ERR %r" % exc)
        time.sleep(0.9)

    def dismiss_native(self):
        """原生弹层（分享面板 / 扫码页 / 选图页）没走完时，退回小程序。"""
        try:
            before = self.app.get_current_page().path
        except Exception:  # noqa: BLE001
            before = None
        try:
            if self.is_android:
                # 只按一次：原生整页（扫码 / 选图）按一次就回到小程序，再按会把页面退掉
                self.native.at.adb.press_back()
                time.sleep(1.0)
            else:
                for t in ("取消", "关闭", "关闭"):
                    if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                        self.native.text_click(t, iscontain=True)
                        break
        except Exception as exc:  # noqa: BLE001
            self.log("dismiss ERR %r" % exc)
        time.sleep(1.0)

    def shot(self, name, hq=True):
        """真机截图：框架 capture（一定进结果包，物理分辨率 JPEG），安卓再补一张高质量 JPEG。"""
        path = None
        try:
            path = self.capture(name)
            self.log("SHOT %s" % os.path.basename(str(path)))
        except Exception as exc:  # noqa: BLE001
            self.log("CAPTURE_ERR %s %r" % (name, exc))
        if self.is_android and hq:
            page_path = ""
            try:
                page_path = self.app._current_page.path
            except Exception:  # noqa: BLE001
                pass
            try:
                p2 = os.path.join(self.image_dir(), name + "-hq.jpg")
                self.native.screen_shot(p2, quality=95)
                if os.path.isfile(p2) and os.path.getsize(p2) > 10000:
                    self.add_screen(name + "-hq", p2, page_path, "page")
                    self.log("SHOT_HQ %s" % os.path.basename(p2))
                else:
                    self.log("SHOT_HQ_EMPTY %s" % os.path.basename(p2))
            except Exception as exc:  # noqa: BLE001
                self.log("SHOT_HQ_ERR %s %r" % (name, exc))
        return path

    # ------------------------------------------------------------ 原生控件树
    def native_nodes(self):
        """原生控件节点列表。云端与本地的接口返回类型不同（树 / 列表 / 属性），这里统一。"""
        out = []
        if self.is_android:
            try:
                tree = self.native.get_source_tree()
            except Exception as exc:  # noqa: BLE001
                self.log("get_source_tree ERR %r" % exc)
                return out
            if callable(tree):
                try:
                    tree = tree()
                except Exception:  # noqa: BLE001
                    pass
            items = list(tree) if isinstance(tree, (list, tuple)) else [tree]
            for item in items:
                if hasattr(item, "iter"):
                    try:
                        out.extend(list(item.iter()))
                        continue
                    except Exception:  # noqa: BLE001
                        pass
                if hasattr(item, "get_children"):
                    stack = [item]
                    while stack:
                        n = stack.pop()
                        out.append(n)
                        try:
                            stack.extend(n.get_children())
                        except Exception:  # noqa: BLE001
                            pass
                else:
                    out.append(item)
        else:
            try:
                nodes = self.native.current_nodes
            except Exception as exc:  # noqa: BLE001
                self.log("current_nodes ERR %r" % exc)
                return out
            if callable(nodes):
                try:
                    nodes = nodes()
                except Exception:  # noqa: BLE001
                    pass
            if isinstance(nodes, (list, tuple)):
                for item in nodes:
                    if isinstance(item, (list, tuple)):
                        out.extend(item)
                    else:
                        out.append(item)
        return out

    @staticmethod
    def node_info(node):
        """返回 (类型名, (x, y, w, h))；取不到返回 (None, None)。

        安卓 UiViewNode 用 g('class') / g('bounds') 或 lxml 的 attrib；
        iOS WDANode 的类型字段是 type，矩形是 rect 字典。
        """
        cls = None
        rect = None

        def from_bounds(b):
            mm = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", str(b).replace(" ", ""))
            if not mm:
                return None
            l, t, r, bb = [int(v) for v in mm.groups()]
            return (float(l), float(t), float(r - l), float(bb - t))

        g = getattr(node, "g", None)
        if callable(g):
            try:
                cls = g("class")
                rect = from_bounds(g("bounds"))
            except Exception:  # noqa: BLE001
                pass
        if rect is None:
            a = getattr(node, "attrib", None)
            if isinstance(a, dict):
                cls = cls or a.get("class")
                rect = from_bounds(a.get("bounds"))
        if rect is None:
            r = getattr(node, "rect", None)
            if r is not None:
                try:
                    rect = (float(r["x"]), float(r["y"]), float(r["width"]), float(r["height"]))
                except Exception:  # noqa: BLE001
                    try:
                        rect = (float(r.x), float(r.y), float(r.width), float(r.height))
                    except Exception:  # noqa: BLE001
                        rect = None
        if cls is None:
            cls = (getattr(node, "class_name", None) or getattr(node, "cls_name", None)
                   or getattr(node, "type", None))
        return cls, rect

    def pick_first_thumbnail(self, index=0):
        """在原生相册 / 选图页里点第 index 张缩略图（从上到下、从左到右数）。"""
        try:
            nodes = self.native_nodes()
            cands = []
            seen = []
            for n in nodes:
                cls, rect = self.node_info(n)
                if not cls or not rect:
                    continue
                x, y, w, h = self.norm_rect(rect)
                if w < 40 or h < 40:
                    continue
                if w > self.screen_w * 0.6:
                    continue  # 整屏容器不是缩略图
                if y > self.screen_h * 0.8:
                    continue  # 底部工具栏（预览 / 原图 / 完成）不是缩略图
                seen.append((str(cls)[:30], int(x), int(y), int(w), int(h)))
                cands.append((str(cls), x, y, w, h))
            best = None
            if self.is_android:
                # 只看图片 / 缩略图容器节点（文字、勾选框不算），把最大的那个宽度当作「网格缩略图」的尺寸，
                # 只在接近这个尺寸的节点里挑最靠上、最靠左的（顶栏的小图标尺寸明显更小，不会被误选）
                pool = [c for c in cands if c[2] >= 50
                        and ("Image" in c[0] or "RelativeLayout" in c[0] or "FrameLayout" in c[0])]
                if pool:
                    max_w = max(c[3] for c in pool)
                    grid = [c for c in pool if c[3] >= max_w * 0.8 and c[4] >= max_w * 0.8] or pool
                    grid.sort(key=lambda c: (c[2], c[1]))
                    # 同一张缩略图有嵌套节点，按中心点去重，index 才是「第几张图」
                    uniq = []
                    for c in grid:
                        key = (int(c[1] + c[3] / 2.0), int(c[2] + c[4] / 2.0))
                        if key not in [u[0] for u in uniq]:
                            uniq.append((key, c))
                    c = uniq[min(index, len(uniq) - 1)][1]
                    best = (c[1] + c[3] / 2.0, c[2] + c[4] / 2.0)
            else:
                imgs = [c for c in cands if c[0] in ("Image", "Cell", "Button", "Other") and c[2] >= 90]
                if imgs:
                    imgs.sort(key=lambda c: (c[2], c[1]))
                    c = imgs[min(index, len(imgs) - 1)]
                    best = (c[1] + c[3] / 2.0, c[2] + c[4] / 2.0)
            self.log("PICK nodes=%d candidates=%s" % (len(nodes), seen[:12]))
            if best:
                self.tap_screen(best[0], best[1])
                self.log("PICK click (%.0f, %.0f)" % best)
                return True
        except Exception as exc:  # noqa: BLE001
            self.log("pick_first_thumbnail ERR %r" % exc)
        return False

    # ------------------------------------------------------------ 逐项交互
    def do_keyboard(self, page, p):
        el = self.find_input(page, p["input"])
        self.tap_el(page, el, "input:%s" % p["slug"])
        ok = self.wait(lambda: (page.data.get("keyboardHeight") or 0) > 0, 6)
        self.log("KEYBOARD %s shown=%s height=%s max=%s"
                 % (p["slug"], ok, page.data.get("keyboardHeight"), page.data.get("keyboardMaxHeight")))
        time.sleep(0.6)
        self.shot("%s-%s-键盘-01" % (self.label, p["slug"]))
        if ok:
            self.hide_keyboard()
            self.wait(lambda: (page.data.get("keyboardHeight") or 0) == 0, 4)

    def do_pull_down(self, page, p):
        try:
            page.scroll_to(0, 200)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.6)
        x = self.win_w / 2.0
        a = self.to_screen(x, 70)
        b = self.to_screen(x, 70 + self.win_h * 0.45)
        self.drag(a[0], a[1], b[0], b[1])
        ok = self.wait(lambda: (page.data.get("refreshCount") or 0) > 0, 5)
        self.log("PULLDOWN %s ok=%s count=%s" % (p["slug"], ok, page.data.get("refreshCount")))

    def do_map(self, page, p):
        ok = self.wait(lambda: (page.data.get("mapUpdatedCount") or 0) > 0, 20)
        self.log("MAP load ok=%s count=%s" % (ok, page.data.get("mapUpdatedCount")))
        m = page.get_element("#res-map", max_timeout=3)
        self.ensure_visible(page, m)
        r = self.rect_of(m)
        w, h = r["width"], r["height"]
        self.capture("%s-map-before" % self.label)
        # 先点一下地图中心让它拿到焦点，再做真实拖动
        c = self.to_screen(r["left"] + w * 0.5, r["top"] + h * 0.5)
        self.native.click_coordinate(int(c[0]), int(c[1]))
        time.sleep(0.8)
        a = self.to_screen(r["left"] + w * 0.3, r["top"] + h * 0.55)
        b = self.to_screen(r["left"] + w * 0.7, r["top"] + h * 0.35)
        self.drag(a[0], a[1], b[0], b[1])
        self.capture("%s-map-after" % self.label)
        self.wait(lambda: (page.data.get("regionGestureCount") or 0) > 0, 5)
        zoom = "n/a"
        if not self.is_android:
            zoom = self.ios_map_gesture(page, {
                "left": r["left"], "top": r["top"] + self.webview_top(),
                "right": r["right"], "bottom": r["bottom"] + self.webview_top(),
            })
            self.wait(lambda: (page.data.get("regionGestureCount") or 0) > 0, 5)
        self.log("MAP gesture=%s update=%s zoom=%s"
                 % (page.data.get("regionGestureCount"), page.data.get("regionUpdateCount"), zoom))

    def ios_map_gesture(self, page, map_rect):
        """iOS 地图：控件树里没有地图节点，只能用坐标手势。

        依次尝试：地图矩形内的 2 秒慢拖；仍无视野变化就在右下区域双击（双击放大同样是真实手势）。
        """
        done = []
        cx = (map_rect["left"] + map_rect["right"]) / 2.0
        cy = (map_rect["top"] + map_rect["bottom"]) / 2.0
        w = map_rect["right"] - map_rect["left"]
        h = map_rect["bottom"] - map_rect["top"]
        sess = self.native.app.session

        def count():
            return int(page.data.get("regionGestureCount") or 0)

        before = count()
        try:
            sess.drag(int(cx - w * 0.25), int(cy + h * 0.1),
                      int(cx + w * 0.25), int(cy - h * 0.15), 2.0)
            time.sleep(1.5)
            done.append("drag-2s")
        except Exception as exc:  # noqa: BLE001
            self.log("map drag-2s ERR %r" % exc)
        if count() == before:
            try:
                sess.double_tap(int(cx + w * 0.28), int(cy + h * 0.22))
                time.sleep(1.5)
                done.append("double-tap")
            except Exception as exc:  # noqa: BLE001
                self.log("map double_tap ERR %r" % exc)
        self.log("MAP ios gestures=%s count %s -> %s" % (done, before, count()))
        return ",".join(done) if done else "no-gesture"
    def open_action_menu(self):
        """打开小程序右上角「···」更多菜单。"""
        if self.is_android:
            self.native.ui.action_menu.click()
        else:
            sess = self.native.app.session
            try:
                sess(class_name="Button", text="更多").click(timeout=10.0)
            except Exception:  # noqa: BLE001
                sess(class_name="Button", partial_text="更多").click(timeout=10.0)
        time.sleep(1.5)

    def dismiss_share_modal(self):
        """体验版在云端账号下会先弹提示「请确保对方已绑定成为该小程序的体验者」
        （安卓标题是「提示」，iOS 是「分享提示」），点「确定」后才是联系人选择页。"""
        for t in ("请确保对方已绑定", "分享提示"):
            try:
                if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                    self.native.text_click("确定", iscontain=True)
                    self.log("SHARE modal %r -> 确定" % t)
                    time.sleep(2.0)
                    return True
            except Exception as exc:  # noqa: BLE001
                self.log("share modal %s ERR %r" % (t, exc))
        return False

    def close_share_picker(self):
        for t in ("关闭", "取消"):
            try:
                if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                    self.native.text_click(t, iscontain=True)
                    time.sleep(1.5)
                    return True
            except Exception as exc:  # noqa: BLE001
                self.log("close picker %s ERR %r" % (t, exc))
        return False

    def back_to_foreground(self):
        """iOS：分享发送后会停在聊天页，连点左上角返回直到回到小程序（只在小程序不在前台时才点）。"""
        if self.is_android:
            return True
        # 导航栏返回按钮的纵向位置随状态栏高度变化（SE 20pt、刘海屏 47pt）
        y = float(self.info.get("statusBarHeight") or 20) + 22.0
        for i in range(4):
            try:
                if self.native._is_in_miniprogram(self.native._get_current_activity()):
                    self.log("FOREGROUND ok after %d taps" % i)
                    return True
            except Exception as exc:  # noqa: BLE001
                self.log("foreground check ERR %r" % exc)
            try:
                self.native.click_coordinate(32, int(y))
            except Exception as exc:  # noqa: BLE001
                self.log("back tap ERR %r" % exc)
            time.sleep(1.2)
        self.log("FOREGROUND failed (tapped y=%s)" % y)
        return False

    def pick_contact_and_send(self):
        """联系人选择页里选联系人并发送：没有最近聊天就先「创建聊天」，再搜云端预置联系人。"""
        name = FIRST_CONTACT if self.is_android else IOS_CONTACT
        notes = ["转发面板已打开"]
        self.capture("%s-转发面板" % self.label)
        # 平台风控：安卓会提示「由于小程序违规，分享功能暂时无法使用」
        try:
            if self.native.text_exists("分享功能暂时无法使用", iscontain=True, wait_seconds=1):
                self.log("SHARE blocked by platform: 分享功能暂时无法使用")
                notes.append("平台提示「由于小程序违规，分享功能暂时无法使用」")
                self._share_note = "；".join(notes)
                return False
        except Exception as exc:  # noqa: BLE001
            self.log("share blocked check ERR %r" % exc)
        picked = False
        if not self.is_android:
            # 先试「多选」：直接看通讯录列表里有没有联系人（云端 iOS 账号的「创建聊天」搜索常常无结果）
            try:
                if self.native.text_exists("多选", iscontain=True, wait_seconds=1):
                    self.native.text_click("多选", iscontain=True)
                    time.sleep(2.0)
                    self.capture("%s-联系人列表" % self.label)
                    sess = self.native.app.session
                    for idx in range(15):
                        try:
                            el = sess(class_name="Cell", index=idx)
                            if not el.exists:
                                break
                            label = str(getattr(el, "label", "") or getattr(el, "name", "") or "").strip()
                        except Exception:  # noqa: BLE001
                            break
                        if label and len(label) > 1 and not re.match(r"^[A-Z#]$", label):
                            sess(class_name="Cell", index=idx).click(timeout=10.0)
                            picked = True
                            notes.append("通讯录里选中「%s」" % label)
                            self.log("CONTACT from list: %s" % label)
                            break
                    if not picked:
                        notes.append("通讯录列表里没有联系人")
                        self.log("CONTACT list has no contact")
                        self.close_share_picker()
            except Exception as exc:  # noqa: BLE001
                self.log("contact list ERR %r" % exc)
        if not picked:
            # 云端账号没有最近聊天：先点「创建聊天」再搜联系人
            try:
                if self.native.text_exists("暂无最近聊天", iscontain=True, wait_seconds=1):
                    self.native.text_click("创建聊天", iscontain=True)
                    self.log("SHARE no recent chat -> 创建聊天")
                    time.sleep(2.0)
            except Exception as exc:  # noqa: BLE001
                self.log("create chat ERR %r" % exc)
            if self.is_android:
                try:
                    if self.native.text_exists("搜索", iscontain=True, wait_seconds=1):
                        self.native.text_click("搜索", iscontain=True)
                        time.sleep(1.0)
                        self.native.input_text(name)
                        time.sleep(1.5)
                    if self.native.text_exists(name, iscontain=True, wait_seconds=1):
                        self.native.text_click(name, iscontain=True)
                        picked = True
                except Exception as exc:  # noqa: BLE001
                    self.log("search contact ERR %r" % exc)
            else:
                try:
                    sess = self.native.app.session
                    field = None
                    for cls in ("TextField", "SearchField"):
                        try:
                            e = sess(class_name=cls)
                            if e.exists:
                                field = e
                                break
                        except Exception:  # noqa: BLE001
                            pass
                    if field is not None:
                        field.set_text(name)
                        time.sleep(1.5)
                        if self.native.text_exists("没有找到", iscontain=True, wait_seconds=1):
                            notes.append("搜索「%s」无结果" % name)
                        # 优先点结果行（Cell），其次点文字；云端 WDA 的 elements 返回字典，按下标重新查元素再点
                        for cls in ("Cell", "StaticText"):
                            try:
                                if sess(class_name=cls, partial_text=name).exists:
                                    sess(class_name=cls, partial_text=name, index=-1).click(timeout=10.0)
                                    picked = True
                                    break
                            except Exception as exc:  # noqa: BLE001
                                self.log("pick %s ERR %r" % (cls, exc))
                except Exception as exc:  # noqa: BLE001
                    self.log("search contact ERR %r" % exc)
        time.sleep(1.5)
        sent = False
        for t in ("发送", "确定", "完成"):
            try:
                if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                    self.native.text_click(t, iscontain=True)
                    sent = True
                    break
            except Exception as exc:  # noqa: BLE001
                self.log("send %s ERR %r" % (t, exc))
        self.log("CONTACT picked=%s sent=%s" % (picked, sent))
        if sent:
            notes.append("已点击发送")
        self._share_note = "；".join(notes)
        return sent

    def do_share(self, page, p):
        self._share_note = ""
        panel_opened = False
        btn = self.find_button(page, p["share"])
        self.tap_el(page, btn, "share:%s" % p["slug"])
        time.sleep(2.0)
        invoked = bool(page.data.get("shareInvoked"))
        self.log("SHARE %s button invoked=%s" % (p["slug"], invoked))
        if not invoked:
            # 页面内分享按钮没唤起转发面板：不退页面，直接走右上角更多菜单 → 转发给朋友
            try:
                self.open_action_menu()
                self.shot("%s-%s-分享菜单" % (self.label, p["slug"]))
                clicked = False
                for t in ("转发给朋友", "发送给朋友"):
                    try:
                        if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                            self.native.text_click(t, iscontain=True)
                            clicked = True
                            panel_opened = True
                            break
                    except Exception as exc:  # noqa: BLE001
                        self.log("share menu %s ERR %r" % (t, exc))
                self.log("SHARE %s menu clicked=%s" % (p["slug"], clicked))
                time.sleep(2.5)
            except Exception as exc:  # noqa: BLE001
                self.log("SHARE menu ERR %r" % exc)
        self.shot("%s-%s-分享-01" % (self.label, p["slug"]))
        self.dismiss_share_modal()
        mid = False
        try:
            mid = bool(page.data.get("shareInvoked"))
        except Exception as exc:  # noqa: BLE001
            self.log("SHARE mid read ERR %r" % exc)
        self.log("SHARE %s picker opened invoked=%s" % (p["slug"], mid))
        sent = False
        if mid:
            # 卡片已经生成（onShareAppMessage 已回调）：关掉选择页即可。
            # 真发出去会把小程序带到聊天页（iOS 上还会退到后台、自动化连接超时），而且安卓会被风控拦下。
            self.close_share_picker()
        else:
            sent = self.pick_contact_and_send()
            if not self.is_android:
                # 发送后停在聊天页：截一张聊天里的卡片作为证据，再回小程序
                self.capture("%s-%s-分享-发送后" % (self.label, p["slug"]))
                self.back_to_foreground()
        ok = False
        for _ in range(8):
            try:
                if bool(page.data.get("shareInvoked")):
                    ok = True
                    break
            except Exception as exc:  # noqa: BLE001
                self.log("SHARE read ERR %r" % exc)
            time.sleep(0.4)
        if not self.is_android and sent:
            try:
                ok = bool(page.data.get("shareInvoked"))
            except Exception as exc:  # noqa: BLE001
                self.log("SHARE read after return ERR %r" % exc)
        payload = None
        if ok:
            try:
                payload = page.data.get("sharePayload")
            except Exception as exc:  # noqa: BLE001
                self.log("SHARE payload read ERR %r" % exc)
        self.log("SHARE %s invoked=%s sent=%s payload=%s"
                 % (p["slug"], ok, sent, payload))
        # onShareAppMessage 已回调就算分享卡片生效；没发出去时只按一次返回键关掉可能开着的面板，
        # 不能连按（会把当前页面也退掉）
        if not sent:
            panel = False
            for t in ("选择聊天", "最近聊天", "创建聊天", "转发给朋友"):
                try:
                    if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                        panel = True
                        break
                except Exception:  # noqa: BLE001
                    pass
            if panel:
                try:
                    if self.is_android:
                        self.native.at.adb.press_back()
                    else:
                        for t in ("关闭", "取消"):
                            if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                                self.native.text_click(t, iscontain=True)
                                break
                except Exception as exc:  # noqa: BLE001
                    self.log("close panel ERR %r" % exc)
                time.sleep(1.5)
        if not ok and panel_opened:
            # 真实打开过转发面板并尝试转发，但 onShareAppMessage 没被框架回调：把这个观测事实记到页面上，
            # 由页面自检逻辑判 fail（不替它下结论）
            note = getattr(self, "_share_note", "") or "转发面板已打开"
            try:
                res = self.ev(
                    "function(){var ps=getCurrentPages();var pg=ps[ps.length-1];"
                    "if(!pg||!pg.markShareAttempt){return 'no-method'}"
                    "return JSON.stringify(pg.markShareAttempt(arguments[0]))}",
                    [{"attempted": True, "panelOpened": True, "contactFound": False,
                      "sent": bool(sent), "note": note}])
            except Exception as exc:  # noqa: BLE001
                res = "ERR %r" % exc
            self.log("SHARE %s markShareAttempt=%s note=%s" % (p["slug"], res, note))

    def tap_album_icon(self):
        """iOS 扫码页的相册入口：右下角图标按钮（没有文字），按节点位置点。"""
        try:
            best = None
            for n in self.native_nodes():
                cls, rect = self.node_info(n)
                if not cls or not rect:
                    continue
                x, y, w, h = self.norm_rect(rect)
                c = str(cls)
                if self.is_android:
                    # 安卓节点类名带包名（android.widget.ImageView 之类），按关键字匹配
                    if not ("Image" in c or "Button" in c):
                        continue
                elif c not in ("Button", "Image", "Other"):
                    continue
                if x < self.screen_w * 0.6 or y < self.screen_h * 0.7:
                    continue
                if not (30 <= w <= 160 and 30 <= h <= 160):
                    continue
                if best is None or (x + y) > (best[0] + best[1]):
                    best = (x, y, w, h)
            if best:
                cx, cy = best[0] + best[2] / 2.0, best[1] + best[3] / 2.0
                self.tap_screen(cx, cy)
                self.log("SCAN album icon click (%.0f, %.0f)" % (cx, cy))
                return True
        except Exception as exc:  # noqa: BLE001
            self.log("tap_album_icon ERR %r" % exc)
        return False

    def count_thumbnails(self):
        """当前原生界面里「像缩略图」的节点数，用来判断相册网格是否已经出来。"""
        c = 0
        try:
            for n in self.native_nodes():
                cls, rect = self.node_info(n)
                if not cls or not rect:
                    continue
                x, y, w, h = self.norm_rect(rect)
                if self.screen_w * 0.08 <= w <= self.screen_w * 0.6 and self.screen_w * 0.08 <= h <= self.screen_w * 0.6 and y >= 90:
                    c += 1
        except Exception:  # noqa: BLE001
            pass
        return c

    def do_scan(self, page, p):
        btn = self.find_button(page, p["save_qr"])
        self.tap_el(page, btn, "saveqr")
        time.sleep(1.5)
        try:
            self.native.allow_write_photos_album(True)
        except Exception as exc:  # noqa: BLE001
            self.log("allow album ERR %r" % exc)
        self.wait(lambda: bool(page.data.get("qrSavedText")), 8)
        self.log("SCAN qr_saved=%s" % page.data.get("qrSavedText"))
        btn = self.find_button(page, p["scan"])
        self.tap_el(page, btn, "scan")
        time.sleep(1.5)
        try:
            self.native.allow_camera(True)
        except Exception as exc:  # noqa: BLE001
            self.log("allow camera ERR %r" % exc)
        time.sleep(2.5)
        self.shot("%s-%s-扫码-01" % (self.label, p["slug"]))
        # 两个平台的扫码页相册入口都是右下角图标按钮（没有「相册」文字），按节点位置点
        opened = self.tap_album_icon()
        if opened:
            self.wait(lambda: self.count_thumbnails() >= 1, 6)
        picked = False
        ok = False
        for attempt in range(3):
            if attempt > 0:
                # 上一次没拿到扫码结果：重新点开扫码页的相册入口，换下一张缩略图
                if not self.tap_album_icon():
                    break
                self.wait(lambda: self.count_thumbnails() >= 1, 6)
            if self.pick_first_thumbnail(attempt):
                picked = True
            time.sleep(0.4)
            self.capture("%s-%s-扫码-02a" % (self.label, p["slug"]))
            for t in ("完成", "选择", "添加", "确定"):
                try:
                    if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                        self.native.text_click(t, iscontain=True)
                        self.log("SCAN confirm %r" % t)
                        break
                except Exception as exc:  # noqa: BLE001
                    self.log("scan confirm %s ERR %r" % (t, exc))
            time.sleep(2.0)
            self.capture("%s-%s-扫码-02" % (self.label, p["slug"]))
            ok = self.wait(lambda: page.data.get("scanRecord") is not None, 12)
            if ok:
                break
            # 没拿到结果：退回小程序，下一轮重新点扫码按钮再进相册
            self.dismiss_native()
            time.sleep(0.8)
            if attempt < 2:
                try:
                    btn = self.find_button(page, p["scan"])
                    self.tap_el(page, btn, "scan-retry")
                    time.sleep(2.5)
                except Exception as exc:  # noqa: BLE001
                    self.log("scan retry ERR %r" % exc)
                    break
        self.log("SCAN %s album_opened=%s picked=%s ok=%s record=%s"
                 % (p["slug"], opened, picked, ok, page.data.get("scanRecord")))
        if not ok:
            self.dismiss_native()

    def do_subscribe(self, page, p):
        btn = self.find_button(page, p["subscribe"])
        self.tap_el(page, btn, "subscribe")
        time.sleep(2.5)
        self.shot("%s-%s-订阅-01" % (self.label, p["slug"]))
        try:
            self.native.allow_send_subscribe_message(True)
        except Exception as exc:  # noqa: BLE001
            self.log("allow subscribe ERR %r" % exc)
        ok = self.wait(lambda: page.data.get("subscribeRecord") is not None, 10)
        self.log("SUBSCRIBE %s ok=%s record=%s" % (p["slug"], ok, page.data.get("subscribeRecord")))
        if not ok:
            self.dismiss_native()

    def do_upload(self, page, p):
        btn = self.find_button(page, p["save_sample"])
        self.tap_el(page, btn, "savesample")
        time.sleep(1.5)
        try:
            self.native.allow_write_photos_album(True)
        except Exception as exc:  # noqa: BLE001
            self.log("allow album ERR %r" % exc)
        self.wait(lambda: bool(page.data.get("sampleSavedText")), 8)
        self.log("UPLOAD sample_saved=%s" % page.data.get("sampleSavedText"))
        btn = self.find_button(page, p["upload"])
        self.tap_el(page, btn, "upload")
        time.sleep(2.5)
        self.shot("%s-%s-上传-01" % (self.label, p["slug"]))
        # chooseMedia 先弹动作面板：拍摄 / 从手机相册选择 / 取消
        for t in ("从手机相册选择", "从相册选择"):
            try:
                if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                    self.native.text_click(t, iscontain=True)
                    self.log("UPLOAD album entry %r" % t)
                    time.sleep(2.5)
                    break
            except Exception as exc:  # noqa: BLE001
                self.log("album entry %s ERR %r" % (t, exc))
        time.sleep(3.0)  # 等相册网格加载完再读控件树
        self.wait(lambda: self.count_thumbnails() >= 1, 6)
        picked = self.pick_first_thumbnail()
        time.sleep(1.5)
        self.capture("%s-%s-上传-02" % (self.label, p["slug"]))
        for t in ("完成", "发送", "确定", "选择", "添加"):
            try:
                if self.native.text_exists(t, iscontain=True, wait_seconds=1):
                    self.native.text_click(t, iscontain=True)
                    break
            except Exception as exc:  # noqa: BLE001
                self.log("text_click %s ERR %r" % (t, exc))
        ok = self.wait(lambda: page.data.get("uploadRecord") is not None, 15)
        self.log("UPLOAD %s picked=%s ok=%s record=%s"
                 % (p["slug"], picked, ok, page.data.get("uploadRecord")))
        if not ok:
            self.dismiss_native()

    def do_fluency(self, page, p):
        btn = self.find_button(page, "重新测一次帧率")
        self.tap_el(page, btn, "fps")
        remote = None
        if self.is_android:
            try:
                remote = self.native.at.adb.screen_record(
                    "%s-%s-fps.mp4" % (self.label, p["slug"]), 12, sync=False)
            except Exception as exc:  # noqa: BLE001
                self.log("screen_record ERR %r" % exc)
        cx = self.win_w / 2.0
        a = self.to_screen(cx, self.win_h * 0.75)
        b = self.to_screen(cx, self.win_h * 0.3)
        t0 = time.time()
        while time.time() - t0 < 11.5:
            if page.data.get("fluencyRecord"):
                break
            self.swipe(a[0], a[1], b[0], b[1], 0.3)
            time.sleep(0.15)
        self.shot("%s-%s-性能" % (self.label, p["slug"]))
        if remote:
            time.sleep(2.0)
            try:
                local = os.path.join(self.image_dir(), "%s-%s-录屏.mp4" % (self.label, p["slug"]))
                self.native.at.adb.pull(remote, local)
                self.log("RECORD pulled %s" % os.path.basename(local))
            except Exception as exc:  # noqa: BLE001
                self.log("pull ERR %r" % exc)
        ok = self.wait(lambda: page.data.get("fluencyRecord") is not None, 8)
        self.log("FLUENCY %s ok=%s record=%s" % (p["slug"], ok, page.data.get("fluencyRecord")))

    def find_strip(self, page):
        """横向手势测试条在页面最底部；先按选择器找，找不到就滚到底再找。"""
        for sel in (".gesture-strip", ".gesture-box .gesture-strip"):
            try:
                els = page.get_elements(sel, max_timeout=3) or []
            except Exception:  # noqa: BLE001
                els = []
            for e in els:
                try:
                    if float(e.size["width"]) > 100:
                        return e
                except Exception:  # noqa: BLE001
                    continue
        try:
            page.scroll_to(page.scroll_height, 300)
            time.sleep(0.6)
        except Exception:  # noqa: BLE001
            pass
        return page.get_element(".gesture-strip", max_timeout=5)

    def do_gesture_strip(self, page, p):
        try:
            kb = float(page.data.get("keyboardHeight") or 0)
            if kb > 0:
                self.hide_keyboard()
                kb = float(page.data.get("keyboardHeight") or 0)
            strip = self.find_strip(page)
            # 底部有固定的机型留痕栏，手势条要离底边远一点，否则滑动会落在留痕栏上
            self.ensure_visible(page, strip, bottom_margin=110 + kb)
            ok = False
            r = self.rect_of(strip)
            # 偶发滑不动（页面还在回弹 / 起点落在别的元素上）：换起点、方向、时长各试一次
            for f0, f1, dur in ((0.85, 0.15, 0.4), (0.15, 0.85, 0.9), (0.70, 0.30, 0.6)):
                r = self.rect_of(strip)
                y = r["top"] + r["height"] / 2.0
                a = self.to_screen(r["left"] + r["width"] * f0, y)
                b = self.to_screen(r["left"] + r["width"] * f1, y)
                self.swipe(a[0], a[1], b[0], b[1], dur)
                ok = self.wait(lambda: (page.data.get("gestureScrollCount") or 0) > 0, 4)
                if ok:
                    break
                time.sleep(0.8)
            if not ok:
                self.capture("%s-%s-手势条" % (self.label, p["slug"]))
                self.log("GESTURE rect=%s kb=%s"
                         % ({k: round(v) for k, v in r.items()}, kb))
            self.log("GESTURE %s ok=%s count=%s"
                     % (p["slug"], ok, page.data.get("gestureScrollCount")))
        except Exception as exc:  # noqa: BLE001
            self.log("GESTURE ERR %s %r" % (p["slug"], exc))

    def do_selfcheck(self, page, p):
        btn = self.find_button(page, "兼容自检")
        self.tap_el(page, btn, "selfcheck")
        ok = self.wait(
            lambda: len(page.data.get("checkRows") or []) >= 13 and not page.data.get("checking"), 30)
        rows = page.data.get("checkRows") or []
        summary = {r.get("key"): r.get("result") for r in rows}
        # 选择器查询偶发超时会让 safe_area（以及放大轮的 font_scale）变成 pending：隔一会儿再点一次自检
        query_pending = summary.get("safe_area") == "pending" or (
            getattr(self, "font_pass_mode", False) and summary.get("font_scale") == "pending")
        if query_pending:
            self.log("SELFCHECK %s retry (selector query timed out)" % p["slug"])
            time.sleep(1.5)
            btn = self.find_button(page, "兼容自检")
            self.tap_el(page, btn, "selfcheck-retry")
            ok = self.wait(
                lambda: len(page.data.get("checkRows") or []) >= 13 and not page.data.get("checking"), 30)
            rows = page.data.get("checkRows") or []
            summary = {r.get("key"): r.get("result") for r in rows}
        self.log("SELFCHECK %s ok=%s %s" % (p["slug"], ok, json.dumps(summary, ensure_ascii=False)))
        return ok

    def save_page(self, page, p):
        """脚本侧保存本页自检结果（云端重启会清小程序存储，不能只靠小程序自己攒）。"""
        res = page.data.get("__checks") or {}
        checks = res.get("checks") if isinstance(res, dict) else None
        if checks:
            if p.get("fluency") and not self.low_end:
                checks["fluency"] = {
                    "result": "na",
                    "detail": "本机不是低配机，按工单不做流畅度采样（低配机的首页与活动瀑布流各采样 10 秒并录屏）",
                    "fps": 0, "frames": 0, "sample_ms": 0, "dropped_frames": 0,
                    "method": "", "proxy": False, "error": "",
                }
            self.saved[p["slug"]] = json.loads(json.dumps(checks))

    # ------------------------------------------------------------ 导航 / 返回键
    def goto(self, p):
        if p.get("tab"):
            self.app.switch_tab(p["path"])
        else:
            cur = self.app.get_current_page().path
            if cur != "/pages/home/index":
                self.app.switch_tab("/pages/home/index")
                time.sleep(0.8)
            self.app.navigate_to(p["path"])
        time.sleep(1.2)
        return self.app.get_current_page()

    def do_back(self, p):
        """安卓非 tabBar 页：真实按下系统返回键，再按真实事件重新判定该页的返回键项。"""
        self.ev("function(){return getApp().resetRecords()}")
        self.press_back()
        ok = self.wait(lambda: self.app.get_current_page().path == "/pages/home/index", 6)
        res = self.ev("function(){return getApp().refreshBackCheck(arguments[0])}", [p["slug"]])
        if res:
            try:
                self.saved.setdefault(p["slug"], {})["back_behavior"] = json.loads(res)
            except Exception as exc:  # noqa: BLE001
                self.log("back parse ERR %r" % exc)
        self.log("BACK %s returned_home=%s result=%s" % (p["slug"], ok, res))

    def leave_page(self, p):
        """iOS 没有系统返回键：非 tabBar 页用框架 navigateBack 回到首页。"""
        try:
            self.app.navigate_back()
        except Exception as exc:  # noqa: BLE001
            self.log("navigate_back ERR %r" % exc)
        time.sleep(1.0)
        self.ev("function(){return getApp().resetRecords()}")

    def recover(self):
        try:
            self.native.back_to_miniprogram()
        except Exception:  # noqa: BLE001
            pass
        try:
            if self.app.get_current_page().path != "/pages/home/index":
                self.app.switch_tab("/pages/home/index")
                time.sleep(1.0)
            self.ev("function(){return getApp().resetRecords()}")
        except Exception as exc:  # noqa: BLE001
            self.log("recover ERR %r" % exc)

    # ------------------------------------------------------------ 字体缩放（安卓）
    def find_seekbar(self):
        try:
            for node in self.native_nodes():
                cls, rect = self.node_info(node)
                if not cls or not rect:
                    continue
                if "SeekBar" in str(cls) or "ProgressBar" in str(cls) or "Slider" in str(cls):
                    x, y, w, h = rect
                    if w > 100:
                        return [x, y, x + w, y + h]
        except Exception as exc:  # noqa: BLE001
            self.log("find_seekbar ERR %r" % exc)
        return None

    @staticmethod
    def node_text(node):
        g = getattr(node, "g", None)
        if callable(g):
            try:
                return str(g("text") or "")
            except Exception:  # noqa: BLE001
                return ""
        a = getattr(node, "attrib", None)
        if isinstance(a, dict):
            return str(a.get("text") or "")
        return str(getattr(node, "label", "") or getattr(node, "name", "") or "")

    def find_standard_tick(self, pos):
        """恢复标准字号用：找「标准」文字，取它正下方在滑块上的位置。

        不同机型 / 微信版本滑块的几何不一样，按固定比例点容易偏一格；找不到就退回固定比例。
        """
        l, t, r, b = pos
        try:
            for n in self.native_nodes():
                cls, rect = self.node_info(n)
                if not cls or not rect:
                    continue
                if self.node_text(n).strip() != "标准":
                    continue
                x, y, w, h = rect  # 原生坐标
                if w <= 0 or w > (r - l):
                    continue
                cx = x + w / 2.0
                if cx < l - 10 or cx > r + 10:
                    continue
                return (int(cx), int((t + b) / 2.0))
        except Exception as exc:  # noqa: BLE001
            self.log("find_standard_tick ERR %r" % exc)
        return None

    def set_wechat_font(self, enlarge, frac=None):
        self.log("FONT change start enlarge=%s" % enlarge)
        try:
            self.native.start_wechat()
        except Exception as exc:  # noqa: BLE001
            self.log("start_wechat ERR %r" % exc)
        time.sleep(3.0)
        # 微信 8.0.74 的路径是「我 → 设置 → 界面与显示 → 字体大小」；旧版是「设置 → 通用 → 字体大小」。
        steps = (("我",), ("设置",), ("界面与显示", "通用"), ("字体大小",))
        for step, names in enumerate(steps):
            done = False
            for attempt in range(4):
                for t in names:
                    try:
                        # 「我」用完全匹配（底部页签），其余用包含匹配（列表项文字可能带前后缀）
                        exact = (t == "我")
                        if self.native.text_exists(t, iscontain=not exact, wait_seconds=2):
                            self.native.text_click(t, iscontain=not exact)
                            self.log("FONT nav step %d clicked %r" % (step, t))
                            done = True
                            break
                    except Exception as exc:  # noqa: BLE001
                        self.log("font nav %s ERR %r" % (t, exc))
                if done:
                    break
                # 列表项可能在屏幕下方：向上滑一屏再找
                try:
                    if self.is_android:
                        w, h = self.native.at.device.device_size()
                        self.native.at.device.swipe(int(w / 2), int(h * 0.7), int(w / 2), int(h * 0.35), 12)
                except Exception as exc:  # noqa: BLE001
                    self.log("font scroll ERR %r" % exc)
                time.sleep(1.0)
            if not done:
                self.log("FONT nav failed at step %d %s" % (step, names))
                self.capture("font-fail-%d" % step)
                return False
            time.sleep(1.5)
            self.capture("font-step-%d" % step)
        pos = self.find_seekbar()
        if not pos:
            self.log("FONT seekbar not found")
            self.capture("font-fail-seekbar")
            return False
        l, t, r, b = pos
        # 滑块共 8 个刻度，滑块中心从 l+pad 走到 r-pad（pad≈滑块半径）；「标准」是第 2 个刻度
        std = None if (enlarge or frac is not None) else self.find_standard_tick(pos)
        if std:
            self.native.click_coordinate(std[0], std[1])
            self.log("FONT restore via 标准 label at x=%s" % std[0])
        else:
            if frac is None:
                frac = 0.97 if enlarge else 0.165
            self.native.click_coordinate(int(l + (r - l) * frac), int((t + b) / 2))
        time.sleep(1.5)
        self.capture("font-slider-%s" % ("enlarge" if enlarge else "restore"))
        # 拖滑块只是预览，必须点右上角「完成」才会保存
        try:
            if self.native.text_exists("完成", iscontain=True, wait_seconds=2):
                self.native.text_click("完成", iscontain=True)
                self.log("FONT saved (完成)")
                time.sleep(1.5)
                self.capture("font-saved-%s" % ("enlarge" if enlarge else "restore"))
                # 微信会弹「需要重启微信才能使新的字体大小生效」：点「确定」让它自己重启
                try:
                    if self.native.text_exists("需要重启微信", iscontain=True, wait_seconds=2):
                        self.native.text_click("确定", iscontain=True)
                        self.log("FONT restart dialog -> 确定")
                        time.sleep(15.0)
                except Exception as exc:  # noqa: BLE001
                    self.log("FONT restart dialog ERR %r" % exc)
            else:
                self.log("FONT 完成 button not found")
        except Exception as exc:  # noqa: BLE001
            self.log("FONT 完成 ERR %r" % exc)
        try:
            self.native.to_main_ui()
        except Exception as exc:  # noqa: BLE001
            self.log("to_main_ui ERR %r" % exc)
        return True

    def font_pass(self):
        self.font_pass_mode = True
        info = self.mini.get_system_info() or {}
        base = {"fontSizeSetting": info.get("fontSizeSetting"),
                "fontSizeScaleFactor": info.get("fontSizeScaleFactor")}
        self.log("FONT baseline %s" % json.dumps(base))
        ok = self.set_wechat_font(True)
        self.log("FONT enlarge ok=%s" % ok)
        self.safe_relaunch()
        info = self.mini.get_system_info() or {}
        self.log("FONT after enlarge fontSizeSetting=%s factor=%s"
                 % (info.get("fontSizeSetting"), info.get("fontSizeScaleFactor")))
        if ok and info.get("fontSizeSetting") == base.get("fontSizeSetting"):
            # 字号没变：可能微信进程缓存了字体设置，重启微信后再拉起小程序
            self.log("FONT unchanged -> restart wechat")
            try:
                self.native.at.adb.run_shell("am force-stop com.tencent.mm")
                time.sleep(3.0)
                self.native.start_wechat()
                time.sleep(10.0)
            except Exception as exc:  # noqa: BLE001
                self.log("wechat restart ERR %r" % exc)
            try:
                self.safe_relaunch()
            except Exception as exc:  # noqa: BLE001
                self.log("relaunch after restart ERR %r" % exc)
                self.relaunch_miniprogram()
                time.sleep(3.0)
                self.apply_compat()
            info = self.mini.get_system_info() or {}
            self.log("FONT after wechat restart fontSizeSetting=%s factor=%s"
                     % (info.get("fontSizeSetting"), info.get("fontSizeScaleFactor")))
        # 重启后本地存储被清空：把标准字号那一轮真实读到的基线回填回去
        self.ev("function(){return getApp().setFontBaseline(arguments[0])}", [base])
        self.apply_compat({"fontPassOnly": True, "fluencySampleMs": 1000})
        for p in PAGES:
            try:
                page = self.goto(p)
                # 放大轮只需要 font_scale：手势条与截图都跳过，省时间（标准轮已经做过）
                self.do_selfcheck(page, p)
                res = page.data.get("__checks") or {}
                cell = (res.get("checks") or {}).get("font_scale") if isinstance(res, dict) else None
                if cell:
                    self.font[p["slug"]] = json.loads(json.dumps(cell))
            except Exception as exc:  # noqa: BLE001
                self.log("FONTPAGE_ERR %s %r" % (p["slug"], exc))
                self.recover()

    def restore_font(self):
        """导出之后再把微信字号拨回标准并重启微信生效。

        只影响这台云真机后续使用，不影响已导出的数据；放在导出之后，被时长上限掐断也不丢数据。
        """
        for attempt, frac in enumerate((None, 0.165, 0.18, 0.15)):
            try:
                restored = self.set_wechat_font(False, frac=frac)
            except Exception as exc:  # noqa: BLE001
                self.log("FONT restore ERR %r" % exc)
                return
            self.log("FONT restore ok=%s frac=%s attempt=%d" % (restored, frac, attempt))
            if restored:
                try:
                    self.safe_relaunch()
                    info = self.mini.get_system_info() or {}
                    self.log("FONT after restore fontSizeSetting=%s factor=%s"
                             % (info.get("fontSizeSetting"), info.get("fontSizeScaleFactor")))
                except Exception as exc:  # noqa: BLE001
                    self.log("FONT restore relaunch ERR %r" % exc)
                return

    # ------------------------------------------------------------ 导出
    def export(self):
        # 先在当前这次启动里跑一页自检，让导出 JSON 的 device 块来自当前真机状态
        try:
            page = self.goto(PAGES[0])
            self.do_selfcheck(page, PAGES[0])
        except Exception as exc:  # noqa: BLE001
            self.log("EXPORT prep ERR %r" % exc)
        s = self.ev("function(){return getApp().exportJson()}")
        if not s:
            self.log("EXPORT empty")
            return
        data = json.loads(s)
        for page in data.get("pages") or []:
            slug = page.get("slug")
            if slug in self.saved:
                page["checks"] = self.saved[slug]
            if slug in self.font:
                page.setdefault("checks", {})["font_scale"] = self.font[slug]
        if self.font:
            first = next(iter(self.font.values()))
            data["font_scale_pass"] = {
                "baseline_font_size": first.get("baseline_font_size"),
                "baseline_scale_factor": first.get("baseline_scale_factor"),
                "enlarged_font_size": first.get("font_size"),
                "enlarged_scale_factor": first.get("scale_factor"),
                "pages": len(self.font),
            }
        merged = json.dumps(data, ensure_ascii=False)
        n = 3000
        chunks = [merged[i:i + n] for i in range(0, len(merged), n)]
        for i, c in enumerate(chunks):
            self.logger.info("EXPORT[%d/%d] %s" % (i, len(chunks), c))
        self.log("EXPORT done len=%d chunks=%d saved=%d font=%d"
                 % (len(merged), len(chunks), len(self.saved), len(self.font)))

    def read_rom(self):
        props = ["ro.build.display.id", "ro.build.version.incremental", "ro.miui.ui.version.name",
                 "ro.build.version.opporom", "ro.build.version.emui", "ro.vivo.os.version",
                 "ro.build.version.oneui", "ro.build.version.magic"]
        vals = []
        for prop in props:
            try:
                v = (self.native.at.adb.run_shell("getprop " + prop) or "").strip()
                if v and v not in vals:
                    vals.append(v)
            except Exception as exc:  # noqa: BLE001
                self.log("getprop %s ERR %r" % (prop, exc))
        return " / ".join(vals)

    # ------------------------------------------------------------ 主流程
    def test_collect(self):
        t_start = time.time()
        self.saved = {}
        self.font = {}
        self.font_pass_mode = False
        info = self.mini.get_system_info() or {}
        self.info = info
        self.platform = (info.get("platform") or "").lower()
        self.is_android = self.platform == "android"
        self.dpr = float(info.get("pixelRatio") or 3)
        self.win_w = float(info.get("windowWidth") or 0)
        self.win_h = float(info.get("windowHeight") or 0)
        self.screen_w = float(info.get("screenWidth") or self.win_w)
        self.screen_h = float(info.get("screenHeight") or self.win_h)
        self.model = info.get("model") or ""
        self.brand = info.get("brand") or ""
        self.label = derive_label(self.model, self.brand, self.platform)
        self.order_id = 3223 if self.is_android else 3225
        self.log("DEVICE platform=%s model=%s brand=%s system=%s wechat=%s sdk=%s dpr=%s win=%sx%s label=%s order=%s"
                 % (self.platform, self.model, self.brand, info.get("system"), info.get("version"),
                    info.get("SDKVersion"), self.dpr, self.win_w, self.win_h, self.label, self.order_id))
        rom = self.read_rom() if self.is_android else ""
        self.log("ROM %r" % rom)
        self.cfg = {"orderId": self.order_id, "deviceLabel": self.label, "rom": rom,
                    "fluencySampleMs": 10000, "fontPassOnly": False}
        # 机型名大小写不敏感：系统给的 model 是大写（如 SM-A045M），名单里是小写
        self.low_end = self.is_android and any(k in (self.model or "").lower() for k in LOW_END_MODELS)
        self.log("LOW_END %s" % self.low_end)
        self.ev("function(){return getApp().clearCompat()}")
        self.apply_compat()
        self.image_dir()

        for p in PAGES:
            try:
                page = self.goto(p)
                self.log("PAGE %s path=%s" % (p["slug"], page.path))
                if p.get("input"):
                    self.do_keyboard(page, p)
                if p.get("pull"):
                    self.do_pull_down(page, p)
                if p.get("map"):
                    self.do_map(page, p)
                if p.get("share"):
                    self.do_share(page, p)
                if p.get("scan"):
                    # iOS 矩阵没有扫码列（只有安全区 / 键盘 / 下拉 / 地图 / 分享），只在安卓跑
                    if self.is_android:
                        self.do_scan(page, p)
                if p.get("subscribe"):
                    self.do_subscribe(page, p)
                if p.get("upload"):
                    # iOS 矩阵没有上传列（只有安全区 / 键盘 / 下拉 / 地图 / 分享），只在安卓跑
                    if self.is_android:
                        self.do_upload(page, p)
                if p.get("fluency"):
                    if self.low_end:
                        self.do_fluency(page, p)
                self.do_gesture_strip(page, p)
                self.do_selfcheck(page, p)
                self.save_page(page, p)
                time.sleep(0.8)  # 等「自检完成」的 toast 消失，整页截图才干净
                self.shot("%s-%s-整页" % (self.label, p["slug"]))
                if not p.get("tab"):
                    if self.is_android:
                        self.do_back(p)
                    else:
                        self.leave_page(p)
            except Exception as exc:  # noqa: BLE001
                self.log("PAGE_ERR %s %r" % (p["slug"], exc))
                self.recover()

        if self.is_android:
            try:
                self.font_pass()
            except Exception as exc:  # noqa: BLE001
                self.log("FONTPASS_ERR %r" % exc)

        self.export()
        if self.is_android:
            try:
                self.restore_font()
            except Exception as exc:  # noqa: BLE001
                self.log("FONT_RESTORE_ERR %r" % exc)
        self.log("DONE elapsed=%.0fs" % (time.time() - t_start))
