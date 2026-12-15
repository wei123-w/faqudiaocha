# -*- coding: utf-8 -*-
"""数据质量检查报告。"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
                             QTableWidget, QTableWidgetItem, QPushButton, QHeaderView)
from PyQt6.QtCore import Qt

from src.core.data_quality import DataQualityChecker


class DataQualityDialog(QDialog):
    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.setWindowTitle("数据质量检查")
        self.resize(980, 620)
        self.issues = DataQualityChecker().check(items)
        layout = QVBoxLayout(self)
        errors = sum(issue.severity == "错误" for issue in self.issues)
        warnings = len(self.issues) - errors
        layout.addWidget(QLabel(f"已检查 {len(items)} 个小班　|　错误 {errors} 项　|　提醒 {warnings} 项"))
        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("显示："))
        self.filter = QComboBox()
        self.filter.addItems(["全部问题", "仅错误", "仅提醒"])
        self.filter.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self.filter)
        toolbar.addStretch()
        close = QPushButton("关闭")
        close.clicked.connect(self.accept)
        toolbar.addWidget(close)
        layout.addLayout(toolbar)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["级别", "小班", "字段", "行号", "问题", "建议", "编号"])
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)
        self.refresh()

    def refresh(self):
        mode = self.filter.currentIndex()
        selected = [x for x in self.issues if mode == 0 or (mode == 1 and x.severity == "错误") or (mode == 2 and x.severity == "提醒")]
        self.table.setRowCount(len(selected))
        for row, issue in enumerate(selected):
            values = (issue.severity, issue.subcomp_label, issue.field, issue.row_number, issue.message, issue.suggestion, issue.subcomp_id)
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if col == 0:
                    cell.setForeground(Qt.GlobalColor.red if issue.severity == "错误" else Qt.GlobalColor.darkYellow)
                self.table.setItem(row, col, cell)
        self.table.setColumnHidden(6, True)
