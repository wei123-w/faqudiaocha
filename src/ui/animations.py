# -*- coding: utf-8 -*-
"""高级动画工具集 — 粒子系统、入场动画、数字滚动"""

from PyQt6.QtCore import (
    QEasingCurve, QPropertyAnimation, QTimer, Qt, QPointF, QRectF,
    QSequentialAnimationGroup, QParallelAnimationGroup, QPauseAnimation,
    QPoint, pyqtProperty, QAbstractAnimation, QVariantAnimation
)
from PyQt6.QtWidgets import QWidget, QGraphicsOpacityEffect, QLabel
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QRadialGradient
import math
import random


# ═══════════════════════════════════════════════════════════
#  粒子系统 — 浮动光点背景
# ═══════════════════════════════════════════════════════════

class Particle:
    """单个粒子"""
    __slots__ = ('x', 'y', 'radius', 'speed_x', 'speed_y', 'opacity',
                 'pulse', 'pulse_speed', 'color')

    def __init__(self, w, h):
        self.x = random.uniform(0, w)
        self.y = random.uniform(0, h)
        self.radius = random.uniform(1.5, 4.5)
        self.speed_x = random.uniform(-0.3, 0.3)
        self.speed_y = random.uniform(-0.5, -0.15)
        self.opacity = random.uniform(0.15, 0.5)
        self.pulse = random.uniform(0, math.pi * 2)
        self.pulse_speed = random.uniform(0.01, 0.03)
        self.color = random.choice([
            QColor(255, 255, 255),
            QColor(200, 230, 200),
            QColor(160, 220, 180),
        ])


class ParticleBackground(QWidget):
    """粒子动画背景 — 浮动光点 + 飘落叶片"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._particles = []
        self._leaves = []
        self._time = 0
        self._initialized = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)  # ~30fps

    def showEvent(self, event):
        super().showEvent(event)
        if not self._initialized:
            self._init_particles()
            self._init_leaves()
            self._initialized = True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._init_particles()
        self._init_leaves()

    def _init_particles(self):
        self._particles = [
            Particle(self.width(), self.height())
            for _ in range(35)
        ]

    def _init_leaves(self):
        self._leaves = []
        for _ in range(12):
            self._leaves.append({
                'x': random.uniform(0, self.width()),
                'y': random.uniform(-50, self.height()),
                'size': random.uniform(6, 14),
                'speed': random.uniform(0.2, 0.7),
                'sway': random.uniform(0, math.pi * 2),
                'sway_speed': random.uniform(0.01, 0.03),
                'rotation': random.uniform(0, 360),
                'rot_speed': random.uniform(-0.5, 0.5),
                'opacity': random.uniform(0.2, 0.5),
                'color': random.choice([
                    QColor(46, 125, 50, 100),
                    QColor(76, 175, 80, 80),
                    QColor(129, 199, 132, 90),
                ])
            })

    def _tick(self):
        self._time += 1
        w, h = self.width(), self.height()

        for p in self._particles:
            p.x += p.speed_x
            p.y += p.speed_y
            p.pulse += p.pulse_speed
            if p.x < -10:
                p.x = w + 10
            elif p.x > w + 10:
                p.x = -10
            if p.y < -10:
                p.y = h + 10
                p.x = random.uniform(0, w)
            elif p.y > h + 10:
                p.y = -10
                p.x = random.uniform(0, w)

        for leaf in self._leaves:
            leaf['y'] += leaf['speed']
            leaf['sway'] += leaf['sway_speed']
            leaf['rotation'] += leaf['rot_speed']
            leaf['x'] += math.sin(leaf['sway']) * 0.4
            if leaf['y'] > h + 30:
                leaf['y'] = -30
                leaf['x'] = random.uniform(0, w)
                leaf['speed'] = random.uniform(0.2, 0.7)

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        for p in self._particles:
            alpha = p.opacity * (0.6 + 0.4 * math.sin(p.pulse))
            c = QColor(p.color)
            c.setAlphaF(max(0.05, alpha))
            painter.setBrush(c)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(p.x, p.y), p.radius, p.radius)

        for leaf in self._leaves:
            painter.save()
            painter.translate(leaf['x'] + leaf['size']/2, leaf['y'] + leaf['size']/2)
            painter.rotate(leaf['rotation'])
            painter.translate(-leaf['size']/2, -leaf['size']/2)

            c = QColor(leaf['color'])
            c.setAlphaF(max(0.05, leaf['opacity'] * (0.7 + 0.3 * math.sin(leaf['sway']))))
            painter.setBrush(c)
            painter.setPen(Qt.PenStyle.NoPen)

            s = leaf['size']
            path = QPainterPath()
            path.moveTo(s * 0.5, 0)
            path.quadTo(s * 0.9, s * 0.3, s * 0.7, s * 0.7)
            path.quadTo(s * 0.5, s, s * 0.5, s)
            path.quadTo(s * 0.5, s, s * 0.3, s * 0.7)
            path.quadTo(s * 0.1, s * 0.3, s * 0.5, 0)
            painter.drawPath(path)

            painter.restore()

        painter.end()


# ═══════════════════════════════════════════════════════════
#  动态渐变背景
# ═══════════════════════════════════════════════════════════

class AnimatedGradientWidget(QWidget):
    """动态渐变背景 — 颜色流动效果"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._time = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def _tick(self):
        self._time += 1
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        centers = [
            (w * 0.25 + math.sin(self._time * 0.01) * 20, h * 0.3 + math.cos(self._time * 0.013) * 15, 0.35),
            (w * 0.7 + math.cos(self._time * 0.012) * 25, h * 0.5 + math.sin(self._time * 0.011) * 20, 0.25),
            (w * 0.5 + math.sin(self._time * 0.008) * 30, h * 0.2 + math.cos(self._time * 0.015) * 10, 0.2),
        ]

        for cx, cy, intensity in centers:
            color = QColor(46, 160, 67, int(40 * intensity * (0.7 + 0.3 * math.sin(self._time * 0.02))))
            gradient = QRadialGradient(QPointF(cx, cy), max(w, h) * 0.6)
            gradient.setColorAt(0, color)
            gradient.setColorAt(0.5, QColor(46, 160, 67, int(15 * intensity)))
            gradient.setColorAt(1, QColor(0, 0, 0, 0))
            painter.setBrush(gradient)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRect(self.rect())

        painter.end()


