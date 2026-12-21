# 云真机采集说明（MiniTest 小程序云测）

本单的真机数据是在**云端真实设备**上采集的：微信开发者工具「云真机」= 微信官方 **MiniTest 小程序云测**
（底层 WeTest 云真机），用 Minium 自定义用例驱动真机，全程 HTTPS API 提交与回收结果。
不是模拟器，也不是手工抄 JSON。

---

## 1. 链路

```
fixtures/mini_app ──cli.bat upload──▶ 体验版（mp.weixin.qq.com 版本管理）
harness/minitest-case/test_compat.py ──case/upload──▶ MiniTest 项目
测试计划（只含 test_collect）──plan──▶ 云端真机任务（指定机型 device_ids）
结果包（running.log + 截图）──▶ harness/postprocess_minitest.py ──▶ raw/
python harness/ingest_device.py ; python -m pytest tests -q
```

## 2. 每台真机上用例做了什么

**标准字号一轮**（12 页逐页）：

| 步骤 | 真实操作 |
| --- | --- |
| 键盘 | 点输入框弹**系统键盘**，读 `wx.onKeyboardHeightChange` 的真实高度，截图后收起 |
| 下拉刷新 | 从页面顶部真实拖拽下拉，读 `onPullDownRefresh` 计数 |
| 地图 | 等瓦片加载（`bindupdated`），真实拖动 / 双击放大，读 `bindregionchange` 的 `causedBy` |
| 分享 | 点页面分享按钮；没唤起面板就开右上角「···」→「转发给朋友」，读 `onShareAppMessage` 回调与卡片标题 / 路径 / 图片 |
| 扫码签到 | 先把签到码存进系统相册，再从扫码页的相册入口选图识图，读 `wx.scanCode` 结果 |
| 订阅消息 | 点「订阅消息授权」，处理授权弹窗，读 `wx.requestSubscribeMessage` 结果 |
| 上传 | 点「从手机相册选择」→ 选图 → 完成，读 `wx.chooseMedia` + `wx.compressImage` 的原始 / 压缩后字节数 |
| 流畅度（仅低配机） | 首页与活动瀑布流各采样 10 秒（canvas 2d `requestAnimationFrame`），同时录屏 |
| 全面屏手势 | 真实横向滑动页面底部的测试条，读 scroll 回调次数，确认页面没有被系统手势弹出 |
| 自检 + 截图 | 点「兼容自检」，截一张物理分辨率整页图 |
| 返回键（安卓） | 非 tabBar 页真实按下系统返回键，按 `onUnload` 事件重新判定 |

**放大字号一轮**（仅安卓）：我 → 设置 → 界面与显示 → 字体大小 → 滑块拖到最大 →「完成」→
「需要重启微信才能使新的字体大小生效」点「确定」→ 重启小程序 → 12 页自检（这一轮只取 `font_scale`，
不再滑手势条、不再截图）→ **先导出，再恢复标准字号**。

**导出**：`getApp().exportJson()`，按 `EXPORT[i/n]` 分段写进日志，由后处理脚本重组。
导出放在恢复标准字号之前，被时长上限掐断时不丢数据；因此设备块里的 `font_size_setting` 是放大后的值，
后处理会按 `font_scale_pass.baseline_font_size` 改回标准字号，原值保留在 `font_size_setting_at_export`。

## 3. 两个云端约束（决定了脚本的写法）

1. **每次重启小程序都会先删后装**（云端启动配置 `delete_before_launch: True`），本地存储一并清空。
   所以自检结果由**脚本侧累计**，导出时合并进 JSON；采集参数与字体基线在每次重启后由脚本回填
   （`getApp().setCompat()` / `getApp().setFontBaseline()`）。
2. **直接调原生 PNG 截图会写成 0 字节**（安卓 `adb pull`、iOS WDA 直存都失败）。
   统一用框架 `capture`（物理分辨率 JPEG），安卓再补一张 `quality=95` 的高质量 JPEG；
   后处理脚本把它们统一转成合法 PNG（尺寸不变）。

## 4. 复现

```powershell
# 1) 上传被测工程为体验版（版本号递增；体验版自动跟随最新上传）
& 'C:\Program Files (x86)\Tencent\微信web开发者工具\cli.bat' upload `
    --project <repo>\fixtures\mini_app -v '0.2.x' -d '<说明>'

# 2) 上传用例（同名文件会被替换）
python tmp/minitest_api.py zip harness/minitest-case tmp/minitest-case.zip
python tmp/minitest_api.py upload tmp/minitest-case.zip

# 3) 提交任务：指定机型（model_id 来自 GET /thirdapi/device_list）
python tmp/minitest_api.py submit <plan_id> --platforms android,ios --wx-version 2 `
    --run-time 1500 --device-ids 1783,468 --desc '...'

# 4) 轮询 + 下载结果包
python tmp/minitest_api.py status <plan_id> --full
python tmp/minitest_api.py resources <plan_id> tmp/minitest-results

# 5) 后处理 → raw/ → 生成 → 门禁
python harness/postprocess_minitest.py <plan_id> tmp/minitest-results/plan-<plan_id> <repo>
python harness/ingest_device.py
python -m pytest tests -q
```

`tmp/minitest_api.py` 是 MiniTest 第三方接口的薄封装（token 只从文件读，不打印）；
提交参数 `device_ids` 对应控制台「自选机型」，免费账号只能用特殊云真机池，付费账号可用完整机型池。

## 5. 已知平台限制（如实记录）

- **分享**：体验版在云端测试账号下会先弹「请确保对方已绑定成为该小程序的体验者」；
  安卓还会被风控提示「由于小程序违规，分享功能暂时无法使用」。
  这两种情况下 `onShareAppMessage` 都已真实回调并返回卡片标题 / 路径 / 图片，`share_card` 据此判定。
- **订阅消息**：需要小程序有基本信息与类目、开通订阅消息并添加模板；模板 ID 写在
  `pages/event-detail/index.ts` 的 `SUBSCRIBE_TMPL_ID`。占位符时 `subscribe_msg` 为 `pending`。
- **字体**：微信 8.0.74 的路径是「我 → 设置 → 界面与显示 → 字体大小」；拖滑块只是预览，
  必须点「完成」，并在重启提示里点「确定」才生效。
- **扫码**：云端手机的摄像头画面是占位图，扫码走「相册识图」；相册按保存时间排序，签到码是最新一张。
  这条只在部分机型成立：小米、华为、vivo 上第一张缩略图就是签到码；三星 Galaxy A04 的相册里前两张
  都不是签到码（截图显示「未发现二维码」），这台机器的 `扫码签到` 判为问题并附证据（见 `raw/issues-sam.json`）。
- **录屏**：云端结果包只回收图片，安卓录屏文件不会被收走；流畅度以 10 秒采样数据 + 性能截图为准。
- **指定机型只扣付费额外时长**：提交接口的预检报的是「免费 + 付费」合并额度，后台创建任务时按付费额度判定。
  付费额度不够申请的上限时任务会「创建失败」，控制台给出的原因是「本次需使用 X 秒，本周剩余可用时间仅剩 Y 秒」。
  排查这类失败要先看控制台的原因，不要当成「设备不可用」。
- **时长上限**：平台按「设备数 × 单台上限」预扣，跑完按实际结算，每台最少计 10 分钟；低配机更慢，
  上限给 1500 秒（1100 秒被掐断过）。
