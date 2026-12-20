"""静电积累预测页：参数录入、步骤表和右侧判据区。计算交给应用层。"""

from __future__ import annotations

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from application import electrostatic
from ui.base_widgets import (
    BannerLabel,
    FieldSpec,
    KeyValueListWidget,
    LineChartWidget,
    PanelFrame,
    ParameterFormWidget,
    StepTableWidget,
    action_button,
    make_scroll,
)

ESD_GROUPS = (
    (
        "一、输送条件",
        (
            FieldSpec("vin", "进风风速", "v", "m/s", "12.0", "管道入口风速"),
            FieldSpec("qm", "颗粒质量流量", "q_m", "kg/min", "1.0", "与仿真模型同一口径"),
            FieldSpec("dp", "颗粒平均粒径", "d_p", "mm", "0.5", "罗辛-拉姆勒分布均值"),
            FieldSpec("rh", "环境相对湿度", "RH", "%", "50", "影响起电强度与电荷泄漏"),
        ),
    ),
    (
        "二、时程与放电判据",
        (
            FieldSpec("t_in", "投料持续时间", "t_in", "s", "60", "起电段时长，此后按泄漏衰减"),
            FieldSpec("t_end", "预测总时长", "t_end", "s", "180", "曲线横轴长度，需 ≥ 投料时间"),
            FieldSpec("cap", "系统对地电容", "C", "pF", "200", "管道与接地体等效电容"),
            FieldSpec("mie", "粉尘最小点火能", "MIE", "mJ", "3.0", "有机粉尘常用 3～10 mJ"),
        ),
    ),
)
_ESD_FIELD_COUNT = sum(len(fields) for _, fields in ESD_GROUPS)


