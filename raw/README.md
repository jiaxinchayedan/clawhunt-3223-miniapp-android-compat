# raw/ —— 真机导出数据放这里

本目录是**真机采集的输入**。`harness/ingest_device.py` 只读这里，生成 `matrix/`、`issues/`、`screenshots/`。
上一版（模拟器时代）的 `collect-*.json` / `mock-*.json` / `_mismatched_screenshots/` 已归档到
`legacy/simulator-2026-12-13/raw/`，**不要**再放回这里。

## 目录结构

```
raw/
  device-<label>.json     每台机型一份：被测小程序「兼容自检」页在真机上导出的 JSON
  issues-<label>.json     每台机型一份：测试者手填的问题记录（没有问题也要写 issues=[]）
  screenshots/            真机截图（文件名必须与导出 JSON 的 screenshot 字段一致）
```

机型标签（安卓订单 3223）：`mi`（小米）、`hw`（华为或荣耀）、`ov`（OPPO 或 vivo）、`sam`（三星，低配机）。
导出的 `device.brand` 必须能归到该档位（小米/红米/POCO → xiaomi；华为/荣耀 → huawei_honor；
OPPO/vivo/一加/realme → oppo_vivo；三星 → samsung），否则门禁会报 vendor 不符。

## device-<label>.json

```json
{
  "schema": "clawhunt-compat-device-export/1",
  "order_id": 3223,
  "exported_at": "2026-12-20T10:00:00+08:00",
  "device": {
    "label": "sam", "model": "SM-A145F", "brand": "samsung", "platform": "android",
    "system": "Android 13", "rom": "One UI Core 5.1",
    "wechat_version": "8.0.55", "sdk_version": "3.5.8", "pixel_ratio": 2,
    "window": {"width": 360, "height": 674}, "screen": {"width": 360, "height": 800},
    "safe_area": {"top": 24, "left": 0, "right": 360, "bottom": 800, "width": 360, "height": 776},
    "font_size_setting": 16, "font_size_scale_factor": 1.0
  },
  "pages": [
    {
      "page": "首页", "slug": "home", "path": "pages/home/index",
      "checks": {
        "safe_area": {"result": "pass", "detail": "...", "insets": {"top": 24, "bottom": 0, "left": 0, "right": 0}},
        "keyboard": {"result": "na", "detail": "...", "input_rect": null, "has_input": false, "keyboard_height": 0},
        "pull_down": {"result": "pass", "detail": "...", "refresh_count": 1},
        "map_gesture": {"result": "na", "detail": "...", "region_change_count": 0},
        "map_load": {"result": "na", "detail": "..."},
        "share_card": {"result": "na", "detail": "...", "share_title": "", "share_invoked": false},
        "font_scale": {"result": "pass", "detail": "...", "font_size": 16},
        "back_behavior": {"result": "na", "detail": "...", "stack_depth": 1},
        "fullscreen_gesture": {"result": "pass", "detail": "..."},
        "upload": {"result": "na", "detail": "...", "original_bytes": 0, "compressed_bytes": 0},
        "scan_code": {"result": "na", "detail": "...", "raw_result": "", "err_msg": ""},
        "subscribe_msg": {"result": "na", "detail": "...", "template_id": "", "status": ""},
        "fluency": {"result": "pass", "detail": "...", "fps": 58, "frames": 696, "sample_ms": 12000,
                    "dropped_frames": 12, "perf_screenshot": "sam-home-性能.png"}
      },
      "screenshot": "sam-home-整页.png"
    }
  ]
}
```

规则：

- `schema` 必须是 `clawhunt-compat-device-export/1`，`order_id` 必须是 `3223`，`device.label` 必须与文件名一致；
- `device.platform` 必须是 `android`（导出里出现 `devtools` 会被判为非真机导出，整台机型作废）；
- **`device.rom` 必填**（设置 → 关于手机里的系统版本，如 `MIUI 14.0.5` / `MagicOS 7.0` / `ColorOS 13.1` / `One UI Core 5.1`），
  自检页没带就手工补进 `device` 块，矩阵 ROM 列要用；
- 12 页的 `page` / `slug` / `path` 必须与 `matrix/contract.json` 一致，每页 13 个检查项都要有；
- `result` 只能是 `pass` / `fail` / `na` / `pending`；
  - `pending` = 该项在本页适用但真机上**还没操作** → 会原样写进矩阵，pytest 直接失败；
  - `na` 只允许用于本页确实没有该能力的地方，并且 `detail` 必须写明原因；
- `detail` 里不要出现「模拟器」「mock」「automator」等字样（门禁会拦）；
- `screenshot` 用手册规定的命名 `<label>-<slug>-整页.png`，文件放在 `raw/screenshots/`；
- **低配机（sam）的首页与活动瀑布流**必须在 `fluency` 检查项里给出 `fps` / `sample_ms` / `dropped_frames`
  以及 `perf_screenshot`（性能截图文件名，默认 `sam-<slug>-性能.png`），采样时长 ≥ 10 秒；
- 保存为 **UTF-8**（不要用记事本另存成 GBK/ANSI）。

## issues-<label>.json

```json
{"schema": "clawhunt-compat-issues/1", "order_id": 3223, "device_label": "sam",
 "issues": [{"id": "AND-001", "page": "电子票", "slug": "ticket", "check_item": "扫码签到",
             "severity": "high", "symptom": "...", "expected": "...", "actual": "...",
             "steps": ["...", "...", "..."], "screenshot": "sam-ticket-scan-01.png"}]}
```

规则：

- `id` 形如 `AND-001`，全仓库唯一；
- `check_item` 必须是矩阵检查项之一（字体缩放 / 全面屏手势冲突 / 返回键行为 / 地图加载 /
  图片上传与压缩 / 扫码签到 / 订阅消息授权弹窗）或 `其他`；
- `severity`：`high`→S1阻断、`medium`→S2严重、`low`→S3一般（也可直接写 S1阻断/S2严重/S3一般）；
- `steps` 至少 3 步（买家验收标准 3）；
- `screenshot` 指向 `raw/screenshots/` 里的真实文件；
- 即使没有问题，也要写一个 `{"issues": []}` 的文件。

矩阵里凡是判为「问题」的单元格，都必须在对应机型的 issues 文件里有条目，否则门禁失败。

## 截图

- 整页截图：`<label>-<slug>-整页.png`（例：`mi-home-整页.png`、`sam-ticket-整页.png`）；
- 问题截图：`<label>-<slug>-<检查项>-NN.png`（例：`sam-ticket-scan-01.png`）；
- 低配机性能截图：`sam-<slug>-性能.png`（或 `fluency.perf_screenshot` 指定的名字）；
- 必须是真机截图（物理像素）。尺寸小于导出窗口的截图会被门禁当成模拟器 CSS 像素截图拦下。
