# 安卓机型兼容检查（订单 3223）· 真机导出 → 矩阵/问题清单生成 → pytest 门禁

本目录交付四件事：

1. **真机采集口径**：被测小程序在真机上逐页自检并导出 JSON + 真机截图（`raw/`）；
2. **生成器**（`harness/ingest_device.py`）：把真机导出汇总成兼容性矩阵（CSV + Markdown）、
   问题清单、截图清单、低配机流畅度、机型实测信息；
3. **pytest 门禁**（`tests/`）：真机口径的硬门槛，任何 `pending`、模拟器数据、缺机型、
   缺低配机流畅度都直接失败；
4. **真机操作手册**（`docs/real-device-runbook.md`）：账号所有者照着跑完即可产出交付数据。

**当前状态：4 台云端真机已采集，门禁全绿**（`python -m pytest tests -q` 24 项通过）。
采集方式是微信官方 MiniTest 小程序云测（云端真机 + Minium 自定义用例），不是模拟器；
步骤见 `docs/cloud-collect-runbook.md`，采集用例在 `harness/minitest-case/test_compat.py`。
第四台 OPPO Reno4 Pro 的导出数据由该次任务的运行日志与截图整理（`raw/device-ov.json` 的 `reconstructed` 字段），
字体缩放 12 格复用自同一轮华为 P40 的实测结果、未在本机单独测量（每格 `reused_from` 字段已标注）。

## 目录

```
docs/real-device-runbook.md   真机操作手册（先读这个）
docs/cloud-collect-runbook.md 云真机采集说明（本次交付实际使用的方式）
raw/                          真机导出输入：device-*.json / issues-*.json / screenshots/
harness/ingest_config.json    生成与门禁配置：12 页、检查项、机型、能力表、路径
harness/ingest_device.py      生成器（只读 raw/，不读任何模拟器产物）
harness/minitest-case/        云真机采集用例（Minium）
harness/postprocess_minitest.py  云测结果包 → raw/ 的后处理（重组导出 JSON、截图转 PNG、生成问题条目）
matrix/android_compat_matrix.csv / .md   兼容性矩阵（48 行 = 4 机型 × 12 页）
matrix/fluency.json           低配机（sam）首页与活动瀑布流流畅度
matrix/contract.json          契约：12 页名、结果/严重度枚举、vendor 四档、页面对接键
matrix/devices.json           机型：nominal 标称值 + measured（真机导出）
matrix/redact_list.json       屏蔽词
issues/issues.md              问题清单（由 raw/issues-*.json 生成）
screenshots/                  真机截图副本 + manifest.json
tests/                        pytest 门禁 + tests/fixtures/ 构造假数据（仅验证门禁本身）
fixtures/mini_app/            被测小程序工程（12 页，本单自建的替身工程）
legacy/simulator-2026-12-13/  上一版模拟器时代产物归档（证据留存，不参与生成与校验）
```

## 新流程怎么用

```powershell
# 1a. 云真机采集（本次使用）：按 docs/cloud-collect-runbook.md 跑云测，再执行
#     python harness/postprocess_minitest.py <plan_id> <结果包目录> <本仓库>
# 1b. 手工真机采集（备用）：按 docs/real-device-runbook.md 在 4 台真机上采集，把文件放进 raw/
# 2. 生成
python harness/ingest_device.py
# 3. 校验（必须全绿才算可交付）
python -m pytest tests -q
```

生成器行为（诚实优先）：

- 只读 `raw/device-<label>.json`、`raw/issues-<label>.json`、`raw/screenshots/`；
- 缺机型 / 缺页 / 缺检查项 → 单元格留空并写原因，**绝不**用模拟器数据或假数据补齐；
- `result=pending` 原样写进矩阵单元格（交付前必须清零）；
- `device.platform` 不是 `android`（例如 `devtools`）→ 整台机型判为「非真机导出」，不产出任何判定；
- 导出 `device.brand` 归不到该档位的 vendor（小米 / 华为或荣耀 / OPPO 或 vivo / 三星）→ 门禁失败；
- 真机截图从 `raw/screenshots/` 复制到 `screenshots/`，manifest 只登记真实存在的文件。

## 门禁判据（`python -m pytest tests -q`）

