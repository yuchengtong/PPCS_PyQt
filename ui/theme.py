"""深色主题。样式表从 theme.qss 加载。"""

from __future__ import annotations

from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PyQt5.QtWidgets import QApplication

QSS_PATH = Path(__file__).resolve().with_name("theme.qss")


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setPalette(_palette())
    app.setStyleSheet(QSS_PATH.read_text(encoding="utf-8"))
    app.setWindowIcon(_icon())


def _palette() -> QPalette:
    palette = QPalette()
    text = QColor("#dde7f2")
    muted = QColor("#63788d")
    palette.setColor(QPalette.Window, QColor("#0a1119"))
    palette.setColor(QPalette.WindowText, text)
    palette.setColor(QPalette.Base, QColor("#17222e"))
    palette.setColor(QPalette.AlternateBase, QColor("#121b25"))
    palette.setColor(QPalette.Text, text)
    palette.setColor(QPalette.Button, QColor("#17222e"))
    palette.setColor(QPalette.ButtonText, text)
    palette.setColor(QPalette.Highlight, QColor("#3b82f6"))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ToolTipBase, QColor("#121b25"))
    palette.setColor(QPalette.ToolTipText, text)
    palette.setColor(QPalette.PlaceholderText, muted)
    palette.setColor(QPalette.Disabled, QPalette.Text, muted)
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, muted)
    return palette


def _icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#2563eb"))
    painter.drawRoundedRect(4, 4, 56, 56, 12, 12)
    painter.setPen(QColor("#ffffff"))
    painter.setFont(QFont("Microsoft YaHei UI", 22, QFont.Bold))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "管")
    painter.end()
    return QIcon(pixmap)
