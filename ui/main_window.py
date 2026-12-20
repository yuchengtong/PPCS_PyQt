"""主窗口：顶栏、模块树、两个节点页和底栏。"""
from datetime import datetime

from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ui.electrostatic_page_widget import ElectrostaticPageWidget
from ui.sidebar_frame import SidebarFrame
from ui.simulation_page_widget import SimulationPageWidget

APP_NAME = "气力管道输送过程安全模型软件"
APP_VERSION = "V1.0"


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1440, 900)
        self.setMinimumSize(1180, 720)

        rootWidget = QWidget()
        rootWidget.setObjectName("appRoot")
        vLayout = QVBoxLayout(rootWidget)
        vLayout.setContentsMargins(0, 0, 0, 0)
        vLayout.setSpacing(0)
        headerFrame = QFrame()
        headerFrame.setObjectName("headerBar")
        headerFrame.setFixedHeight(46)
        headerHLayout = QHBoxLayout(headerFrame)
        headerHLayout.setContentsMargins(16, 0, 16, 0)
        headerHLayout.setSpacing(10)

        logoFrame = QFrame()
        logoFrame.setObjectName("logoMark")
        logoFrame.setFixedSize(22, 22)
        logoHLayout = QHBoxLayout(logoFrame)
        logoHLayout.setContentsMargins(0, 0, 0, 0)
        logoLabel = QLabel("管")
        logoLabel.setObjectName("logoText")
        logoLabel.setAlignment(Qt.AlignCenter)
        logoHLayout.addWidget(logoLabel)

        titleLabel = QLabel(APP_NAME)
        titleLabel.setObjectName("appTitle")
        versionLabel = QLabel(APP_VERSION)
        versionLabel.setObjectName("appVersion")
        liveDotLabel = QLabel("●")
        liveDotLabel.setObjectName("liveDot")
        self.liveTextLabel = QLabel("应用层已加载")
        self.liveTextLabel.setObjectName("liveText")

        headerHLayout.addWidget(logoFrame)
        headerHLayout.addWidget(titleLabel)
        headerHLayout.addWidget(versionLabel)
        headerHLayout.addStretch(1)
        headerHLayout.addWidget(liveDotLabel)
        headerHLayout.addWidget(self.liveTextLabel)
        vLayout.addWidget(headerFrame)

        hLayout = QHBoxLayout()
        hLayout.setContentsMargins(0, 0, 0, 0)
        hLayout.setSpacing(0)
        self.sidebarFrame = SidebarFrame()
        self.stackedWidget = QStackedWidget()
        self.stackedWidget.setObjectName("pageStack")
        self.simulationPageWidget = SimulationPageWidget()
        self.electrostaticPageWidget = ElectrostaticPageWidget()
        self.stackedWidget.addWidget(self.simulationPageWidget)
        self.stackedWidget.addWidget(self.electrostaticPageWidget)
        hLayout.addWidget(self.sidebarFrame)
        hLayout.addWidget(self.stackedWidget, 1)
        vLayout.addLayout(hLayout, 1)

        footerFrame = QFrame()
        footerFrame.setObjectName("statusBar")
        footerFrame.setFixedHeight(26)
        footerHLayout = QHBoxLayout(footerFrame)
        footerHLayout.setContentsMargins(14, 0, 14, 0)
        self.statusTextLabel = QLabel("就绪")
        self.statusTextLabel.setObjectName("statusText")
        self.statusPathLabel = QLabel("应用层 · 等待校核")
        self.statusPathLabel.setObjectName("statusPath")
        self.statusClockLabel = QLabel()
        self.statusClockLabel.setObjectName("statusClock")
        footerHLayout.addWidget(self.statusTextLabel)
        footerHLayout.addWidget(self.statusPathLabel, 1)
        footerHLayout.addWidget(self.statusClockLabel)
        vLayout.addWidget(footerFrame)
        self.setCentralWidget(rootWidget)

        self.sidebarFrame.node_selected.connect(self._show_page)
        self.simulationPageWidget.status_changed.connect(self.statusTextLabel.setText)
        self.simulationPageWidget.solver_changed.connect(self._refresh_solver)
        self.electrostaticPageWidget.status_changed.connect(self.statusTextLabel.setText)
        self._show_page(0)

        self.clockTimer = QTimer(self)
        self.clockTimer.timeout.connect(self._tick)
        self.clockTimer.start(1000)
        self._refresh_solver()
        self._tick()

    def _show_page(self, index: int) -> None:
        if index < 0:
            return
        self.sidebarFrame.set_active(index)
        self.stackedWidget.setCurrentIndex(index)
        page = self.stackedWidget.currentWidget()
        self.statusTextLabel.setText(page.status_message())
        self.statusPathLabel.setText(self.simulationPageWidget.path_message())

    def _refresh_solver(self) -> None:
        self.liveTextLabel.setText(self.simulationPageWidget.solver_live_text())
        self.statusPathLabel.setText(self.simulationPageWidget.path_message())

    def _tick(self) -> None:
        self.statusClockLabel.setText(datetime.now().strftime("%Y/%m/%d %H:%M:%S"))
        self.statusPathLabel.setText(self.simulationPageWidget.path_message())

