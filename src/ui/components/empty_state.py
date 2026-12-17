# -*- coding: utf-8 -*-
"""统一空状态插画 — 无数据页面共用"""

import math

from PyQt6.QtCore import Qt, QPointF, QRectF, QEvent, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QFrame

from src.ui.components._helpers import _qc
from src.ui.styles import C, RADIUS


class EmptyState(QFrame):
    """空状态卡片：渐变山丘 + 柱条 + 树冠插画，配标题与引导文案"""

    def __init__(self, title="暂无数据", hint="", min_height=220, parent=None):
        super().__init__(parent)
        self.setObjectName("emptyStateCard")
        self._title = title
        self._hint = hint
        self.setMinimumHeight(min_height)
        self.setStyleSheet(f"""
            QFrame#emptyStateCard {{
                background: {C['home_card_bg']};
                border: 1px dashed {C['home_card_border']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        self._phase = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(2600)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._anim.valueChanged.connect(self._on_phase)

    def set_content(self, title=None, hint=None):
        if title is not None:
            self._title = title
        if hint is not None:
            self._hint = hint
        self.update()

    def start_animation(self):
        if self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()

    def stop_animation(self):
        self._anim.stop()

    def _on_phase(self, value):
        self._phase = float(value)
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.start_animation()

    def hideEvent(self, event):
        self.stop_animation()
        super().hideEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pulse = 0.5 + 0.5 * math.sin(self._phase * math.pi * 2)

        # 插画 + 文案整体垂直居中；高度不足时按比例缩小插画，避免文案被裁切
        s = max(0.55, min(1.0, h / 300.0))
        art_top, art_bottom = 72 * s, 48 * s
        text_h = 52
        top = max(4.0, (h - art_top - art_bottom - 10 - text_h) / 2)
        base_y = top + art_top

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_qc(C["home_green"], 26))
        painter.drawEllipse(QPointF(w / 2, base_y + 30 * s), 118 * s, 18 * s)

        bars = [
            (w / 2 - 92 * s, 26 * s, 16 * s),
            (w / 2 - 62 * s, 46 * s, 20 * s),
            (w / 2 - 32 * s, 36 * s, 24 * s),
        ]
        for index, (x, height, width) in enumerate(bars):
            alpha = 60 + int(50 * (0.5 + 0.5 * math.sin(self._phase * math.pi * 2 + index)))
            painter.setBrush(_qc(C["home_green_soft"], alpha))
            painter.drawRoundedRect(QRectF(x, base_y - height, width, height), 4 * s, 4 * s)

        # 树干与树冠
        painter.setPen(QPen(_qc(C["home_green"], 200), 3 * s, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(w / 2 + 62 * s, base_y + 16 * s),
                         QPointF(w / 2 + 62 * s, base_y - 26 * s))
        painter.setPen(Qt.PenStyle.NoPen)
        radius = (24 + pulse * 3) * s
        gradient = QRadialGradient(QPointF(w / 2 + 62 * s, base_y - 48 * s), radius)
        gradient.setColorAt(0.0, _qc(C["home_green"], 200))
        gradient.setColorAt(1.0, _qc(C["home_green"], 40))
        painter.setBrush(gradient)
        painter.drawEllipse(QPointF(w / 2 + 62 * s, base_y - 48 * s), radius, radius * 0.92)

        title_y = base_y + art_bottom + 10
        painter.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        painter.setPen(_qc(C["home_ink"]))
        painter.drawText(QRectF(0, title_y, w, 26),
                         Qt.AlignmentFlag.AlignCenter, self._title)
        if self._hint:
            painter.setFont(QFont("Microsoft YaHei", 10))
            painter.setPen(_qc(C["home_ink_sub"]))
            painter.drawText(QRectF(0, title_y + 24, w, 22),
                             Qt.AlignmentFlag.AlignCenter, self._hint)
        painter.end()


class TableEmptyState(EmptyState):
    """覆盖在表格之上的统一空状态层，按行数自动显隐。"""

    def __init__(self, table, title="暂无数据", hint=""):
        super().__init__(title, hint, 0, table)
        self._table = table
        # 覆盖在表格上，用不透明白底挡住表头
        self.setStyleSheet(f"""
            QFrame#emptyStateCard {{
                background: {C['card']};
                border: 1px dashed {C['border']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        table.installEventFilter(self)
        self.setGeometry(table.rect())
        self.hide()

    def eventFilter(self, obj, event):
        if obj is self._table and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._table.rect())
        return super().eventFilter(obj, event)

    def update_visibility(self):
        """数据刷新后调用：无行时显示空状态，有行时隐藏。"""
        self.setGeometry(self._table.rect())
        empty = self._table.rowCount() == 0
        self.setVisible(empty)
        if empty:
            self.raise_()

