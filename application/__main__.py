"""命令行核验应用层，默认不启动 Workbench。

用法（在 PPCS_PyQt 目录下）：
    .venv\\Scripts\\python.exe -m application
    .venv\\Scripts\\python.exe -m application check
    .venv\\Scripts\\python.exe -m application prepare --name CLI
    .venv\\Scripts\\python.exe -m application esd
    .venv\\Scripts\\python.exe -m application status --name CLI
    .venv\\Scripts\\python.exe -m application solver --runwb2 <runwb2.exe>
    .venv\\Scripts\\python.exe -m application runs
"""
from __future__ import annotations

import argparse
import json
import sys

from core import config, esd

from . import electrostatic, simulation


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _runwb2(args) -> str:
    return getattr(args, "runwb2", "") or simulation.load_solver_path()


def cmd_check(args) -> int:
    result = simulation.check(config.defaults(), "CLI", _runwb2(args))
    _print(result)
    return 0 if result["ok"] else 1


def cmd_prepare(args) -> int:
    _print(simulation.prepare(config.defaults(), args.name, simulation.load_solver_path()))
    return 0


def cmd_esd(_args) -> int:
    result = electrostatic.predict(esd.defaults())
    _print(result)
    return 0 if result["ok"] else 1


def cmd_status(args) -> int:
    _print(simulation.status(args.name))
    return 0


def cmd_solver(args) -> int:
    info = simulation.solver_info(_runwb2(args))
    _print(info)
    return 0 if info["ready"] else 1


def cmd_runs(_args) -> int:
    _print(simulation.list_runs())
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="PPCS_PyQt 应用层命令行")
    sub = parser.add_subparsers(dest="cmd")
    check_parser = sub.add_parser("check", help="校核默认仿真参数并给出换算清单")
    check_parser.add_argument("--runwb2", default="", help="用户填写的 runwb2.exe 路径")
    prepare_parser = sub.add_parser("prepare", help="校核并写入算例脚本，不启动求解")
    prepare_parser.add_argument("--name", default="CLI")
    sub.add_parser("esd", help="按默认参数做静电预测")
    status_parser = sub.add_parser("status", help="查询算例进度")
    status_parser.add_argument("--name", default="CLI")
    solver_parser = sub.add_parser("solver", help="校验用户填写的求解器路径")
    solver_parser.add_argument("--runwb2", default="", help="用户填写的 runwb2.exe 路径")
    sub.add_parser("runs", help="列出历史算例")
    args = parser.parse_args(argv)
    cmd = args.cmd or "check"
    handlers = dict(
        check=cmd_check, prepare=cmd_prepare, esd=cmd_esd,
        status=cmd_status, solver=cmd_solver, runs=cmd_runs,
    )
    try:
        return handlers[cmd](args)
    except (ValueError, RuntimeError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
