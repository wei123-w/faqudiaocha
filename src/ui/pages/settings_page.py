# -*- coding: utf-8 -*-
"""系统设置页"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QMessageBox, QFrame, QScrollArea, QFileDialog
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import ModernButton, ModernLineEdit
from src.ui.styles import C, RADIUS


class SettingsWidget(QWidget):
    def __init__(self, data_manager, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(20)

        title = QLabel("系统设置")
        title.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content = QWidget()
        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(20)

        content_layout.addWidget(self._make_formula_card())
        content_layout.addWidget(self._make_backup_card())
        content_layout.addWidget(self._make_about_card())
        content_layout.addStretch()

        layout.addWidget(scroll)

    def _make_formula_card(self):
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("材积公式参数配置")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['primary']};")
        layout.addWidget(title)

        sub = QLabel("二元材积公式: V = a x D^b x H^c  (D=胸径cm, H=树高m)")
        sub.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Light))
        sub.setStyleSheet(f"color: {C['text_muted']};")
        layout.addWidget(sub)

        self.formula_inputs = {}
        config = self.data_manager.get_formula_config()

        for species, params in config.items():
            row = QFrame()
            row.setStyleSheet(f"background: {C['bg']}; border-radius: 8px;")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(16, 12, 16, 12)
            row_layout.setSpacing(16)

            sp_label = QLabel(f"<b>{species}</b>")
            sp_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.DemiBold))
            sp_label.setStyleSheet(f"color: {C['text_primary']}; min-width: 60px;")
            row_layout.addWidget(sp_label)

            for letter in ['a', 'b', 'c']:
                lbl = QLabel(f"{letter} =")
                lbl.setStyleSheet(f"color: {C['text_secondary']};")
                row_layout.addWidget(lbl)
                inp = ModernLineEdit(str(params[letter]))
                inp.setFixedWidth(120)
                self.formula_inputs.setdefault(species, {})[letter] = inp
                row_layout.addWidget(inp)

            row_layout.addStretch()
            layout.addWidget(row)

        btn_save = ModernButton("保存公式设置", color=C["primary"])
        btn_save.clicked.connect(self.save_formulas)
        layout.addWidget(btn_save)
        return card

    def _make_backup_card(self):
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("数据备份")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['primary']};")
        layout.addWidget(title)

        sub = QLabel("将历史调查数据打包为 ZIP 文件，方便迁移或归档")
        sub.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Light))
        sub.setStyleSheet(f"color: {C['text_muted']};")
        layout.addWidget(sub)

        btn_backup = ModernButton("立即备份数据", color=C["blue"])
        btn_backup.clicked.connect(self.run_backup)
        layout.addWidget(btn_backup)
        return card

    def _make_about_card(self):
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)

        title = QLabel("关于系统")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['primary']};")
        layout.addWidget(title)

        info = (
            "伐区调查管理系统 V2.0<br/>"
            "专为广西田林县林业调查设计<br/>"
            "支持杉木、松木、桉树材积精准计算<br/>"
            "离线运行 · 数据本地存储 · 标准报表导出"
        )
        info_lbl = QLabel(info)
        info_lbl.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Normal))
        info_lbl.setStyleSheet(f"color: {C['text_secondary']};")
        info_lbl.setWordWrap(True)
        layout.addWidget(info_lbl)
        return card

    def save_formulas(self):
        config = {}
        for species, inps in self.formula_inputs.items():
            try:
                config[species] = {
                    "type": "binary",
                    "a": float(inps['a'].text()),
                    "b": float(inps['b'].text()),
                    "c": float(inps['c'].text())
                }
            except ValueError:
                QMessageBox.warning(self, "错误", f"{species} 的系数必须为数字！")
                return
        self.data_manager.save_formula_config(config)
        QMessageBox.information(self, "成功", "公式参数已保存，重启软件后生效。")

    def run_backup(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "选择备份保存路径", "Forestry_Backup.zip", "Zip Files (*.zip)"
        )
        if path:
            if self.data_manager.backup_to_zip(path):
                QMessageBox.information(self, "成功", f"备份已保存至:\n{path}")
            else:
                QMessageBox.critical(self, "错误", "备份失败！")
