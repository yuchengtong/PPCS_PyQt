"""静电积累预测模型（起电—泄漏—积累—放电判据）。

模型链（系数集中在 source/data/models/esd_pipe_v2.json，可复标而不改代码）：

    单位质量电荷  k_q  = k0·(v/v_ref)^a_v·(d/d_ref)^a_d·exp(−b_rh·(RH−RH_ref))   [C/kg]
    起电电流      I    = k_q·q_m                                                  [A]
    泄漏时间常数  τ    = τ0·exp(−b_tau·(RH−RH_ref))                               [s]
    饱和电荷      Q_ss = I·τ                                                      [C]
    时程          Q(t) = Q_ss·(1−e^(−t/τ))              t ≤ t_in
                       = Q_peak·e^(−(t−t_in)/τ)          t > t_in
    放电能量      W    = Q²/(2C)                                                  [J]
    临界电荷      Q_cr = √(2·C·MIE)                                               [C]

当前系数按气力输送荷质比量级给定，尚未用实测数据复标。预测结果只作工程量级参考，
不能写成已验证的安全结论。
"""
from __future__ import annotations

import json
import math
import os
import time

from . import paths

FIELDS = [
    dict(g="一、输送条件"),
    dict(key="vin", ph="v_in", nm="进风风速", sym="v", un="m/s", v=12.0, lo=0.0, hi=35.0, st=0.5,
         d=2, note="管道入口风速"),
    dict(key="qm", ph="q_m", nm="颗粒质量流量", sym="q_m", un="kg/min", v=1.0, lo=0.0, hi=5.0, st=0.1,
         d=3, note="与仿真模型同一口径"),
    dict(key="dp", ph="d_p", nm="颗粒平均粒径", sym="d_p", un="mm", v=0.5, lo=0.1, hi=3.0, st=0.01,
         d=2, note="罗辛-拉姆勒分布均值"),
    dict(key="rh", ph="RH", nm="环境相对湿度", sym="RH", un="%", v=50.0, lo=5.0, hi=95.0, st=1,
         d=0, note="影响起电强度与电荷泄漏"),
    dict(g="二、时程与放电判据"),
    dict(key="t_in", ph="t_in", nm="投料持续时间", sym="t_in", un="s", v=60.0, lo=1.0, hi=3600.0, st=1,
         d=1, note="起电段时长，此后按泄漏衰减"),
    dict(key="t_end", ph="t_end", nm="预测总时长", sym="t_end", un="s", v=180.0, lo=2.0, hi=3600.0, st=5,
         d=1, note="曲线横轴长度，需 ≥ 投料时间"),
    dict(key="cap", ph="C", nm="系统对地电容", sym="C", un="pF", v=200.0, lo=20.0, hi=2000.0, st=10,
         d=0, note="管道与接地体等效电容"),
    dict(key="mie", ph="MIE", nm="粉尘最小点火能", sym="MIE", un="mJ", v=3.0, lo=0.1, hi=100.0, st=0.1,
         d=2, note="有机粉尘常用 3～10 mJ"),
]

_DEFAULT_CONST = dict(
    rho_p=1200.0,
    k0=9.0e-7,
    v_ref=10.0, d_ref=0.5, rh_ref=50.0,
    a_v=0.8, a_d=-0.3, b_rh=0.02,
    tau0=70.0, b_tau=0.035, tau_min=3.0, tau_max=900.0,
    level_low=0.3, level_mid=1.0,
)

DISCLAIMER = "当前静电模型尚未用实测数据复标，结果只作工程量级参考，不能作为已验证的安全结论。"