class ElectrostaticPageWidget(QWidget):
    status_changed = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("centerPage")
        self.nodeName = "静电积累预测"
        self._status = "就绪 · 静电积累预测"

        headerWidget = _nodeHeaderWidget()
        self.parameterFormWidget = ParameterFormWidget(ESD_GROUPS)
        paramPanelFrame = PanelFrame("参数录入", f"共 {_ESD_FIELD_COUNT} 项，带 * 为必填")
        paramPanelFrame.bodyLayout.addWidget(self.parameterFormWidget)

        self.bannerLabel = BannerLabel("参数已就绪，点击“计算预测”得到 Q(t) 曲线。")
        actionsHLayout = QHBoxLayout()
        actionsHLayout.setSpacing(8)
        self.predictButton = action_button("计算预测", "primary")
        self.resetButton = action_button("恢复默认值", "ghost")
        actionsHLayout.addWidget(self.predictButton)
        actionsHLayout.addWidget(self.resetButton)
        actionsHLayout.addStretch(1)

        self.stepTableWidget = StepTableWidget()
        stepPanelFrame = PanelFrame("计算步骤", "起电 → 泄漏 → 积累 → 判据")
        stepPanelFrame.bodyLayout.addWidget(self.stepTableWidget)
        self.calibLabel = QLabel("当前静电模型尚未用实测数据复标，结果只作工程量级参考。")
        self.calibLabel.setObjectName("noteText")
        self.calibLabel.setWordWrap(True)
        self.calibLabel.setContentsMargins(12, 8, 12, 10)
        stepPanelFrame.bodyLayout.addWidget(self.calibLabel)

        contentWidget = QWidget()
        contentWidget.setObjectName("scrollInner")
        contentVLayout = QVBoxLayout(contentWidget)
        contentVLayout.setContentsMargins(16, 14, 16, 14)
        contentVLayout.setSpacing(12)
        contentVLayout.addWidget(headerWidget)
        contentVLayout.addWidget(paramPanelFrame)
        contentVLayout.addWidget(self.bannerLabel)
        contentVLayout.addLayout(actionsHLayout)
        contentVLayout.addWidget(stepPanelFrame)
        contentVLayout.addStretch(1)

        centerWidget = QWidget()
        centerWidget.setObjectName("centerPane")
        centerVLayout = QVBoxLayout(centerWidget)
        centerVLayout.setContentsMargins(0, 0, 0, 0)
        centerVLayout.addWidget(make_scroll(contentWidget), 1)

        rightFrame = QFrame()
        rightFrame.setObjectName("rightPane")
        rightVLayout = QVBoxLayout(rightFrame)
        rightVLayout.setContentsMargins(10, 10, 10, 8)
        rightVLayout.setSpacing(10)

        self.kpiFrame = _esdKpiFrame()
        self.lineChartWidget = LineChartWidget("计算后绘制积累电荷曲线", "时间 / s", "电荷 / µC")
        self.lineChartWidget.setMinimumHeight(150)
        self.lineChartWidget.setMaximumHeight(170)
        chartPanelFrame = PanelFrame("静电积累-时间曲线", "Q(t)")
        chartPanelFrame.set_body_margins(8, 8, 8, 8)
        chartPanelFrame.bodyLayout.addWidget(self.lineChartWidget)

        self.judgeListWidget = KeyValueListWidget(
            (
                ("w", "峰值放电能量 W"),
                ("mie", "最小点火能 MIE"),
                ("ratio", "W / MIE"),
                ("qcr", "临界电荷 Q_cr"),
                ("peak_ratio", "峰值 / 临界"),
            )
        )
        judgePanelFrame = PanelFrame("放电判据")
        judgePanelFrame.set_body_margins(12, 8, 12, 10)
        judgePanelFrame.bodyLayout.addWidget(self.judgeListWidget)
        self.adviceLabel = QLabel("尚未计算")
        self.adviceLabel.setObjectName("noteText")
        self.adviceLabel.setWordWrap(True)
        judgePanelFrame.bodyLayout.addWidget(self.adviceLabel)

        self.midListWidget = KeyValueListWidget(
            (
                ("kq", "单位质量电荷 k_q"),
                ("ich", "起电电流 I"),
                ("tau", "泄漏时间常数 τ"),
                ("flow", "风速 / 质量流量"),
                ("particle", "平均粒径 / 湿度"),
                ("time", "投料 / 预测时长"),
            )
        )
        midPanelFrame = PanelFrame("中间量与工况")
        midPanelFrame.set_body_margins(12, 8, 12, 10)
        midPanelFrame.bodyLayout.addWidget(self.midListWidget)
        self.modelNoteLabel = QLabel("模型文件：source/data/models/esd_pipe_v2.json")
        self.modelNoteLabel.setObjectName("noteText")
        midPanelFrame.bodyLayout.addWidget(self.modelNoteLabel)

        rightVLayout.addWidget(self.kpiFrame)
        rightVLayout.addWidget(chartPanelFrame)
        rightVLayout.addWidget(judgePanelFrame)
        rightVLayout.addWidget(midPanelFrame)
        rightVLayout.addStretch(1)

        rightScrollArea = make_scroll(rightFrame)
        rightScrollArea.setFixedWidth(450)

        rootHLayout = QHBoxLayout(self)
        rootHLayout.setContentsMargins(0, 0, 0, 0)
        rootHLayout.setSpacing(0)
        rootHLayout.addWidget(centerWidget, 1)
        rootHLayout.addWidget(rightScrollArea)

        self.predictButton.clicked.connect(self._on_predict)
        self.resetButton.clicked.connect(self._on_reset)
        self.parameterFormWidget.changed.connect(self._on_edited)

    def status_message(self) -> str:
        return self._status

    def _on_predict(self) -> None:
        result = electrostatic.predict(self.parameterFormWidget.values())
        if not result["ok"]:
            self.bannerLabel.set_state("bad", "参数校核未通过：" + "；".join(result["notes"]))
            self._set_status("静电参数校核未通过")
            return
        self.stepTableWidget.set_rows(result["step_rows"])
        self.lineChartWidget.set_series(
            (("Q(t)", "#3aa0ff", [(pt[0], pt[1]) for pt in result["series"]]),),
            ref_value=result["q_crit"],
            ref_label="Q_cr",
        )
        for key, text in result["judge"].items():
            self.judgeListWidget.set_value(key, text)
        for key, text in result["mid"].items():
            self.midListWidget.set_value(key, text)
        self.adviceLabel.setText(result["advice"])
        self.calibLabel.setText(result["calib_text"])
        self._set_kpi("%.4g" % result["peak"], result["tone"], result["kpi_detail"])
        self.bannerLabel.set_state("warn", result["disclaimer"])
        self._set_status("静电预测完成 · 风险等级 %s" % result["level"])

    def _on_reset(self) -> None:
        self.parameterFormWidget.apply_defaults()
        self.stepTableWidget.show_placeholder()
        self.lineChartWidget.clear()
        self.judgeListWidget.reset()
        self.midListWidget.reset()
        self.adviceLabel.setText("尚未计算")
        self._set_kpi("—", "", "尚未计算")
        self.bannerLabel.set_state("idle", "已恢复默认参数，点击“计算预测”得到 Q(t) 曲线。")
        self._set_status("已恢复默认参数")

    def _on_edited(self) -> None:
        self.bannerLabel.set_state("idle", "参数已修改，点击“计算预测”刷新曲线。")
        self._set_status("参数已修改")

    def _set_kpi(self, value: str, tone: str, detail: str) -> None:
        self.kpiFrame.setProperty("tone", tone)
        self.kpiFrame.findChild(QLabel, "kpiValue").setText(value)
        pillLabel = self.kpiFrame.findChild(QLabel, "riskPill")
        pillLabel.setProperty("tone", tone)
        pillLabel.setText("" if not tone else {"ok": "低风险", "warn": "中风险", "bad": "高风险"}.get(tone, ""))
        pillLabel.setVisible(bool(tone))
        self.kpiFrame.findChild(QLabel, "kpiDetail").setText(detail)
        for widget in (self.kpiFrame, pillLabel):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def _set_status(self, text: str) -> None:
        self._status = text
        self.status_changed.emit(text)