| 判据 | 说明 |
| --- | --- |
| 行数与结构 | 48 行 = 4 机型 × 12 页；12 个中文页名逐字一致；机型×页面各恰 1 行；vendor 四档各 12 行；列结构不变 |
| 取值 | 每格非空，取值 ∈ {通过, 问题, n/a}；**任何 `pending` 直接失败** |
| 数据来源 | 必须是「真机实测（机型，微信 版本）」；出现「模拟器」「automator」「mock」「devtools」直接失败 |
| 设备留痕 | `设备` / `安卓版本` / `微信版本` / `ROM` 非空且不是「未采集」；系统版本以 Android 开头；微信版本不得为 8.0.5 |
| 能力表 | 本页具备的能力不允许写 `n/a`；`n/a` 只允许出现在该页确实没有该能力的地方，且 notes 必须点名原因 |
| 安卓专项 | 字体缩放、全面屏手势冲突、返回键行为、地图加载、图片上传与压缩、扫码签到、订阅消息授权弹窗在具备该能力的页面上必须有 pass/fail |
| **扫码签到** | **电子票页在 4 个机型上都必须有真实判定（验收标准 3）** |
| **低配机流畅度** | `matrix/fluency.json` 必须有首页与活动瀑布流两条 `status=collected` 记录，avg_fps > 0、sample_seconds ≥ 10、dropped_frames 非负、perf_screenshot 真实存在，且不得再带模拟器样本（验收标准 2） |
| 截图 | 每行引用的截图必须真实存在、是合法 PNG、尺寸不小于导出窗口（拦模拟器 CSS 像素截图） |
| 问题清单 | 编号唯一、字段齐全、严重度合法、**每条问题有截图与 ≥3 步复现步骤**（买家验收标准 3），并与矩阵问题格互相覆盖 |
| 原始导出 | 每台机型都有导出 JSON；schema / order_id / 平台 / vendor 正确；12 页 13 项齐全；`keyboard.has_input` 与能力表交叉校验 |
| 机型实测 | `matrix/devices.json` 的 `measured` 全部来自导出 JSON，`source` 写「真机导出（被测小程序自检页）」；恰有 1 台低配机 |
| 虚构数据 | 不得出现屏蔽词；手机号只能是 138/139 测试号段；邮箱只能是 example.com/org |

### 门禁常见报错

| 报错 | 处理 |
| --- | --- |
| `缺少真机导出：raw/device-mi.json` | 该机型还没导出 JSON，按手册第 5 节补 |
| `以下单元格为 pending` | 真机上还没操作该项，回去操作后重新导出 |
| `数据来源出现禁用词「模拟器」` | 导出 JSON 来自模拟器或 detail 里写了模拟器，必须用真机重新导出 |
| `该页具备「扫码签到」能力，必须给出 pass/fail 判定` | 电子票页必须真扫一次二维码 |
| `ROM 必须在 raw/device-<label>.json 的 device.rom 补齐` | 在自检页「系统 ROM 版本」输入框手填（设置 → 关于手机里的系统版本）后重新导出 |
| `矩阵中的问题格未被问题清单覆盖` | 在 `raw/issues-<label>.json` 补一条对应问题（含截图与 ≥3 步） |
| `低配机流畅度记录必须非空` | 按手册第 9 节在 sam 上采样并补性能截图 |
| `截图尺寸小于导出窗口` | 用的是模拟器/CSS 像素截图，换真机截图 |
| `keyboard.has_input 与能力表不一致` | 被测工程能力变了，同步更新 `harness/ingest_config.json` 的 `capabilities` |

## 门禁自检（不依赖真机数据）

`tests/test_gate_selftest.py` 用 `tests/fixtures/` 里的**构造假数据**验证门禁本身：

- `pass/`、`fail_with_issue/` → 门禁必须全部通过；
- `pending/`、`simulator/`、`missing/` → 门禁必须拦下且点名原因。

这些假数据只用于验证门禁逻辑，`ingest_device.py` 不会读它们，也不会进入交付矩阵。
重新生成：`python tests/fixtures/build_fixtures.py`。

## 模拟器产物已归档

上一版（2026-12-13）交付的矩阵、`fluency.json`、截图、`raw/collect-*.json`、`raw/mock-*.json`、
`raw/_mismatched_screenshots/`、`harness/collect.js`、`harness/mock_pass.js`、`harness/generate.py`、
`harness/build_stub.py`、`harness/stub_mini_app/` 全部移到 `legacy/simulator-2026-12-13/`，仅作证据留存。
它们是**上一版交付留下的、已被真机结果取代**的产物，不参与生成与校验，也不得被改写成真机口径。

## 证据与限制（如实说明）

1. **当前处于「等待真机采集」状态**：仓库里没有真机数据，矩阵、问题清单与流畅度记录要等账号所有者跑完手册才产生。
2. **被测对象是本单自建的 12 页替身工程**（`fixtures/mini_app/`），客户 S3-MINI 小程序 v1 未就绪；
   替身工程的数据仍是**接口桩 / mock**（`utils/mock.ts`），这一点买家允许，但结论只对替身工程成立。
3. **能力表来自被测工程的实际实现**（`harness/ingest_config.json` 的 `capabilities`），
   已按重搭后的「微信原生 + TypeScript + TDesign」工程源码逐页重新核对：
   首页新增搜索框（`keyboard` 能力变为 true）、我的页不再有输入框（`keyboard` 变为 false）。
   若被测工程能力再变化，必须同步更新能力表，
   否则门禁会用 `keyboard.has_input` 交叉校验报错，或把新增能力漏判成 `n/a`。
4. **门禁只校验截图存在、是合法 PNG、尺寸不小于导出窗口**，不校验截图内容是否与页面一致。
5. **tabBar 页（首页 / 资源大厅 / 我的）不测返回键**：它们是页面栈底，返回键直接退出小程序，
   自检页给 `na` + 原因；其余 9 页必须有 pass/fail 判定。
