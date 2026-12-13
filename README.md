# 安卓机型兼容检查（订单 3223）· 自动化 harness + 矩阵/问题清单生成 + pytest 校验

本目录交付三件事：
1. **harness**（Node + miniprogram-automator）：在微信开发者工具模拟器上逐页采集被测小程序的页面自检结果与截图；
2. **生成器**（Python）：把采集结果汇总成兼容性矩阵（CSV + Markdown，48 行）、问题清单、截图清单、低配机流畅度记录；
3. **pytest 校验**（4 个测试文件）：矩阵完整性（含扫码签到覆盖）、低配机流畅度、问题清单与截图证据、被测工程 app.json 的 12 页声明。

全部数据为虚构测试数据，交付物中不出现客户企业名称。

## 目录

```
harness/config.json        采集配置：12 页路由、7 类检查项、机型档位、结果映射、流畅度配置
harness/collect.js         采集脚本（逐页导航 → 截图 → runChecks）
harness/generate.py        生成矩阵 / 问题清单 / 截图清单 / 机型实测 / fluency.json
harness/build_stub.py      生成临时桩工程（仅用于打通 harness，不是被测对象）
harness/stub_mini_app/     桩工程（12 页）
fixtures/mini_app/         被测小程序工程（**本单自建的 12 页替身工程**；客户 S3-MINI 小程序 v1 未就绪）
harness/mock_pass.js       mock 补齐采集（scanCode / requestSubscribeMessage / chooseMedia）
raw/collect-<档位>.json    每次采集的原始结果
raw/mock-<档位>.json      mock 补齐采集的原始结果
matrix/android_compat_matrix.csv / .md   兼容性矩阵（48 行 = 4 机型 × 12 页面）
matrix/fluency.json        低配机流畅度记录（首页 + 活动瀑布流）
matrix/contract.json       契约：12 页名、结果/严重度/vendor 枚举、页面对接键
matrix/devices.json        机型：标称规格 + 实测 systemInfo
matrix/redact_list.json    屏蔽词
issues/issues.md           问题清单
screenshots/               截图 + manifest.json（逐格登记，缺失写原因）
tests/                     4 个 pytest 文件
conftest.py                pytest 夹具
```

## 运行方法

### 1. 开启自动化端口（用命令行，不要在 Node 里 spawn）

```powershell
& 'C:\Program Files (x86)\Tencent\微信web开发者工具\cli.bat' auto --project '<本目录绝对路径>/fixtures/mini_app' --auto-port 9420 --trust-project
```

成功标志：输出 `√ auto`。

### 2. 采集（一次只采当前模拟器机型）

```powershell
node harness/collect.js --device-label mi --ws ws://127.0.0.1:9420 --focus-window true
```

- `--device-label`：机型档位（`mi` / `hw` / `ov` / `sam`），由操作者按当前模拟器机型标注；
- `--focus-window true`：**必加**。实测微信开发者工具窗口不在前台时 `mp.screenshot` 会一直挂起；
- 任何调用 30 秒超时即记录并继续，整轮有总预算 watchdog，超时写盘退出，不会挂死。

### 3. 生成矩阵 / 问题清单 / 截图清单 / 流畅度记录

```powershell
python harness/generate.py
```

### 4. 校验

```powershell
pytest tests/ -v
```

## 机型切换（重要）

`miniprogram-automator` **没有切换模拟器机型的 API**。因此：

- harness 每次运行只采集**当前模拟器机型**，并把 `mp.systemInfo().model` 原样写进矩阵的「设备」列；
- 要覆盖 4 个机型，需在**微信开发者工具顶部机型下拉框手动切换**后重跑第 2 步，分别用
  `--device-label mi` / `hw` / `ov` / `sam`；
- 未采集的机型在矩阵中整行为 `n/a`，notes 写明「未采集 + 需手动切换机型重跑」，**不补通过**；
- `matrix/devices.json` 的 `nominal` 是计划机型的**标称规格（待客户确认）**，不是实测值；
  `measured` 才是 `mp.systemInfo()` 的实测结果。

## 对接点（被测小程序工程需满足的接口约定）

