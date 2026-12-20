"""仿真应用层：校核、准备算例、提交、停止和进度查询。"""
from __future__ import annotations

import os
import shutil
import subprocess
import time

from core import journal, paths, results, solver

from .store import now_str, read_json, write_json

CREATE_NO_WINDOW = 0x08000000


def _tasklist(args: list[str]) -> str:
    try:
        completed = subprocess.run(
            ["tasklist", *args],
            capture_output=True, text=True, encoding="gbk", errors="replace", timeout=15,
        )
        return completed.stdout or ""
    except Exception:
        return ""


def alive(pid: int) -> bool:
    if not pid:
        return False
    return str(pid) in _tasklist(["/fi", "PID eq %d" % pid, "/fo", "csv", "/nh"])


def busy_cases() -> list[str]:
    names = []
    if not os.path.isdir(paths.RUNS_DIR):
        return names
    for name in os.listdir(paths.RUNS_DIR):
        task = read_json(os.path.join(paths.run_dir(name), "task.json"), {}) or {}
        pid = int(task.get("pid") or 0)
        if pid and alive(pid):
            names.append(name)
    return names


def load_solver_path() -> str:
    data = read_json(paths.SETTINGS_FILE, {}) or {}
    return solver.normalize(str(data.get("runwb2") or ""))


def save_solver_path(path: str) -> str:
    exe = solver.normalize(path)
    data = read_json(paths.SETTINGS_FILE, {}) or {}
    data["runwb2"] = exe
    write_json(paths.SETTINGS_FILE, data)
    return exe


def solver_info(runwb2: str = "") -> dict:
    info = solver.inspect(runwb2)
    info["archive_ok"] = os.path.isfile(paths.ARCHIVE)
    info["journal_ok"] = os.path.isfile(paths.TPL_JOURNAL)
    info["archive"] = paths.ARCHIVE
    info["template"] = paths.TPL_JOURNAL
    return info


def check(params: dict, name: str = "", runwb2: str = "") -> dict:
    notes = journal.validate(params)
    bad = [item["text"] for item in notes if item["lv"] == "bad"]
    rows = []
    si = {}
    if not bad:
        try:
            si, rows = journal.convert(params)
        except ValueError as exc:
            bad.append(str(exc))
            notes.append(dict(lv="bad", text=str(exc)))
    solver_state = solver_info(runwb2)
    warnings = []
    if not solver_state["journal_ok"]:
        warnings.append("缺少脚本模板：" + paths.TPL_JOURNAL)
    if not solver_state["archive_ok"]:
        warnings.append("缺少工程归档：" + paths.ARCHIVE)
    if not solver_state["ready"]:
        warnings.append(solver_state["text"])
    return dict(
        ok=not bad,
        name=paths.safe_name(name) if name else "",
        notes=notes,
        errors=bad,
        warnings=warnings,
        si=si,
        rows=rows,
        solver=solver_state,
    )


def prepare(params: dict, name: str, runwb2: str = "") -> dict:
    checked = check(params, name, runwb2)
    if not checked["ok"]:
        raise ValueError("参数校核未通过：" + "；".join(checked["errors"]))
    meta = journal.write_journal(params, name)
    case = dict(
        name=meta["name"],
        params=params,
        si=meta["si"],
        rows=meta["rows"],
        time=now_str(),
        iters=int(meta["si"]["ITERS"]),
        procs=int(meta["si"]["PROCS"]),
        archive=meta["archive"],
        wbpj=meta["wbpj"],
        fluent_dir=meta["fluent_dir"],
        journal=meta["journal"],
        unfinished=meta["left"],
    )
    write_json(os.path.join(paths.run_dir(name), "case.json"), case)
    return dict(ok=True, check=checked, case=case, warnings=meta["warnings"] + checked["warnings"])


