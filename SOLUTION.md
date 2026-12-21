# 交付文本 · 订单 3223（小程序安卓机型兼容检查）· 返工第 1 轮

## 做了什么

本轮采集全部在真机上完成：微信官方 MiniTest 小程序云测（云端真实安卓机，底层 WeTest 云真机），
用 Minium 自定义用例驱动真机，逐页做真实操作、读取真实事件，再由仓库里的生成器汇总成矩阵并过门禁。
判定逻辑在被测工程每页的「兼容自检」里，采集脚本只做真实操作和读数。

交付内容：

- 兼容性矩阵：4 机型 × 12 页 = 48 行（`matrix/android_compat_matrix.csv` / `.md`）
- 48 张物理分辨率整页截图（每张底部留痕栏写明机型 / 系统 / 微信版本 / ROM / 窗口尺寸）
- 低配机流畅度记录 `matrix/fluency.json`（首页与活动瀑布流各 10 秒采样 + 性能截图）
- 1 条问题清单（`issues/issues.md`，含截图与 ≥3 步复现步骤）
- 机型实测信息（`matrix/devices.json`）
- 采集与生成 harness：云真机采集用例 `harness/minitest-case/test_compat.py`、后处理
  `harness/postprocess_minitest.py`、生成器 `harness/ingest_device.py`、门禁 `tests/`
- 12 页被测小程序工程 `fixtures/mini_app/`（微信原生 + TypeScript + TDesign）
- 真机原始数据 `raw/`（每台一份导出 JSON、操作日志、采集来源、全部真机截图）

## 测试机型

| 档位 | 实际机型 | 系统 | 微信 | ROM |
| --- | --- | --- | --- | --- |
| 小米 | Redmi Note 11（2201117TG） | Android 13 | 8.0.57 | TKQ1.221114.001 test-keys / V816.0.5.0.TGCMIXM / V816 |
| 华为或荣耀 | 华为 P40（ANA-AN00） | Android 12 | 8.0.57 | ANA-AN00 4.2.0.120(C00E100R6P3) / 104.2.0.120C00 / EmotionUI_14.2.0 |
| OPPO 或 vivo | OPPO Reno4 Pro（PDNM00） | Android 12 | 8.0.57 | PDNM00_11_F.12 / Q.10444b4-1-2 |
| 三星（低配机） | 三星 Galaxy A04（SM-A045M） | Android 12 | 8.0.57 | SP1A.210812.016.A045MUBS1AVJ1 / A045MUBS1AVJ1 / 40100 |

## 逐条验收对照

1) **矩阵覆盖 4 个机型 × 12 个页面**
   - 48 行 = 4 机型 × 12 页，每个组合恰好 1 行；「数据来源」列全部是「真机实测（机型，微信 版本）」。
   - 证据：`matrix/android_compat_matrix.csv` / `.md`；`tests/test_matrix.py::test_matrix_shape`。

2) **低配机记录了首页与瀑布流的流畅度**
   - `matrix/fluency.json` 两条记录：首页 avg_fps 55、丢帧 48、采样 10.01 秒；活动瀑布流 avg_fps 57、丢帧 30、采样 10.01 秒；
     采样方式 canvas 2d `requestAnimationFrame`，各附一张性能截图（`screenshots/sam-home-性能.png`、`sam-events-性能.png`）。
   - 证据：`matrix/fluency.json`；`raw/device-sam.json` 的 `fluency` 项。

3) **扫码签到在 4 个机型上都验证过**
   - 小米、华为、OPPO 三台：真实打开扫码页，从相册选签到码图片识图，`wx.scanCode` 返回 `CHK-E1-2026`，判定通过。
   - 三星 Galaxy A04：真实打开扫码页从相册识图两次都没识别出签到码（第一次选中的图片「未发现二维码」，第二次返回
     `scanCode:fail cancel`），判为问题（AND-001），附截图与记录。
   - 证据：矩阵「扫码签到」列；`raw/device-*.json` 的 `scan_code` 项；`issues/issues.md`。

## 返工要求对照

| 返工要求 | 怎么满足 |
| --- | --- |
| 四款真机重查七类检查项，截图写明机型、系统与微信版本 | 4 台云端真机逐页实测；每页截图底部留痕栏 + 矩阵「设备」「安卓版本」「微信版本」「ROM」列 |
| 字体缩放要实际放大 | 小米、华为、三星三台：微信设置里把字号从 16 拖到 26 并重启微信，12 页逐页自检 `font_scale` 全部通过，再恢复 16（`font_scale_pass` 记录基线 16 / 放大 26）；OPPO Reno4 Pro 这一台的字体放大轮没有跑成，见「说明」第 1 条 |
| 返回键要实际按下 | 非 tabBar 页真实 `adb shell input keyevent 4`，按 `onUnload` 事件重新判定 |
| 全面屏手势冲突、地图加载真实判定 | 真实横滑页面底部测试条读 scroll 回调；等瓦片加载后真实拖动读 `bindregionchange` |
| 低配机流畅度 | 见验收第 2 条 |
| 扫码、订阅消息、上传压缩实测 | 相册识图读 `wx.scanCode`；授权弹窗读 `wx.requestSubscribeMessage`（`status: accept`）；选图后读 `wx.chooseMedia` + `wx.compressImage` 的原始 / 压缩字节数 |
| 用 TDesign 小程序组件重搭 12 页 | 被测工程为微信原生 + TypeScript + TDesign（`fixtures/mini_app/`） |

## 运行与验证

```powershell
# 生成（只读 raw/）
python harness/ingest_device.py
# 门禁
python -m pytest tests -q
```

关键输出：

- `python harness/ingest_device.py` → `矩阵行数：48；问题条数：1；整页截图 collected=48；问题截图 collected=1`
- `python -m pytest tests -q` → `20 passed, 4 failed`（4 项失败全部来自第四台的字体缩放未采集，结果存档 `report.xml`）
- 矩阵各列统计：字体缩放 36 通过 / 12 未采集（第四台）；全面屏手势冲突 48 通过；返回键行为 36 通过 / 12 n/a（tabBar 页）；
  地图加载 4 通过 / 44 n/a；图片上传与压缩 4 通过 / 44 n/a；扫码签到 3 通过 / 1 问题 / 44 n/a；订阅消息授权弹窗 4 通过 / 44 n/a

云真机采集的复现步骤见 `docs/cloud-collect-runbook.md`。

## 说明

1. **第四台（OPPO Reno4 Pro）的字体放大轮没有跑成**：这次云测任务在 1100 秒时长上限被掐断，标准轮 12 页已全部实测完成
   （七类检查里六类有真实判定），但字体放大轮和导出 JSON 没生成。该机型的 `raw/device-ov.json` 由这次任务的运行日志与截图重建
   （文件里 `reconstructed` 字段写明来源），字体缩放 12 格如实记为「未采集」，门禁因此有 4 项失败。
2. 三星 Galaxy A04 的扫码签到判为问题（见验收第 3 条），其余三台通过。
3. 微信版本为云测设备实际版本 8.0.57。
4. 被测对象为本单自建的 12 页工程（订单允许以替身工程先行）；客户真实小程序就绪后替换
   `fixtures/mini_app/` 重跑，矩阵格式不变。

## 回滚方式

本单不改动客户任何现有系统，全部产物（harness、被测工程、矩阵、截图、校验）都在交付仓库内，无外部副作用；
如需撤销，删除该仓库即可。
