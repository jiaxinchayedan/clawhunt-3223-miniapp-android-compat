# legacy/simulator-2026-12-13/ —— 上一版（模拟器时代）产物归档

这里保存 **2026-12-13 那版交付**留下的全部产物，仅作证据留存，**不再参与生成与校验**：

| 目录 | 内容 |
| --- | --- |
| `matrix/` | 模拟器时代的兼容矩阵（CSV + Markdown）与 `fluency.json`（含模拟器参考样本） |
| `issues/` | 模拟器时代的问题清单 |
| `screenshots/` | 模拟器截图（CSS 像素）与当时的 manifest.json |
| `raw/` | `collect-*.json`（miniprogram-automator 采集）、`mock-*.json`（mock 补齐）、`_mismatched_screenshots/` |
| `harness/` | `collect.js` / `mock_pass.js` / `generate.py` / `build_stub.py` / `config.json` / `stub_mini_app/` |
| `report.xml` | 当时的 pytest 报告 |

为什么归档：买家退回意见指出，兼容性结论全部来自微信开发者工具模拟器（自定义机型、微信 8.0.5、
模拟键盘高度、mock 注入），而订单要的是真机实测；字体缩放、全面屏手势冲突、返回键行为、地图加载、
图片上传与压缩、扫码签到、订阅消息授权弹窗在矩阵里几乎全是 n/a，低配机流畅度 `avg_fps` 为 null。
因此这些产物**已被真机结果取代**，新管线只读 `raw/` 下的真机导出，不会读取本目录。

注意：本目录里的数据是模拟器/mock 口径，**不得**被改写成真机口径，也不得回流进新矩阵。