def _nodeHeaderWidget() -> QWidget:
    headerWidget = QWidget()
    headerVLayout = QVBoxLayout(headerWidget)
    headerVLayout.setContentsMargins(0, 0, 0, 0)
    headerVLayout.setSpacing(6)
    crumbLabel = QLabel("气力管道输送过程安全模型  ›  静电积累预测")
    crumbLabel.setObjectName("crumb")
    titleHLayout = QHBoxLayout()
    titleLabel = QLabel("静电积累预测")
    titleLabel.setObjectName("nodeTitle")
    badgeLabel = QLabel("起电—泄漏—积累—判据")
    badgeLabel.setObjectName("nodeBadge")
    titleHLayout.addWidget(titleLabel)
    titleHLayout.addWidget(badgeLabel)
    titleHLayout.addStretch(1)
    descLabel = QLabel(
        "沿用仿真模型的输送条件，展示颗粒与管壁摩擦起电、电荷泄漏与积累电荷 Q(t)，"
        "并以电容储能与最小点火能比较判定放电风险。本页只负责界面，计算由应用层完成。"
    )
    descLabel.setObjectName("nodeDesc")
    descLabel.setWordWrap(True)
    headerVLayout.addWidget(crumbLabel)
    headerVLayout.addLayout(titleHLayout)
    headerVLayout.addWidget(descLabel)
    return headerWidget


def _esdKpiFrame() -> QFrame:
    kpiFrame = QFrame()
    kpiFrame.setObjectName("kpi")
    kpiVLayout = QVBoxLayout(kpiFrame)
    kpiVLayout.setContentsMargins(14, 12, 14, 12)
    kpiVLayout.setSpacing(4)
    titleHLayout = QHBoxLayout()
    titleLabel = QLabel("峰值静电积累电荷 Q_pk")
    titleLabel.setObjectName("kpiLabel")
    pillLabel = QLabel("")
    pillLabel.setObjectName("riskPill")
    pillLabel.setVisible(False)
    titleHLayout.addStretch(1)
    titleHLayout.addWidget(titleLabel)
    titleHLayout.addWidget(pillLabel)
    titleHLayout.addStretch(1)
    valueHLayout = QHBoxLayout()
    valueLabel = QLabel("—")
    valueLabel.setObjectName("kpiValue")
    unitLabel = QLabel("µC")
    unitLabel.setObjectName("kpiUnit")
    valueHLayout.addStretch(1)
    valueHLayout.addWidget(valueLabel)
    valueHLayout.addWidget(unitLabel)
    valueHLayout.addStretch(1)
    detailLabel = QLabel("尚未计算")
    detailLabel.setObjectName("kpiDetail")
    detailLabel.setAlignment(Qt.AlignCenter)
    kpiVLayout.addLayout(titleHLayout)
    kpiVLayout.addLayout(valueHLayout)
    kpiVLayout.addWidget(detailLabel)
    return kpiFrame
