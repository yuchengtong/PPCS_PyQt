"""Fluent 结果读取与质量检查。

沉积率文件和云图按算例自己的 Fluent 目录读取。归档解包可能带出旧文件，
因此可用提交时刻 t0 过滤：只有 mtime 晚于 t0 的文件才算本次结果。
"""
from __future__ import annotations

import os
import re
import time

CLOUDS = [
    dict(key="traj", label="颗粒轨迹云图", prefix="animation-1"),
    dict(key="dist", label="颗粒分布云图", prefix="animation-2"),
    dict(key="shear", label="剪切应力云图", prefix="animation-3"),
]


def parse_chenjilv(path: str, t0: float = 0.0) -> list:
    """chenjilv-rfile.out：前三行为表头，之后每行 “迭代步 沉积率”。"""
    pts = []
    if not os.path.isfile(path):
        return pts
    try:
        if t0 and os.path.getmtime(path) <= t0:
            return pts
    except OSError:
        return pts
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line or not line[0].isdigit():
                    continue
                parts = line.split()
                if len(parts) < 2:
                    continue
                try:
                    pts.append([int(float(parts[0])), float(parts[1])])
                except ValueError:
                    continue
    except OSError:
        pass
    return pts


def inspect_deposition(series: list) -> list:
    """检查沉积率是否超出物理范围，以及末步是否突然跳变。"""
    notes = []
    if not series:
        return notes
    over = [pt for pt in series if pt[1] > 1.0]
    if over:
        notes.append(dict(
            lv="bad",
            text="沉积率出现大于 1 的值（最大 %.4f，出现在第 %d 步），体积分数或沉积率结果不可直接采用"
            % (max(pt[1] for pt in over), over[0][0]),
        ))
    if len(series) >= 3:
        prev2, prev1, last = series[-3][1], series[-2][1], series[-1][1]
        declining = prev1 <= prev2
        jump = last - prev1
        if declining and jump > 0.05:
            notes.append(dict(
                lv="warn",
                text="沉积率在最后一步由 %.4f 跳到 %.4f，与前序下降趋势不符，末步结果需复核"
                % (prev1, last),
            ))
    return notes


def latest_images(fluent_dir: str, t0: float = 0.0) -> tuple[list, float, int]:
    imgs, newest, count = [], 0.0, 0
    if not os.path.isdir(fluent_dir):
        return imgs, newest, count
    names = os.listdir(fluent_dir)
    count = len(names)
    files = [name for name in names if name.lower().endswith((".png", ".jpg"))]
    for cloud in CLOUDS:
        hits = []
        for name in files:
            if name.startswith(cloud["prefix"] + "_"):
                match = re.search(r"_(\d+)\.png$", name, re.I)
                hits.append((int(match.group(1)) if match else -1, name))
        if not hits:
            continue
        hits.sort(reverse=True)
        for idx, filename in hits:
            path = os.path.join(fluent_dir, filename)
            try:
                ts = os.path.getmtime(path)
                if t0 and ts <= t0:
                    break
                size = os.path.getsize(path)
            except OSError:
                break
            newest = max(newest, ts)
            imgs.append(dict(
                key=cloud["key"], label=cloud["label"], file=filename, path=path,
                frame=idx, ts=time.strftime("%H:%M:%S", time.localtime(ts)),
                mtime=ts, size=size,
            ))
            break
    return imgs, newest, count


def load_case_results(fluent_dir: str, t0: float = 0.0) -> dict:
    series = parse_chenjilv(os.path.join(fluent_dir, "chenjilv-rfile.out"), t0)
    images, newest, nfiles = latest_images(fluent_dir, t0)
    notes = inspect_deposition(series)
    return dict(
        series=series,
        series_pct=[[pt[0], pt[1] * 100.0] for pt in series],
        dep=series[-1][1] if series else None,
        images=images,
        newest=newest,
        files=nfiles,
        notes=notes,
        fluent_dir=fluent_dir,
    )
