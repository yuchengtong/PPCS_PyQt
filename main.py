import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from ui.main_window import MainWindow
from ui.theme import apply_theme

APP_NAME = "气力管道输送过程安全模型软件"
APP_VERSION = "V1.0"


def main() -> None:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    apply_theme(app)
    mainWindow = MainWindow()
    mainWindow.show()
    raise SystemExit(app.exec_())


if __name__ == "__main__":
    main()
