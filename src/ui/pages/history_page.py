# -*- coding: utf-8 -*-
"""历史记录页"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QLineEdit, QMessageBox, QFrame,
    QCheckBox, QDialog, QPlainTextEdit, QScrollArea, QPushButton
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import ModernButton, GhostButton, DangerButton, DataTable
from src.ui.styles import C, RADIUS
from src.ui.components.empty_state import TableEmptyState


class HistoryMgmtWidget(QWidget):
    edit_requested = pyqtSignal(object)  # 编辑某条历史记录

    def __init__(self, data_manager, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 24)
        layout.setSpacing(14)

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
        self.table_empty = TableEmptyState(
            self.table, "暂无历史记录", "完成一次伐区调查并保存后，历史记录会显示在这里"
        )

        # 按钮行
        btn_row = QHBoxLayout()
        self.btn_load = ModernButton("加载选中记录", color=C["primary"])
        self.btn_edit = GhostButton("编辑选中记录")
        self.btn_details = GhostButton("查看计算详情")
        self.btn_compare = GhostButton("对比两条记录")
        self.btn_delete = DangerButton("删除选中记录")
        btn_row.addWidget(self.btn_load)
        btn_row.addWidget(self.btn_edit)
        btn_row.addWidget(self.btn_details)
        btn_row.addWidget(self.btn_compare)
        btn_row.addWidget(self.btn_delete)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.btn_edit.clicked.connect(self._on_edit_clicked)
        self.btn_details.clicked.connect(self._on_details_clicked)
        self.btn_compare.clicked.connect(self._on_compare_clicked)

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
        self.table_empty.update_visibility()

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

    def _on_details_clicked(self):
        item = self.get_selected_item()
        if not item:
            QMessageBox.warning(self, "提示", "请先选中一条历史记录！")
            return

        calculation = item.get("calculation", {})
        snapshot = calculation.get("formula_snapshot")
        detail_dialog = QDialog(self)
        detail_dialog.setWindowTitle("历史计算详情")
        detail_dialog.setMinimumSize(760, 560)
        detail_dialog.resize(860, 680)
        detail_dialog.setStyleSheet(f"""
            QDialog {{ background: {C['bg']}; }}
            QLabel {{ color: {C['text_primary']}; }}
            QFrame#detailCard {{ background: #FFFFFF; border: 1px solid #E1E9E3; border-radius: {RADIUS['card']}px; }}
            QFrame#detailHeader {{ background: #0D3B0E; border: none; }}
            QLabel#eyebrow {{ color: #C9DCCB; font-size: 11px; }}
            QLabel#headerTitle {{ color: #FFFFFF; font-size: 22px; font-weight: 700; }}
            QLabel#headerSub {{ color: #D4E3D5; font-size: 12px; }}
            QLabel#sectionTitle {{ color: #183A22; font-size: 14px; font-weight: 700; }}
            QLabel#metaCaption {{ color: #718078; font-size: 11px; }}
            QLabel#metaValue {{ color: #173A23; font-size: 14px; font-weight: 600; }}
            QLabel#notice {{ color: #705B25; background: #FFF8E5; border: 1px solid #F0E1B6; border-radius: 9px; padding: 12px; }}
            QLabel#muted {{ color: #718078; font-size: 12px; }}
            QPlainTextEdit {{ background: #F7FAF8; border: 1px solid #E1E9E3; border-radius: 8px; color: #34463A; padding: 10px; font-family: Consolas; font-size: 11px; }}
            QPushButton#closeButton {{ background: #0D3B0E; color: white; border: none; border-radius: 8px; padding: 10px 24px; font-size: 13px; font-weight: 600; }}
            QPushButton#closeButton:hover {{ background: #1B5E20; }}
        """)

        shell = QVBoxLayout(detail_dialog)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        header = QFrame()
        header.setObjectName("detailHeader")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(28, 22, 28, 22)
        header_layout.setSpacing(5)
        eyebrow = QLabel("调查计算档案")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("历史计算详情")
        title.setObjectName("headerTitle")
        subtitle = QLabel("查看本次计算参数、运行时间与导出文件")
        subtitle.setObjectName("headerSub")
        header_layout.addWidget(eyebrow)
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        shell.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 20, 24, 20)
        content_layout.setSpacing(14)

        meta_card = QFrame()
        meta_card.setObjectName("detailCard")
        meta_layout = QHBoxLayout(meta_card)
        meta_layout.setContentsMargins(18, 16, 18, 16)
        meta_layout.setSpacing(24)

        def add_meta(caption, value, tooltip=""):
            block = QVBoxLayout()
            block.setSpacing(6)
            cap = QLabel(caption)
            cap.setObjectName("metaCaption")
            val = QLabel(value)
            val.setObjectName("metaValue")
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            if tooltip:
                val.setToolTip(tooltip)
            block.addWidget(cap)
            block.addWidget(val)
            meta_layout.addLayout(block, 1)

        record_time = str(item.get("timestamp", "—"))
        calc_time = str(calculation.get("calculated_at", "旧记录"))
        fingerprint = str(calculation.get("formula_version", "未记录"))
        add_meta("记录时间", record_time)
        add_meta("计算时间", calc_time)
        add_meta("参数版本", fingerprint[:16] + ("…" if len(fingerprint) > 16 else ""), fingerprint)
        content_layout.addWidget(meta_card)

        if not snapshot:
            notice = QLabel("旧记录未保存当时的计算参数。重新计算后，系统会自动记录参数快照和版本指纹。")
            notice.setObjectName("notice")
            notice.setWordWrap(True)
            content_layout.addWidget(notice)

        if snapshot:
            param_card = QFrame()
            param_card.setObjectName("detailCard")
            param_layout = QVBoxLayout(param_card)
            param_layout.setContentsMargins(18, 16, 18, 16)
            param_layout.setSpacing(10)
            param_title = QLabel("本次计算参数")
            param_title.setObjectName("sectionTitle")
            param_layout.addWidget(param_title)
            param_text = QPlainTextEdit()
            param_text.setReadOnly(True)
            param_text.setMaximumHeight(230)
            import json
            param_text.setPlainText(json.dumps(snapshot, ensure_ascii=False, indent=2))
            param_layout.addWidget(param_text)
            content_layout.addWidget(param_card)

        export_card = QFrame()
        export_card.setObjectName("detailCard")
        export_layout = QVBoxLayout(export_card)
        export_layout.setContentsMargins(18, 16, 18, 16)
        export_layout.setSpacing(10)
        export_title = QLabel("关联报表")
        export_title.setObjectName("sectionTitle")
        export_layout.addWidget(export_title)
        exports = item.get("exports", [])
        if exports:
            for entry in exports:
                row = QFrame()
                row.setStyleSheet("QFrame { background: #F5F8F6; border: 1px solid #E7EEE9; border-radius: 8px; }")
                row_layout = QVBoxLayout(row)
                row_layout.setContentsMargins(12, 10, 12, 10)
                row_layout.setSpacing(4)
                name = QLabel(str(entry.get("name", "报表")))
                name.setStyleSheet("font-size: 13px; font-weight: 600; color: #173A23; border: none; background: transparent;")
                path = QLabel(str(entry.get("path", "")))
                path.setObjectName("muted")
                path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                path.setWordWrap(True)
                when = QLabel(f"导出时间：{entry.get('exported_at', '—')}")
                when.setObjectName("muted")
                row_layout.addWidget(name)
                row_layout.addWidget(path)
                row_layout.addWidget(when)
                export_layout.addWidget(row)
        else:
            empty = QLabel("尚未关联导出报表")
            empty.setObjectName("muted")
            export_layout.addWidget(empty)
        content_layout.addWidget(export_card)
        content_layout.addStretch(1)
        scroll.setWidget(content)
        shell.addWidget(scroll, 1)

        footer = QFrame()
        footer.setStyleSheet("QFrame { background: #FFFFFF; border-top: 1px solid #E4EAE6; }")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(24, 12, 24, 12)
        footer_layout.addStretch()
        close_button = QPushButton("关闭")
        close_button.setObjectName("closeButton")
        close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        close_button.clicked.connect(detail_dialog.accept)
        footer_layout.addWidget(close_button)
        shell.addWidget(footer)
        detail_dialog.exec()

    def _on_compare_clicked(self):
        records = self.get_selected_items()
        if len(records) != 2:
            QMessageBox.information(self, "选择两条记录", "请按住 Ctrl 选择两条历史记录，再点击对比。")
            return

        import html
        from PyQt6.QtWidgets import QDialogButtonBox

        def totals(record):
            summaries = record.get("summaries", {})
            if summaries:
                values = list(summaries.values())
            elif record.get("summary"):
                values = [record["summary"]]
            else:
                values = []
            keys = ("total_accumulation", "total_output", "total_spec", "total_small", "total_trees")
            return {key: sum(float(value.get(key, 0) or 0) for value in values) for key in keys}

        labels = {
            "total_accumulation": "总蓄积量（立方米）",
            "total_output": "总出材量（立方米）",
            "total_spec": "规格材量（立方米）",
            "total_small": "小材量（立方米）",
            "total_trees": "株数（株）",
        }
        left, right = (totals(record) for record in records)
        rows = []
        for key, label in labels.items():
            a, b = left[key], right[key]
            rows.append(
                f"<tr><td>{label}</td><td>{a:,.2f}</td><td>{b:,.2f}</td>"
                f"<td>{b-a:+,.2f}</td></tr>"
            )
        first_calc = records[0].get("calculation", {}).get("formula_version", "旧记录无参数指纹")
        second_calc = records[1].get("calculation", {}).get("formula_version", "旧记录无参数指纹")
        html_text = (
            "<h2>历史计算结果对比</h2>"
            f"<p>记录一：{html.escape(str(records[0].get('timestamp', '')))}　参数指纹：{html.escape(str(first_calc))}</p>"
            f"<p>记录二：{html.escape(str(records[1].get('timestamp', '')))}　参数指纹：{html.escape(str(second_calc))}</p>"
            "<table border='1' cellspacing='0' cellpadding='7' width='100%'>"
            "<tr><th>指标</th><th>记录一</th><th>记录二</th><th>差值（二－一）</th></tr>"
            + "".join(rows) + "</table>"
        )
        dialog = QDialog(self)
        dialog.setWindowTitle("历史结果对比")
        dialog.resize(760, 420)
        layout = QVBoxLayout(dialog)
        browser = QTextBrowser()
        browser.setHtml(html_text)
        layout.addWidget(browser)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).clicked.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.exec()
