"""仿真参数校核、单位换算与 Workbench Journal 渲染。"""
from __future__ import annotations

import os
import re

from . import config, paths

PLACEHOLDER = re.compile(r"\{\{[A-Za-z0-9_]+\}\}")


def _num(value, digits=6) -> str:
    text = ("%.*f" % (digits, float(value))).rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def _as_float(raw, field: dict) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("%s 不是数值" % field["nm"]) from exc


def validate(params: dict) -> list:
    notes = []
    values = {}
    for field in config.UNITS:
        raw = params.get(field["key"], field["v"])
        try:
            value = _as_float(raw, field)
        except ValueError as exc:
            notes.append(dict(lv="bad", text=str(exc)))
            continue
        values[field["key"]] = value
        if value < field["lo"] or value > field["hi"]:
            notes.append(dict(
                lv="bad",
                text="%s %g%s 超出 %g～%g%s" % (
                    field["nm"], value, field["un"], field["lo"], field["hi"], field["un"]),
            ))
    if all(key in values for key in ("P3", "P4", "P5")):
        p3, p4, p5 = values["P3"], values["P4"], values["P5"]
        if not (p3 <= p5 <= p4):
            notes.append(dict(
                lv="bad",
                text="粒径需满足 最小 ≤ 平均 ≤ 最大（当前 %g / %g / %g mm）" % (p3, p5, p4),
            ))
    if "ITERS" in values and int(round(values["ITERS"])) < 10:
        notes.append(dict(lv="bad", text="迭代步数不足 10 步，云图不会导出"))
    return notes


def convert(params: dict) -> tuple[dict, list]:
    """界面单位 → 脚本 SI 单位。非法数值直接报错，不回退到默认值。"""
    si, rows = {}, []
    for field in config.UNITS:
        raw = params.get(field["key"], field["v"])
        value = _as_float(raw, field)
        if field.get("kind") == "int":
            value = int(round(value))
            out = value
        else:
            out = value * field["fac"]
        si[field["ph"]] = out
        rows.append(dict(
            key=field["key"], nm=field["nm"], ph=field["ph"], un=field["un"], si=field["si"],
            ui=value, value=out, text=_num(out, 6),
        ))
    return si, rows


def render(params: dict, name: str = "preview") -> tuple[str, dict]:
    if not os.path.isfile(paths.TPL_JOURNAL):
        raise FileNotFoundError("缺少脚本模板：" + paths.TPL_JOURNAL)
    notes = validate(params)
    bad = [n["text"] for n in notes if n["lv"] == "bad"]
    if bad:
        raise ValueError("参数校核未通过：" + "；".join(bad))

    with open(paths.TPL_JOURNAL, encoding="utf-8") as fh:
        text = fh.read()
    si, rows = convert(params)
    fill = dict(si)
    fill["WBZ"] = paths.ARCHIVE.replace("\\", "/")
    fill["WBPJ"] = paths.wbpj_path(name).replace("\\", "/")
    fill["PROCS"] = str(int(si["PROCS"]))
    fill["ITERS"] = str(int(si["ITERS"]))
    for ph, val in fill.items():
        text = text.replace("{{%s}}" % ph, str(val))
    left = PLACEHOLDER.findall(text)
    warnings = []
    if not os.path.isfile(paths.ARCHIVE):
        warnings.append("缺少工程归档模板：" + paths.ARCHIVE)
    return text, dict(
        name=paths.safe_name(name),
        si=si,
        rows=rows,
        left=left,
        notes=notes,
        warnings=warnings,
        archive=paths.ARCHIVE,
        wbpj=paths.wbpj_path(name),
        fluent_dir=paths.fluent_dir(name),
        journal=paths.journal_path(name),
    )


def write_journal(params: dict, name: str) -> dict:
    text, meta = render(params, name)
    if meta["left"]:
        raise ValueError("脚本仍有未替换占位符：" + "、".join(meta["left"]))
    os.makedirs(paths.run_dir(name), exist_ok=True)
    os.makedirs(paths.project_dir(name), exist_ok=True)
    with open(paths.journal_path(name), "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(text)
    meta["text"] = text
    return meta
