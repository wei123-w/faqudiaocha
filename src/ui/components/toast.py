# -*- coding: utf-8 -*-
"""轻提示 Toast — 右下角淡入、自动消失，用于成功类操作反馈"""

from PyQt6.QtCore import (
    Qt, QPoint, QRectF, QPropertyAnimation, QEasingCurve, QTimer
)
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QApplication, QGraphicsOpacityEffect, QWidget
)

from src.ui.components._helpers import _qc
from src.ui.styles import C

_MARGIN = 22        # 距窗口右下角的边距
_GAP = 10           # 多条提示之间的间距
_RESERVED_BOTTOM = 30  # 预留状态栏高度


def _accent(kind):
    """提示类型对应的强调色"""
    return {
        "success": C["success"],
        "info": C["primary"],
        "warning": C["warning"],
        "error": C["error"],
    }.get(kind, C["success"])


class ToastCard(QWidget):
    """单条提示卡片：图标 + 文案，淡入后自动淡出"""

    def __init__(self, parent, text, kind="success", duration=2600):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._text = str(text)
        self._kind = kind
        self._accent = _accent(kind)

        font = QFont("Microsoft YaHei", 9)
        width = int(QFontMetricsF(font).horizontalAdvance(self._text)) + 84
        self.resize(max(200, width), 46)
        self._target = QPoint(0, 0)

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)

        self._fade_in = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade_in.setDuration(220)
        self._fade_in.setStartValue(0.0)
        self._fade_in.setEndValue(1.0)
        self._fade_in.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._slide = QPropertyAnimation(self, b"pos", self)
        self._slide.setDuration(260)
        self._slide.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._fade_out = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade_out.setDuration(200)
        self._fade_out.setStartValue(1.0)
        self._fade_out.setEndValue(0.0)
        self._fade_out.finished.connect(self._on_finished)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out.start)
        self._duration = duration

    # ── 生命周期 ──
    def show_at(self, target):
        self._target = QPoint(target)
        self.move(target.x(), target.y() + 14)
        self.show()
        self.raise_()
        self._slide.setStartValue(QPoint(target.x(), target.y() + 14))
        self._slide.setEndValue(QPoint(target))
        self._slide.start()
        self._fade_in.start()
        self._timer.start(self._duration)

    def dismiss(self):
        self._timer.stop()
        self._fade_out.start()

    def _on_finished(self):
        manager = _TOAST_MANAGER
        window = self.parentWidget()
        self.hide()
        if window is not None:
            manager._remove(window, self)
        self.deleteLater()

    # ── 绘制 ──
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        painter.setPen(QPen(_qc(self._accent, 90), 1))
        painter.setBrush(_qc(C["surface"], 250))
        painter.drawRoundedRect(rect, 10, 10)

        # 左侧图标圆底 + 对勾
        center = QPoint(int(26), self.height() // 2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_qc(self._accent, 34))
        painter.drawEllipse(center, 12, 12)

        painter.setPen(QPen(QColor(self._accent), 1.8, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self._kind == "warning" or self._kind == "error":
            painter.drawLine(center.x(), center.y() - 5, center.x(), center.y() + 1)
            painter.drawPoint(center.x(), center.y() + 5)
        else:
            path = QPainterPath()
            path.moveTo(center.x() - 4.5, center.y())
            path.lineTo(center.x() - 1, center.y() + 3.5)
            path.lineTo(center.x() + 4.8, center.y() - 3.5)
            painter.drawPath(path)

        painter.setFont(QFont("Microsoft YaHei", 9))
        painter.setPen(_qc(C["text_primary"]))
        painter.drawText(QRectF(46, 0, self.width() - 58, self.height()),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self._text)
        painter.end()


class _ToastManager:
    """按窗口维护提示栈，新提示叠在上一条上方"""

    def __init__(self):
        self._stacks = {}

    @staticmethod
    def _window_of(anchor):
        if isinstance(anchor, QWidget):
            window = anchor.window()
            if window is not None:
                return window
        return QApplication.activeWindow()

    def show(self, anchor, text, kind="success", duration=2600):
        # 容错：老代码里可能把元组 (parent, "文本") 传进来
        if isinstance(anchor, tuple):
            anchor, text = anchor[0], str(anchor[1])
        window = self._window_of(anchor)
        if window is None:
            return None

        card = ToastCard(window, text, kind, duration)
        stack = self._stacks.setdefault(window, [])
        stack.append(card)

        x = window.width() - card.width() - _MARGIN
        y = window.height() - _RESERVED_BOTTOM - _MARGIN - card.height()
        for other in reversed(stack[:-1]):
            if other.isVisible():
                y -= other.height() + _GAP
        card.show_at(QPoint(x, y))
        self._stacks[window] = [item for item in stack if item.isVisible()]
        return card

    def _remove(self, window, card):
        stack = self._stacks.get(window, [])
        if card in stack:
            stack.remove(card)
        if not stack:
            self._stacks.pop(window, None)

    def clear(self, window=None):
        targets = [window] if window is not None else list(self._stacks.keys())
        for target in targets:
            for card in list(self._stacks.get(target, [])):
                card.dismiss()


_TOAST_MANAGER = _ToastManager()


def show_toast(anchor, text, kind="success", duration=2600):
    """在窗口右下角弹出轻提示（成功类默认 2.6 秒后自动消失）"""
    return _TOAST_MANAGER.show(anchor, text, kind, duration)
