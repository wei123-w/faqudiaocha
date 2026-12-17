# -*- coding: utf-8 -*-
"""调查项目档案页：归档历史批次并汇总处理进度。"""

import os

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QDialog, QFormLayout, QLineEdit,
    QComboBox, QPlainTextEdit, QMessageBox, QAbstractItemView
)

from src.core.project_manager import ProjectManager
from src.ui.styles import C, RADIUS, table_stylesheet
from src.ui.components.modern_widgets import ModernButton, GhostButton, DangerButton
from src.ui.components.empty_state import TableEmptyState


class ProjectPage(QWidget):
    def __init__(self, data_manager, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self.manager = ProjectManager(data_manager.data_dir)
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("调查项目管理")
        title.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color:{C['text_primary']};")
        subtitle = QLabel("按年度、调查任务或林场整理调查批次，跟踪录入、计算、质检与导出进度")
        subtitle.setStyleSheet(f"color:{C['text_secondary']};")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.add_button = ModernButton("＋ 新建项目")
        self.edit_button = GhostButton("编辑项目")
        self.delete_button = DangerButton("删除项目")
        header.addWidget(self.add_button)
        header.addWidget(self.edit_button)
        header.addWidget(self.delete_button)
        root.addLayout(header)

        self.stats = QLabel()
        self.stats.setMinimumHeight(46)
        self.stats.setStyleSheet(f"background:{C['card']}; border:1px solid {C['border']}; border-radius:{RADIUS['card']}px; padding:10px 14px; color:{C['text_primary']};")
        root.addWidget(self.stats)

        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels(["项目名称", "年度", "林场 / 任务", "关联批次", "待录入", "待计算", "待质检", "待导出", "已导出", "创建时间"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for col in (1, 3, 4, 5, 6, 7, 8, 9):
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setMouseTracking(True)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.setStyleSheet(table_stylesheet())
        root.addWidget(self.table, 1)
        self.table_empty = TableEmptyState(
            self.table, "暂无调查项目", "点击右上角「新建项目」，把调查批次归档并按年度跟踪进度"
        )

        actions = QHBoxLayout()
        self.link_button = ModernButton("关联历史批次")
        self.quality_button = GhostButton("标记所选批次已完成质检")
        self.detail = QLabel("选择一个项目以查看批次")
        self.detail.setStyleSheet(f"color:{C['text_secondary']};")
        actions.addWidget(self.link_button)
        actions.addWidget(self.quality_button)
        actions.addStretch()
        actions.addWidget(self.detail)
        root.addLayout(actions)

        self.add_button.clicked.connect(self._create)
        self.edit_button.clicked.connect(self._edit)
        self.delete_button.clicked.connect(self._delete)
        self.link_button.clicked.connect(self._link_history)
        self.quality_button.clicked.connect(self._mark_quality)
        self.table.itemSelectionChanged.connect(self._show_selected)

    def refresh(self):
        self.manager.data_dir = self.data_manager.data_dir
        self.manager.file_path = os.path.join(self.manager.data_dir, "projects", "survey_projects.json")
        projects = self.manager.list_projects()
        histories = {x.get("filename"): x for x in self.data_manager.get_history_list() if x.get("filename")}
        self.table.setRowCount(len(projects))
        stage_total = {"待录入": 0, "待计算": 0, "待质检": 0, "待导出": 0, "已导出": 0}
        for row, project in enumerate(projects):
            records = [histories[name] for name in project.get("history_files", []) if name in histories]
            counts = self._stage_counts(project, records)
            for key in stage_total:
                stage_total[key] += counts[key]
            values = [project.get("name", ""), project.get("year", ""), " / ".join(x for x in (project.get("forest", ""), project.get("task", "")) if x), len(project.get("history_files", [])), counts["待录入"], counts["待计算"], counts["待质检"], counts["待导出"], counts["已导出"], project.get("created_at", "")]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if col == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, project.get("id"))
                if col in (3, 4, 5, 6, 7, 8):
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, cell)
        self.stats.setText("项目档案　{} 个　　 待录入 {} 批　　 待计算 {} 批　　 待质检 {} 批　　 待导出 {} 批　　 已导出 {} 批".format(len(projects), stage_total["待录入"], stage_total["待计算"], stage_total["待质检"], stage_total["待导出"], stage_total["已导出"]))
        self.table_empty.update_visibility()
        self._show_selected()

    @staticmethod
    def _stage_counts(project, records):
        counts = {"待录入": 0, "待计算": 0, "待质检": 0, "待导出": 0, "已导出": 0}
        if not project.get("history_files"):
            counts["待录入"] = 1
            return counts
        quality_done = set(project.get("quality_done", []))
        for item in records:
            calculated = bool(item.get("summaries") or item.get("summary") or item.get("results"))
            if not calculated:
                counts["待计算"] += 1
            elif item.get("filename") in quality_done:
                if item.get("exports"):
                    counts["已导出"] += 1
                else:
                    counts["待导出"] += 1
            else:
                counts["待质检"] += 1
        return counts

    def _selected_project(self):
        row = self.table.currentRow()
        if row < 0 or self.table.item(row, 0) is None:
            return None
        project_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        return next((p for p in self.manager.list_projects() if p.get("id") == project_id), None)

    def _show_selected(self):
        project = self._selected_project()
        self.detail.setText("选择一个项目以查看批次" if not project else f"已关联批次：{len(project.get('history_files', []))} 条　·　使用“关联历史批次”调整归档内容")

    def _project_dialog(self, project=None):
        dialog = QDialog(self)
        dialog.setWindowTitle("编辑调查项目" if project else "新建调查项目")
        dialog.setMinimumWidth(480)
        dialog.setStyleSheet(f"QDialog{{background:{C['bg']};}} QLabel{{color:{C['text_primary']};}} QLineEdit,QComboBox,QPlainTextEdit{{background:{C['surface']};border:1px solid {C['border']};border-radius:7px;padding:8px;}}")
        form = QFormLayout(dialog)
        form.setContentsMargins(22, 20, 22, 16)
        form.setSpacing(12)
        name = QLineEdit(project.get("name", "") if project else "")
        year = QComboBox()
        year.setEditable(True)
        year.addItems([str(y) for y in range(2026, 2018, -1)])
        if project and project.get("year"):
            year.setCurrentText(str(project["year"]))
        forest = QLineEdit(project.get("forest", "") if project else "")
        task = QLineEdit(project.get("task", "") if project else "")
        note = QPlainTextEdit(project.get("note", "") if project else "")
        note.setMaximumHeight(90)
        form.addRow("项目名称", name)
        form.addRow("调查年度", year)
        form.addRow("林场 / 林区", forest)
        form.addRow("调查任务", task)
        form.addRow("备注", note)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = GhostButton("取消")
        save = ModernButton("保存项目")
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        form.addRow(buttons)
        cancel.clicked.connect(dialog.reject)
        save.clicked.connect(dialog.accept)
        if dialog.exec() != QDialog.DialogCode.Accepted or not name.text().strip():
            return None
        result = dict(project or {})
        result.update({"name": name.text().strip(), "year": year.currentText().strip(), "forest": forest.text().strip(), "task": task.text().strip(), "note": note.toPlainText().strip()})
        return result

    def _create(self):
        data = self._project_dialog()
        if data:
            self.manager.save(data)
            self.refresh()

    def _edit(self):
        project = self._selected_project()
        if not project:
            QMessageBox.information(self, "提示", "请先选择要编辑的项目。")
            return
        data = self._project_dialog(project)
        if data:
            self.manager.save(data)
            self.refresh()

    def _delete(self):
        project = self._selected_project()
        if project and QMessageBox.question(self, "删除项目", f"删除项目“{project['name']}”？项目关联的历史记录不会被删除。") == QMessageBox.StandardButton.Yes:
            self.manager.delete(project["id"])
            self.refresh()

    def _history_picker(self, project):
        histories = self.data_manager.get_history_list()
        dialog = QDialog(self)
        dialog.setWindowTitle("关联历史批次")
        dialog.resize(760, 500)
        layout = QVBoxLayout(dialog)
        hint = QLabel("勾选要归入此项目的历史记录。源历史文件不会被移动或修改。")
        layout.addWidget(hint)
        table = QTableWidget(len(histories), 4)
        table.setHorizontalHeaderLabels(["纳入", "时间", "记录文件", "小班数量"])
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.setColumnWidth(0, 60)
        existing = set(project.get("history_files", []))
        for row, item in enumerate(histories):
            check = QTableWidgetItem()
            check.setFlags(check.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            check.setCheckState(Qt.CheckState.Checked if item.get("filename") in existing else Qt.CheckState.Unchecked)
            check.setData(Qt.ItemDataRole.UserRole, item.get("filename"))
            table.setItem(row, 0, check)
            table.setItem(row, 1, QTableWidgetItem(item.get("timestamp", "")))
            table.setItem(row, 2, QTableWidgetItem(item.get("filename", "")))
            table.setItem(row, 3, QTableWidgetItem(str(item.get("subcomp_count", len(item.get("all_subcomps_data", [])) or 1))))
        layout.addWidget(table)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel, save = GhostButton("取消"), ModernButton("保存关联")
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)
        cancel.clicked.connect(dialog.reject)
        save.clicked.connect(dialog.accept)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        selected = [table.item(row, 0).data(Qt.ItemDataRole.UserRole) for row in range(table.rowCount()) if table.item(row, 0).checkState() == Qt.CheckState.Checked]
        keep = set(selected)
        quality = [name for name in project.get("quality_done", []) if name in keep]
        self.manager.update_project(project["id"], history_files=selected, quality_done=quality)
        self.refresh()

    def _link_history(self):
        project = self._selected_project()
        if not project:
            QMessageBox.information(self, "提示", "请先选择一个项目。")
            return
        self._history_picker(project)

    def _mark_quality(self):
        project = self._selected_project()
        if not project or not project.get("history_files"):
            QMessageBox.information(self, "提示", "请先选择一个包含历史批次的项目。")
            return
        records = self.data_manager.get_history_list()
        names = set(project.get("quality_done", []))
        changed = [item.get("filename") for item in records if item.get("filename") in project["history_files"] and item.get("filename") not in names and (item.get("summaries") or item.get("summary") or item.get("results"))]
        if not changed:
            QMessageBox.information(self, "提示", "没有可标记的已计算批次。")
            return
        reply = QMessageBox.question(self, "确认质检状态", f"请先在“数据录入”页完成数据质检。确定将 {len(changed)} 条已计算批次标记为已完成质检吗？")
        if reply == QMessageBox.StandardButton.Yes:
            self.manager.update_project(project["id"], quality_done=list(names | set(changed)))
            self.refresh()

    def _unlink_history(self):
        project = self._selected_project()
        if not project or not project.get("history_files"):
            return
        QMessageBox.information(self, "移出項目", "請使用「關聯歷史批次」取消勾選对应记录并保存；源历史记录不会被删除。")

