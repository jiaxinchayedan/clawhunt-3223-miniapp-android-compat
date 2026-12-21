# 被测小程序工程（12 页兼容性夹具 · 微信原生 + TypeScript + TDesign 小程序组件）

本工程是为 iOS（订单 3225）与安卓（订单 3223）机型兼容检查提供的**可导入微信开发者工具的被测小程序**，
覆盖两单检查项的超集。全部数据（人名、企业名、活动名、金额）均为虚构，不含任何客户企业名称。

> **旧 JS 夹具已被本工程整体替换**：`app.js`、`utils/mock.js`、`utils/checks.js` 与 12 个页面的 `index.js`
> 全部删除，改为 `app.ts` + `utils/*.ts` + `pages/*/index.ts`，并新增 TDesign 小程序组件、自检页与扫码素材。

## 1. 导入与构建

1. 在本目录执行 `npm install`（依赖 `tdesign-miniprogram@1.18.1`；devDependencies 为 `miniprogram-api-typings`、`typescript`）。
2. 微信开发者工具 → 导入项目 → 目录选择本目录（`fixtures/mini_app`）。
3. 工具 → **构建 npm**（生成 `miniprogram_npm/`，TDesign 组件才能解析）。
4. AppID：`project.config.json` 当前为测试号 `touristappid`。**真机测试必须换成真实 AppID**
   （`project.config.json` 的 `"appid"` 字段；测试号无法在真机预览 / 真机调试）。
5. `node_modules/` 与 `miniprogram_npm/` 不进仓库（见 `.gitignore`），构建产物由上面两步生成。

本机自验证（不需要开发者工具）：

```powershell
npm install
npm run typecheck                 # npx tsc --noEmit
python scripts/verify_project.py  # 静态校验，逐项 PASS/FAIL
```

## 2. 12 个页面与能力对照

| 中文页名 | slug | 路径 | 用到的 TDesign 组件 | 对应检查项（能力） |
| --- | --- | --- | --- | --- |
| 首页 | home | pages/home/index | t-swiper、t-grid、t-grid-item、t-cell、t-cell-group、t-search、t-button | keyboard（搜索框）、pull_down、fluency、fullscreen_gesture |
| 资源大厅 | resources | pages/resources/index | t-search、t-tabs、t-tab-panel、t-cell、t-cell-group、t-button | keyboard（搜索框）、fullscreen_gesture |
| 资源地图 | map | pages/map/index | t-cell、t-cell-group、t-tag、t-button | map_gesture、map_load、fullscreen_gesture |
| 发布供需 | publish | pages/publish/index | t-form、t-form-item、t-input、t-textarea、t-button | keyboard（标题 / 描述 / 预算）、fullscreen_gesture |
| 活动瀑布流 | events | pages/events/index | t-tag、t-button | pull_down、fluency、fullscreen_gesture |
| 活动详情与报名 | event-detail | pages/event-detail/index | t-cell、t-cell-group、t-input、t-button | keyboard（联系人）、share_card、subscribe_msg、fullscreen_gesture |
| 电子票 | ticket | pages/ticket/index | t-image、t-tag、t-button | scan_code、share_card、fullscreen_gesture |
| 会员动态 | feed | pages/feed/index | t-avatar、t-image、t-input、t-button | keyboard（评论框）、pull_down、share_card、fullscreen_gesture |
| 学院 | academy | pages/academy/index | t-tabs、t-tab-panel、t-cell、t-cell-group、t-button | fullscreen_gesture |
| 我的 | mine | pages/mine/index | t-avatar、t-cell、t-cell-group、t-button | fullscreen_gesture（入口到认证 / 管家对话 / 自检页） |
| 认证 | verify | pages/verify/index | t-form、t-form-item、t-input、t-textarea、t-image、t-button | keyboard（企业名称 / 联系人 / 手机号 / 说明）、upload、fullscreen_gesture |
| 管家对话 | steward | pages/steward/index | t-input、t-button | keyboard（聊天输入框）、fullscreen_gesture |

- tabBar 为「首页 / 资源大厅 / 我的」，其余页面从首页宫格或「我的」进入。
- 工具页 `pages/selfcheck/index`（自检汇总与导出）**不算在 12 个被测页面里**。
- 每页底部固定一条**机型留痕栏**（机型 / 系统 / 微信版本 / SDK / 窗口尺寸，取自
  `wx.getDeviceInfo()` / `wx.getAppBaseInfo()` / `wx.getWindowInfo()`），任何整页截图都自带机型与微信版本。

## 3. 页面内自检与导出

### 逐页自检