被测对象是 `fixtures/mini_app/`（**本单自建的 12 页替身工程**，客户 S3-MINI 小程序 v1 未就绪）。harness 依赖：

| 对接点 | 约定 |
| --- | --- |
| 路由 | `harness/config.json` 的 `pages[].route` 必须等于被测工程 `app.json` 的 12 个路由 |
| tabBar 页 | `pages[].tab=true` 的页用 `switchTab` 导航，其余用 `navigateTo` |
| 自检接口 | 每页实现 `runChecks()`，返回 `{page, slug, checks:{<key>:{result, detail, ...}}}` |
| 结果取值 | 页面用 `pass` / `fail` / `na`；harness 按 `config.result_map` 归一为 `通过` / `问题` / `n/a` |
| 检查项键 | `config.checks[].source_key` 指向页面返回的键；`source_key=null` 的检查项在矩阵中记 `n/a` 并写明「被测工程未实现」 |
| 扫码签到 | 「电子票」页的 `runChecks()` 需返回 `scan_code`（调用 `wx.scanCode`） |
| 流畅度 | 「首页」「活动瀑布流」的 `runChecks()` 需返回 `fluency`（含 `fps`） |
| 问题态（可选） | 页面实现 `prepareForCheck(checkKey)` 时，harness 才额外截「问题」图；没有则问题条目引用整页截图并写明 |

**本单七类检查项与被测工程的对应关系（如实说明）：**

| 合同检查项 | 被测工程实现 | 矩阵取值 |
| --- | --- | --- |
| 字体缩放 | `font_scale` | 取页面结果 |
| 全面屏手势冲突 | **未实现** | 全部 `n/a` + 原因（需真机人工验证） |
| 返回键行为 | `back_behavior` | 取页面结果（栈底页页面自判 `na`） |
| 地图加载 | 以 `map_gesture` 替代 | 取页面结果，notes 写明替代判据与「真机加载耗时未测」 |
| 图片上传与压缩 | `image_upload`（mock 补齐） | mock `chooseMedia` + **真实** `wx.compressImage`；4 档「认证」页通过，标注 mock/模拟验证 |
| 扫码签到 | `scan_code`（mock 补齐） | mock `scanCode` 固定返回值；4 档「电子票」页通过，标注 mock/模拟验证 |
| 订阅消息授权弹窗 | `subscribe_msg`（mock 补齐） | mock `requestSubscribeMessage` 三分支 accept/reject/ban；4 档「活动详情与报名」页通过，标注 mock/模拟验证 |

## 证据与限制（请先读这一节）

1. **截图是 CSS 像素，不是真机物理像素。** 实测截图宽高等于 `systemInfo` 的 `windowWidth × windowHeight`，
   达不到合同承诺的真机物理像素下限（mi/hw/ov ≥1080×2340、sam ≥720×1600）。
   `tests/test_issues.py` 因此**不断言物理像素达标**，改为断言「截图存在、是合法 PNG、
   宽高与 systemInfo 的 windowWidth/Height 一致」。这是与合同承诺的实质差异，需客户确认。
2. **无真机设备证据图**：模拟器里没有安卓「关于本机 / 设备信息」页面，**不生成任何伪造的设备信息截图**。
   设备留痕改用 `mp.systemInfo()` 的 `model` / `system` / `version`（微信版本）。
   矩阵的 ROM 列在模拟器上无法取得，一律写「未采集（开发者工具模拟器不返回 ROM 信息）」。
3. **低配机流畅度 `matrix/fluency.json` 目前为「未采集」**：FPS 需在低配真机开启开发者选项
   「GPU 呈现/帧率显示」后录屏截帧统计，模拟器帧率不代表低配真机性能。
   若采集到了模拟器上的页面自测 fps，会额外记在 `simulator_sample` 字段并**明确标注为模拟器样本**，
   不冒充低配真机数据。
