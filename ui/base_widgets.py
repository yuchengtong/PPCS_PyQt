"""界面层可复用控件。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


def refresh_style(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def action_button(text: str, role: str) -> QPushButton:
    button = QPushButton(text)
    button.setProperty("role", role)
    button.setCursor(Qt.PointingHandCursor)
    button.setFixedHeight(30)
    return button


def make_scroll(inner: QWidget) -> QScrollArea:
    scrollArea = QScrollArea()
    scrollArea.setWidgetResizable(True)
    scrollArea.setFrameShape(QFrame.NoFrame)
    scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    scrollArea.setWidget(inner)
    return scrollArea


class BannerLabel(QLabel):
    def __init__(self, text: str, state: str = "idle") -> None:
        super().__init__()
        self.setObjectName("banner")
        self.setWordWrap(True)
        self.set_state(state, text)

    def set_state(self, state: str, text: str) -> None:
        self.setProperty("state", state)
        self.setText(text)
        refresh_style(self)


class PanelFrame(QFrame):
    def __init__(self, title: str, tag: str = "") -> None:
        super().__init__()
        self.setObjectName("panel")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        vLayout = QVBoxLayout(self)
        vLayout.setContentsMargins(0, 0, 0, 0)
        vLayout.setSpacing(0)

        headerFrame = QFrame()
        headerFrame.setObjectName("panelHeader")
        headerHLayout = QHBoxLayout(headerFrame)
        headerHLayout.setContentsMargins(12, 8, 12, 8)
        self.titleLabel = QLabel(title)
        self.titleLabel.setObjectName("panelTitle")
        self.tagLabel = QLabel(tag)
        self.tagLabel.setObjectName("panelTag")
        self.tagLabel.setVisible(bool(tag))
        headerHLayout.addWidget(self.titleLabel)
        headerHLayout.addStretch(1)
        headerHLayout.addWidget(self.tagLabel)

        bodyWidget = QWidget()
        self.bodyLayout = QVBoxLayout(bodyWidget)
        self.bodyLayout.setContentsMargins(0, 0, 0, 0)
        self.bodyLayout.setSpacing(0)
        vLayout.addWidget(headerFrame)
        vLayout.addWidget(bodyWidget)

    def set_tag(self, text: str) -> None:
        self.tagLabel.setText(text)
        self.tagLabel.setVisible(bool(text))

    def set_body_margins(self, left: int, top: int, right: int, bottom: int) -> None:
        self.bodyLayout.setContentsMargins(left, top, right, bottom)


class NavItemFrame(QFrame):
    clicked = pyqtSignal()

    def __init__(self, number: str, text: str) -> None:
        super().__init__()
        self.setObjectName("navItem")
        self.setFixedHeight(36)
        self.setCursor(Qt.PointingHandCursor)
        hLayout = QHBoxLayout(self)
        hLayout.setContentsMargins(18, 0, 12, 0)
        hLayout.setSpacing(8)
        self.numLabel = QLabel(number)
        self.numLabel.setObjectName("navNum")
        self.numLabel.setFixedSize(16, 16)
        self.numLabel.setAlignment(Qt.AlignCenter)
        self.textLabel = QLabel(text)
        self.textLabel.setObjectName("navText")
        hLayout.addWidget(self.numLabel)
        hLayout.addWidget(self.textLabel)
        hLayout.addStretch(1)
        self.set_active(False)

    def set_active(self, active: bool) -> None:
        self.setProperty("active", active)
        refresh_style(self)
        refresh_style(self.numLabel)
        refresh_style(self.textLabel)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


@dataclass(frozen=True)
class FieldSpec:
    key: str
    name: str
    symbol: str
    unit: str
    default: str
    hint: str


class ParameterFormWidget(QWidget):
    changed = pyqtSignal()

    def __init__(self, groups: Sequence[tuple[str, tuple[FieldSpec, ...]]]) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.valueEdits: dict[str, QLineEdit] = {}
        self.fieldSpecs: dict[str, FieldSpec] = {}
        gridLayout = QGridLayout(self)
        gridLayout.setContentsMargins(0, 0, 0, 0)
        gridLayout.setHorizontalSpacing(0)
        gridLayout.setVerticalSpacing(0)
        gridLayout.setColumnStretch(0, 28)
        gridLayout.setColumnStretch(1, 16)
        gridLayout.setColumnStretch(2, 10)
        gridLayout.setColumnStretch(3, 10)
        gridLayout.setColumnStretch(4, 36)

        for column, text in enumerate(("参数名称", "数值", "单位", "变量", "说明")):
            headerLabel = QLabel(text)
            headerLabel.setObjectName("columnHeader")
            headerLabel.setContentsMargins(10, 7, 10, 7)
            gridLayout.addWidget(headerLabel, 0, column)

        row = 1
        for group_name, fields in groups:
            groupLabel = QLabel(group_name)
            groupLabel.setObjectName("groupTitle")
            groupLabel.setContentsMargins(10, 6, 10, 6)
            gridLayout.addWidget(groupLabel, row, 0, 1, 5)
            row += 1
            for spec in fields:
                self.fieldSpecs[spec.key] = spec
                nameLabel = QLabel(f'{spec.name}<span style="color:#e06666"> *</span>')
                nameLabel.setObjectName("fieldName")
                nameLabel.setTextFormat(Qt.RichText)
                gridLayout.addWidget(_cellFrame(nameLabel, expand=True), row, 0)
                gridLayout.addWidget(self._edit_cell(spec), row, 1)
                unitLabel = QLabel(spec.unit)
                unitLabel.setObjectName("unitText")
                gridLayout.addWidget(_cellFrame(unitLabel), row, 2)
                symbolLabel = QLabel(spec.symbol)
                symbolLabel.setObjectName("symbolText")
                gridLayout.addWidget(_cellFrame(symbolLabel), row, 3)
                hintLabel = QLabel(spec.hint)
                hintLabel.setObjectName("hintText")
                hintLabel.setWordWrap(True)
                gridLayout.addWidget(_cellFrame(hintLabel, expand=True), row, 4)
                row += 1

    def values(self) -> dict[str, str]:
        return {key: edit.text().strip() for key, edit in self.valueEdits.items()}

    def set_values(self, values: dict[str, str]) -> None:
        for key, text in values.items():
            edit = self.valueEdits.get(key)
            if edit is None:
                continue
            edit.blockSignals(True)
            edit.setText(text)
            edit.blockSignals(False)

    def apply_defaults(self) -> None:
        for key, edit in self.valueEdits.items():
            edit.blockSignals(True)
            edit.setText(self.fieldSpecs[key].default)
            edit.blockSignals(False)
        self.mark_invalid(None)

    def mark_invalid(self, key: str | None) -> None:
        for name, edit in self.valueEdits.items():
            edit.setProperty("state", "invalid" if name == key else "")
            refresh_style(edit)

    def _edit_cell(self, spec: FieldSpec) -> QFrame:
        valueEdit = QLineEdit(spec.default)
        valueEdit.setFixedSize(118, 26)
        valueEdit.setAlignment(Qt.AlignRight)
        valueEdit.textChanged.connect(lambda _text: self.changed.emit())
        self.valueEdits[spec.key] = valueEdit
        return _cellFrame(valueEdit)


class KeyValueListWidget(QWidget):
    def __init__(self, rows: Sequence[tuple[str, str]]) -> None:
        super().__init__()
        self.valueLabels: dict[str, QLabel] = {}
        vLayout = QVBoxLayout(self)
        vLayout.setContentsMargins(0, 0, 0, 0)
        vLayout.setSpacing(0)
        for key, label in rows:
            lineWidget = QWidget()
            rowHLayout = QHBoxLayout(lineWidget)
            rowHLayout.setContentsMargins(0, 4, 0, 4)
            nameLabel = QLabel(label)
            nameLabel.setObjectName("kvKey")
            valueLabel = QLabel("—")
            valueLabel.setObjectName("kvVal")
            valueLabel.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            rowHLayout.addWidget(nameLabel)
            rowHLayout.addStretch(1)
            rowHLayout.addWidget(valueLabel)
            vLayout.addWidget(lineWidget)
            self.valueLabels[key] = valueLabel

    def set_value(self, key: str, text: str) -> None:
        valueLabel = self.valueLabels.get(key)
        if valueLabel is not None:
            valueLabel.setText(text)

    def reset(self) -> None:
        for valueLabel in self.valueLabels.values():
            valueLabel.setText("—")


class StepTableWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.gridLayout = QGridLayout(self)
        self.gridLayout.setContentsMargins(0, 0, 0, 0)
        self.gridLayout.setSpacing(0)
        headers = ("步骤", "中间量", "符号", "数值", "单位", "关系式")
        for column, text in enumerate(headers):
            headerLabel = QLabel(text)
            headerLabel.setObjectName("columnHeader")
            headerLabel.setContentsMargins(8, 6, 8, 6)
            self.gridLayout.addWidget(headerLabel, 0, column)
        self.gridLayout.setColumnStretch(5, 1)
        self.show_placeholder()

    def show_placeholder(self) -> None:
        self.set_rows(())

    def set_rows(self, rows: Sequence[tuple[str, str, str, str, str, str]]) -> None:
        while self.gridLayout.count() > 6:
            item = self.gridLayout.takeAt(6)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not rows:
            emptyLabel = QLabel("计算完成后在此列出起电、泄漏、积累与判据中间量。")
            emptyLabel.setObjectName("hintText")
            emptyLabel.setContentsMargins(10, 10, 10, 10)
            self.gridLayout.addWidget(emptyLabel, 1, 0, 1, 6)
            return
        for row_index, row in enumerate(rows, start=1):
            for column, text in enumerate(row):
                cellLabel = QLabel(text)
                cellLabel.setObjectName("monoValue" if column in (2, 3) else "hintText")
                cellLabel.setWordWrap(column == 5)
                self.gridLayout.addWidget(_cellFrame(cellLabel, expand=column == 5), row_index, column)


class LineChartWidget(QWidget):
    def __init__(self, empty_text: str, x_label: str, y_label: str) -> None:
        super().__init__()
        self.setMinimumHeight(168)
        self._empty_text = empty_text
        self._x_label = x_label
        self._y_label = y_label
        self._series: list[tuple[str, QColor, list[tuple[float, float]]]] = []
        self._ref_value: float | None = None
        self._ref_label = ""

    def set_series(
        self,
        series: Sequence[tuple[str, str, Sequence[tuple[float, float]]]],
        ref_value: float | None = None,
        ref_label: str = "",
    ) -> None:
        self._series = [
            (name, QColor(color), list(points))
            for name, color, points in series
            if points
        ]
        self._ref_value = ref_value
        self._ref_label = ref_label
        self.update()

    def clear(self) -> None:
        self.set_series(())

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        try:
            painter.fillRect(self.rect(), QColor("#070d13"))
            painter.setPen(QPen(QColor("#22303e")))
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
            if not self._series:
                painter.setPen(QColor("#63788d"))
                painter.drawText(self.rect(), Qt.AlignCenter, self._empty_text)
                return
            self._draw_series(painter)
        finally:
            painter.end()

    def _draw_series(self, painter: QPainter) -> None:
        points = [point for _, _, series in self._series for point in series]
        min_x = min(point[0] for point in points)
        max_x = max(point[0] for point in points)
        ys = [point[1] for point in points]
        if self._ref_value is not None:
            ys.append(self._ref_value)
        min_y = 0.0
        max_y = max(ys) if ys else 1.0
        if max_x == min_x:
            max_x += 1.0
        if max_y <= min_y:
            max_y = min_y + 1.0
        max_y *= 1.15
        plot = self.rect().adjusted(46, 22, -12, -26)

        painter.setFont(QFont("Consolas", 8))
        for index in range(5):
            y = plot.top() + plot.height() * index / 4
            painter.setPen(QColor("#22303e"))
            painter.drawLine(plot.left(), int(y), plot.right(), int(y))
            tick = max_y - (max_y - min_y) * index / 4
            painter.setPen(QColor("#63788d"))
            painter.drawText(
                QRectF(2, y - 8, plot.left() - 6, 16),
                Qt.AlignRight | Qt.AlignVCenter,
                f"{tick:.3g}",
            )

        painter.setPen(QColor("#63788d"))
        painter.drawText(
            QRectF(plot.left(), self.height() - 20, plot.width(), 16),
            Qt.AlignHCenter | Qt.AlignVCenter,
            self._x_label,
        )
        painter.drawText(QRectF(4, 2, 80, 16), Qt.AlignLeft, self._y_label)

        if self._ref_value is not None:
            y = plot.bottom() - (self._ref_value - min_y) / (max_y - min_y) * plot.height()
            pen = QPen(QColor("#ef4444"))
            pen.setStyle(Qt.DashLine)
            painter.setPen(pen)
            painter.drawLine(plot.left(), int(y), plot.right(), int(y))
            painter.setPen(QColor("#f87171"))
            painter.drawText(QRectF(plot.right() - 110, y - 16, 108, 14), Qt.AlignRight, self._ref_label)

        legend_x = plot.left()
        for name, color, series in self._series:
            pen = QPen(color)
            pen.setWidthF(1.8)
            painter.setPen(pen)
            mapped = [
                QPointF(
                    plot.left() + (x - min_x) / (max_x - min_x) * plot.width(),
                    plot.bottom() - (y - min_y) / (max_y - min_y) * plot.height(),
                )
                for x, y in series
            ]
            if len(mapped) == 1:
                painter.drawEllipse(mapped[0], 2.5, 2.5)
            else:
                painter.drawPolyline(QPolygonF(mapped))
            painter.fillRect(QRectF(legend_x, 6, 14, 3), color)
            painter.setPen(QColor("#8ea3b8"))
            painter.drawText(QRectF(legend_x + 18, 0, 90, 16), Qt.AlignLeft | Qt.AlignVCenter, name)
            legend_x += 108


class ContourCardFrame(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("contourCard")
        self._path: Path | None = None
        vLayout = QVBoxLayout(self)
        vLayout.setContentsMargins(0, 0, 0, 0)
        vLayout.setSpacing(0)

        headFrame = QFrame()
        headFrame.setObjectName("contourHead")
        headHLayout = QHBoxLayout(headFrame)
        headHLayout.setContentsMargins(8, 4, 8, 4)
        titleLabel = QLabel(title)
        titleLabel.setObjectName("contourTitle")
        self.frameLabel = QLabel("待生成")
        self.frameLabel.setObjectName("contourMeta")
        headHLayout.addWidget(titleLabel)
        headHLayout.addStretch(1)
        headHLayout.addWidget(self.frameLabel)

        self.imageLabel = QLabel("每 10 步导出一帧")
        self.imageLabel.setObjectName("contourImage")
        self.imageLabel.setAlignment(Qt.AlignCenter)
        self.imageLabel.setFixedHeight(118)
        self.imageLabel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        footFrame = QFrame()
        footFrame.setObjectName("contourFoot")
        footHLayout = QHBoxLayout(footFrame)
        footHLayout.setContentsMargins(8, 3, 8, 3)
        self.fileLabel = QLabel("—")
        self.fileLabel.setObjectName("contourMeta")
        self.timeLabel = QLabel("—")
        self.timeLabel.setObjectName("contourMeta")
        footHLayout.addWidget(self.fileLabel)
        footHLayout.addStretch(1)
        footHLayout.addWidget(self.timeLabel)

        vLayout.addWidget(headFrame)
        vLayout.addWidget(self.imageLabel)
        vLayout.addWidget(footFrame)

    def set_image(self, path: Path | None, frame: str = "", stamp: str = "") -> None:
        self._path = path
        self.frameLabel.setText(frame or "待生成")
        self.fileLabel.setText(path.name if path is not None else "—")
        self.timeLabel.setText(stamp or "—")
        self._refresh()

    def clear(self) -> None:
        self.set_image(None)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        path = self._path
        if path is not None and path.is_file():
            pixmap = QPixmap(str(path))
            if not pixmap.isNull() and self.imageLabel.width() > 0:
                scaled = pixmap.scaled(
                    self.imageLabel.size(),
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation,
                )
                self.imageLabel.setPixmap(scaled)
                return
        self.imageLabel.setPixmap(QPixmap())
        self.imageLabel.setText("每 10 步导出一帧")


class LogViewEdit(QPlainTextEdit):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("logView")
        self.setReadOnly(True)
        self.setMaximumHeight(120)
        self.setPlainText("—")

    def set_lines(self, lines: Sequence[str]) -> None:
        self.setPlainText("\n".join(lines) if lines else "—")


def _cellFrame(widget: QWidget, expand: bool = False) -> QFrame:
    cellFrame = QFrame()
    cellFrame.setObjectName("paramCell")
    hLayout = QHBoxLayout(cellFrame)
    hLayout.setContentsMargins(10, 5, 10, 5)
    hLayout.addWidget(widget)
    if expand:
        hLayout.setStretch(0, 1)
    else:
        hLayout.addStretch(1)
    return cellFrame
