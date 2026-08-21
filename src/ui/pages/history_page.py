# -*- coding: utf-8 -*-
"""历史记录页"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QLineEdit, QMessageBox, QFrame,
    QCheckBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import ModernButton, GhostButton, DataTable
from src.ui.styles import C, RADIUS


class HistoryMgmtWidget(QWidget):
    edit_requested = pyqtSignal(object)  # 编辑某条历史记录

    def __init__(self, data_manager, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(16)

        # 标题
        title_row = QHBoxLayout()
        title_lbl = QLabel("历史记录管理")
        title_lbl.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title_lbl.setStyleSheet(f"color: {C['text_primary']};")
        title_row.addWidget(title_lbl)
        title_row.addStretch()
        layout.addLayout(title_row)

        # 搜索栏
        search_row = QHBoxLayout()
        search_row.addWidget(QLabel("搜索:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索树种、林班或小班号...")
        self.search_input.setMinimumHeight(36)
        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background: {C['surface']};
                border: 1.5px solid {C['border']};
                border-radius: {RADIUS['input']}px;
                padding: 0 12px;
                font-size: 13px;
                color: {C['text_primary']};
            }}
            QLineEdit:focus {{
                border-color: {C['primary']};
                border-width: 2px;
                padding: 0 11px;
            }}
        """)
        self.search_input.textChanged.connect(self.refresh_history)
        search_row.addWidget(self.search_input)
        search_row.addStretch()
        layout.addLayout(search_row)

        # 全选工具行
        select_row = QHBoxLayout()
        self.chk_select_all = QCheckBox("全选")
        self.chk_select_all.setFont(QFont("Microsoft YaHei", 12))
        self.chk_select_all.toggled.connect(self._on_select_all_toggled)
        self.lbl_selection_count = QLabel("已选 0 条")
        self.lbl_selection_count.setStyleSheet(
            f"color: {C['text_secondary']}; font-size: 12px;"
        )
        select_row.addWidget(self.chk_select_all)
        select_row.addWidget(self.lbl_selection_count)
        select_row.addStretch()
        layout.addLayout(select_row)

        # 表格
        self.table = DataTable()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["时间", "树种", "林班", "小班号", "蓄积量(m³)"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.MultiSelection)
        self.table.itemSelectionChanged.connect(self._update_selection_state)
        layout.addWidget(self.table)

        # 按钮行
        btn_row = QHBoxLayout()
        self.btn_load = ModernButton("加载选中记录", color=C["primary"])
        self.btn_edit = GhostButton("编辑选中记录")
        self.btn_delete = ModernButton("删除选中记录", color=C["error"])
        btn_row.addWidget(self.btn_load)
        btn_row.addWidget(self.btn_edit)
        btn_row.addWidget(self.btn_delete)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.btn_edit.clicked.connect(self._on_edit_clicked)

        self.refresh_history()

    def _extract_history_summary(self, item):
        """兼容新旧格式提取合计蓄积"""
        summaries = item.get('summaries', {})
        if isinstance(summaries, dict) and summaries:
            return sum(s.get('total_accumulation', 0) for s in summaries.values())
        summary = item.get('summary', {})
        return summary.get('total_accumulation', 0)

    def _extract_subcomp_numbers(self, item):
        """提取记录中所有小班号，用逗号拼接"""
        if 'all_subcomps_data' in item and item['all_subcomps_data']:
            nums = [str(sc['basic_info'].get('小班号', '')) for sc in item['all_subcomps_data']]
            return ','.join(n for n in nums if n)
        if 'input_data' in item:
            return str(item['input_data']['basic_info'].get('小班号', ''))
        return ''

    def refresh_history(self):
        query = self.search_input.text()
        history = self.data_manager.get_history_list(query)
        self.table.setRowCount(0)
        self.chk_select_all.blockSignals(True)
        self.chk_select_all.setChecked(False)
        self.chk_select_all.blockSignals(False)
        self.lbl_selection_count.setText("已选 0 条")
        for item in history:
            row = self.table.rowCount()
            self.table.insertRow(row)
            # 兼容多小班数据格式
            if 'all_subcomps_data' in item and item['all_subcomps_data']:
                basic = item['all_subcomps_data'][0]['basic_info']
            elif 'input_data' in item:
                basic = item['input_data']['basic_info']
            else:
                basic = {}

            sub_nums = self._extract_subcomp_numbers(item)
            total_acc = self._extract_history_summary(item)

            self.table.setItem(row, 0, QTableWidgetItem(item['timestamp']))
            self.table.setItem(row, 1, QTableWidgetItem(basic.get('优势树种', '')))
            self.table.setItem(row, 2, QTableWidgetItem(str(basic.get('林班', ''))))
            self.table.setItem(row, 3, QTableWidgetItem(sub_nums))
            self.table.setItem(row, 4, QTableWidgetItem(f"{round(total_acc):,}" if total_acc else "0"))
            self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, item)

    def get_selected_item(self):
        items = self.get_selected_items()
        return items[0] if items else None

    def get_selected_items(self):
        """返回所有选中的历史记录"""
        items = []
        for index in self.table.selectionModel().selectedRows():
            item = self.table.item(index.row(), 0)
            if item is not None:
                items.append(item.data(Qt.ItemDataRole.UserRole))
        return items

    def _on_select_all_toggled(self, checked):
        if checked:
            self.table.selectAll()
        else:
            self.table.clearSelection()

    def _update_selection_state(self):
        count = len(self.table.selectionModel().selectedRows())
        self.lbl_selection_count.setText(f"已选 {count} 条")
        all_selected = self.table.rowCount() > 0 and count == self.table.rowCount()
        self.chk_select_all.blockSignals(True)
        self.chk_select_all.setChecked(all_selected)
        self.chk_select_all.blockSignals(False)

    def _on_edit_clicked(self):
        item = self.get_selected_item()
        if item:
            self.edit_requested.emit(item)
        else:
            QMessageBox.warning(self, "提示", "请先选中一条历史记录！")
