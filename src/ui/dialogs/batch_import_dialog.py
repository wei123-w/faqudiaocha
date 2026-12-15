# -*- coding: utf-8 -*-
"""批量表格导入向导。"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QFileDialog, QListWidget, QComboBox, QTableWidget,
                             QTableWidgetItem, QHeaderView, QMessageBox, QSplitter,
                             QWidget, QFormLayout, QScrollArea)
from PyQt6.QtCore import Qt

from src.core.batch_importer import BatchImporter, FIELDS
from src.core.data_quality import DataQualityChecker


class BatchImportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("批量导入与字段映射")
        self.resize(1120, 760)
        self.importer = BatchImporter()
        self.sources = []
        self.issues = []
        self.selections = {}
        self.items = []
        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.status = QLabel("选择多个 .xlsx 或 .csv 文件，按预览核对映射后再追加导入。")
        top.addWidget(self.status, 1)
        choose = QPushButton("选择文件")
        choose.clicked.connect(self.choose_files)
        top.addWidget(choose)
        root.addLayout(top)
        split = QSplitter(Qt.Orientation.Horizontal)
        self.source_list = QListWidget()
        self.source_list.currentRowChanged.connect(self.select_source)
        split.addWidget(self.source_list)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        self.role = QComboBox()
        self.role.addItem("小班基础信息", "basic")
        self.role.addItem("标准地检尺数据", "survey")
        self.role.addItem("更新信息", "update")
        self.role.addItem("平面表格（小班和检尺在同一表）", "flat")
        self.role.currentIndexChanged.connect(self.role_changed)
        right_layout.addWidget(self.role)
        mapping_widget = QWidget()
        self.mapping_form = QFormLayout(mapping_widget)
        self.mapping_combos = {}
        mapping_scroll = QScrollArea()
        mapping_scroll.setWidgetResizable(True)
        mapping_scroll.setWidget(mapping_widget)
        mapping_scroll.setMaximumHeight(260)
        right_layout.addWidget(mapping_scroll)
        self.preview_label = QLabel("尚未生成预览")
        right_layout.addWidget(self.preview_label)
        self.preview = QTableWidget(0, 5)
        self.preview.setHorizontalHeaderLabels(["林班", "小班号", "面积", "检尺行数", "优势树种"])
        self.preview.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        right_layout.addWidget(self.preview, 1)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        root.addWidget(split, 1)
        self.error_table = QTableWidget(0, 5)
        self.error_table.setMaximumHeight(150)
        self.error_table.setHorizontalHeaderLabels(["级别", "文件/工作表", "行", "字段", "说明"])
        self.error_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.error_table)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.confirm = QPushButton("追加导入")
        self.confirm.setEnabled(False)
        self.confirm.clicked.connect(self.accept_import)
        buttons.addWidget(cancel)
        buttons.addWidget(self.confirm)
        root.addLayout(buttons)

    def choose_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "选择要批量导入的文件", "", "表格文件 (*.xlsx *.csv)")
        if not paths:
            return
        self.sources, self.issues = self.importer.inspect(paths)
        self.selections.clear()
        self.source_list.clear()
        for source in self.sources:
            self.source_list.addItem(f"{source.path}  |  {source.sheet_name}")
            role = self.guess_role(source)
            targets = self.targets_for_role(role)
            self.selections[id(source)] = {
                role: self.importer.suggest_mapping(source.headers, targets)
            }
        if self.issues:
            self.status.setText(f"读取到 {len(self.sources)} 张表，另有 {len(self.issues)} 个文件问题。")
        if self.sources:
            self.source_list.setCurrentRow(0)
        else:
            self.refresh_preview()

    def select_source(self, index):
        if index < 0 or index >= len(self.sources):
            return
        source = self.sources[index]
        self.role.blockSignals(True)
        saved_roles = list(self.selections.get(id(source), {}))
        role = saved_roles[0] if saved_roles else self.guess_role(source)
        self.role.setCurrentIndex(max(0, self.role.findData(role)))
        self.role.blockSignals(False)
        self.role.setEnabled(not source.sheet_name.lower().endswith(".csv"))
        self.render_mapping(source, role)

    @staticmethod
    def guess_role(source):
        if source.sheet_name.lower().endswith(".csv"):
            return "flat"
        name = source.sheet_name.lower()
        if any(word in name for word in ("检尺", "样地", "survey")):
            return "survey"
        if any(word in name for word in ("更新", "update")):
            return "update"
        return "basic"

    @staticmethod
    def targets_for_role(role):
        if role == "flat":
            return list(dict.fromkeys(FIELDS["basic"] + FIELDS["survey"] + FIELDS["update"]))
        return FIELDS[role]

    def role_changed(self):
        index = self.source_list.currentRow()
        if index >= 0:
            self.render_mapping(self.sources[index], self.role.currentData())

    def render_mapping(self, source, role):
        while self.mapping_form.rowCount():
            self.mapping_form.removeRow(0)
        self.mapping_combos.clear()
        saved = self.selections.setdefault(id(source), {})
        for previous_role in list(saved):
            if previous_role != role:
                del saved[previous_role]
        targets = self.targets_for_role(role)
        mapping = saved.setdefault(role, self.importer.suggest_mapping(source.headers, targets))
        for target in targets:
            combo = QComboBox()
            combo.addItem("（不映射）", None)
            for header in source.headers:
                combo.addItem(str(header), header)
            current = mapping.get(target)
            idx = combo.findData(current)
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.currentIndexChanged.connect(lambda _=0, s=source, r=role: self.mapping_changed(s, r))
            self.mapping_combos[target] = combo
            self.mapping_form.addRow(target, combo)
        self.refresh_preview()

    def mapping_changed(self, source, role):
        self.selections.setdefault(id(source), {})[role] = {key: combo.currentData() for key, combo in self.mapping_combos.items()}
        self.refresh_preview()

    def refresh_preview(self):
        preview = self.importer.build_preview(self.sources, self.selections)
        all_issues = self.issues + preview.issues
        for issue in DataQualityChecker().check(preview.items):
            all_issues.append(type("PreviewIssue", (), {
                "severity": issue.severity,
                "path": "导入数据预检",
                "sheet_name": issue.subcomp_label,
                "row_number": issue.row_number,
                "field": issue.field,
                "message": issue.message,
            })())
        self.items = preview.items
        errors = sum(x.severity == "错误" for x in all_issues)
        warnings = len(all_issues) - errors
        self.status.setText(f"解析出 {len(self.items)} 个小班　|　错误 {errors} 项　|　提醒 {warnings} 项")
        self.preview.setRowCount(min(len(self.items), 100))
        for row, item in enumerate(self.items[:100]):
            basic = item["basic_info"]
            values = [basic.get("林班", ""), basic.get("小班号", ""), basic.get("小班面积(公顷)", ""), len(item["survey_data"]), basic.get("优势树种", "")]
            for col, value in enumerate(values):
                self.preview.setItem(row, col, QTableWidgetItem(str(value or "")))
        self.error_table.setRowCount(min(len(all_issues), 100))
        for row, issue in enumerate(all_issues[:100]):
            vals = [issue.severity, f"{issue.path} / {issue.sheet_name}", issue.row_number, issue.field, issue.message]
            for col, value in enumerate(vals):
                self.error_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.confirm.setEnabled(bool(self.items) and errors == 0)

    def accept_import(self):
        self.accept()

    def imported_items(self):
        return self.items if self.result() == QDialog.DialogCode.Accepted else []
