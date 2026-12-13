# 被测小程序工程（12 页兼容性夹具）

本工程是为 iOS（3225）与安卓（3223）机型兼容检查提供的**可导入微信开发者工具的被测小程序**，
同时覆盖两单检查项的超集。全部数据（人名、企业名、活动名、金额）均为虚构，不含任何客户企业名称。

## 导入

- 微信开发者工具 → 导入项目 → 目录选择本目录（`fixtures/mini_app`）
- AppID 使用测试号 `touristappid`（`project.config.json` 已写好）
- 不依赖任何付费插件，不引用任何外链资源（贴图全部为本地文件 / 纯色 / emoji）

## 12 个页面

| 中文页名（data-page） | slug（data-page-slug） | 路径 |
| --- | --- | --- |
| 首页 | home | pages/home/index |
| 资源大厅 | resources | pages/resources/index |
| 资源地图 | map | pages/map/index |
| 发布供需 | publish | pages/publish/index |
| 活动瀑布流 | events | pages/events/index |
| 活动详情与报名 | event-detail | pages/event-detail/index |
| 电子票 | ticket | pages/ticket/index |
| 会员动态 | feed | pages/feed/index |
| 学院 | academy | pages/academy/index |
| 我的 | mine | pages/mine/index |
| 认证 | verify | pages/verify/index |
| 管家对话 | steward | pages/steward/index |

tabBar 为「首页 / 资源大厅 / 我的」，其余 9 页从首页入口或「我的」进入。

## 自检接口 runChecks()

每页都实现了 `runChecks()`，返回可直接 `JSON.stringify` 的纯 JSON：

```json
{
  "page": "首页",
  "slug": "home",
  "checks": {
    "safe_area": { "result": "pass|fail|na", "detail": "...", "insets": { "top": 0, "bottom": 0 } },
    "keyboard": { "result": "...", "detail": "...", "input_rect": null, "has_input": false },
    "pull_down": { "result": "...", "detail": "..." },
    "map_gesture": { "result": "...", "detail": "..." },
    "share_card": { "result": "...", "detail": "...", "share_title": "" },
    "font_scale": { "result": "...", "detail": "...", "font_size": 0 },
    "back_behavior": { "result": "...", "detail": "..." },
    "scan_code": { "result": "...", "detail": "..." },
    "subscribe_msg": { "result": "...", "detail": "..." },
    "fluency": { "result": "...", "detail": "...", "fps": 0 }
  }
}
```

- `result` 只能是 `pass` / `fail` / `na`
- 不适用的项一律 `na`，并在 `detail` 写明原因
- 所有数值都来自真实 API（`wx.getWindowInfo` / `wx.getAppBaseInfo` / `wx.getSystemInfoSync` /
  `wx.createSelectorQuery` / `wx.requestAnimationFrame` / `wx.onKeyboardHeightChange`），没有写死假数据
- 结果同时写入 `getApp().globalData.checks[slug]` 与页面 `data.__checks`

### 各项的实现方式

| 检查项 | 实现 |
| --- | --- |
| safe_area | `wx.getWindowInfo().safeArea` 计算 insets，再用选择器取 `.page-root` 矩形判定是否越入状态栏 |
| keyboard | `wx.onKeyboardHeightChange` 记录键盘高度 + 选择器取输入框矩形比较；键盘高度为 0 时判 `na` |
| pull_down | 页面 json 声明 `enablePullDownRefresh`，`onPullDownRefresh` 累加 `refreshCount` / `lastRefreshAt` 并重排列表 |
| map_gesture | `<map>` 组件 + `bindregionchange` 记录缩放与回调次数，选择器确认渲染尺寸 |
| share_card | 直接调用本页 `onShareAppMessage()`，校验 title / path / imageUrl 完整 |
| font_scale | `wx.getAppBaseInfo().fontSize` / `fontSizeScaleFactor` / `setting` 原样上报 |
| back_behavior | `getCurrentPages()` 栈深度；栈底页判 `na` |
| scan_code | 调 `wx.scanCode`，成功写签到状态，失败（模拟器无摄像头）走失败分支并记录 `errMsg` |
| subscribe_msg | 调 `wx.requestSubscribeMessage`，模板 ID 取页面常量 `SUBSCRIBE_TMPL_ID`，记录 accept/reject/ban |
| fluency | `wx.requestAnimationFrame` 采样 600ms 统计帧率，写入 `data.fps` |

## 对接点（依赖 S3-MINI，先用 mock）

- 资源 / 活动 / 动态 / 课程数据：`utils/mock.js`
- 报名、发布、认证提交：仅本地 mock，不请求任何后端
- 订阅消息模板 ID：`pages/event-detail/index.js` 的 `SUBSCRIBE_TMPL_ID` 常量
- 分享图：`assets/share-event.png`、`assets/share-ticket.png`（本地生成的纯色占位图）

## 自动化调用方式

见文末「最终确认的调用方式」一节（由实测回填）。