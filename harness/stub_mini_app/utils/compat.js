// 桩页面自检工具（安卓七类）。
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
