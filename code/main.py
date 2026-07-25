import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont

from utils.config import AppConfig
from ui.main_window import MainWindow
from ui.styles import apply_style
from utils.gamepad import GamepadManager


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("MarinovBackupSaveUtility")
    app.setFont(QFont("Sans", 14))

    apply_style(app)

    config = AppConfig()
    window = MainWindow(config)

    gamepad = GamepadManager(app)
    gamepad.start()

    window.showFullScreen()

    ret = app.exec()

    gamepad.stop()
    sys.exit(ret)


if __name__ == "__main__":
    main()