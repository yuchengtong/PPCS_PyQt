"""左侧模型模块树。"""

from __future__ import annotations

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QFrame, QLabel, QVBoxLayout

from ui.base_widgets import NavItemFrame


class SidebarFrame(QFrame):
    node_selected = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(220)
        vLayout = QVBoxLayout(self)
        vLayout.setContentsMargins(0, 0, 0, 0)
        vLayout.setSpacing(0)

        titleLabel = QLabel("模型模块")
        titleLabel.setObjectName("sideTitle")
        titleLabel.setContentsMargins(14, 12, 14, 6)

        rootLabel = QLabel("气力管道输送过程安全模型")
        rootLabel.setObjectName("treeRoot")
        rootLabel.setWordWrap(True)
        rootLabel.setContentsMargins(14, 8, 14, 8)

        self.navItemFrames = [
            NavItemFrame("1", "仿真模型"),
            NavItemFrame("2", "静电积累预测"),
        ]
        for index, item in enumerate(self.navItemFrames):
            item.clicked.connect(lambda i=index: self.node_selected.emit(i))

        footLabel = QLabel(
            "<b>仿真模型</b>：界面参数按单位换算写入 ANSYS Workbench 脚本 "
            "P1～P6，后台调用 Workbench 打开 Fluent，完成初始化与设定步数迭代，"
            "回读沉积率与三张云图。<br><br>"
            "<b>静电积累预测</b>：按同一输送条件算起电电流、泄漏时间常数与积累电荷 "
            "Q(t)，并与电容储能引燃判据比较，给出风险等级。<br><br>"
            "<b>计算耗时</b>：解包工程约 1 min，随后按迭代步数累计；云图每 10 步导出一帧，"
            "因此迭代步数不少于 10 步。<br>"
            "PCSM · Pneumatic Conveying Safety Model V1.0"
        )
        footLabel.setObjectName("sideFoot")
        footLabel.setWordWrap(True)
        footLabel.setTextFormat(Qt.RichText)
        footLabel.setContentsMargins(14, 10, 14, 12)
        footLabel.setAlignment(Qt.AlignLeft | Qt.AlignTop)

        vLayout.addWidget(titleLabel)
        vLayout.addWidget(rootLabel)
        for item in self.navItemFrames:
            vLayout.addWidget(item)
        vLayout.addStretch(1)
        vLayout.addWidget(footLabel)

    def set_active(self, index: int) -> None:
        for item_index, item in enumerate(self.navItemFrames):
            item.set_active(item_index == index)
