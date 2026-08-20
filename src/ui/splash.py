# -*- coding: utf-8 -*-
"""启动闪屏 — 深色森林主题 + 飘落叶粒子动画"""

import math
import random
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, pyqtSignal
from PyQt6.QtGui import (
    QFont, QPainter, QColor, QLinearGradient, QPainterPath,
    QRadialGradient
)


class SplashWidget(QWidget):
    """高级启动闪屏 — 飘落树叶 + 粒子光点 + 毛玻璃面板"""

    finished = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(
            parent,
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(520, 320)

        self._time = 0
        self._leaves = []
        self._particles = []
        self._progress = 0
        self._init_leaves()
        self._init_particles()

        self._setup_ui()
        self._start_anim()

    def _init_leaves(self):
        self._leaves = []
        for _ in range(20):
            self._leaves.append({
                'x': random.uniform(-20, 540),
                'y': random.uniform(-60, 340),
                'size': random.uniform(5, 13),
                'speed': random.uniform(0.3, 1.0),
                'sway': random.uniform(0, math.pi * 2),
                'sway_speed': random.uniform(0.01, 0.04),
                'rotation': random.uniform(0, 360),
                'rot_speed': random.uniform(-1.0, 1.0),
                'opacity': random.uniform(0.25, 0.6),
                'color': random.choice([
                    QColor(76, 175, 80, 140),
                    QColor(129, 199, 132, 100),
                    QColor(165, 214, 167, 80),
                    QColor(200, 230, 201, 60),
                ])
            })

    def _init_particles(self):
        self._particles = []
        for _ in range(18):
            self._particles.append({
                'x': random.uniform(0, 520),
                'y': random.uniform(0, 320),
                'radius': random.uniform(1.0, 3.5),
                'speed_x': random.uniform(-0.2, 0.2),
                'speed_y': random.uniform(-0.4, -0.1),
                'pulse': random.uniform(0, math.pi * 2),
                'pulse_speed': random.uniform(0.02, 0.05),
                'opacity': random.uniform(0.3, 0.7),
            })

    def _setup_ui(self):
        # 毛玻璃内容面板
        panel = QWidget(self)
        panel.setFixedSize(420, 200)
        panel.move(50, 60)
        panel.setStyleSheet("""
            background: rgba(255,255,255,0.08);
            border: 1px solid rgba(255,255,255,0.12);
            border-radius: 20px;
        """)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(40, 30, 40, 24)
        layout.setSpacing(12)

        # 标题
        title = QLabel("伐区调查管理系统")
        title.setFont(QFont("Microsoft YaHei", 28, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("color: #FFFFFF; background: transparent; border: none;")
        layout.addWidget(title)

        # 副标题
        sub = QLabel("精准计算  ·  智能分析  ·  标准导出")
        sub.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Light))
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet("color: rgba(255,255,255,0.6); background: transparent; border: none;")
        layout.addWidget(sub)

        layout.addSpacing(14)

        # 进度条
        self.progress_bg = QLabel()
        self.progress_bg.setFixedHeight(4)
        self.progress_bg.setFixedWidth(340)
        self.progress_bg.setStyleSheet(
            "background: rgba(255,255,255,0.15); border-radius: 2px; border: none;"
        )
        layout.addWidget(self.progress_bg, alignment=Qt.AlignmentFlag.AlignCenter)

        self.progress_fill = QLabel()
        self.progress_fill.setFixedHeight(4)
        self.progress_fill.setFixedWidth(0)
        self.progress_fill.setStyleSheet(
            "background: qlineargradient(x1:0,y1:0,x2:1,y2:0, "
            "stop:0 #4CAF50, stop:1 #81C784); border-radius: 2px; border: none;"
        )
        layout.addWidget(self.progress_fill, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addSpacing(6)

        # 加载文字
        self.status_label = QLabel("正在初始化系统...")
        self.status_label.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Light))
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet(
            "color: rgba(255,255,255,0.5); background: transparent; border: none;"
        )
        layout.addWidget(self.status_label)

    def _start_anim(self):
        # 帧动画定时器
        self._frame_timer = QTimer(self)
        self._frame_timer.timeout.connect(self._tick)
        self._frame_timer.start(30)  # ~33fps

        # 进度条定时器
        self._progress_timer = QTimer(self)
        self._progress_timer.timeout.connect(self._advance_progress)
        self._progress_timer.start(25)

    def _tick(self):
        self._time += 1
        w, h = 520, 320

        # 更新飘叶
        for leaf in self._leaves:
            leaf['y'] += leaf['speed']
            leaf['sway'] += leaf['sway_speed']
            leaf['rotation'] += leaf['rot_speed']
            leaf['x'] += math.sin(leaf['sway']) * 0.6
            if leaf['y'] > h + 40:
                leaf['y'] = -40
                leaf['x'] = random.uniform(-20, 540)
                leaf['speed'] = random.uniform(0.3, 1.0)

        # 更新粒子
        for p in self._particles:
            p['x'] += p['speed_x']
            p['y'] += p['speed_y']
            p['pulse'] += p['pulse_speed']
            if p['x'] < -10:
                p['x'] = w + 10
            elif p['x'] > w + 10:
                p['x'] = -10
            if p['y'] < -10:
                p['y'] = h + 10
            elif p['y'] > h + 10:
                p['y'] = -10

        self.update()

    def _advance_progress(self):
        self._progress += 2.5
        max_w = self.progress_bg.width()

        if self._progress >= max_w:
            self._progress = max_w
            self._progress_timer.stop()
            self.status_label.setText("加载完成")
            self.progress_fill.setFixedWidth(int(max_w))
            self.finished.emit()
            QTimer.singleShot(500, self.close)
            return

        self.progress_fill.setFixedWidth(int(self._progress))

        # 动态加载文字
        pct = int(self._progress / max_w * 100)
        if pct < 30:
            self.status_label.setText("正在加载核心模块...")
        elif pct < 60:
            self.status_label.setText("正在初始化数据引擎...")
        elif pct < 85:
            self.status_label.setText("正在准备用户界面...")
        else:
            self.status_label.setText("即将完成...")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # 深色森林渐变背景
        bg_grad = QLinearGradient(0, 0, 0, h)
        bg_grad.setColorAt(0, QColor(13, 50, 13))
        bg_grad.setColorAt(0.4, QColor(10, 40, 10))
        bg_grad.setColorAt(0.7, QColor(8, 30, 8))
        bg_grad.setColorAt(1, QColor(5, 20, 5))
        painter.fillRect(0, 0, w, h, bg_grad)

        # 动态光晕
        for i, (cx, cy, radius, alpha) in enumerate([
            (w * 0.2 + math.sin(self._time * 0.008) * 15, h * 0.3, 130, 0.12),
            (w * 0.75 + math.cos(self._time * 0.01) * 20, h * 0.55, 150, 0.08),
            (w * 0.5 + math.sin(self._time * 0.006) * 10, h * 0.15, 100, 0.06),
        ]):
            glow = QRadialGradient(QPointF(cx, cy), radius)
            glow.setColorAt(0, QColor(46, 160, 67, int(255 * alpha * (0.7 + 0.3 * math.sin(self._time * 0.015 + i)))))
            glow.setColorAt(1, QColor(0, 0, 0, 0))
            painter.setBrush(glow)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRect(self.rect())

        # 粒子光点
        for p in self._particles:
            alpha = p['opacity'] * (0.5 + 0.5 * math.sin(p['pulse']))
            c = QColor(200, 240, 200, int(alpha * 255))
            painter.setBrush(c)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(p['x'], p['y']), p['radius'], p['radius'])

        # 飘落叶片
        for leaf in self._leaves:
            painter.save()
            painter.translate(leaf['x'], leaf['y'])
            painter.rotate(leaf['rotation'])

            alpha = leaf['opacity'] * (0.6 + 0.4 * math.sin(leaf['sway']))
            c = QColor(leaf['color'])
            c.setAlphaF(max(0.05, alpha))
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

        # 圆角边框
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.end()