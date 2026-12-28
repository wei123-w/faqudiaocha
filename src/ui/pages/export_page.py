# -*- coding: utf-8 -*-
"""报表导出页"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QFileDialog, QMessageBox, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import ModernButton, GhostButton, SecondaryButton
from src.ui.components.toast import show_toast
from src.ui.styles import C, RADIUS


class ExportWidget(QWidget):
    def __init__(self, exporter, app_config=None, parent=None):
        super().__init__(parent)
        self.exporter = exporter
        self.app_config = app_config
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 24)
        layout.setSpacing(16)

        # 标题
        title = QLabel("报表生成导出")
        title.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(title)

        # 报表选择区
        select_card = QFrame()
        select_card.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        select_layout = QVBoxLayout(select_card)
        select_layout.setContentsMargins(20, 16, 20, 16)
        select_layout.setSpacing(12)

        lbl_select = QLabel("选择要导出的报表")
        lbl_select.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        lbl_select.setStyleSheet(f"color: {C['text_primary']};")
        select_layout.addWidget(lbl_select)

        self.list_reports = QListWidget()
        self.list_reports.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        reports = [
            "《伐区调查及林木检尺登记簿》",
            "《伐区调查设计汇总表（皆伐）》",
            "《伐区调查设计按树种统计汇总表（皆伐）》",
            "《林木每公顷蓄积量和出材量统计表》",
        ]
        for r in reports:
            item = QListWidgetItem(r)
            item.setCheckState(Qt.CheckState.Checked)
            self.list_reports.addItem(item)

        self.list_reports.setStyleSheet(self._list_style())
        select_layout.addWidget(self.list_reports)
        layout.addWidget(select_card)

        # 扩展报表（每小班一张，独立列表，不与标准报表混排）
        extra_card = QFrame()
        extra_card.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        extra_layout = QVBoxLayout(extra_card)
        extra_layout.setContentsMargins(20, 16, 20, 16)
        extra_layout.setSpacing(12)

        lbl_extra = QLabel("其他报表（一个小班一张表）")
        lbl_extra.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        lbl_extra.setStyleSheet(f"color: {C['text_primary']};")
        extra_layout.addWidget(lbl_extra)

        self.list_extra_reports = QListWidget()
        self.list_extra_reports.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        for r in ["《简易伐区调查设计表》", "《皆伐树种表》"]:
            item = QListWidgetItem(r)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.list_extra_reports.addItem(item)

        self.list_extra_reports.setStyleSheet(self._list_style())
        # 高度按条目数量自适应，避免出现滚动条或条目被裁切
        row_hint = self.list_extra_reports.sizeHintForRow(0)
        if row_hint <= 0:
            row_hint = 44
        self.list_extra_reports.setFixedHeight(row_hint * self.list_extra_reports.count() + 10)
        extra_layout.addWidget(self.list_extra_reports)
        layout.addWidget(extra_card)

        # 保存路径
        path_card = QFrame()
        path_card.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        path_layout = QHBoxLayout(path_card)
        path_layout.setContentsMargins(20, 14, 20, 14)
        path_layout.setSpacing(12)

        path_layout.addWidget(QLabel("保存路径:"))
        self.lbl_path = QLabel(self.exporter.output_dir)
        self.lbl_path.setStyleSheet(f"color: {C['blue']}; font-weight: bold; font-size: 12px;")
        self.lbl_path.setWordWrap(True)
        path_layout.addWidget(self.lbl_path)
        path_layout.addStretch()

        btn_path = GhostButton("更改路径")
        btn_path.clicked.connect(self.change_export_path)
        path_layout.addWidget(btn_path)
        layout.addWidget(path_card)

        # 操作按钮
        btn_row = QHBoxLayout()
        self.btn_preview = SecondaryButton("预览选中报表")
        self.btn_export = ModernButton("导出选中报表", color=C["accent"])
        btn_row.addStretch()
        btn_row.addWidget(self.btn_preview)
        btn_row.addWidget(self.btn_export)
        layout.addLayout(btn_row)

        layout.addStretch()

    def _list_style(self):
        return f"""
            QListWidget {{
                background: {C['bg']};
                border: 1px solid {C['border']};
                border-radius: {RADIUS['panel']}px;
                font-size: 12px;
                padding: 4px;
            }}
            QListWidget::item {{
                padding: 10px 12px;
                border-radius: 4px;
                margin: 2px 0;
            }}
            QListWidget::item:selected {{
                background: {C['primary_bg']};
                color: {C['primary']};
            }}
            QListWidget::item:hover {{
                background: rgba(27,94,32,0.06);
            }}
        """

    def change_export_path(self):
        dir_path = QFileDialog.getExistingDirectory(self, "选择报表保存文件夹", self.exporter.output_dir)
        if dir_path:
            if self.app_config is not None:
                ok, errors = self.app_config.set_paths({
                    "data_dir": self.app_config.get_paths().get("data_dir", "data"),
                    "report_dir": dir_path,
                    "template_dir": self.app_config.get_paths().get("template_dir", ""),
                })
                if not ok:
                    QMessageBox.warning(self, "校验失败", "\n".join(errors))
                    return
                self.app_config.save()
                self.exporter.set_output_dir(self.app_config.resolve_report_dir())
            else:
                self.exporter.set_output_dir(dir_path)
            self.lbl_path.setText(self.exporter.output_dir)
            show_toast(self, f"报表导出路径已设置为 {self.exporter.output_dir}")
