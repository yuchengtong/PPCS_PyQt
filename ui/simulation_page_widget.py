"""仿真模型页：参数录入区和结果回显区。计算动作交给应用层。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from application import simulation
from ui.base_widgets import (
    BannerLabel,
    ContourCardFrame,
    FieldSpec,
    KeyValueListWidget,
    LineChartWidget,
    LogViewEdit,
    PanelFrame,
    ParameterFormWidget,
    action_button,
    make_scroll,
)

SIM_GROUPS = (
    (
        "一、颗粒投入与输送条件",
        (
            FieldSpec("P1", "颗粒投入总时间", "t_in", "min", "1.0", "注入起止时间，写入 s"),
            FieldSpec("P2", "颗粒质量流量", "q_m", "kg/min", "1.0", "DPM 总质量流量，写入 kg/s"),
            FieldSpec("P3", "颗粒最小粒径", "d_min", "mm", "0.4", "R-R 分布下限，写入 m"),
            FieldSpec("P4", "颗粒最大粒径", "d_max", "mm", "0.6", "R-R 分布上限，≥ 平均粒径"),
            FieldSpec("P5", "颗粒平均粒径", "d_avg", "mm", "0.5", "需在最小与最大之间"),
        ),
    ),
    (
        "二、进风条件",
        (FieldSpec("P6", "进风风速", "v_in", "m/s", "12.0", "inlet-qt 速度，写入 m/s"),),
    ),
    (
        "三、求解设置",
        (
            FieldSpec("PROCS", "Fluent 并行核数", "n_core", "核", "4", "同时写入求解与网格并行核数"),
            FieldSpec("ITERS", "迭代步数", "N", "步", "20", "云图每 10 步一帧，≥ 10"),
        ),
    ),
)
CLOUD_ITEMS = (
    ("traj", "颗粒轨迹云图"),
    ("dist", "颗粒分布云图"),
    ("shear", "剪切应力云图"),
)
_SIM_FIELD_COUNT = sum(len(fields) for _, fields in SIM_GROUPS)

_CONVERT_ROWS = tuple((spec.key, spec.name) for _, fields in SIM_GROUPS for spec in fields)


class SimulationPageWidget(QWidget):
    status_changed = pyqtSignal(str)
    solver_changed = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("centerPage")
        self.nodeName = "仿真模型"
        self._status = "就绪 · 仿真模型"

        headerWidget = _nodeHeaderWidget(
            "气力管道输送过程安全模型  ›  仿真模型",
            "仿真模型",
            "ANSYS Workbench + Fluent",
            "录入颗粒投入与进风条件。界面只负责展示与录入，单位换算、脚本写入和求解由应用层完成。"
            "迭代过程中回传沉积率与颗粒轨迹、颗粒分布、壁面剪切应力三张云图。",
        )

        self.parameterFormWidget = ParameterFormWidget(SIM_GROUPS)
        paramPanelFrame = PanelFrame("参数录入", f"共 {_SIM_FIELD_COUNT} 项，带 * 为必填")
        paramPanelFrame.bodyLayout.addWidget(self.parameterFormWidget)

        self.caseNameEdit = QLineEdit(_defaultCaseName())
        self.solverPathEdit = QLineEdit(simulation.load_solver_path())
        self.solverPathEdit.setPlaceholderText("请填写 runwb2.exe 的完整路径")
        self.solverBrowseButton = action_button("浏览", "ghost")
        casePanelFrame = PanelFrame("算例与求解器", "模板只读，运行时复制")
        casePanelFrame.set_body_margins(12, 8, 12, 10)
        casePanelFrame.bodyLayout.setSpacing(6)
        casePanelFrame.bodyLayout.addWidget(_caseRowWidget("算例名称", self.caseNameEdit, "作为 source/runs 下的目录名"))
        casePanelFrame.bodyLayout.addWidget(
            _solverRowWidget(self.solverPathEdit, self.solverBrowseButton)
        )
        self.solverLabel = _infoLineLabel("求解器", "请手动填写 runwb2.exe 路径")
        self.archiveLabel = _infoLineLabel("工程模板", "source/cases/template/qlgd.wbpz")
        self.journalLabel = _infoLineLabel("脚本模板", "source/cases/template/qlgd.wbjn.tpl")
        casePanelFrame.bodyLayout.addWidget(self.solverLabel)
        casePanelFrame.bodyLayout.addWidget(self.archiveLabel)
        casePanelFrame.bodyLayout.addWidget(self.journalLabel)
        solverNoteLabel = QLabel("求解器路径由用户填写，软件不再自动搜索本机安装位置。")
        solverNoteLabel.setObjectName("noteText")
        solverNoteLabel.setWordWrap(True)
        casePanelFrame.bodyLayout.addWidget(solverNoteLabel)

        self.bannerLabel = BannerLabel("参数已就绪，点击“参数校核”或“开始计算”。")
        actionsHLayout = QHBoxLayout()
        actionsHLayout.setSpacing(8)
        self.checkButton = action_button("参数校核", "normal")
        self.runButton = action_button("开始计算", "primary")
        self.stopButton = action_button("停止计算", "normal")
        self.resetButton = action_button("恢复默认值", "ghost")
        for button in (self.checkButton, self.runButton, self.stopButton, self.resetButton):
            actionsHLayout.addWidget(button)
        actionsHLayout.addStretch(1)

        self.taskPanelFrame = PanelFrame("计算任务", "未运行")
        self.taskPanelFrame.set_body_margins(12, 8, 12, 10)
        self.taskNameLabel = QLabel("—")
        self.taskNameLabel.setObjectName("taskValue")
        self.taskStageLabel = QLabel("尚未提交")
        self.taskStageLabel.setObjectName("taskMeta")
        self.taskProgressBar = QProgressBar()
        self.taskProgressBar.setObjectName("taskProgress")
        self.taskProgressBar.setRange(0, 100)
        self.taskProgressBar.setValue(0)
        self.taskProgressBar.setTextVisible(False)
        self.taskProgressBar.setFixedHeight(6)
        self.taskProgressTextLabel = QLabel("0 % · 0/0 步")
        self.taskProgressTextLabel.setObjectName("taskMeta")
        self.taskFilesLabel = QLabel("Fluent 目录文件  0")
        self.taskFilesLabel.setObjectName("taskMeta")
        self.logViewEdit = LogViewEdit()
        nameHLayout = QHBoxLayout()
        nameHLayout.addWidget(QLabel("算例"))
        nameHLayout.addWidget(self.taskNameLabel)
        nameHLayout.addStretch(1)
        nameHLayout.addWidget(self.taskStageLabel)
        progressHLayout = QHBoxLayout()
        progressHLayout.addWidget(self.taskProgressTextLabel)
        progressHLayout.addStretch(1)
        progressHLayout.addWidget(self.taskFilesLabel)
        self.taskPanelFrame.bodyLayout.addLayout(nameHLayout)
        self.taskPanelFrame.bodyLayout.addWidget(self.taskProgressBar)
        self.taskPanelFrame.bodyLayout.addLayout(progressHLayout)
        self.taskPanelFrame.bodyLayout.addWidget(self.logViewEdit)

        self.convertPanelFrame = PanelFrame("写入 Workbench 的数值", "界面单位 → 脚本 SI 单位")
        self.convertHintLabel = QLabel("点击“参数校核”后显示换算清单。")
        self.convertHintLabel.setObjectName("noteText")
        self.convertHintLabel.setContentsMargins(12, 10, 12, 10)
        self.convertListWidget = KeyValueListWidget(_CONVERT_ROWS)
        self.convertListWidget.setContentsMargins(12, 4, 12, 10)
        self.convertListWidget.hide()
        self.convertPanelFrame.bodyLayout.addWidget(self.convertHintLabel)
        self.convertPanelFrame.bodyLayout.addWidget(self.convertListWidget)

        self.historyPanelFrame = PanelFrame("历史算例", "0 个")
        self.historyPanelFrame.set_body_margins(0, 0, 0, 0)
        historyHeadHLayout = QHBoxLayout()
        historyHeadHLayout.setContentsMargins(12, 8, 12, 8)
        historyHintLabel = QLabel("点击一条记录可回看该算例的沉积率、云图和日志。")
        historyHintLabel.setObjectName("noteText")
        self.historyRefreshButton = action_button("刷新列表", "ghost")
        historyHeadHLayout.addWidget(historyHintLabel, 1)
        historyHeadHLayout.addWidget(self.historyRefreshButton)
        self.historyListWidget = QListWidget()
        self.historyListWidget.setObjectName("historyList")
        self.historyListWidget.setMinimumHeight(96)
        self.historyListWidget.setMaximumHeight(148)
        self.historyPanelFrame.bodyLayout.addLayout(historyHeadHLayout)
        self.historyPanelFrame.bodyLayout.addWidget(self.historyListWidget)

        contentWidget = QWidget()
        contentWidget.setObjectName("scrollInner")
        contentVLayout = QVBoxLayout(contentWidget)
        contentVLayout.setContentsMargins(16, 14, 16, 14)
        contentVLayout.setSpacing(12)
        contentVLayout.addWidget(headerWidget)
        contentVLayout.addWidget(paramPanelFrame)
        contentVLayout.addWidget(self.bannerLabel)
        contentVLayout.addLayout(actionsHLayout)
        contentVLayout.addWidget(casePanelFrame)
        contentVLayout.addWidget(self.taskPanelFrame)
        contentVLayout.addWidget(self.convertPanelFrame)
        contentVLayout.addWidget(self.historyPanelFrame)
        contentVLayout.addStretch(1)

        centerWidget = QWidget()
        centerWidget.setObjectName("centerPane")
        centerVLayout = QVBoxLayout(centerWidget)
        centerVLayout.setContentsMargins(0, 0, 0, 0)
        centerVLayout.addWidget(make_scroll(contentWidget), 1)

        rightFrame = QFrame()
        rightFrame.setObjectName("rightPane")
        rightFrame.setFixedWidth(450)
        rightVLayout = QVBoxLayout(rightFrame)
        rightVLayout.setContentsMargins(10, 10, 10, 8)
        rightVLayout.setSpacing(10)

        self.kpiFrame = _kpiFrame("当前物料沉积率 η", "%", "尚未提交计算")
        self.lineChartWidget = LineChartWidget("提交计算后按迭代步绘制", "迭代步数", "沉积率 / %")
        self.lineChartWidget.setMinimumHeight(140)
        self.lineChartWidget.setMaximumHeight(156)
        chartPanelFrame = PanelFrame("沉积率-迭代曲线", "chenjilv-rfile.out")
        chartPanelFrame.set_body_margins(8, 8, 8, 8)
        chartPanelFrame.bodyLayout.addWidget(self.lineChartWidget)

        cloudPanelFrame = PanelFrame("计算云图", "0/3 张")
        self.cloudPanelFrame = cloudPanelFrame
        cloudPanelFrame.set_body_margins(8, 8, 8, 8)
        cloudPanelFrame.bodyLayout.setSpacing(7)
        self.contourCardFrames = {key: ContourCardFrame(title) for key, title in CLOUD_ITEMS}
        for card in self.contourCardFrames.values():
            cloudPanelFrame.bodyLayout.addWidget(card)
        cloudNoteLabel = QLabel("云图由 Fluent 每 10 步自动导出，此处按最新帧刷新。")
        cloudNoteLabel.setObjectName("noteText")
        cloudNoteLabel.setWordWrap(True)
        cloudPanelFrame.bodyLayout.addWidget(cloudNoteLabel)

        self.monitorListWidget = KeyValueListWidget(
            (
                ("files", "监控目录文件数"),
                ("changed", "目录最后变化"),
                ("points", "迭代数据点"),
                ("project", "工程文件"),
                ("archive", "模板归档"),
            )
        )
        monitorPanelFrame = PanelFrame("监控与工程")
        monitorPanelFrame.set_body_margins(12, 8, 12, 10)
        monitorPanelFrame.bodyLayout.addWidget(self.monitorListWidget)
        self.monitorListWidget.set_value("project", "qlgd.wbpj")
        self.monitorListWidget.set_value("archive", "待检测")

        rightVLayout.addWidget(self.kpiFrame)
        rightVLayout.addWidget(chartPanelFrame)
        rightVLayout.addWidget(cloudPanelFrame)
        rightVLayout.addWidget(monitorPanelFrame)
        rightVLayout.addStretch(1)
        rightScrollArea = make_scroll(rightFrame)
        rightScrollArea.setFixedWidth(450)

        rootHLayout = QHBoxLayout(self)
        rootHLayout.setContentsMargins(0, 0, 0, 0)
        rootHLayout.setSpacing(0)
        rootHLayout.addWidget(centerWidget, 1)
        rootHLayout.addWidget(rightScrollArea)

        self.checkButton.clicked.connect(self._on_check)
        self.runButton.clicked.connect(self._on_run)
        self.stopButton.clicked.connect(self._on_stop)
        self.resetButton.clicked.connect(self._on_reset)
        self.parameterFormWidget.changed.connect(self._on_edited)
        self.caseNameEdit.textChanged.connect(self._on_edited)
        self.solverPathEdit.textChanged.connect(self._on_solver_edited)
        self.solverPathEdit.editingFinished.connect(self._save_solver_path)
        self.solverBrowseButton.clicked.connect(self._on_browse_solver)
        self.historyRefreshButton.clicked.connect(self._refresh_history)
        self.historyListWidget.itemClicked.connect(self._on_history_selected)

        self.pollTimer = QTimer(self)
        self.pollTimer.timeout.connect(self._on_poll)
        self._refresh_solver()
        self._refresh_history()

    def status_message(self) -> str:
        return self._status

    def path_message(self) -> str:
        solverState = simulation.solver_info(self._solver_path())
        if solverState["ready"]:
            solverText = "Workbench 已就绪"
        elif self._solver_path():
            solverText = "Workbench 路径无效"
        else:
            solverText = "未指定 Workbench"
        caseName = self.caseNameEdit.text().strip() or "—"
        return "%s  ·  算例 %s" % (solverText, caseName)

    def solver_ready(self) -> bool:
        return bool(simulation.solver_info(self._solver_path())["ready"])

    def solver_live_text(self) -> str:
        if self.solver_ready():
            return "Workbench 已就绪"
        if self._solver_path():
            return "Workbench 路径无效"
        return "未指定 Workbench"

    def _params(self) -> dict[str, str]:
        return self.parameterFormWidget.values()

    def _case_name(self) -> str:
        return self.caseNameEdit.text().strip() or _defaultCaseName()

    def _solver_path(self) -> str:
        return self.solverPathEdit.text().strip()

    def _refresh_solver(self) -> None:
        solverState = simulation.solver_info(self._solver_path())
        self.solverLabel.setText("求解器    %s" % solverState["text"])
        self.solverPathEdit.setProperty("state", "" if solverState["ready"] or not self._solver_path() else "invalid")
        self.solverPathEdit.style().unpolish(self.solverPathEdit)
        self.solverPathEdit.style().polish(self.solverPathEdit)
        self.archiveLabel.setText(
            "工程模板    source/cases/template/qlgd.wbpz%s"
            % ("" if solverState["archive_ok"] else "  （缺失）")
        )
        self.journalLabel.setText(
            "脚本模板    source/cases/template/qlgd.wbjn.tpl%s"
            % ("" if solverState["journal_ok"] else "  （缺失）")
        )
        self.monitorListWidget.set_value("archive", "已找到" if solverState["archive_ok"] else "缺失")
        self.monitorListWidget.set_value("project", "source/runs/%s/project/qlgd.wbpj" % self._case_name())

    def _show_convert_rows(self, rows: list) -> None:
        self.convertHintLabel.hide()
        self.convertListWidget.show()
        for row in rows:
            self.convertListWidget.set_value(row["key"], "%s %s" % (row["text"], row["si"]))

    def _on_check(self) -> None:
        result = simulation.check(self._params(), self._case_name(), self._solver_path())
        self._refresh_solver()
        if not result["ok"]:
            self.parameterFormWidget.mark_invalid(None)
            self.bannerLabel.set_state("bad", "参数校核未通过：" + "；".join(result["errors"]))
            self._set_status("参数校核未通过")
            return
        self.parameterFormWidget.mark_invalid(None)
        self._show_convert_rows(result["rows"])
        extra = ("；" + "；".join(result["warnings"])) if result["warnings"] else ""
        self.bannerLabel.set_state("ok" if not result["warnings"] else "warn", "参数校核通过，已完成单位换算。" + extra)
        self._set_status("参数校核通过")

    def _on_run(self) -> None:
        try:
            started = simulation.start(self._params(), self._case_name(), self._solver_path())
        except (ValueError, RuntimeError, FileNotFoundError) as exc:
            self.bannerLabel.set_state("bad", str(exc))
            self._set_status(str(exc))
            return
        self._show_convert_rows(started["rows"])
        self.taskNameLabel.setText(started["name"])
        self.taskPanelFrame.set_tag("计算中")
        self.bannerLabel.set_state("ok", "已提交算例 %s，正在调用 Workbench。" % started["name"])
        self._set_status("计算中 · %s" % started["name"])
        self._refresh_history()
        self.pollTimer.start(1500)
        self._on_poll()

    def _on_stop(self) -> None:
        result = simulation.stop(self._case_name())
        if result["stopped"]:
            self.bannerLabel.set_state("warn", "已停止算例 %s。" % result["name"])
            self._set_status("已停止 · %s" % result["name"])
        else:
            self.bannerLabel.set_state("warn", result.get("reason") or "算例未在运行")
            self._set_status(result.get("reason") or "算例未在运行")
        self._on_poll()

    def _on_poll(self) -> None:
        state = simulation.status(self._case_name())
        self._apply_status(state)
        if not state["running"]:
            self.pollTimer.stop()
            self._refresh_history()

    def _apply_status(self, state: dict) -> None:
        self.taskNameLabel.setText(state["name"] if state["prepared"] or state["running"] else "—")
        self.taskStageLabel.setText(state["stage"])
        self.taskProgressBar.setValue(state["progress"])
        self.taskProgressTextLabel.setText("%d %% · %d/%d 步" % (state["progress"], state["done"], state["iters"]))
        self.taskFilesLabel.setText("Fluent 目录文件  %d" % state["files"])
        self.taskPanelFrame.set_tag("计算中" if state["running"] else ("已结束" if state["finished"] else "未运行"))
        self.logViewEdit.set_lines(state["log"])
        self.monitorListWidget.set_value("files", str(state["files"]))
        self.monitorListWidget.set_value("changed", state["newest_ts"] or "—")
        self.monitorListWidget.set_value("points", str(len(state["series"])))
        self.monitorListWidget.set_value("project", state["wbpj"])
        if state["series"]:
            self.lineChartWidget.set_series((("沉积率", "#3aa0ff", [(pt[0], pt[1]) for pt in state["series"]]),))
        if state["dep"] is not None:
            detail = "第 %d 步" % state["done"]
            if state["notes"]:
                detail = state["notes"][0]["text"]
            self._set_kpi("%.2f" % state["dep"], "warn" if state["notes"] else "n", detail)
        imageMap = {item["key"]: item for item in state["images"]}
        shown = 0
        for key, card in self.contourCardFrames.items():
            image = imageMap.get(key)
            if image:
                card.set_image(Path(image["path"]), "帧 %s" % image["frame"], image["ts"])
                shown += 1
            elif not state["running"]:
                card.clear()
        self.cloudPanelFrame.set_tag("%d/3 张" % shown)
        if state["notes"] and not state["running"]:
            tone = "bad" if state["notes"][0].get("lv") == "bad" else "warn"
            self.bannerLabel.set_state(tone, state["notes"][0]["text"])
            self._set_status(state["stage"])
        elif state["finished"]:
            self._set_status(state["stage"])

    def _on_reset(self) -> None:
        self.pollTimer.stop()
        self.parameterFormWidget.apply_defaults()
        self.caseNameEdit.setText(_defaultCaseName())
        self.taskProgressBar.setValue(0)
        self.taskPanelFrame.set_tag("未运行")
        self.taskNameLabel.setText("—")
        self.taskStageLabel.setText("尚未提交")
        self.taskProgressTextLabel.setText("0 % · 0/0 步")
        self.lineChartWidget.clear()
        for card in self.contourCardFrames.values():
            card.clear()
        self.cloudPanelFrame.set_tag("0/3 张")
        self.convertListWidget.reset()
        self.convertListWidget.hide()
        self.convertHintLabel.show()
        self._set_kpi("—", "n", "尚未提交计算")
        self._refresh_solver()
        self._refresh_history()
        self.bannerLabel.set_state("idle", "已恢复默认参数，请重新校核。")
        self._set_status("已恢复默认参数")

    def _on_edited(self) -> None:
        self.bannerLabel.set_state("idle", "参数已修改，请重新校核。")
        self._set_status("参数已修改，请重新校核")

    def _on_solver_edited(self) -> None:
        self._refresh_solver()
        self.solver_changed.emit()

    def _save_solver_path(self) -> None:
        simulation.save_solver_path(self._solver_path())
        self._refresh_solver()
        self.solver_changed.emit()

    def _on_browse_solver(self) -> None:
        startDir = self._solver_path()
        selectedPath, _filter = QFileDialog.getOpenFileName(
            self,
            "选择 Workbench 求解器",
            startDir,
            "Workbench (runwb2.exe);;可执行文件 (*.exe)",
        )
        if not selectedPath:
            return
        self.solverPathEdit.setText(selectedPath)
        self._save_solver_path()

    def _set_kpi(self, value: str, tone: str, detail: str) -> None:
        self.kpiFrame.setProperty("tone", tone)
        self.kpiFrame.findChild(QLabel, "kpiValue").setText(value)
        self.kpiFrame.findChild(QLabel, "kpiDetail").setText(detail)
        self.kpiFrame.style().unpolish(self.kpiFrame)
        self.kpiFrame.style().polish(self.kpiFrame)

    def _refresh_history(self) -> None:
        runs = simulation.list_runs()
        currentName = self._case_name()
        self.historyListWidget.clear()
        for item in runs:
            depText = "—" if item["dep"] is None else "%.2f %%" % item["dep"]
            text = "%s    %s    %d/%d 步    %s" % (
                item["name"], item["stage"], item["done"], item["iters"], depText,
            )
            listItem = QListWidgetItem(text)
            listItem.setData(Qt.UserRole, item["name"])
            self.historyListWidget.addItem(listItem)
            if item["name"] == currentName:
                self.historyListWidget.setCurrentItem(listItem)
        self.historyPanelFrame.set_tag("%d 个" % len(runs))

    def _on_history_selected(self, listItem: QListWidgetItem) -> None:
        caseName = listItem.data(Qt.UserRole)
        if not caseName:
            return
        state = simulation.status(caseName)
        self.caseNameEdit.blockSignals(True)
        self.caseNameEdit.setText(caseName)
        self.caseNameEdit.blockSignals(False)
        if state["params"]:
            self.parameterFormWidget.set_values({key: str(value) for key, value in state["params"].items()})
        if state["rows"]:
            self._show_convert_rows(state["rows"])
        self._apply_status(state)
        self._refresh_solver()
        if state["running"]:
            self.pollTimer.start(1500)
            self.bannerLabel.set_state("ok", "已打开正在计算的算例 %s。" % caseName)
            self._set_status("计算中 · %s" % caseName)
        else:
            self.pollTimer.stop()
            note = state["notes"][0]["text"] if state["notes"] else "已打开历史算例 %s。" % caseName
            self.bannerLabel.set_state("warn" if state["notes"] else "ok", note)
            self._set_status("已打开历史算例 · %s" % caseName)

    def _set_status(self, text: str) -> None:
        self._status = text
        self.status_changed.emit(text)


def _defaultCaseName() -> str:
    return "PIPE" + datetime.now().strftime("%y%m%d-%H%M")


def _nodeHeaderWidget(crumb: str, title: str, badge: str, desc: str) -> QWidget:
    headerWidget = QWidget()
    headerVLayout = QVBoxLayout(headerWidget)
    headerVLayout.setContentsMargins(0, 0, 0, 0)
    headerVLayout.setSpacing(6)
    crumbLabel = QLabel(crumb)
    crumbLabel.setObjectName("crumb")
    titleHLayout = QHBoxLayout()
    titleLabel = QLabel(title)
    titleLabel.setObjectName("nodeTitle")
    badgeLabel = QLabel(badge)
    badgeLabel.setObjectName("nodeBadge")
    titleHLayout.addWidget(titleLabel)
    titleHLayout.addWidget(badgeLabel)
    titleHLayout.addStretch(1)
    descLabel = QLabel(desc)
    descLabel.setObjectName("nodeDesc")
    descLabel.setWordWrap(True)
    headerVLayout.addWidget(crumbLabel)
    headerVLayout.addLayout(titleHLayout)
    headerVLayout.addWidget(descLabel)
    return headerWidget


def _solverRowWidget(editor: QLineEdit, browseButton: QPushButton) -> QWidget:
    rowWidget = QWidget()
    rowHLayout = QHBoxLayout(rowWidget)
    rowHLayout.setContentsMargins(0, 0, 0, 0)
    nameLabel = QLabel("求解器")
    nameLabel.setFixedWidth(72)
    hintLabel = QLabel("runwb2.exe")
    hintLabel.setObjectName("noteText")
    rowHLayout.addWidget(nameLabel)
    rowHLayout.addWidget(editor, 1)
    rowHLayout.addWidget(browseButton)
    rowHLayout.addWidget(hintLabel)
    return rowWidget


def _caseRowWidget(name: str, editor: QLineEdit, hint: str) -> QWidget:
    rowWidget = QWidget()
    rowHLayout = QHBoxLayout(rowWidget)
    rowHLayout.setContentsMargins(0, 0, 0, 0)
    nameLabel = QLabel(name)
    nameLabel.setFixedWidth(72)
    hintLabel = QLabel(hint)
    hintLabel.setObjectName("noteText")
    rowHLayout.addWidget(nameLabel)
    rowHLayout.addWidget(editor, 1)
    rowHLayout.addWidget(hintLabel)
    return rowWidget


def _infoLineLabel(name: str, value: str) -> QLabel:
    infoLabel = QLabel(f"{name}    {value}")
    infoLabel.setObjectName("noteText")
    infoLabel.setWordWrap(True)
    return infoLabel


def _kpiFrame(label: str, unit: str, detail: str) -> QFrame:
    kpiFrame = QFrame()
    kpiFrame.setObjectName("kpi")
    kpiFrame.setProperty("tone", "n")
    kpiVLayout = QVBoxLayout(kpiFrame)
    kpiVLayout.setContentsMargins(14, 12, 14, 12)
    kpiVLayout.setSpacing(2)
    titleLabel = QLabel(label)
    titleLabel.setObjectName("kpiLabel")
    titleLabel.setAlignment(Qt.AlignCenter)
    valueHLayout = QHBoxLayout()
    valueLabel = QLabel("—")
    valueLabel.setObjectName("kpiValue")
    unitLabel = QLabel(unit)
    unitLabel.setObjectName("kpiUnit")
    valueHLayout.addStretch(1)
    valueHLayout.addWidget(valueLabel)
    valueHLayout.addWidget(unitLabel)
    valueHLayout.addStretch(1)
    detailLabel = QLabel(detail)
    detailLabel.setObjectName("kpiDetail")
    detailLabel.setAlignment(Qt.AlignCenter)
    kpiVLayout.addWidget(titleLabel)
    kpiVLayout.addLayout(valueHLayout)
    kpiVLayout.addWidget(detailLabel)
    return kpiFrame
