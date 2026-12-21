# 真机操作手册 · 安卓机型兼容检查（订单 3223）

本手册面向**账号所有者 / 真机测试执行人**。照着做一遍，把产出的文件放进仓库，然后运行最后一条命令，
本仓库生成的东西就是返工交付物（矩阵、问题清单、截图清单、低配机流畅度、机型实测信息）。

> 真机实测由账号所有者在真机或真机云测平台上完成；生成与校验由本仓库脚本完成。
> **不要**用微信开发者工具模拟器补任何一项，模拟器结论一律不算。

---

## 0. 一句话流程

**本次交付走的是云真机自动采集**（微信官方 MiniTest 小程序云测，详见 `docs/cloud-collect-runbook.md`）：

```
harness/minitest-case/test_compat.py 在 4 台云端真机上跑 12 页
（真实键盘 / 下拉 / 地图 / 分享 / 扫码 / 订阅 / 上传 / 返回键 / 字体放大 / 流畅度）
→ 结果包（running.log + 截图）→ harness/postprocess_minitest.py
→ raw/device-<label>.json、raw/screenshots/、raw/issues-<label>.json
→ python harness/ingest_device.py ; python -m pytest tests -q
```

下面各节保留的是**手工真机**的等价步骤（备用）：自动采集做的操作与手工步骤一一对应，
生成与门禁完全相同。

---

## 1. 机型与标签

| 标签 | 机型（订单要求） | 说明 |
| --- | --- | --- |
| `mi` | 小米 | 任意小米/红米/POCO 机型 |
| `hw` | 华为或荣耀 | 任意华为或荣耀机型 |
| `ov` | OPPO 或 vivo | 任意 OPPO/vivo/一加/realme 机型 |
| `sam` | 三星（**低配机**） | 三星入门机型，用于低配机流畅度记录 |

标签必须与 `raw/device-<label>.json` 的文件名、`device.label` 三处一致；
导出的 `device.brand` 必须能归到该档位，否则门禁报 vendor 不符。

## 2. 准备

1. **AppID**：位置在 `fixtures/mini_app/project.config.json` 的 `"appid"` 字段，**当前值是
   `wx2cc2e30a6c8e521d`**（账号所有者提供的真实 AppID，已上传体验版）。真机测试必须用真实 AppID。
2. **真机调试 / 体验版**：
   - 体验版：微信开发者工具 → 上传 → 微信公众平台「版本管理」设为体验版 → 真机微信扫码进入；
   - 或真机调试：开发者工具「预览」→ 真机扫码。
   - **本手册不要求也不允许启动模拟器采集**；开发者工具只用来上传/预览。
3. **微信升级到最新版**：订单要求用微信最新版本。每台机型在「我 → 设置 → 关于微信」确认版本号，
   自检页会自动带进导出 JSON。门禁会拒绝微信 `8.0.5`（模拟器时代版本）。
4. **被测小程序自检页**：每页右上角有「兼容自检」入口，点开后有「复制 JSON」按钮。
   自检页只上报**真机实测值**，不注入任何 mock。
5. **ROM**：微信 API 不提供系统 ROM 版本。自动采集由脚本用 `adb shell getprop` 读
   （`ro.build.display.id` / `ro.build.version.incremental` / 各厂商 ROM 字段），写进导出 JSON 的
   `device.rom`，矩阵 ROM 列直接取它；手工真机时在自检页「系统 ROM 版本」输入框里手填。
   没填（或写成「未提供」）门禁会失败。
6. **网络**：地图页需要能加载地图瓦片。
7. **订单号（`order_id`）**：自检页「订单号」卡片默认是 `3225`；自动采集由脚本按平台写入
   （安卓 `3223`、iOS `3225`），手工真机时导出前必须切到 `3223`，
   否则 `raw/device-<label>.json` 的 `order_id` 与本单不符，门禁直接失败。
8. **订阅消息模板 ID**：`pages/event-detail/index.ts` 的 `SUBSCRIBE_TMPL_ID` 当前是占位符
   `MOCK_TMPL_0000000000000000`。占位符时自检页把 `subscribe_msg` 记成 `pending`，
   而本单要求订阅消息授权弹窗必须有 pass/fail 判定，所以**真机采集前必须换成真实模板 ID 并重新上传小程序**；
   用哪个模板由账号所有者决定。

