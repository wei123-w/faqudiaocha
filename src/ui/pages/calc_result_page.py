# -*- coding: utf-8 -*-
"""计算结果预览页 — 全场合计 + 各小班结果卡 + 径阶明细"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTableWidget,
    QTableWidgetItem, QScrollArea
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import (
    ModernButton, DataTable, SecondaryButton, GhostButton, StatCard
)
from src.ui.styles import C, RADIUS, table_stylesheet
from src.ui.components.empty_state import TableEmptyState


class SubcompResultCard(QFrame):
    """单个小班的计算结果卡（只读展示，点击切换明细）"""

    clicked = pyqtSignal(int)

    def __init__(self, item, parent=None):
        super().__init__(parent)
        self._sc_id = item.get("id")
        self._selected = False
        self.setObjectName("subcompResultCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(78)
        self._build(item)
        self.set_selected(False)

    def _build(self, item):
        row = QHBoxLayout(self)
        row.setContentsMargins(18, 12, 18, 12)
        row.setSpacing(14)

        left = QWidget()
        left.setFixedWidth(196)
        left.setStyleSheet("background: transparent;")
        left_col = QVBoxLayout(left)
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(3)

        title = QLabel(item.get("title") or f"小班 #{self._sc_id}")
        title.setStyleSheet(
            f"color: {C['text_primary']}; font-size: 14px; font-weight: 600;"
            f"background: transparent;"
        )
        meta = QLabel(item.get("meta", ""))
        meta.setStyleSheet(
            f"color: {C['text_muted']}; font-size: 11px; background: transparent;"
        )
        left_col.addWidget(title)
        left_col.addWidget(meta)
        row.addWidget(left)

        summary = item.get("summary") or {}
        metrics = [
            ("蓄积量", f"{round(float(summary.get('total_accumulation', 0) or 0)):,} m³"),
            ("每公顷蓄积", f"{float(summary.get('vol_per_ha', 0) or 0):.2f} m³/ha"),
            ("出材量", f"{round(float(summary.get('total_output', 0) or 0)):,} m³"),
            ("出材率", f"{float(summary.get('total_output_rate', 0) or 0) * 100:.1f} %"),
        ]
        for caption, value in metrics:
            block = QWidget()
            block.setStyleSheet("background: transparent;")
            column = QVBoxLayout(block)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(2)
            cap = QLabel(caption)
            cap.setStyleSheet(
                f"color: {C['text_muted']}; font-size: 10px; background: transparent;"
            )
            val = QLabel(value)
            val.setStyleSheet(
                f"color: {C['text_primary']}; font-size: 15px; font-weight: 600;"
                f"background: transparent;"
            )
            column.addWidget(cap)
            column.addWidget(val)
            row.addWidget(block, 1)

        chevron = QLabel("›")
        chevron.setStyleSheet(
            f"color: {C['text_muted']}; font-size: 18px; background: transparent;"
        )
        row.addWidget(chevron)

    def set_selected(self, selected):
        self._selected = bool(selected)
        if self._selected:
            self.setStyleSheet(f"""
                QFrame#subcompResultCard {{
                    background: {C['primary_bg']};
                    border: 1.5px solid {C['primary_light']};
                    border-radius: {RADIUS['card']}px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame#subcompResultCard {{
                    background: {C['surface']};
                    border: 1px solid {C['border']};
                    border-radius: {RADIUS['card']}px;
                }}
                QFrame#subcompResultCard:hover {{
                    border-color: {C['primary_light']};
                }}
            """)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self._sc_id)
        super().mouseReleaseEvent(event)


class CalculationPreviewWidget(QWidget):
    """计算结果预览：顶部全场合计、中部各小班结果卡、底部选中班径阶明细"""

    subcomp_selected = pyqtSignal(object)  # 用户切换小班（仅通知，不改动计算结果）

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []
        self._cards = []
        self._index = -1
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 24)
        layout.setSpacing(14)

        # 标题
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title = QLabel("计算结果预览")
        title.setFont(QFont("Microsoft YaHei", 22, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']}; font-size: 22px;")
        title_row.addWidget(title)
        self.lbl_scope = QLabel("")
        self.lbl_scope.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        title_row.addWidget(self.lbl_scope, 0, Qt.AlignmentFlag.AlignBottom)
        title_row.addStretch()
        layout.addLayout(title_row)

        # 全场合计卡片
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self.card_acc = StatCard.create_green("总蓄积量", "0.00", "m³")
        self.card_ha = StatCard.create_blue("每公顷蓄积", "0.00", "m³/ha")
        self.card_out = StatCard.create_accent("总出材量", "0.00", "m³")
        self.card_rate = StatCard.create_teal("出材率", "0.0%", "%")
        cards_row.addWidget(self.card_acc)
        cards_row.addWidget(self.card_ha)
        cards_row.addWidget(self.card_out)
        cards_row.addWidget(self.card_rate)
        layout.addLayout(cards_row)

        # 各小班结果卡
        self.cards_section = QWidget()
        self.cards_section.setStyleSheet("background: transparent;")
        section_layout = QVBoxLayout(self.cards_section)
        section_layout.setContentsMargins(0, 0, 0, 0)
        section_layout.setSpacing(8)

        section_title = QLabel("各小班计算结果")
        section_title.setStyleSheet(
            f"color: {C['text_secondary']}; font-size: 12px; font-weight: 600;"
        )
        section_layout.addWidget(section_title)

        self.cards_scroll = QScrollArea()
        self.cards_scroll.setWidgetResizable(True)
        self.cards_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.cards_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.cards_scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 2, 0)
        self.cards_layout.setSpacing(8)
        self.cards_layout.addStretch()
        self.cards_scroll.setWidget(self.cards_container)
        section_layout.addWidget(self.cards_scroll)
        layout.addWidget(self.cards_section)

        # 径阶明细标题 + 当前小班 + 上/下一班
        detail_row = QHBoxLayout()
        detail_row.setSpacing(10)
        detail_label = QLabel("<b>各径阶计算明细</b>")
        detail_label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        detail_label.setStyleSheet(f"color: {C['text_primary']}; font-size: 14px;")
        detail_row.addWidget(detail_label)
        self.lbl_current = QLabel("")
        self.lbl_current.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        detail_row.addWidget(self.lbl_current)
        detail_row.addStretch()

        self.btn_prev = GhostButton("上一班")
        self.btn_prev.setFixedHeight(30)
        self.btn_prev.clicked.connect(self._show_previous)
        detail_row.addWidget(self.btn_prev)

        self.btn_next = GhostButton("下一班")
        self.btn_next.setFixedHeight(30)
        self.btn_next.clicked.connect(self._show_next)
        detail_row.addWidget(self.btn_next)
        layout.addLayout(detail_row)

        self.table = DataTable()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["径阶(cm)", "平均树高(m)", "径阶蓄积(m³)", "出材率(%)", "出材量(m³)"])
        for i in range(5):
            self.table.setColumnWidth(i, 140)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        # 统一表格样式（斑马纹 + 悬停 + 固定表头）
        self.table.setStyleSheet(table_stylesheet() + """
            QTableWidget {
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 8px;
            }
        """)
        layout.addWidget(self.table, 1)
        self.table_empty = TableEmptyState(
            self.table, "暂无计算结果", "在「数据录入」页完成录入并点击计算后，径阶明细会显示在这里"
        )
        self.table_empty.update_visibility()

        # 底部按钮
        btn_row = QHBoxLayout()
        self.btn_recalc = SecondaryButton("返回修改录入")
        self.btn_export = ModernButton("立即导出报表", color=C["accent"])
        btn_row.addWidget(self.btn_recalc)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_export)
        layout.addLayout(btn_row)

    # ─────────── 小班结果卡 ───────────

    def update_subcomps(self, items, focus_id=None):
        """刷新小班结果卡与明细。items 由主窗口按计算结果组装，本方法只做展示。"""
        self._items = list(items or [])
        self._clear_cards()

        for item in self._items:
            card = SubcompResultCard(item)
            card.clicked.connect(self._select_subcomp)
            self.cards_layout.insertWidget(self.cards_layout.count() - 1, card)
            self._cards.append(card)

        self._update_totals()
        self.cards_section.setVisible(bool(self._items))
        if not self._items:
            self._index = -1
            self.lbl_current.setText("")
            self.btn_prev.setEnabled(False)
            self.btn_next.setEnabled(False)
            self.update_table([])
            return

        self.cards_scroll.setFixedHeight(min(len(self._items) * 86 + 2, 274))
        index = 0
        if focus_id is not None:
            for i, item in enumerate(self._items):
                if item.get("id") == focus_id:
                    index = i
                    break
        self._select_index(index, emit=False)

    def _clear_cards(self):
        for card in self._cards:
            self.cards_layout.removeWidget(card)
            card.deleteLater()
        self._cards = []

    def _update_totals(self):
        """全场合计：累加各小班汇总，只用于展示，不参与计算与导出"""
        acc = sum(float((item.get("summary") or {}).get("total_accumulation", 0) or 0)
                  for item in self._items)
        out = sum(float((item.get("summary") or {}).get("total_output", 0) or 0)
                  for item in self._items)
        area = sum(float(item.get("area", 0) or 0) for item in self._items)
        per_ha = acc / area if area > 0 else 0.0
        rate = out / acc if acc > 0 else 0.0

        self.card_acc.lbl_value.setText(f"{round(acc):,}")
        self.card_ha.lbl_value.setText(f"{per_ha:.2f}")
        self.card_out.lbl_value.setText(f"{round(out):,}")
        self.card_rate.lbl_value.setText(f"{rate * 100:.1f}%")
        self.lbl_scope.setText(
            f"共 {len(self._items)} 个小班 · 全场合计" if self._items else ""
        )

    def _select_subcomp(self, subcomp_id):
        for index, item in enumerate(self._items):
            if item.get("id") == subcomp_id:
                self._select_index(index, emit=True)
                return

    def _select_index(self, index, emit=True):
        if not self._items:
            return
        index = max(0, min(index, len(self._items) - 1))
        self._index = index
        for i, card in enumerate(self._cards):
            card.set_selected(i == index)

        item = self._items[index]
        species = item.get("species") or ""
        current = item.get("title", "")
        if species:
            current = f"{current} · {species}"
        self.lbl_current.setText(f"当前：{current}")
        self.btn_prev.setEnabled(index > 0)
        self.btn_next.setEnabled(index < len(self._items) - 1)
        self.update_table(item.get("results") or [])
        if emit:
            self.subcomp_selected.emit(item.get("id"))

    def _show_previous(self):
        self._select_index(self._index - 1)

    def _show_next(self):
        self._select_index(self._index + 1)

    # ─────────── 径阶明细 ───────────

    def update_table(self, results):
        """填充径阶计算明细表"""
        self.table.setRowCount(0)
        if not results:
            self.table_empty.update_visibility()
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

        # 行填充完成后按实际行数更新空状态，避免插画层遮住明细
        self.table_empty.update_visibility()