4. **无切换机型 API**：机型必须在开发者工具顶部下拉框手动切换；未采集的机型整行 `n/a` + 原因，不写「通过」。
   本次四档全部是按真实规格写入的**自定义机型**（小米 / 华为荣耀 360×780@3x、OPPO/vivo 360×800@3x、三星低配 360×800@2x），
   都不是真机固件；ROM 列在模拟器上取不到，一律写「未采集」。
5. **判定来源是页面自检，不是人工真机判定**：问题清单中页面未提供的现象/复现步骤/期望/实际/严重度
   由 harness 模板补全并标注「待人工确认」，不冒充已核实结论。
6. 采集依赖被测工程就绪；`fixtures/mini_app` 未就绪时可用 `harness/stub_mini_app` 打通流程
   （桩工程的结论只代表桩页面自身，不代表客户小程序）。

7. **部分检查项是 mock/模拟验证，不是实测**：`harness/mock_pass.js` 用 `mockWxMethod` 固定 `scanCode` /
   `requestSubscribeMessage`（accept/reject/ban）/ `chooseMedia`（配**真实** `wx.compressImage`）的返回值。
   矩阵 notes 标注「mock/模拟验证，非实测」。**这只证明处理链路能跑通，不等于真机实测通过**——
   尤其验收标准 3「扫码签到在 4 个机型上都验证过」，本次做到的是「4 个档位都跑通扫码回调链路」，不是真实摄像头扫码。
8. **被测对象是本单自建的 12 页替身工程**（`fixtures/mini_app/`），客户 S3-MINI 小程序 v1 未就绪；
   客户交付真实包后替换目录、改 `harness/config.json` 重跑即可，矩阵格式不变。

## 本次实测（2026-12-13，微信开发者工具 2.02.2612010 + miniprogram-automator 0.13.0）

每档机型跑一次采集与一次 mock 补齐，机型在开发者工具顶部下拉框手动切换：

```powershell
node harness/collect.js --device-label <mi|hw|ov|sam> --ws ws://127.0.0.1:9421 --focus-window true
node harness/mock_pass.js --device-label <mi|hw|ov|sam> --ws ws://127.0.0.1:9421
python harness/generate.py
pytest tests/ -q
```

| 项 | 结果 |
| --- | --- |
| 矩阵行数 | 48（4 机型 × 12 页面），四档全部已采集 |
| 机型 | mi = 小米 自定义；hw = 华为/荣耀 自定义；ov = OPPO/vivo 自定义；sam = 三星低配 自定义 |
| 系统 / 微信版本 | Android 5.0（模拟器）/ 微信 8.0.5；ROM 未采集 |
| 字体缩放 | 48 通过 |
| 返回键行为 | 36 通过 / 12 n/a（栈底页无返回目标） |
| 全面屏手势冲突 | 48 n/a（无系统手势层，需真机） |
| 地图加载 | 48 n/a（模拟器不渲染瓦片、无法触发真实手势） |
| 图片上传与压缩（mock） | 4 通过 / 44 n/a |
| 扫码签到（mock） | 4 通过 / 44 n/a（4 档「电子票」页） |
| 订阅消息授权弹窗（mock） | 4 通过 / 44 n/a（4 档「活动详情与报名」页，含 accept/reject/ban 三分支） |
| 整页截图 | 48 张（mi/hw 360×780、ov/sam 360×800 CSS px） |
| 问题清单 | 0 条 |
| 低配机流畅度 | **未采集**（`matrix/fluency.json` 2 条记录状态为「未采集」+ 原因；另附模拟器参考样本 fps 36/35，已标注不代表低配真机） |
| pytest | `18 passed`（0 failed / 0 skipped） |

矩阵 48 行的「结论」全部为「部分未判定」。验收标准 3「扫码签到在 4 个机型上都验证过」本次为 **mock 链路验证**，
不是真实摄像头扫码；验收标准 2「低配机记录首页与瀑布流流畅度」只建了记录结构并写明未采集原因，**没有低配真机 FPS 数据**。

## 交付物状态

见 `matrix/android_compat_matrix.md`、`issues/issues.md`、`matrix/fluency.json`；
逐格截图状态见 `screenshots/manifest.json`（`status=collected` 为真实存在的文件，
`status=missing` 附未产出原因）。
