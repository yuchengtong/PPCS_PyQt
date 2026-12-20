"""校验用户填写的 ANSYS Workbench 求解器路径。"""
from __future__ import annotations

import os

SOLVER_NAME = "runwb2.exe"


def normalize(path: str) -> str:
    text = (path or "").strip().strip('"')
    return os.path.normpath(text) if text else ""


def inspect(path: str) -> dict:
    exe = normalize(path)
    if not exe:
        return dict(
            runwb2="",
            ready=False,
            text="请手动填写 runwb2.exe 路径",
        )
    if not os.path.isfile(exe):
        return dict(
            runwb2=exe,
            ready=False,
            text="求解器路径不存在：" + exe,
        )
    if os.path.basename(exe).lower() != SOLVER_NAME:
        return dict(
            runwb2=exe,
            ready=False,
            text="请填写 Workbench 的 runwb2.exe，当前文件是：" + os.path.basename(exe),
        )
    return dict(
        runwb2=exe,
        ready=True,
        text="已指定 Workbench：" + exe,
    )
