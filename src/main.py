# -*- coding: utf-8 -*-
"""程序主入口 — 带高级闪屏启动"""

import sys
import os
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon

from src.ui.splash import SplashWidget
from src.ui.styles import apply_appearance
from src.ui.widgets import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    resource_root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    icon_path = os.path.join(resource_root, "assets", "app-icon.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    # 应用外观设置（主题、字号、背景透明度），需在创建界面之前完成
    apply_appearance(app)

    # 创建主窗口（先不显示）
    window = MainWindow()

    # 显示闪屏，完成后自动显示主窗口
    splash = SplashWidget()
    splash.finished.connect(window.show)
    splash.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