def start(params: dict, name: str, runwb2: str = "") -> dict:
    solver_state = solver.inspect(runwb2)
    if not solver_state["ready"]:
        raise RuntimeError(solver_state["text"])
    exe = solver_state["runwb2"]
    save_solver_path(exe)
    if not os.path.isfile(paths.ARCHIVE):
        raise RuntimeError("缺少工程归档模板：" + paths.ARCHIVE)
    running = busy_cases()
    if running:
        raise RuntimeError("已有算例在计算中（%s），请等待结束或先停止" % running[0])

    prepared = prepare(params, name, exe)
    case_name = prepared["case"]["name"]
    run_dir = paths.run_dir(case_name)
    _clear_previous_outputs(run_dir)
    bat = [
        "@echo off",
        "chcp 936 >nul",
        'cd /d "%~dp0"',
        'set "WB=%s"' % exe,
        'if not exist "%WB%" (echo missing runwb2 & pause & exit /b 1)',
        '"%WB%" -B -R "run.wbjn"',
        "echo exit=%%errorlevel%% > exit_code.txt",
        "pause",
    ]
    with open(os.path.join(run_dir, "run_case.bat"), "w", encoding="gbk", errors="replace") as fh:
        fh.write("\r\n".join(bat) + "\r\n")

    log = open(os.path.join(run_dir, "run.log"), "wb")
    proc = subprocess.Popen(
        [exe, "-B", "-R", "run.wbjn"],
        cwd=run_dir,
        stdout=log,
        stderr=subprocess.STDOUT,
        creationflags=CREATE_NO_WINDOW,
    )
    write_json(os.path.join(run_dir, "task.json"), dict(
        pid=proc.pid,
        started=time.time(),
        started_str=now_str(),
        iters=prepared["case"]["iters"],
    ))
    return dict(
        ok=True,
        name=case_name,
        dir=run_dir,
        pid=proc.pid,
        started=now_str(),
        iters=prepared["case"]["iters"],
        procs=prepared["case"]["procs"],
        rows=prepared["case"]["rows"],
        si=prepared["case"]["si"],
        warnings=prepared["warnings"],
    )


def stop(name: str) -> dict:
    task = read_json(os.path.join(paths.run_dir(name), "task.json"), {}) or {}
    pid = int(task.get("pid") or 0)
    if pid and alive(pid):
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=30)
        task["stopped"] = True
        task["ended"] = time.time()
        write_json(os.path.join(paths.run_dir(name), "task.json"), task)
        return dict(ok=True, stopped=True, pid=pid, name=paths.safe_name(name))
    return dict(ok=True, stopped=False, reason="算例未在运行", name=paths.safe_name(name))


def _after_submit(path: str, t0: float) -> bool:
    if not t0:
        return True
    try:
        return os.path.getmtime(path) > t0
    except OSError:
        return False


def _fluent_logs(run_dir: str, t0: float = 0.0) -> list[str]:
    names = []
    if not os.path.isdir(run_dir):
        return names
    for name in sorted(os.listdir(run_dir)):
        if not (name.startswith("fluent-") and name.endswith(".log")):
            continue
        if _after_submit(os.path.join(run_dir, name), t0):
            names.append(name)
    return names


def _clear_previous_outputs(run_dir: str) -> None:
    if not os.path.isdir(run_dir):
        return
    for name in os.listdir(run_dir):
        if name.startswith("fluent-") and name.endswith(".log"):
            try:
                os.remove(os.path.join(run_dir, name))
            except OSError:
                pass
    out_dir = os.path.join(run_dir, "out")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir, ignore_errors=True)


def _read_log(run_dir: str, t0: float = 0.0) -> list[str]:
    lines = []
    path = os.path.join(run_dir, "run.log")
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines.extend(line.rstrip() for line in fh.readlines()[-40:] if line.strip())
        except OSError:
            pass
    for name in _fluent_logs(run_dir, t0):
        try:
            with open(os.path.join(run_dir, name), encoding="utf-8", errors="replace") as fh:
                extra = [line.rstrip() for line in fh.readlines() if line.strip()]
        except OSError:
            continue
        if extra:
            lines.append("%s:" % name)
            lines.extend(extra[-10:])
    return lines[-40:]


def _failure_notes(run_dir: str, series: list, running: bool, t0: float = 0.0) -> list:
    notes = []
    if running or series:
        return notes
    if _fluent_logs(run_dir, t0):
        notes.append(dict(
            lv="bad",
            text="Fluent 异常退出，未写出本次迭代结果。请检查求解器许可证是否可用，并查看算例目录中的 fluent 日志。",
        ))
    return notes


def _snapshot(name: str, images: list, series: list, iters: int, t0: float = 0.0) -> None:
    run_dir = paths.run_dir(name)
    fluent_dir = paths.fluent_dir(name)
    if not os.path.isdir(fluent_dir):
        return
    out_dir = os.path.join(run_dir, "out")
    try:
        os.makedirs(out_dir, exist_ok=True)
        prefixes = [cloud["prefix"] for cloud in results.CLOUDS] + ["chenjilv-rfile.out"]
        copied = []
        for filename in os.listdir(fluent_dir):
            if not (any(filename.startswith(prefix) for prefix in prefixes) and filename.lower().endswith((".png", ".out"))):
                continue
            src = os.path.join(fluent_dir, filename)
            if not _after_submit(src, t0):
                continue
            shutil.copy2(src, os.path.join(out_dir, filename))
            copied.append(filename)
        for filename in os.listdir(out_dir):
            if filename == "snapshot.json" or filename in copied:
                continue
            if any(filename.startswith(prefix) for prefix in prefixes) and filename.lower().endswith((".png", ".out")):
                os.remove(os.path.join(out_dir, filename))
        write_json(os.path.join(out_dir, "snapshot.json"), dict(
            name=paths.safe_name(name),
            iters=iters,
            done=series[-1][0] if series else 0,
            dep=series[-1][1] if series else None,
            images=[item["file"] for item in images],
            time=now_str(),
        ))
    except OSError:
        pass