1. 进入页面，按该页能力做真实操作（点输入框弹键盘、下拉、缩放 / 拖动地图、点分享、扫码、点订阅授权、选图上传）。
2. 点页面上的「兼容自检」按钮 → 运行 `runChecks()` → 页面下方渲染「检查项 / 判定 / 依据」。
3. 结果同时写入 `getApp().globalData.checks[slug]` 与页面 `data.__checks`。

### 汇总与导出

1. 「我的」→「兼容自检汇总与导出」（`pages/selfcheck/index`）。
2. 选择机型档位 `device.label`：iOS `se / 13 / 15pm`，安卓 `mi / hw / ov / sam`。
3. 选择订单号 `order_id`：默认 `3225`；**3223 仓库导出时切到 `3223`**
   （或直接改 `utils/compat-config.ts` 的 `COMPAT_ORDER_ID`）。
4. **手填系统 ROM 版本**（写进导出 JSON 的 `device.rom`）：微信 API 不提供系统 ROM 版本
   （`wx.getDeviceInfo` / `wx.getSystemInfo` 都没有该字段），自检页「系统 ROM 版本」输入框由测试者按
   「设置 → 关于手机」手填；未填时 `device.rom` 为空串。安卓矩阵的 ROM 列必须非空，iOS 单不要求、
   缺该字段管线也不报错。
5. 点「复制 JSON」→ `wx.setClipboardData` 复制 `clawhunt-compat-device-export/1` 的 JSON（页面同时显示预览）。

### runChecks() 契约

每页 `runChecks()` 返回纯 JSON：`{ page, slug, path, checks: { 13 项 } }`，
每项为 `{ "result": ..., "detail": ..., <该项数值字段> }`。

| 键 | 判定依据（真实状态） |
| --- | --- |
| safe_area | `wx.getWindowInfo().safeArea` 计算 insets + `.page-root` 矩形是否越入状态栏 |
| keyboard | `wx.onKeyboardHeightChange` 的真实高度 vs 输入框矩形 bottom |
| pull_down | 页面 json 声明 `enablePullDownRefresh`；`onPullDownRefresh` 累加 `refreshCount` |
| map_gesture | `bindregionchange` 计数（区分 causedBy=gesture / update） |
| map_load | `bindupdated`（地图渲染更新完成）计数 + map 矩形 |
| share_card | `onShareAppMessage` 是否被框架**真实触发**，以及 title / path / imageUrl 是否完整 |
| font_scale | 基线 = 本机第一次自检读到的 `fontSizeSetting`（落本地存储）；**只有当前字号大于基线时**才量 `.page-root` 横向溢出并判 pass / fail，标准字号下一律 pending |
| back_behavior | 真实按键事件：非栈底页看本页 `onUnload`（`records.back[slug]`），栈底页看 `App.onHide`（`records.appHide`，含当时页面路径）；没按过就是 pending |
| fullscreen_gesture | 页面内横向滑动测试条的 `scroll` 回调计数 + 留痕文字是否进入底部安全区 + 手势期间是否被系统手势弹出 |
| upload | `wx.chooseMedia` + `wx.compressImage` + 压缩后文件字节数 |
| scan_code | `wx.scanCode` 的 `rawResult` / `errMsg` |
| subscribe_msg | `wx.requestSubscribeMessage` 的真实返回状态 |
| fluency | 首页与活动瀑布流：canvas 2d `requestAnimationFrame` 采样（fps / frames / sample_ms / dropped_frames），采样时长默认 10 秒（合同要求 ≥ 10 秒；可用 `globalData.compat.fluencySampleMs` 调整） |

`result` 取值：`pass | fail | na | pending`

- `pending` = 该项在本页适用但**还没在真机上操作过**（没下拉、没弹键盘、没扫码、没按返回键、字体还没放大……）。
- `na` 只用于本页确实不具备该能力（没有输入框 / 没有 map / 没有分享入口 / 没有上传入口 / 不在流畅度范围 /
  栈底页没有可回退目标），并在 `detail` 写明原因。
- **默认代码路径没有任何 mock 注入**：工程里没有 wx 方法替身，扫码 / 订阅 / 上传 / 键盘全部走真实 wx API。

### 跨重启保留与采集脚本接口

字体缩放要在「标准字号 → 放大字号 → 恢复标准字号」之间切换，每一步都会重启小程序，
所以下面四类数据都落在本地存储里（`utils/compat-config.ts` 的 `*_STORAGE_KEY`）：
自检结果、字体基线、字体放大档逐页结果、`App.onHide` 记录，以及采集参数 `compat`。

采集脚本通过 `getApp()` 上的几个方法驱动（页面本身不依赖）：

