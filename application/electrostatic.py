"""静电预测应用层：调用内核并把结果整理成界面可直接显示的数据。"""
from __future__ import annotations

from core import esd, paths


def _fmt(value, digits: int) -> str:
    text = "%.*f" % (digits, float(value))
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def predict(params: dict) -> dict:
    raw = esd.predict(params or {})
    info = esd.model()
    if not raw.get("ok"):
        return dict(
            ok=False,
            notes=raw.get("notes") or [],
            disclaimer=raw.get("disclaimer") or esd.DISCLAIMER,
            calibrated=False,
            model_file=paths.MODEL_FILE,
            model=raw.get("model") or dict(name=info["name"], ver=info["ver"], calibrated=False),
        )

    level = raw["level"]
    tone = {"低": "ok", "中": "warn", "高": "bad"}.get(level, "warn")
    step_rows = [
        (row["step"], row["nm"], row["sym"], _fmt(row["val"], row["d"]), row["un"], row["f"])
        for row in raw["rows"]
    ]
    peak_ratio = (raw["peak"] / raw["q_crit"]) if raw["q_crit"] else 0.0
    return dict(
        ok=True,
        level=level,
        tone=tone,
        advice=raw["advice"],
        disclaimer=raw["disclaimer"],
        calibrated=False,
        peak=raw["peak"],
        q_crit=raw["q_crit"],
        w_peak=raw["w_peak"],
        ratio=raw["ratio"],
        series=raw["series"],
        step_rows=step_rows,
        judge=dict(
            w="%s mJ" % _fmt(raw["w_peak"], 3),
            mie="%s mJ" % _fmt(raw["params"]["mie"], 2),
            ratio=_fmt(raw["ratio"], 3),
            qcr="%s µC" % _fmt(raw["q_crit"], 3),
            peak_ratio=_fmt(peak_ratio, 3),
        ),
        mid=dict(
            kq="%s µC/kg" % _fmt(raw["kq"], 4),
            ich="%s nC/s" % _fmt(raw["i_ch"], 3),
            tau="%s s" % _fmt(raw["tau"], 2),
            flow="%s m/s  /  %s kg/min" % (_fmt(raw["params"]["vin"], 2), _fmt(raw["params"]["qm"], 3)),
            particle="%s mm  /  %s %%" % (_fmt(raw["params"]["dp"], 2), _fmt(raw["params"]["rh"], 0)),
            time="%s s  /  %s s" % (_fmt(raw["params"]["t_in"], 1), _fmt(raw["params"]["t_end"], 1)),
        ),
        kpi_detail="未复标模型 · 风险等级 %s · W/MIE = %s" % (level, _fmt(raw["ratio"], 3)),
        calib_text="%s  模型 %s %s。%s" % (
            raw["disclaimer"], info["name"], info["ver"], info.get("calib") or "",
        ),
        model_file=paths.MODEL_FILE,
        params=raw["params"],
        notes=[],
    )
