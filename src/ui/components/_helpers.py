# -*- coding: utf-8 -*-
"""辅助颜色函数"""

from PyQt6.QtGui import QColor


def _lighten(hex_color, ratio=0.9):
    """将十六进制颜色变浅"""
    c = QColor(hex_color)
    r = min(255, int(c.red() + (255 - c.red()) * (1 - ratio)))
    g = min(255, int(c.green() + (255 - c.green()) * (1 - ratio)))
    b = min(255, int(c.blue() + (255 - c.blue()) * (1 - ratio)))
    return f"#{r:02X}{g:02X}{b:02X}"


def _darken(hex_color, amount=30):
    """将十六进制颜色变深"""
    c = QColor(hex_color)
    c.setRed(max(0, c.red() - amount))
    c.setGreen(max(0, c.green() - amount))
    c.setBlue(max(0, c.blue() - amount))
    return c.name()