# ═══════════════════════════════════════════════════════════
#  Opacity 辅助 — 处理已有阴影等特效的兼容
# ═══════════════════════════════════════════════════════════

def _get_or_create_opacity_effect(widget):
    """
    获取或创建 QGraphicsOpacityEffect。
    如果 widget 已有 QGraphicsDropShadowEffect 等其他特效，
    则返回 None (无法叠加两个 QGraphicsEffect)，跳过透明度动画。
    """
    from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QGraphicsBlurEffect, QGraphicsColorizeEffect

    existing = widget.graphicsEffect()
    if existing is None:
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        return effect
    if isinstance(existing, QGraphicsOpacityEffect):
        return existing
    # 已有阴影/模糊/着色等特效，返回 None
    return None


# ═══════════════════════════════════════════════════════════
#  入场动画
# ═══════════════════════════════════════════════════════════

def fade_slide_up(widget, duration=500, delay=0):
    """淡入 + 上滑动画 — 兼容已有阴影特效的 widget"""
    opacity_effect = _get_or_create_opacity_effect(widget)

    if opacity_effect is not None:
        opacity_effect.setOpacity(0)
        anim_opacity = QPropertyAnimation(opacity_effect, b"opacity")
        anim_opacity.setDuration(duration)
        anim_opacity.setStartValue(0.0)
        anim_opacity.setEndValue(1.0)
        anim_opacity.setEasingCurve(QEasingCurve.Type.OutCubic)
    else:
        anim_opacity = None

    orig_pos = widget.pos()
    widget.move(orig_pos.x(), orig_pos.y() + 30)

    anim_pos = QPropertyAnimation(widget, b"pos")
    anim_pos.setDuration(duration)
    anim_pos.setStartValue(widget.pos())
    anim_pos.setEndValue(orig_pos)
    anim_pos.setEasingCurve(QEasingCurve.Type.OutCubic)

    if delay > 0:
        if anim_opacity:
            group = QSequentialAnimationGroup()
            group.addAnimation(QPauseAnimation(delay))
            group.addAnimation(anim_opacity)
            group.start()
        group2 = QSequentialAnimationGroup()
        group2.addAnimation(QPauseAnimation(delay))
        group2.addAnimation(anim_pos)
        group2.start()
    else:
        if anim_opacity:
            anim_opacity.start()
        anim_pos.start()


def fade_slide_up_stagger(widgets, duration=500, stagger=80):
    """批量淡入上滑 — 交错延迟"""
    for i, w in enumerate(widgets):
        fade_slide_up(w, duration, delay=i * stagger)


def pulse_glow(widget, duration=600):
    """脉冲发光效果"""
    opacity_effect = _get_or_create_opacity_effect(widget)
    if opacity_effect is None:
        return

    anim = QPropertyAnimation(opacity_effect, b"opacity")
    anim.setDuration(duration)
    anim.setStartValue(0.6)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutBack)
    anim.start()