def _read(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def model() -> dict:
    raw = _read(paths.MODEL_FILE, {}) or {}
    const = dict(_DEFAULT_CONST)
    const.update(raw.get("const") or {})
    return dict(
        ver=raw.get("ver", "2.0.0"),
        calib=raw.get("calib", ""),
        name=raw.get("name", os.path.basename(paths.MODEL_FILE)),
        const=const,
        calibrated=False,
        disclaimer=DISCLAIMER,
    )


def defaults() -> dict:
    return {f["key"]: f["v"] for f in FIELDS if f.get("key")}


def validate(params: dict) -> tuple[dict, list]:
    values, bad = {}, []
    for field in FIELDS:
        if not field.get("key"):
            continue
        try:
            value = float(params.get(field["key"], field["v"]))
        except (TypeError, ValueError):
            bad.append("%s 不是数值" % field["nm"])
            value = field["v"]
        values[field["key"]] = value
        if value < field["lo"] or value > field["hi"]:
            bad.append("%s %.4g%s 超出 %g～%g%s" % (
                field["nm"], value, field["un"], field["lo"], field["hi"], field["un"]))
    if values.get("t_end", 0) < values.get("t_in", 0):
        bad.append("预测总时长需不小于投料持续时间")
    return values, bad


def predict(params: dict, points: int = 121) -> dict:
    values, bad = validate(params or {})
    info = model()
    if bad:
        return dict(
            ok=False, notes=bad, params=values, calibrated=False,
            disclaimer=DISCLAIMER, model=dict(name=info["name"], ver=info["ver"],
                                              calib=info["calib"], calibrated=False),
            time=time.strftime("%Y-%m-%d %H:%M:%S"),
        )

    const = info["const"]
    vin, qm, dp = values["vin"], values["qm"], values["dp"]
    rh, t_in, t_end = values["rh"], values["t_in"], values["t_end"]
    cap = values["cap"] * 1e-12
    mie = values["mie"] * 1e-3

    qs = qm / 60.0
    kq = (const["k0"] * (max(vin, 1e-6) / const["v_ref"]) ** const["a_v"]
          * (max(dp, 1e-6) / const["d_ref"]) ** const["a_d"]
          * math.exp(-const["b_rh"] * (rh - const["rh_ref"])))
    i_ch = kq * qs
    tau = const["tau0"] * math.exp(-const["b_tau"] * (rh - const["rh_ref"]))
    tau = min(max(tau, const["tau_min"]), const["tau_max"])
    q_ss = i_ch * tau
    q_peak = q_ss * (1.0 - math.exp(-t_in / tau)) if tau > 0 else q_ss

    series = []
    last = max(points, 2)
    for i in range(last):
        t = t_end * i / (last - 1.0)
        if t <= t_in:
            q = q_ss * (1.0 - math.exp(-t / tau)) if tau > 0 else q_ss
        else:
            q = q_peak * math.exp(-(t - t_in) / tau) if tau > 0 else q_peak
        series.append([round(t, 2), round(q * 1e6, 4)])

    w_peak = q_peak ** 2 / (2.0 * cap)
    q_crit = math.sqrt(2.0 * cap * mie)
    ratio = w_peak / mie if mie > 0 else 0.0
    if ratio < const["level_low"]:
        level, advice = "低", "按当前未复标模型，电荷与放电能量低于引燃判据量级"
    elif ratio < const["level_mid"]:
        level, advice = "中", "按当前未复标模型，已进入判据同一量级，建议缩短投料、提高湿度或增设泄放"
    else:
        level, advice = "高", "按当前未复标模型，达到或超过最小点火能量级，须复核接地、惰化或输送强度"

    rows = [
        dict(step="① 输运折算", nm="颗粒质量流率", sym="q_s", val=qs, un="kg/s", d=4,
             f="q_s = q_m / 60"),
        dict(step="① 输运折算", nm="单位质量电荷", sym="k_q", val=kq * 1e6, un="µC/kg", d=3,
             f="k_q = k0·(v/v_ref)^%g·(d/d_ref)^%g·e^(−%g(RH−%g))" % (
                 const["a_v"], const["a_d"], const["b_rh"], const["rh_ref"])),
        dict(step="② 起电", nm="起电电流", sym="I", val=i_ch * 1e9, un="nC/s", d=2,
             f="I = k_q·q_s"),
        dict(step="③ 泄漏", nm="泄漏时间常数", sym="τ", val=tau, un="s", d=1,
             f="τ = τ0·e^(−%g(RH−%g))，限幅 %g～%g s" % (
                 const["b_tau"], const["rh_ref"], const["tau_min"], const["tau_max"])),
        dict(step="④ 积累", nm="饱和电荷量", sym="Q_ss", val=q_ss * 1e6, un="µC", d=3,
             f="Q_ss = I·τ"),
        dict(step="④ 积累", nm="峰值电荷量", sym="Q_pk", val=q_peak * 1e6, un="µC", d=3,
             f="Q_pk = Q_ss·(1−e^(−t_in/τ))"),
        dict(step="⑤ 判据", nm="峰值放电能量", sym="W", val=w_peak * 1e3, un="mJ", d=3,
             f="W = Q²/(2C)，C = %g pF" % values["cap"]),
        dict(step="⑤ 判据", nm="临界电荷量", sym="Q_cr", val=q_crit * 1e6, un="µC", d=3,
             f="Q_cr = √(2·C·MIE)"),
    ]
    return dict(
        ok=True, branch="静电积累预测模型",
        level=level, advice=advice, ratio=round(ratio, 3),
        peak=round(q_peak * 1e6, 4), q_ss=round(q_ss * 1e6, 4),
        q_crit=round(q_crit * 1e6, 4), w_peak=round(w_peak * 1e3, 4),
        i_ch=round(i_ch * 1e9, 3), tau=round(tau, 2), kq=round(kq * 1e6, 4),
        t_peak=round(t_in, 2), t_end=round(t_end, 2),
        series=series, rows=rows, params=values, notes=[],
        calibrated=False, disclaimer=DISCLAIMER,
        model=dict(name=info["name"], ver=info["ver"], calib=info["calib"], calibrated=False),
        time=time.strftime("%Y-%m-%d %H:%M:%S"),
    )
