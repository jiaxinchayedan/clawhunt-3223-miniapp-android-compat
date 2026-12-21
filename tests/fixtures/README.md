# tests/fixtures/ —— 构造的假数据（仅用于验证门禁）

这里的文件**不是真机数据**，是 `build_fixtures.py` 按 `harness/ingest_config.json` 生成的构造数据，
只给 `tests/test_gate_selftest.py` 用，用来证明「真机口径门禁」本身是对的：

| 场景 | 内容 | 门禁应当 |
| --- | --- | --- |
| `pass/` | 字段齐全、判定全 pass、无问题 | 全部通过 |
| `fail_with_issue/` | 一格 fail + 一条完整问题记录（截图 + 3 步） | 全部通过 |
| `pending/` | 两格仍是 pending | 拦下 |
| `simulator/` | platform=devtools、微信 8.0.5、detail 带「模拟器/mock」 | 拦下 |
| `missing/` | 只给第一台机型的导出 | 拦下 |

- `ingest_device.py` 只读 `raw/`，不会读这里；这些文件不会进入交付矩阵。
- 自检时截图由 `test_gate_selftest.py` 在临时目录里按导出 JSON 的文件名合成占位 PNG，
  仓库里不提交任何图片。
- 重新生成：`python tests/fixtures/build_fixtures.py`
