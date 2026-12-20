"""命令行核验计算内核，不启动界面，也不提交 Workbench。

用法（在 PPCS_PyQt 目录下）：
    .venv\\Scripts\\python.exe -m core
    .venv\\Scripts\\python.exe -m core check
    .venv\\Scripts\\python.exe -m core convert
    .venv\\Scripts\\python.exe -m core render --name CLI
    .venv\\Scripts\\python.exe -m core esd
    .venv\\Scripts\\python.exe -m core parse --file <chenjilv-rfile.out>
    .venv\\Scripts\\python.exe -m core solver --runwb2 <runwb2.exe>
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import config, esd, journal, paths, results, solver

SAMPLE_CHENJILV = os.path.join(
    os.path.dirname(paths.PKG_ROOT), "PPCS", "runs", "FINAL20", "out", "chenjilv-rfile.out"
)


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def cmd_check(args) -> int:
    params = config.defaults()
    notes = journal.validate(params)
    si, rows = journal.convert(params)
    text, meta = journal.render(params, "CLI")
    esd_out = esd.predict(esd.defaults())
    solver_info = solver.inspect(getattr(args, "runwb2", ""))
    sample_notes = []
    if os.path.isfile(SAMPLE_CHENJILV):
        sample_notes = results.inspect_deposition(results.parse_chenjilv(SAMPLE_CHENJILV))

    expected = dict(P1=60.0, P2=1.0 / 60.0, P3=0.0004, P4=0.0006, P5=0.0005, P6=12.0, PROCS=4, ITERS=20)
    convert_ok = all(abs(float(si[key]) - float(val)) < 1e-9 for key, val in expected.items())
    render_ok = not meta["left"] and "{{" not in text
    workspace_ok = meta["wbpj"].replace("\\", "/").endswith("runs/CLI/project/qlgd.wbpj")
    esd_ok = bool(esd_out.get("ok")) and esd_out.get("calibrated") is False
    jump_ok = (not os.path.isfile(SAMPLE_CHENJILV)) or any("跳" in n["text"] for n in sample_notes)

    report = dict(
        ok=convert_ok and render_ok and workspace_ok and esd_ok and jump_ok and not notes,
        validate=notes,
        convert_ok=convert_ok,
        si=si,
        rows=rows,
        render_ok=render_ok,
        leftover=meta["left"],
        wbpj=meta["wbpj"],
        archive_exists=os.path.isfile(paths.ARCHIVE),
        template_exists=os.path.isfile(paths.TPL_JOURNAL),
        esd_ok=esd_ok,
        esd=dict(level=esd_out.get("level"), ratio=esd_out.get("ratio"),
                 calibrated=esd_out.get("calibrated"), disclaimer=esd_out.get("disclaimer")),
        sample_notes=sample_notes,
        solver=solver_info,
    )
    _print(report)
    return 0 if report["ok"] else 1


def cmd_convert(_args) -> int:
    si, rows = journal.convert(config.defaults())
    _print(dict(si=si, rows=rows))
    return 0


def cmd_render(args) -> int:
    meta = journal.write_journal(config.defaults(), args.name)
    _print(dict(
        journal=meta["journal"], wbpj=meta["wbpj"], fluent_dir=meta["fluent_dir"],
        leftover=meta["left"], warnings=meta["warnings"], si=meta["si"],
    ))
    return 0


def cmd_esd(_args) -> int:
    _print(esd.predict(esd.defaults()))
    return 0


def cmd_parse(args) -> int:
    path = args.file
    fluent_dir = args.fluent_dir
    if fluent_dir:
        _print(results.load_case_results(fluent_dir))
        return 0
    if not path:
        path = SAMPLE_CHENJILV
    series = results.parse_chenjilv(path)
    _print(dict(file=path, series=series, notes=results.inspect_deposition(series)))
    return 0 if series else 1


def cmd_solver(args) -> int:
    info = solver.inspect(args.runwb2)
    _print(info)
    return 0 if info["ready"] else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="PPCS_PyQt 计算内核命令行")
    sub = parser.add_subparsers(dest="cmd")
    check_parser = sub.add_parser("check", help="核验校核、换算、渲染、静电预测和结果检查")
    check_parser.add_argument("--runwb2", default="", help="用户填写的 runwb2.exe 路径")
    sub.add_parser("convert", help="按默认参数做单位换算")
    render_parser = sub.add_parser("render", help="渲染默认参数 Journal 到 source/runs/<name>/")
    render_parser.add_argument("--name", default="CLI")
    sub.add_parser("esd", help="按默认参数做静电预测")
    parse_parser = sub.add_parser("parse", help="读取沉积率文件并做质量检查")
    parse_parser.add_argument("--file", default="")
    parse_parser.add_argument("--fluent-dir", default="")
    solver_parser = sub.add_parser("solver", help="校验用户填写的 runwb2.exe 路径")
    solver_parser.add_argument("--runwb2", default="", help="用户填写的 runwb2.exe 路径")
    args = parser.parse_args(argv)
    cmd = args.cmd or "check"
    handlers = dict(
        check=cmd_check, convert=cmd_convert, render=cmd_render,
        esd=cmd_esd, parse=cmd_parse, solver=cmd_solver,
    )
    try:
        return handlers[cmd](args)
    except (ValueError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