## 3. 每台机型要做的系统设置

自动采集时这些都由脚本完成（字体在微信设置里改、返回键用 adb 真实按下、流畅度用页面内 canvas 采样）；
手工真机时四台机型都要做：

- **字体大小**：先把系统字体调到**最大**跑一遍 12 页（看文字是否溢出/截断/重叠），
  再调回**标准**跑一遍并导出 JSON。导出时 `font_size_setting` 应为标准档（一般 16）。
  两遍都要看，判定写在 `font_scale` 的 `detail` 里。
- **全面屏手势**：设置 → 系统导航 → 选「全面屏手势」（不要用三键导航），
  然后逐页做侧滑返回 / 底部上滑，看是否与页面手势冲突。
- **开发者选项 → 帧率显示**（仅低配机 `sam` 必需）：
  设置 → 关于手机 → 连点版本号进入开发者模式 → 开发者选项 → 打开「显示帧率 / GPU 呈现」，
  用于低配机流畅度采样（见第 9 节）。
- 关闭「自动旋转」以外的任何显示缩放；保持系统默认 DPI。
- 截图用系统截图（电源键 + 音量下），**不要**用开发者工具或模拟器截图。

## 4. 12 页逐页操作

通用规则：

- **进入方式**：非 tabBar 页必须从「首页」入口 `navigateTo` 进入（页面栈深度 ≥ 2），
  tabBar 页（首页 / 资源大厅 / 我的）用底部 tab 切换；
- **每页做完必须点一次「兼容自检」**，否则该页检查项会停在 `pending`；
- **每页必须截一张整页图**，文件名 `<label>-<slug>-整页.png`（例：`mi-home-整页.png`）；
- 字体缩放与全面屏手势冲突**每页都要测**；返回键行为只对非 tabBar 页测。

| 页名 | slug | 路径 | 本页要做的操作 | 预期现象 |
| --- | --- | --- | --- | --- |
| 首页 | `home` | `pages/home/index` | 最大字体/标准字体各看一遍；侧滑返回；底部上滑回桌面；**点顶部搜索框弹出键盘**（安卓矩阵不判键盘，但导出 JSON 的 `keyboard.has_input` 要与能力表一致） | 文字不溢出不截断；手势不冲突；搜索框不被键盘遮挡 |
| 资源大厅 | `resources` | `pages/resources/index` | 同上；tab 页**不测返回键**（栈底页，返回直接退出小程序） | 文字正常；手势不冲突 |
| 资源地图 | `map` | `pages/map/index` | 等地图瓦片加载完成；缩放/拖动；按**系统返回键**回上一页 | 地图完整加载、标记点可见；返回键正常回退 |
| 发布供需 | `publish` | `pages/publish/index` | 字体两档；侧滑返回；按系统返回键 | 文字正常；返回正常 |
| 活动瀑布流 | `events` | `pages/events/index` | 字体两档；上下滑动瀑布流；按系统返回键；低配机另测流畅度 | 滑动不卡顿；返回正常 |
| 活动详情与报名 | `event-detail` | `pages/event-detail/index` | 字体两档；点「订阅消息」入口，**授权弹窗**出现后选允许；按系统返回键 | 弹窗可唤起、选择有反馈；返回正常 |
| 电子票 | `ticket` | `pages/ticket/index` | 点「扫码签到」，用真机摄像头扫第 8 节的二维码；按系统返回键 | 扫码成功并写入签到状态 |
| 会员动态 | `feed` | `pages/feed/index` | 字体两档；侧滑返回；按系统返回键；点分享按钮触发**转发**（安卓矩阵无分享列，顺带确认卡片正常） | 文字正常；返回正常；转发卡片标题与封面正常 |
| 学院 | `academy` | `pages/academy/index` | 字体两档；侧滑返回；按系统返回键 | 文字正常；返回正常 |
| 我的 | `mine` | `pages/mine/index` | 字体两档；tab 页**不测返回键**；**本页没有输入框**（键盘项由自检页给 `na` + 原因） | 文字正常；手势不冲突 |
| 认证 | `verify` | `pages/verify/index` | 点「上传证照」→ 选图 → 压缩上传；按系统返回键 | 选图成功、压缩后体积明显变小、上传有反馈 |
| 管家对话 | `steward` | `pages/steward/index` | 字体两档；侧滑返回；按系统返回键 | 文字正常；返回正常 |

