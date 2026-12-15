# -*- coding: utf-8 -*-
"""绘制应用内统一的简洁线条图标。"""

from PyQt6.QtCore import Qt, QSize, QRectF
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QWidget


def _draw_icon(painter, name, color):
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(painter.device().width() / 24, painter.device().height() / 24)
    pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine,
               Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "home":
        path = QPainterPath()
        path.moveTo(3, 11)
        path.lineTo(12, 3.5)
        path.lineTo(21, 11)
        path.moveTo(5.5, 9.5)
        path.lineTo(5.5, 20)
        path.lineTo(18.5, 20)
        path.lineTo(18.5, 9.5)
        painter.drawPath(path)
        painter.drawRoundedRect(10, 13, 4, 7, 1, 1)
    elif name == "map":
        painter.drawEllipse(8, 3, 8, 8)
        path = QPainterPath()
        path.moveTo(8.5, 9)
        path.lineTo(12, 21)
        path.lineTo(15.5, 9)
        painter.drawPath(path)
        painter.drawEllipse(QRectF(10.5, 5.5, 3.0, 3.0))
    elif name == "template":
        painter.drawRoundedRect(3, 6, 18, 14, 2, 2)
        painter.drawLine(3, 9, 9, 9)
        painter.drawLine(9, 9, 11, 6)
        painter.drawLine(11, 6, 18, 6)
    elif name == "entry":
        painter.drawRoundedRect(5, 3, 13, 18, 1, 1)
        painter.drawLine(8, 8, 15, 8)
        painter.drawLine(8, 11, 15, 11)
        painter.drawLine(8, 14, 12, 14)
        painter.drawLine(13, 19, 20, 12)
        painter.drawLine(12, 20, 13, 19)
    elif name == "result":
        painter.drawLine(4, 20, 20, 20)
        painter.drawLine(5, 19, 5, 5)
        painter.drawRoundedRect(8, 12, 3, 7, 1, 1)
        painter.drawRoundedRect(13, 8, 3, 11, 1, 1)
        painter.drawRoundedRect(18, 4, 3, 15, 1, 1)
    elif name == "chart":
        path = QPainterPath()
        path.moveTo(4, 19)
        path.lineTo(4, 5)
        path.moveTo(4, 19)
        path.lineTo(21, 19)
        painter.drawPath(path)
        painter.drawLine(7, 15, 11, 11)
        painter.drawLine(11, 11, 15, 13)
        painter.drawLine(15, 13, 20, 7)
        for x, y in ((7, 15), (11, 11), (15, 13), (20, 7)):
            painter.drawEllipse(x - 1, y - 1, 2, 2)
    elif name == "history":
        painter.drawEllipse(3, 3, 18, 18)
        painter.drawLine(12, 7, 12, 12)
        painter.drawLine(12, 12, 16, 15)
    elif name == "project":
        painter.drawRoundedRect(3, 5, 18, 15, 2, 2)
        painter.drawLine(3, 9, 21, 9)
        painter.drawLine(8, 5, 8, 3)
        painter.drawLine(16, 5, 16, 3)
    elif name == "measure":
        painter.drawEllipse(3, 3, 18, 18)
        painter.drawLine(12, 6, 12, 18)
        painter.drawLine(8, 9, 16, 9)
        painter.drawLine(8, 15, 16, 15)
    elif name == "export":
        painter.drawRoundedRect(5, 9, 14, 12, 1, 1)
        painter.drawLine(12, 15, 12, 3)
        painter.drawLine(8, 7, 12, 3)
        painter.drawLine(12, 3, 16, 7)
    elif name == "tree":
        painter.drawLine(12, 12, 12, 21)
        painter.drawLine(8, 21, 16, 21)
        painter.drawEllipse(5, 5, 8, 6)
        painter.drawEllipse(11, 3, 8, 6)
        painter.drawEllipse(8, 9, 9, 6)
    elif name == "guide":
        path = QPainterPath()
        path.moveTo(12, 20)
        path.cubicTo(9, 17.5, 6, 17.5, 3, 18)
        path.lineTo(3, 5)
        path.cubicTo(6.5, 4, 9.5, 5, 12, 7)
        path.moveTo(12, 20)
        path.cubicTo(15, 17.5, 18, 17.5, 21, 18)
        path.lineTo(21, 5)
        path.cubicTo(17.5, 4, 14.5, 5, 12, 7)
        path.moveTo(12, 7)
        path.lineTo(12, 20)
        painter.drawPath(path)
    elif name == "settings":
        painter.drawEllipse(8, 8, 8, 8)
        painter.drawEllipse(10, 10, 4, 4)
        for angle in range(0, 360, 45):
            painter.save()
            painter.translate(12, 12)
            painter.rotate(angle)
            painter.drawLine(0, -8, 0, -11)
            painter.restore()


class LineIcon(QWidget):
    """可按需指定颜色和尺寸的线条图标控件。"""

    def __init__(self, name, color="#326B4C", size=20, parent=None):
        super().__init__(parent)
        self.name = name
        self.color = color
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        _draw_icon(painter, self.name, self.color)


def line_icon(name, color="#D5E2D9", size=20):
    """创建用于列表项的线条图标。"""
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    _draw_icon(painter, name, color)
    painter.end()
    return QIcon(pixmap)
