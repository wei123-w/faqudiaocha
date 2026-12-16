# -*- coding: utf-8 -*-
"""系统设置页 — 分组导航配置中心"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QStackedWidget, QLabel
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QFont

from src.ui.styles import C, RADIUS
from src.ui.pages.settings_panels import (
    GeneralSettingsPanel,
    FormulaSettingsPanel,
    PathSettingsPanel,
    MaintenanceSettingsPanel,
)
from src.ui.pages.ai_assistant_settings import AIAssistantSettingsPanel
from src.ui.pages.about_panel import AboutPanel
from src.ui.pages.appearance_panel import AppearanceSettingsPanel


class SettingsWidget(QWidget):
    open_template_page = pyqtSignal()

    def __init__(self, app_config, calculator, data_manager, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.calculator = calculator
        self.data_manager = data_manager
        self._setup_ui()
        self.app_config.add_listener(self._refresh_panels)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 24)
        layout.setSpacing(16)

        title = QLabel("系统设置")
        title.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(title)

        body = QHBoxLayout()
        body.setSpacing(16)

        self.nav = QListWidget()
        self.nav.setFixedWidth(180)
        self.nav.setStyleSheet(f"""
            QListWidget {{
                background: {C['card']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['panel']}px;
                font-size: 13px;
                padding: 6px;
            }}
            QListWidget::item {{
                padding: 10px 12px;
                border-radius: 6px;
                margin: 2px 0;
            }}
            QListWidget::item:selected {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {C['nav_sel_start']}, stop:1 {C['nav_sel_end']});
                color: {C['nav_icon_active']};
                font-weight: 600;
            }}
            QListWidget::item:hover:!selected {{
                background: {C['primary_bg']};
                color: {C['primary']};
            }}
        """)
        for text in ["常规设置", "外观", "计算参数", "路径与数据", "备份与维护", "AI 助手", "关于系统"]:
            item = QListWidgetItem(text)
            item.setSizeHint(QSize(160, 40))
            self.nav.addItem(item)

        self.stack = QStackedWidget()
        self.stack.addWidget(GeneralSettingsPanel(self.app_config))
        self.stack.addWidget(AppearanceSettingsPanel(self.app_config))
        self.stack.addWidget(FormulaSettingsPanel(self.app_config, self.calculator))
        path_panel = PathSettingsPanel(self.app_config)
        self.stack.addWidget(path_panel)
        self.stack.addWidget(MaintenanceSettingsPanel(self.app_config, self.data_manager))
        self.stack.addWidget(AIAssistantSettingsPanel(self.app_config))
        self.stack.addWidget(AboutPanel(self.app_config))

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        body.addWidget(self.nav)
        body.addWidget(self.stack, 1)
        layout.addLayout(body, 1)

    def _refresh_panels(self, config):
        """配置变化后刷新各面板显示值"""
        for index in range(self.stack.count()):
            panel = self.stack.widget(index)
            if hasattr(panel, "load_values"):
                panel.load_values()