能力表（门禁按它判定，已按重搭后的工程源码逐页重新核对）：字体缩放、全面屏手势冲突每页都测；
返回键行为只对 9 个非 tabBar 页测；地图加载只在资源地图测；图片上传与压缩只在认证页测；
扫码签到只在电子票页测；订阅消息授权弹窗只在活动详情与报名页测。
键盘不在安卓矩阵里，但导出 JSON 的 `keyboard.has_input` 会与能力表交叉校验：
**首页现在有搜索框（要真的点开一次）、我的页已没有输入框**。
**没有该能力的页必须由自检页给出 `na` + 原因**，不允许用 `na` 逃避真机操作。

## 5. 导出 JSON

自动采集时导出 JSON 由脚本完成：脚本调用 `getApp().exportJson()`，按 `EXPORT[i/n]` 分段写进日志，
后处理脚本重组成 `raw/device-<label>.json`，并把脚本侧累计的逐页自检结果合并进去
（云端每次重启小程序都会清本地存储，所以结果不能只靠小程序自己攒）。
手工真机时：

1. 12 页全部操作完、每页都点过「兼容自检」后，在自检页点「**复制 JSON**」；
2. 粘贴到文本编辑器，保存为 `raw/device-<label>.json`（UTF-8）；
3. 确认 `device.rom` 已在自检页填好（第 2 节第 5 点），**不要手改 JSON**；
4. 检查：
   - `schema` = `clawhunt-compat-device-export/1`，`order_id` = `3223`（自检页必须已切到 3223）；
   - `device.label` = 文件名里的标签，`device.platform` = `android`；
   - `pages` 有 12 页，`page` / `slug` / `path` 与 `matrix/contract.json` 一致；
   - 每页 13 个检查项都在；
   - **没有任何 `pending`**（有就回到真机把那一项操作掉，再重新导出）；
   - `screenshot` 用的是 `<label>-<slug>-整页.png` 命名。

## 6. 截图

- 整页截图放 `raw/screenshots/`，文件名与导出 JSON 的 `screenshot` 字段一致；
- 发现问题时**额外**截问题图，命名 `<label>-<slug>-<检查项>-NN.png`
  （例：`sam-ticket-scan-01.png`），并写进 `raw/issues-<label>.json`；
- 低配机性能截图命名 `sam-<slug>-性能.png`（或写进 `fluency.perf_screenshot`）；
- 必须是真机截图（物理像素）。尺寸小于导出窗口的截图会被门禁判定为模拟器 CSS 像素截图。

## 7. 问题记录

每台机型一份 `raw/issues-<label>.json`，格式见 `raw/README.md`。要点：

- `id` 形如 `AND-001`，全仓库唯一；
- `check_item` 用矩阵检查项名（字体缩放 / 全面屏手势冲突 / 返回键行为 / 地图加载 /
  图片上传与压缩 / 扫码签到 / 订阅消息授权弹窗），或 `其他`；
- `steps` **至少 3 步**（买家验收标准 3）；
- `screenshot` 指向 `raw/screenshots/` 里的真实文件；
- `severity`：`high` / `medium` / `low`；
- 即使没有问题，也要写一个 `{"issues": []}` 的文件。

矩阵里凡是判为「问题」的单元格，都必须有对应问题条目，否则门禁失败。

## 8. 扫码签到素材

- 二维码素材位置：`fixtures/mini_app/assets/checkin-qr.png`
  （内容为虚构签到码 `CHK-E1-2026`）；
- 自动采集走**相册识图**：脚本先把签到码存进系统相册，再从扫码页右下角的相册入口选图识别
  （云端手机的摄像头画面是占位图，无法用摄像头扫）；
- 手工真机时打印出来，或用另一台设备全屏显示，供真机摄像头扫描；
- **验收标准 3：扫码签到必须在 4 个机型上都验证过**，所以 4 台机型都要在「电子票」页真扫一次，
  自检页的 `scan_code` 必须是 `pass` 或 `fail`（不能是 `na` / `pending`）。

## 9. 低配机流畅度（验收标准 2）

只在低配机 `sam` 上做，页面为**首页**与**活动瀑布流**：

