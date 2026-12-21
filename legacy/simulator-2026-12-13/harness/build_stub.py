#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 harness/stub_mini_app —— 仅用于打通 harness 的临时桩工程（12 页，安卓七类检查）。

桩工程不是交付的被测对象：真实被测工程在 fixtures/mini_app（由 S3-MINI 工单产出）。
桩页面实现的接口约定（真实工程需同样实现，见 README「对接点」）：
  - 每页 Page() 上有 runChecks()，返回 {page, route, checks:{<key>:{result,phenomenon,steps,expected,actual,severity,detail}}}
  - 每页 onShow 调用 runChecks() 并把结果写入 getApp().globalData.__compatChecks[route]
  - 可选 prepareForCheck(checkKey)：进入该检查项的问题态，供 harness 截「问题」图
  - 每页 onShareAppMessage() 返回 {title, path, imageUrl}
本桩的七类检查在开发者工具模拟器内均无法验证，全部如实返回 n/a + 原因（不猜通过）。
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "harness" / "config.json").read_text(encoding="utf-8"))
OUT = ROOT / CFG["stub_app_root"]

APP_JSON = {
    "pages": [p["route"] for p in CFG["pages"]],
    "window": {
        "navigationBarTitleText": "兼容检查桩",
        "navigationBarBackgroundColor": "#ffffff",
        "navigationBarTextStyle": "black",
        "backgroundTextStyle": "dark",
        "enablePullDownRefresh": True,
    },
    "style": "v2",
    "sitemapLocation": "sitemap.json",
}

PROJECT_CONFIG = {
    "appid": "touristappid",
    "projectname": "compat-stub-%s" % CFG["order_id"],
    "compileType": "miniprogram",
    "libVersion": "3.18.1",
    "setting": {"urlCheck": False, "es6": True, "enhance": True, "postcss": True, "minified": False},
    "condition": {},
}

APP_JS = """App({
  globalData: {
    __compatChecks: {},
    subscribeTmplId: 'TEST_TMPL_ID_PENDING_CONFIRM'
  }
});
"""

APP_WXSS = """page { background: #f5f6f8; font-family: -apple-system, sans-serif; }
"""

COMPAT_JS = r"""// 桩页面自检工具（安卓七类）。
// 模拟器无法验证的检查项一律返回 n/a 并写明原因，不猜、不填通过。
function info() {
  try {
    if (wx.getWindowInfo) return wx.getWindowInfo();
  } catch (e) {}
  return wx.getSystemInfoSync();
}

function na(reason) {
  return { result: 'n/a', detail: reason, phenomenon: '', steps: [], expected: '', actual: '', severity: '' };
}

function fontScale(meta) {
  var s = info();
  var f = s.fontSizeScaleFactor;
  if (typeof f !== 'number') return na('模拟器未返回 fontSizeScaleFactor，无法判定');
  return na('系统字体缩放需在真机「设置 → 显示 → 字体大小」逐档调整后人工核对布局；'
    + '当前模拟器 fontSizeScaleFactor=' + f + '（仅作记录，不作判定）');
}

function gestureConflict(meta) {
  return na('全面屏手势冲突需真机开启系统全面屏手势后滑动验证，模拟器无系统手势层');
}

function backBehavior(meta) {
  return na('返回键行为需真机物理/虚拟返回键验证（不同 ROM 语义不同），模拟器无返回键');
}

function mapLoad(meta) {
  if (!meta.hasMap) return na('该页无 map 组件，地图加载不适用');
  return na('地图瓦片加载依赖真机网络与定位授权，模拟器无法判定加载成功与耗时');
}

function imageUpload(meta) {
  if (!meta.hasUpload) return na('该页无图片上传入口，图片上传与压缩不适用');
  return na('图片上传与压缩需真机相册选图并观察压缩后体积，模拟器无法验证');
}

function scanCheckin(meta) {
  if (!meta.hasScan) return na('该页无扫码签到入口，扫码签到不适用');
  return na('模拟器无相机，wx.scanCode 无法调用；扫码签到需真机验证');
}

function subscribeMsg(meta) {
  if (!meta.hasSubscribe) return na('该页无订阅消息入口，订阅消息授权弹窗不适用');
  var app = getApp();
  var tmpl = app && app.globalData && app.globalData.subscribeTmplId;
  return na('测试号无订阅消息模板（当前 tmplId=' + tmpl + '，待确认），'
    + 'wx.requestSubscribeMessage 在模拟器无法验证授权弹窗');
}

function run(meta, shareFn) {
  var checks = {
    font_scale: fontScale(meta),
    gesture_conflict: gestureConflict(meta),
    back_behavior: backBehavior(meta),
    map_load: mapLoad(meta),
    image_upload: imageUpload(meta),
    scan_checkin: scanCheckin(meta),
    subscribe_msg: subscribeMsg(meta)
  };
  return { page: meta.page, route: meta.route, slug: meta.slug, checks: checks };
}

function cache(route, result) {
  var app = getApp();
  if (!app || !app.globalData) return;
  app.globalData.__compatChecks = app.globalData.__compatChecks || {};
  app.globalData.__compatChecks[route] = result;
  app.globalData.__compatChecks.__last__ = result;
}

module.exports = { run: run, cache: cache, info: info };
"""

