# -*- coding: utf-8 -*-
"""主界面新手产品导览遮罩。"""

from PyQt6.QtCore import Qt, QRect, QRectF, QEvent, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel

from src.ui.styles import C
from src.ui.components.modern_widgets import ModernButton, GhostButton


class ProductTourOverlay(QWidget):
    """逐步定位主导航功能的轻量产品导览。"""

    closed = pyqtSignal(bool)

    STEPS = [
        (0, "首页总览", "首页汇总常用入口和最近使用情况。你可以从这里快速开始调查，也可以随时返回查看概况。"),
        (3, "数据录入", "在这里填写小班基础信息、检尺数据和更新信息。导览只介绍入口，不会修改或保存表单内容。"),
        (4, "计算结果", "查看当前调查数据的计算结果，并从结果页面继续复核或导出。计算规则和参数保持原样。"),
        (5, "图表分析", "用图表查看径阶、蓄积量和出材情况，辅助理解已生成的计算结果。"),
        (1, "伐区空间分布图", "查看地图底图与已加载图层，定位和浏览小班空间信息。导览不会增删图层。"),
        (7, "调查项目", "按调查任务组织项目并查看项目进度，便于管理一批调查工作。"),
        (11, "林地树木计算", "进入样地株数材积、车辆方数吨数和计算记录等独立工具。"),
        (12, "系统设置", "管理系统路径、计算参数和其他偏好。完成后即可开始使用系统。"),
    ]

    def __init__(self, host, navigation, stack=None, steps=None, on_close=None):
        super().__init__(host)
        self.host = host
        self.navigation = navigation
        self.stack = stack
        self._return_home_on_finish = steps is None
        self.steps = steps or self.STEPS
        self.on_close = on_close
        self.step_index = 0
        self.spotlight = QRect()
        self.setGeometry(host.rect())
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._build_card()
        host.installEventFilter(self)

    def _build_card(self):
        self.card = QFrame(self)
        self.card.setObjectName("productTourCard")
        self.card.setStyleSheet(f"""
            QFrame#productTourCard {{
                background: {C['surface']};
                border: 1px solid {C['border']};
                border-radius: 18px;
            }}
            QLabel#tourEyebrow {{ color: {C['primary']}; font-size: 12px; font-weight: 600; border: none; }}
            QLabel#tourTitle {{ color: {C['text_primary']}; font-size: 22px; font-weight: 700; border: none; }}
            QLabel#tourDescription {{ color: {C['text_secondary']}; font-size: 14px; border: none; }}
            QLabel#tourProgress {{ color: {C['text_muted']}; font-size: 12px; border: none; }}
        """)
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(10)

        self.eyebrow = QLabel("伐区调查管理系统 · 产品导览")
        self.eyebrow.setObjectName("tourEyebrow")
        layout.addWidget(self.eyebrow)
        self.title = QLabel()
        self.title.setObjectName("tourTitle")
        layout.addWidget(self.title)
        self.description = QLabel()
        self.description.setObjectName("tourDescription")
        self.description.setWordWrap(True)
        self.description.setMinimumHeight(58)
        layout.addWidget(self.description)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.progress = QLabel()
        self.progress.setObjectName("tourProgress")
        footer.addWidget(self.progress)
        footer.addStretch()
        self.skip_button = GhostButton("跳过导览")
        self.previous_button = GhostButton("上一步")
        self.next_button = ModernButton("下一步")
        footer.addWidget(self.skip_button)
        footer.addWidget(self.previous_button)
        footer.addWidget(self.next_button)
        layout.addLayout(footer)

        self.skip_button.clicked.connect(lambda: self._finish(mark_seen=True))
        self.previous_button.clicked.connect(self.previous_step)
        self.next_button.clicked.connect(self.next_step)
        self.card.setFixedWidth(590)
        self.card.setMinimumHeight(228)

    def start(self):
        self.step_index = 0
        self._show_step()
        self.show()
        self.raise_()
        self.setFocus()

    def _show_step(self):
        step = self.steps[self.step_index]
        nav_index, title, description = step[:3]
        self.navigation.setCurrentRow(nav_index)
        self.title.setText(title)
        self.description.setText(description)
        self.progress.setText(f"第 {self.step_index + 1} 步，共 {len(self.steps)} 步")
        self.previous_button.setEnabled(self.step_index > 0)
        last = self.step_index == len(self.steps) - 1
        self.next_button.setText("开始使用" if last else "下一步")
        self._update_spotlight()
        self._place_card()
        self.update()

    def _update_spotlight(self):
        step = self.steps[self.step_index]
        nav_index = step[0]
        target_type = step[3] if len(step) > 3 else "navigation"
        if target_type == "page_header" and self.stack is not None:
            target = self.stack.widget(nav_index)
            global_top_left = target.mapToGlobal(target.rect().topLeft())
            top_left = self.mapFromGlobal(global_top_left)
            rect = QRect(top_left, target.size())
            rect.setHeight(min(170, rect.height()))
            self.spotlight = rect.adjusted(8, 8, -8, -4)
            return

        item = self.navigation.item(nav_index)
        if item is None:
            self.spotlight = QRect()
            return
        rect = self.navigation.visualItemRect(item)
        global_top_left = self.navigation.viewport().mapToGlobal(rect.topLeft())
        top_left = self.mapFromGlobal(global_top_left)
        self.spotlight = QRect(top_left, rect.size()).adjusted(-5, -4, 5, 4)

    def _place_card(self):
        margin = 28
        width = min(590, max(420, self.width() - margin * 2))
        height = 228
        x = self.width() - width - margin
        y = self.height() - height - margin
        if y < 20:
            y = max(20, self.height() - height - 12)
        self.card.setGeometry(x, y, width, height)

    def next_step(self):
        if self.step_index >= len(self.steps) - 1:
            if self._return_home_on_finish:
                self.navigation.setCurrentRow(0)
            self._finish(mark_seen=True)
            return
        self.step_index += 1
        self._show_step()

    def previous_step(self):
        if self.step_index <= 0:
            return
        self.step_index -= 1
        self._show_step()

    def _finish(self, mark_seen):
        if self.on_close:
            self.on_close(mark_seen)
        self.hide()
        self.deleteLater()
        self.closed.emit(mark_seen)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        outer = QPainterPath()
        outer.addRect(QRectF(self.rect()))
        if not self.spotlight.isNull():
            cutout = QPainterPath()
            spotlight_rect = QRectF(self.spotlight)
            cutout.addRoundedRect(spotlight_rect, 12.0, 12.0)
            outer = outer.subtracted(cutout)
        painter.fillPath(outer, QColor(7, 18, 12, 172))
        if not self.spotlight.isNull():
            painter.setPen(QPen(QColor("#D9B75F"), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(self.spotlight), 12.0, 12.0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_spotlight()
        self._place_card()

    def eventFilter(self, watched, event):
        if watched is self.host and event.type() == QEvent.Type.Resize:
            self.setGeometry(self.host.rect())
            self._update_spotlight()
            self._place_card()
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._finish(mark_seen=True)
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Right):
            self.next_step()
        elif event.key() == Qt.Key.Key_Left:
            self.previous_step()
        else:
            super().keyPressEvent(event)
