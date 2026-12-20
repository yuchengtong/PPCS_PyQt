"""仿真参数定义与单位换算表。

界面单位与 Workbench 脚本 P1～P6 的 SI 单位不同，换算关系集中在这里。
"""

APP = dict(
    key="pipe",
    name="气力管道输送过程安全模型软件",
    en="Pneumatic Conveying Safety Model",
    abbr="PCSM",
    ver="1.0",
    solver="ANSYS Workbench 2022 R2 + Fluent",
)

FIELDS = [
    dict(g="一、颗粒投入与输送条件"),
    dict(key="P1", ph="P1", nm="颗粒投入总时间", sym="t_in", un="min", si="s", fac=60.0,
         v=1.0, lo=0.1, hi=60.0, st=0.1, d=1,
         note="注入起止时间，写入 s"),
    dict(key="P2", ph="P2", nm="颗粒质量流量", sym="q_m", un="kg/min", si="kg/s", fac=1 / 60.0,
         v=1.0, lo=0.1, hi=10.0, st=0.1, d=3,
         note="DPM 总质量流量，写入 kg/s"),
    dict(key="P3", ph="P3", nm="颗粒最小粒径", sym="d_min", un="mm", si="m", fac=0.001,
         v=0.4, lo=0.05, hi=5.0, st=0.01, d=2,
         note="R-R 分布下限，写入 m"),
    dict(key="P4", ph="P4", nm="颗粒最大粒径", sym="d_max", un="mm", si="m", fac=0.001,
         v=0.6, lo=0.05, hi=5.0, st=0.01, d=2,
         note="R-R 分布上限，≥ 平均粒径"),
    dict(key="P5", ph="P5", nm="颗粒平均粒径", sym="d_avg", un="mm", si="m", fac=0.001,
         v=0.5, lo=0.05, hi=5.0, st=0.01, d=2,
         note="需在最小与最大之间"),
    dict(g="二、进风条件"),
    dict(key="P6", ph="P6", nm="进风风速", sym="v_in", un="m/s", si="m/s", fac=1.0,
         v=12.0, lo=0.0, hi=40.0, st=0.5, d=2,
         note="inlet-qt 速度，写入 m/s"),
    dict(g="三、求解设置"),
    dict(key="PROCS", ph="PROCS", nm="Fluent 并行核数", sym="n_core", un="核", si="核", fac=1.0,
         v=4, lo=1, hi=16, st=1, d=0, kind="int",
         note="同时写入求解与网格并行核数"),
    dict(key="ITERS", ph="ITERS", nm="迭代步数", sym="N", un="步", si="步", fac=1.0,
         v=20, lo=10, hi=5000, st=10, d=0, kind="int",
         note="云图每 10 步一帧，≥ 10"),
]

UNITS = [f for f in FIELDS if f.get("ph")]
BY_KEY = {f["key"]: f for f in FIELDS if f.get("key")}


def defaults() -> dict:
    return {f["key"]: f["v"] for f in UNITS}
