"""PPCS_PyQt 资源与算例路径。

每个算例使用独立工作区 source/runs/<name>/project/，避免多个算例共用同一份
Workbench 工程目录，把旧云图和沉积率文件误当成当前结果。
"""
from __future__ import annotations

import os

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DIR = os.path.join(PKG_ROOT, "source")
CASES_DIR = os.path.join(SOURCE_DIR, "cases")
TPL_DIR = os.path.join(CASES_DIR, "template")
DATA_DIR = os.path.join(SOURCE_DIR, "data")
MODEL_DIR = os.path.join(DATA_DIR, "models")
RUNS_DIR = os.path.join(SOURCE_DIR, "runs")
SETTINGS_FILE = os.path.join(SOURCE_DIR, "settings.json")

ARCHIVE = os.path.join(TPL_DIR, "qlgd.wbpz")
TPL_JOURNAL = os.path.join(TPL_DIR, "qlgd.wbjn.tpl")
MODEL_FILE = os.path.join(MODEL_DIR, "esd_pipe_v2.json")

FLUENT_REL = os.path.join("qlgd_files", "dp0", "FLU", "Fluent")
CHENJILV_NAME = "chenjilv-rfile.out"


def safe_name(name: str) -> str:
    safe = "".join(c for c in (name or "") if c.isalnum() or c in "-_.").strip()
    return safe or "case"


def run_dir(name: str) -> str:
    return os.path.join(RUNS_DIR, safe_name(name))


def project_dir(name: str) -> str:
    return os.path.join(run_dir(name), "project")


def wbpj_path(name: str) -> str:
    return os.path.join(project_dir(name), "qlgd.wbpj")


def fluent_dir(name: str) -> str:
    return os.path.join(project_dir(name), FLUENT_REL)


def chenjilv_path(name: str) -> str:
    return os.path.join(fluent_dir(name), CHENJILV_NAME)


def journal_path(name: str) -> str:
    return os.path.join(run_dir(name), "run.wbjn")
