# -*- coding: utf-8 -*-
"""计算结果预览页 - 优化字体显示"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import ModernButton, DataTable, GhostButton, SecondaryButton
from src.ui.styles import C, RADIUS


class CalculationPreviewWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(20)

        # 标题
        title = QLabel("计算结果预览")
        title.setFont(QFont("Microsoft YaHei", 22, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']}; font-size: 22px;")
        layout.addWidget(title)

        # 统计卡片
        cards_row = QHBoxLayout()
        cards_row.setSpacing(16)
        self.card_acc = StatCard.create_green("总蓄积量", "0.00", "m³")
        self.card_ha = StatCard.create_blue("每公顷蓄积", "0.00", "m³/ha")
        self.card_out = StatCard.create_accent("总出材量", "0.00", "m³")
        self.card_rate = StatCard.create_teal("出材率", "0.0%", "%")
        cards_row.addWidget(self.card_acc)
        cards_row.addWidget(self.card_ha)
        cards_row.addWidget(self.card_out)
        cards_row.addWidget(self.card_rate)
        layout.addLayout(cards_row)

        # 详细结果表格
        detail_label = QLabel("<b>各径阶计算明细</b>")
        detail_label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        detail_label.setStyleSheet(f"color: {C['text_primary']}; margin-top: 8px; font-size: 14px;")
        layout.addWidget(detail_label)

        self.table = DataTable()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["径阶(cm)", "平均树高(m)", "径阶蓄积(m³)", "出材率(%)", "出材量(m³)"])
        for i in range(5):
            self.table.setColumnWidth(i, 140)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        # 优化表格字体
        self.table.setStyleSheet(f"""
            QTableWidget {{
                font-size: 13px;
                color: {C['text_primary']};
                background: {C['surface']};
                border: 1px solid {C['border']};
                border-radius: {RADIUS['panel']}px;
            }}
            QTableWidget::item {{
                padding: 8px;
                color: {C['text_primary']};
            }}
            QHeaderView::section {{
                background: {C['primary_bg']};
                color: {C['primary']};
                font-weight: bold;
                padding: 10px;
                border: 1px solid {C['border']};
            }}
        """)
        layout.addWidget(self.table)

        # 底部按钮
        btn_row = QHBoxLayout()
        self.btn_recalc = SecondaryButton("返回修改录入")
        self.btn_export = ModernButton("立即导出报表", color=C["accent"])
        btn_row.addWidget(self.btn_recalc)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_export)
        layout.addLayout(btn_row)

    def update_table(self, results):
        """填充径阶计算明细表"""
        self.table.setRowCount(0)
        if not results:
            return
        self.table.setRowCount(len(results))
        for i, r in enumerate(results):
            d_class = r.get("径阶(cm)", r.get("diameter_class", 0))
            h = r.get("树高(m)", r.get("avg_h", 0))
            v_total = r.get("v_total", 0)
            rate = r.get("output_rate", 0)
            out_total = r.get("output_total", 0)

            self.table.setItem(i, 0, QTableWidgetItem(str(int(float(d_class)))))
            self.table.setItem(i, 1, QTableWidgetItem(f"{float(h):.1f}"))
            self.table.setItem(i, 2, QTableWidgetItem(f"{float(v_total):.4f}"))
            self.table.setItem(i, 3, QTableWidgetItem(f"{float(rate) * 100:.1f}"))
            self.table.setItem(i, 4, QTableWidgetItem(f"{float(out_total):.4f}"))

            for j in range(5):
                item = self.table.item(i, j)
                if item:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)


# 需要从 modern_widgets 导入 StatCard
from src.ui.components.modern_widgets import StatCard