def _load_results(name: str, t0: float) -> dict:
    loaded = results.load_case_results(paths.fluent_dir(name), t0)
    if loaded["series"] or loaded["images"]:
        loaded["source"] = "fluent"
        return loaded
    archived = results.load_case_results(os.path.join(paths.run_dir(name), "out"), 0.0)
    if archived["series"] or archived["images"]:
        archived["source"] = "archive"
        return archived
    loaded["source"] = "fluent"
    return loaded


def status(name: str) -> dict:
    run_dir = paths.run_dir(name)
    case = read_json(os.path.join(run_dir, "case.json"), {}) or {}
    task = read_json(os.path.join(run_dir, "task.json"), {}) or {}
    iters = int(task.get("iters") or case.get("iters") or 0)
    pid = int(task.get("pid") or 0)
    running = alive(pid)
    started = task.get("started")
    t0 = float(started) if started else 0.0
    loaded = _load_results(name, t0)
    series_pct = loaded["series_pct"]
    done = series_pct[-1][0] if series_pct else 0
    elapsed = round(time.time() - started, 1) if started else None

    if not running and task and started and not task.get("ended"):
        candidates = []
        for path in (os.path.join(run_dir, "run.log"), paths.wbpj_path(name)):
            try:
                if os.path.isfile(path):
                    candidates.append(os.path.getmtime(path))
            except OSError:
                pass
        ended = max(candidates) if candidates else time.time()
        task["ended"] = max(float(ended), float(started))
        write_json(os.path.join(run_dir, "task.json"), task)
    if elapsed is not None and task.get("ended"):
        elapsed = round(max(0.0, float(task["ended"]) - float(started)), 1)

    if running:
        stage = "Workbench 已启动，正在解包工程并调用 Fluent"
        if loaded["images"]:
            stage = "Fluent 迭代中，云图已写出（%d/%d 步）" % (done, iters or done)
        elif series_pct:
            stage = "Fluent 迭代中（%d/%d）" % (done, iters or done)
    elif task:
        if task.get("stopped"):
            stage = "任务已停止"
        elif done:
            stage = "任务已结束"
        else:
            stage = "任务已退出，未读到迭代数据"
            if _failure_notes(run_dir, loaded["series"], running, t0):
                stage = "任务已退出，Fluent 未完成求解"
    elif case:
        stage = "算例已准备，尚未提交求解"
    else:
        stage = "尚未提交"

    if (
        not running
        and task
        and loaded.get("source") == "fluent"
        and (loaded["images"] or loaded["series"])
    ):
        _snapshot(name, loaded["images"], loaded["series"], iters, t0)

    dep_pct = series_pct[-1][1] if series_pct else None
    return dict(
        ok=True,
        name=paths.safe_name(name),
        dir=run_dir,
        running=running,
        finished=bool(task) and not running,
        prepared=bool(case),
        iters=iters,
        done=done,
        progress=int(min(100, round(100.0 * done / iters))) if iters else 0,
        stage=stage,
        elapsed_s=elapsed,
        files=loaded["files"],
        newest_ts=time.strftime("%H:%M:%S", time.localtime(loaded["newest"])) if loaded["newest"] else "",
        images=loaded["images"],
        series=series_pct,
        dep=dep_pct,
        notes=loaded["notes"] + _failure_notes(run_dir, loaded["series"], running, t0),
        params=case.get("params", {}),
        rows=case.get("rows", []),
        si=case.get("si", {}),
        started=task.get("started_str", ""),
        log=_read_log(run_dir, t0),
        fluent_dir=paths.fluent_dir(name),
        wbpj=paths.wbpj_path(name),
        archive=paths.ARCHIVE,
        result_source=loaded.get("source", "fluent"),
    )


def list_runs() -> list:
    items = []
    if not os.path.isdir(paths.RUNS_DIR):
        return items
    for name in os.listdir(paths.RUNS_DIR):
        if os.path.isdir(paths.run_dir(name)):
            item = status(name)
            case = read_json(os.path.join(paths.run_dir(name), "case.json"), {}) or {}
            items.append(dict(
                name=item["name"], done=item["done"], iters=item["iters"],
                running=item["running"], finished=item["finished"],
                stage=item["stage"], time=item["started"] or case.get("time") or "",
                dep=item["dep"], prepared=item["prepared"],
            ))
    items.sort(key=lambda item: (1 if item["running"] else 0, item["time"] or ""), reverse=True)
    return items
