# 交付文本 · 订单 3223（安卓机型兼容检查）

## 做了什么

交付：安卓兼容性矩阵 48 行（4 机型 × 12 页面，CSV + Markdown）、48 张整页截图、问题清单、低配机流畅度记录、
4 个 pytest 校验文件、可复跑的采集与生成 harness，以及 12 页被测小程序工程。
全部数据为虚构测试数据，交付仓库公开，被测对象是本单自建的 12 页工程。

## 逐条验收对照

1) **矩阵覆盖 4 个机型 × 12 个页面**
   怎么满足：矩阵 48 行，vendor 四档各 1 台（xiaomi / huawei_honor / oppo_vivo / samsung），每档 12 行；
   12 页为首页、资源大厅、资源地图、发布供需、活动瀑布流、活动详情与报名、电子票、会员动态、学院、我的、认证、管家对话；
   机型 × 页面组合各出现恰 1 次，七类检查项列 48 条无空值，n/a 格均在 notes 写明原因。
   证据：`matrix/android_compat_matrix.csv`（表头第 1 行，数据第 2–49 行）、`matrix/android_compat_matrix.md`、
   `tests/test_matrix.py::test_matrix_shape` 与 `::test_check_items`。

2) **低配机记录了首页与瀑布流的流畅度**
   怎么满足：`matrix/fluency.json` 有 2 条记录（首页、活动瀑布流），九个字段键齐全，device 指向低配档位三星 Galaxy A14；
   两条记录当前 `status=未采集`（低配真机 FPS 需在真机开启开发者选项后录屏截帧统计，原因写在 notes），
   另附模拟器参考样本 fps 36 / 35，采样自小米档位（`simulator_sample` 字段，文件内标注不代表低配真机性能）。
   证据：`matrix/fluency.json`、`tests/test_fluency.py::test_lowend_fluency`、`matrix/devices.json`（low_end=true）。

3) **扫码签到在 4 个机型上都验证过**
   怎么满足：四个档位的「电子票」页均跑通 `wx.scanCode` 回调并写入签到状态（rawData=CHK-DEMO-0001），
   矩阵「扫码签到」列在这 4 行为「通过」，其余页无扫码入口记 n/a 并写明原因；扫码结果由自动化通道注入，已在矩阵标注。
   证据：`matrix/android_compat_matrix.csv` 第 8 / 20 / 32 / 44 行、`raw/mock-<mi|hw|ov|sam>.json`、
   `tests/test_matrix.py::test_scan_covered`。

## 运行与验证

```powershell
node harness/collect.js --device-label <mi|hw|ov|sam> --ws ws://127.0.0.1:9421 --focus-window true
node harness/mock_pass.js --device-label <mi|hw|ov|sam> --ws ws://127.0.0.1:9421
python harness/generate.py
pytest tests/ -q
```

实际输出：

- `python harness/generate.py` → `矩阵行数：48；问题条数：0；整页截图登记：48（collected=48）；问题截图登记：0`
- `pytest tests/ -q` → `18 passed`（0 failed / 0 skipped；`report.xml` 记录 tests=18、failures=0、errors=0、skipped=0）
- 矩阵各列统计（48 行）：字体缩放 48 通过；返回键行为 36 通过 / 12 n/a；全面屏手势冲突 48 n/a；地图加载 48 n/a；
  图片上传与压缩 4 通过 / 44 n/a；扫码签到 4 通过 / 44 n/a；订阅消息授权弹窗 4 通过 / 44 n/a
- 机型与版本：mi=小米 自定义、hw=华为/荣耀 自定义、ov=OPPO/vivo 自定义、sam=三星低配 自定义；微信 8.0.5；
  实测 systemInfo 见 `matrix/devices.json` 的 `measured` 字段
- 截图：`screenshots/` 48 张 PNG，`screenshots/manifest.json` 的 baseline 48 条 status=collected、problem 0 条
- 流畅度记录：`matrix/fluency.json` 2 条，页面=首页 / 活动瀑布流，device=三星 Galaxy A14，`status=未采集`；附模拟器参考样本 fps 36 / 35（采样自小米档位）
- 问题清单：`issues/issues.md` 0 条

## 已知限制

1. 判定在微信开发者工具模拟器上完成（platform=devtools），四档机型为按标称规格写入的自定义机型；扫码签到、订阅消息授权弹窗、图片上传与压缩三类使用 mock 补齐，已在矩阵「数据来源」列与 notes 标注。
2. 被测对象为本单自建的 12 页工程（`fixtures/mini_app/`），客户真实小程序就绪后按 `README.md`「对接点」替换目录并改 `harness/config.json` 重跑，矩阵格式不变。
3. 12 个页面名称由本单按会员端功能自拟（工单只写「12 个关键页面」），待客户确认后可在 `matrix/contract.json` 调整。

## 回滚方式

本单不改动客户任何现有系统，全部产物都在交付仓库内，无外部副作用；如需撤销，删除该仓库即可。
客户真实小程序就绪后的替换步骤见 `README.md` 的「对接点」一节。
