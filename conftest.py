# -*- coding: utf-8 -*-
"""pytest 公共夹具：读取 ingest 配置、矩阵、问题清单、截图清单、原始导出。"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from validators import load_matrix_rows, parse_issues  # noqa: E402


def _json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def repo_root():
    return ROOT


@pytest.fixture(scope="session")
def cfg():
    return _json("harness/ingest_config.json")


@pytest.fixture(scope="session")
def contract():
    return _json("matrix/contract.json")


@pytest.fixture(scope="session")
def devices(cfg):
    path = ROOT / cfg["devices_file"]
    assert path.exists(), "devices.json 不存在：%s（先跑 python harness/ingest_device.py）" % path
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def redact_words(contract):
    return _json(contract["redact_list"])["words"]


@pytest.fixture(scope="session")
def matrix_rows(cfg):
    rows = load_matrix_rows(ROOT, cfg)
    assert rows is not None, "矩阵 CSV 不存在：%s（先跑 python harness/ingest_device.py）" % cfg["matrix_csv"]
    return rows


@pytest.fixture(scope="session")
def manifest(cfg):
    path = ROOT / cfg["manifest"]
    assert path.exists(), "截图清单不存在：%s（先跑 python harness/ingest_device.py）" % path
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def issues(cfg):
    path = ROOT / cfg["issues_md"]
    assert path.exists(), "问题清单不存在：%s（先跑 python harness/ingest_device.py）" % path
    return parse_issues(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def issues_text(cfg):
    path = ROOT / cfg["issues_md"]
    return path.read_text(encoding="utf-8") if path.exists() else ""


@pytest.fixture(scope="session")
def matrix_text(cfg):
    path = ROOT / cfg["matrix_csv"]
    return path.read_text(encoding="utf-8-sig") if path.exists() else ""


@pytest.fixture(scope="session")
def fluency(cfg):
    fcfg = cfg.get("fluency")
    if not fcfg:
        pytest.skip("本单没有低配机流畅度记录")
    path = ROOT / fcfg["file"]
    assert path.exists(), "fluency.json 不存在：%s（先跑 python harness/ingest_device.py）" % path
    return json.loads(path.read_text(encoding="utf-8"))