| 方法 | 作用 |
| --- | --- |
| `clearCompat()` | 清空全部兼容自检存储并复位记录（每台机型开测前） |
| `setCompat({orderId, deviceLabel, rom, fluencySampleMs, fontPassOnly})` | 写入采集参数 |
| `resetRecords()` | 清空返回键 / onHide / 手势抢占记录（每次按返回键之前） |
| `refreshBackCheck(slug)` | 页面被返回键卸载后，按同一套 `checkBack` 重新判定并写回 |
| `exportJson()` | 返回 `clawhunt-compat-device-export/1` 的 JSON 字符串 |

`fontPassOnly = true` 时自检只把字体缩放结果记进放大档记录，不覆盖标准字号那一轮的自检结果。
- 流畅度降级顺序：canvas 2d 节点 `requestAnimationFrame` → `wx.requestAnimationFrame`（部分运行时不存在）→
  `setData` + 选择器往返折算（只作代理指标，结果记 `pending`，不冒充帧率）。
- `dropped_frames` 以 60fps 为基准估算：`max(0, round(sample_ms / 16.67) - frames)`。

## 4. 需要替换的两处

| 项 | 位置 | 说明 |
| --- | --- | --- |
| 订阅消息模板 ID | `pages/event-detail/index.ts` 的 `SUBSCRIBE_TMPL_ID` | 当前是占位符 `MOCK_TMPL_0000000000000000`。换成客户小程序的真实模板 ID 后，`subscribe_msg` 才能在真机判 pass；占位符时该项记 `pending` 并在 detail 写明原因 |
| AppID | `project.config.json` 的 `"appid"` | 当前 `touristappid`；真机测试必须换成真实 AppID |

## 5. 扫码素材

- `assets/checkin-qr.png`：本地生成的**真实可扫二维码**，内容为虚构签到码 `CHK-E1-2026`。
- 电子票页「扫码签到」用 `wx.scanCode` 扫描后解析该码（正则 `^CHK-[A-Z0-9-]+$`）并写入签到状态，
  `rawResult` / `errMsg` 记录在 `scan_code` 项。
- `assets/marker.png`：地图 marker 图标（本地生成，无外链）。

## 6. 对接点（数据仍是 mock）

- 资源 / 活动 / 动态 / 课程 / 管家回复数据：`utils/mock.ts`（全部虚构）。
- 报名、发布、认证提交：仅本地 mock，不请求任何后端。
- 分享图：`assets/share-event.png`、`assets/share-ticket.png`（本地文件）。
- 依赖 S3-MINI（会员小程序 v1）的接口尚未就绪，本工程先用 mock 数据。

## 7. 合规与网络

- 不出现真实个人信息、企业信息或客户名称；不请求任何外网；不引入向境外发送数据的 SDK。
- **TDesign 图标字体是外链**（`tdesign-miniprogram/icon/icon.wxss` 里的 `@font-face` 指向 `https://tdesign.gtimg.com`）。
  为满足「不请求任何外网」，本工程**不使用任何会渲染 t-icon 的属性**：
  `t-search` 传 `left-icon=""` 且 `clearable="{{false}}"`、`t-cell` 不传 arrow / leftIcon / rightIcon、
  `t-grid-item` 只用文字与自定义插槽、`t-button` 不传 icon、`t-input` 不传 prefixIcon / suffixIcon / clearable、
  不使用 `t-radio` / `t-checkbox` 等带图标的组件。
- 组件 props / 事件均以 `node_modules/tdesign-miniprogram@1.18.1` 的实际源码为准核对
  （`*/props.js`、`*/xxx.wxml`、`*/xxx.js`）。

## 8. 目录

```
app.ts / app.json / app.wxss      App 入口、12 页 + selfcheck 路由、全局样式
project.config.json / sitemap.json / tsconfig.json / package.json / package-lock.json / .gitignore
assets/                           checkin-qr.png、marker.png、share-event.png、share-ticket.png
common/compat-panel.wxml          自检结果面板 + 手势测试条 + 机型留痕栏（WXML 模板）
pages/<slug>/index.{ts,wxml,wxss,json}   12 个被测页面 + selfcheck 工具页
utils/compat-config.ts            页名 / slug / 路径、机型档位、检查项键、订单号常量
utils/mock.ts                     虚构数据
utils/device.ts                   机型留痕（getDeviceInfo / getAppBaseInfo / getWindowInfo）
utils/checks.ts                   runChecks 实现（13 项）
utils/export.ts                   导出 JSON（clawhunt-compat-device-export/1）
utils/app-state.ts                globalData 类型与读取
scripts/verify_project.py         静态校验（可加 --other 比对另一个仓库）
```