PAGE_WXML = """<view class="page" data-page="{{slug}}">
  <view class="hd">{{page}}</view>
  <view class="tip">兼容检查桩页面 · 全部为虚构测试数据</view>
  <block wx:if="{{hasInput}}">
    <input class="ipt" placeholder="测试输入框（虚构数据）" />
  </block>
  <block wx:if="{{hasMap}}">
    <map class="map" latitude="31.2304" longitude="121.4737" scale="14"></map>
  </block>
  <view class="btns">
    <button wx:if="{{hasScan}}" size="mini" bindtap="onScan">扫码签到</button>
    <button wx:if="{{hasUpload}}" size="mini" bindtap="onUpload">上传图片</button>
    <button wx:if="{{hasSubscribe}}" size="mini" bindtap="onSubscribe">订阅消息</button>
  </view>
  <view class="list">
    <view class="item" wx:for="{{items}}" wx:key="*this">{{item}}</view>
  </view>
  <view class="bar">底部固定栏</view>
  <view class="focus" wx:if="{{focusCheck}}">问题态：{{focusCheck}}</view>
</view>
"""

PAGE_WXSS = """.page { padding: 24rpx; padding-bottom: 0; }
.hd { font-size: 40rpx; font-weight: 600; margin-bottom: 12rpx; }
.tip { font-size: 24rpx; color: #888; margin-bottom: 24rpx; }
.ipt { border: 1px solid #dcdcdc; border-radius: 8rpx; padding: 16rpx; background: #fff; margin-bottom: 24rpx; }
.map { width: 100%; height: 300rpx; margin-bottom: 24rpx; }
.btns { display: flex; gap: 16rpx; flex-wrap: wrap; margin-bottom: 24rpx; }
.item { background: #fff; padding: 24rpx; margin-bottom: 16rpx; border-radius: 8rpx; font-size: 28rpx; }
.bar { position: fixed; left: 0; right: 0; bottom: 0; height: 98rpx; line-height: 98rpx; text-align: center;
  background: #ffffff; border-top: 1px solid #e5e5e5; font-size: 26rpx; }
.focus { margin-top: 24rpx; padding: 16rpx; background: #fff1f0; color: #cf1322; font-size: 26rpx; border-radius: 8rpx; }
"""

PAGE_JS = """var compat = require('../../utils/compat.js');

Page({
  data: {
    page: '__PAGE__',
    slug: '__SLUG__',
    route: '__ROUTE__',
    hasInput: __HAS_INPUT__,
    hasMap: __HAS_MAP__,
    hasScan: __HAS_SCAN__,
    hasUpload: __HAS_UPLOAD__,
    hasSubscribe: __HAS_SUBSCRIBE__,
    focusCheck: '',
    items: ['虚构条目 A', '虚构条目 B', '虚构条目 C', '虚构条目 D', '虚构条目 E'],
    checks: null
  },
  onShow: function () {
    this.runChecks();
  },
  onPullDownRefresh: function () {
    this.runChecks();
    wx.stopPullDownRefresh();
  },
  onShareAppMessage: function () {
    return {
      title: '__PAGE__ · 会员端（虚构测试数据）',
      path: '/__ROUTE__',
      imageUrl: '/static/share-__SLUG__.png'
    };
  },
  onScan: function () {
    wx.scanCode({ success: function () {}, fail: function () {} });
  },
  onUpload: function () {
    wx.chooseMedia({ count: 1, mediaType: ['image'], success: function () {}, fail: function () {} });
  },
  onSubscribe: function () {
    var app = getApp();
    wx.requestSubscribeMessage({
      tmplIds: [app.globalData.subscribeTmplId],
      success: function () {},
      fail: function () {}
    });
  },
  runChecks: function () {
    var r = compat.run(this.data, this.onShareAppMessage.bind(this));
    this.setData({ checks: r.checks });
    compat.cache(this.data.route, r);
    return r;
  },
  prepareForCheck: function (key) {
    this.setData({ focusCheck: key });
    return key;
  }
});
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "utils").mkdir(exist_ok=True)
    (OUT / "app.json").write_text(json.dumps(APP_JSON, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "project.config.json").write_text(json.dumps(PROJECT_CONFIG, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "sitemap.json").write_text(json.dumps({"desc": "桩工程", "rules": [{"action": "allow", "page": "*"}]},
                                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "app.js").write_text(APP_JS, encoding="utf-8")
    (OUT / "app.wxss").write_text(APP_WXSS, encoding="utf-8")
    (OUT / "utils" / "compat.js").write_text(COMPAT_JS, encoding="utf-8")

    for p in CFG["pages"]:
        d = OUT / p["route"].rsplit("/", 1)[0]
        d.mkdir(parents=True, exist_ok=True)
        stem = p["route"].rsplit("/", 1)[1]
        js = (PAGE_JS
              .replace("__PAGE__", p["name"])
              .replace("__SLUG__", p["slug"])
              .replace("__ROUTE__", p["route"])
              .replace("__HAS_INPUT__", "true" if p.get("has_input") else "false")
              .replace("__HAS_MAP__", "true" if p["slug"] == "map" else "false")
              .replace("__HAS_SCAN__", "true" if p["slug"] == "ticket" else "false")
              .replace("__HAS_UPLOAD__", "true" if p["slug"] in ("publish", "verify", "feed") else "false")
              .replace("__HAS_SUBSCRIBE__", "true" if p["slug"] in ("event-detail", "ticket") else "false"))
        (d / (stem + ".js")).write_text(js, encoding="utf-8")
        (d / (stem + ".wxml")).write_text(PAGE_WXML, encoding="utf-8")
        (d / (stem + ".wxss")).write_text(PAGE_WXSS, encoding="utf-8")

    print("stub written: %s (%d pages)" % (OUT, len(CFG["pages"])))


if __name__ == "__main__":
    main()