def smooth_fade_in(widget, duration=400):
    """平滑淡入"""
    opacity_effect = _get_or_create_opacity_effect(widget)
    if opacity_effect is None:
        return

    opacity_effect.setOpacity(0)
    anim = QPropertyAnimation(opacity_effect, b"opacity")
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.start()


# ═══════════════════════════════════════════════════════════
#  数字滚动动画
# ═══════════════════════════════════════════════════════════

class AnimatedLabel(QLabel):
    """支持数字滚动动画的标签"""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._anim_value = 0.0

    def get_anim_value(self):
        return self._anim_value

    def set_anim_value(self, val):
        self._anim_value = val

    animValue = pyqtProperty(float, get_anim_value, set_anim_value)


def count_up(label, target, duration=800, decimals=0, prefix="", suffix=""):
    """数字滚动动画 — 从0滚动到目标值。兼容 AnimatedLabel 和普通 QLabel"""
    if isinstance(label, AnimatedLabel):
        label._anim_target = target
        label._anim_decimals = decimals
        label._anim_prefix = prefix
        label._anim_suffix = suffix

        anim = QPropertyAnimation(label, b"animValue")
        anim.setDuration(duration)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(lambda v: _update_count(label, v))
        anim.start()
        label._count_anim = anim
    else:
        # 普通 QLabel：使用 QVariantAnimation，不依赖 widget 属性
        label._count_target = target
        label._count_dec = decimals
        label._count_prefix = prefix
        label._count_suffix = suffix

        anim = QVariantAnimation()
        anim.setDuration(duration)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(lambda v: _update_count_simple(label, v))
        anim.start()
        label._count_anim = anim


def _update_count(label, progress):
    target = getattr(label, '_anim_target', 0)
    dec = getattr(label, '_anim_decimals', 0)
    prefix = getattr(label, '_anim_prefix', "")
    suffix = getattr(label, '_anim_suffix', "")
    current = target * progress
    if dec > 0:
        label.setText(f"{prefix}{current:,.{dec}f}{suffix}")
    else:
        label.setText(f"{prefix}{int(round(current)):,}{suffix}")


def _update_count_simple(label, progress):
    target = getattr(label, '_count_target', 0)
    dec = getattr(label, '_count_dec', 0)
    prefix = getattr(label, '_count_prefix', "")
    suffix = getattr(label, '_count_suffix', "")
    current = target * progress
    if dec > 0:
        label.setText(f"{prefix}{current:,.{dec}f}{suffix}")
    else:
        label.setText(f"{prefix}{int(round(current)):,}{suffix}")


# ═══════════════════════════════════════════════════════════
#  页面切换动画
# ═══════════════════════════════════════════════════════════

def slide_in(widget, direction="right", duration=350):
    """页面滑入动画"""
    opacity_effect = _get_or_create_opacity_effect(widget)
    offsets = {"left": -40, "right": 40, "up": 20, "down": -20}
    offset = offsets.get(direction, 40)

    orig_pos = widget.pos()
    widget.move(orig_pos.x() + offset, orig_pos.y())

    anim_pos = QPropertyAnimation(widget, b"pos")
    anim_pos.setDuration(duration)
    anim_pos.setStartValue(widget.pos())
    anim_pos.setEndValue(orig_pos)
    anim_pos.setEasingCurve(QEasingCurve.Type.InOutCubic)

    if opacity_effect is not None:
        opacity_effect.setOpacity(0)
        anim_opacity = QPropertyAnimation(opacity_effect, b"opacity")
        anim_opacity.setDuration(duration)
        anim_opacity.setStartValue(0.0)
        anim_opacity.setEndValue(1.0)
        anim_opacity.setEasingCurve(QEasingCurve.Type.InOutCubic)
        parall = QParallelAnimationGroup()
        parall.addAnimation(anim_opacity)
        parall.addAnimation(anim_pos)
        parall.start()
    else:
        anim_pos.start()


def fade_in(widget, duration=400):
    """淡入动画"""
    opacity_effect = _get_or_create_opacity_effect(widget)
    if opacity_effect is None:
        return

    opacity_effect.setOpacity(0)
    anim = QPropertyAnimation(opacity_effect, b"opacity")
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.start()


def stagger_cards(cards, start_delay=60, duration=350):
    """卡片依次入场动画"""
    for i, card in enumerate(cards):
        QTimer.singleShot(i * start_delay, lambda w=card, d=duration: fade_slide_up(w, d))