1. 自动采集：点页面上的「重新测一次帧率」，页面内 canvas 2d `requestAnimationFrame` 采样 10 秒，
   采样期间脚本做真实上下滑动，并截一张性能截图 `sam-<slug>-性能.png`（云端结果包只回收图片，
   录屏文件收不回来，以采样数据 + 性能截图为准）；
2. 手工真机：打开开发者选项的「显示帧率 / GPU 呈现」，进入页面**匀速上下滑动 12 秒以上**（建议录屏）；
3. 记录：平均帧率 `fps`、采样时长 `sample_ms`（必须 ≥ 10000）、丢帧数 `dropped_frames`；
4. 性能截图命名 `sam-<slug>-性能.png`，放进 `raw/screenshots/`；
5. 在该页点「兼容自检」，确认 `fluency` 项的 `fps` / `sample_ms` / `dropped_frames` /
   `perf_screenshot` 都有值，且 `result` 是 `pass` 或 `fail`。

生成器会把这些写进 `matrix/fluency.json`，`status` 必须是 `collected`（不能再是「未采集」），
并且**不再带任何模拟器样本**。其他机型不记录流畅度。

## 10. 哪些结论必须真机操作才能得到

下面这些在模拟器里**根本测不出来**，只能真机操作：

| 结论 | 为什么必须真机 |
| --- | --- |
| 字体缩放 | 模拟器 fontSizeSetting 是写死的值，系统最大字体档只能在真机调 |
| 全面屏手势冲突 | 模拟器没有系统手势层 |
| 返回键行为 | 模拟器没有系统返回键 |
| 地图加载 | 模拟器不渲染地图瓦片 |
| 图片上传与压缩 | 模拟器选图是 mock 注入 |
| 扫码签到 | 模拟器没有摄像头 |
| 订阅消息授权弹窗 | 自动化通道无法产生用户点击手势 |
| 低配机流畅度 | 模拟器帧率不代表低配真机性能 |
| 微信版本 / 系统版本 / ROM / 机型 | 模拟器恒为 devtools + 8.0.5 |

**没做的项会表现为 `pending`**：自检页会把「本页适用但还没操作」的检查项标成 `pending`，
生成器会把它原样写进矩阵单元格，`pytest` 直接失败。交付前必须把 `pending` 清零。
如果自检页对「本页确实没有该能力」的项返回 `pending`，不要手改 JSON 蒙混过去——
把它记成被测小程序自检的问题，并让工程侧把自检逻辑改成 `na` + 原因后重新导出。

## 11. 生成与校验

```powershell
python harness/ingest_device.py
python -m pytest tests -q
```

或一条命令：`python harness/ingest_device.py && python -m pytest tests -q`
（注意：Windows PowerShell 5.1 不支持 `&&`，请分两行执行，或写成
`python harness/ingest_device.py; if ($LASTEXITCODE -eq 0) { python -m pytest tests -q }`）

生成器会写出：

- `matrix/android_compat_matrix.csv` / `.md`（48 行 = 4 机型 × 12 页，列结构不变）
- `matrix/devices.json`（`measured` 全部来自导出 JSON 的 `device` 块）
- `matrix/fluency.json`（低配机首页与活动瀑布流，`status` 必须是 `collected`）
- `issues/issues.md`（由 `raw/issues-*.json` 生成）
- `screenshots/manifest.json` + `screenshots/`（由 `raw/screenshots/` 复制）

门禁全绿才算可交付。常见报错与处理见 `README.md`「门禁常见报错」。

## 12. 交付前自查

- [ ] 4 台机型各有 `raw/device-<label>.json`，`device.platform=android`、微信为最新版、`order_id=3223`、`device.rom` 已在自检页填好
- [ ] 48 张整页截图都在 `raw/screenshots/`，命名 `<label>-<slug>-整页.png`
- [ ] 矩阵里没有任何 `pending`、没有任何空单元格
- [ ] 能力页没有被写成 `n/a`；**电子票页的扫码签到在 4 个机型上都有真实判定**
- [ ] 低配机 `sam` 的首页与活动瀑布流流畅度已记录（`status=collected`，有性能截图）
- [ ] 每个「问题」单元格都有问题条目，且每条问题有截图 + ≥3 步
- [ ] `python -m pytest tests -q` 全绿
