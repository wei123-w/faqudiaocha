# -*- coding: utf-8 -*-
"""首页 — 高级设计：粒子背景、动态渐变、玻璃态卡片、微动效"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QFrame, QScrollArea, QGraphicsDropShadowEffect, QGraphicsOpacityEffect,
    QSizePolicy
)
from PyQt6.QtCore import (
    Qt, QTimer, QRectF, QPointF, QEasingCurve, QPropertyAnimation,
    QSequentialAnimationGroup, QPauseAnimation, QParallelAnimationGroup
)
from PyQt6.QtGui import (
    QFont, QPainter, QColor, QLinearGradient, QPainterPath,
    QPen, QBrush, QRadialGradient, QConicalGradient
)
import math
import random
import os

from src.ui.components.modern_widgets import ModernButton, GhostButton
from src.ui.styles import C, RADIUS
from src.ui.animations import (
    ParticleBackground, AnimatedGradientWidget, AnimatedLabel,
    fade_slide_up, fade_slide_up_stagger, count_up, smooth_fade_in,
    pulse_glow
)


# ═══════════════════════════════════════════════════════════
#  Hero 树木动画 — 更丰富的动态效果
# ═══════════════════════════════════════════════════════════

class TreeLandscapeWidget(QWidget):
    """高级树木景观动画 — 多树、飘叶、动态光效"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(260, 240)
        self.setStyleSheet("background: transparent;")
        self._time = 0
        self._leaves = []
        self._fireflies = []

        # 初始化飘叶
        for _ in range(15):
            self._leaves.append({
                'x': random.uniform(0, 260),
                'y': random.uniform(0, 200),
                'size': random.uniform(3, 8),
                'speed': random.uniform(0.3, 0.8),
                'sway': random.uniform(0, math.pi * 2),
                'sway_speed': random.uniform(0.015, 0.04),
                'rotation': random.uniform(0, 360),
                'rot_speed': random.uniform(-0.8, 0.8),
                'opacity': random.uniform(0.3, 0.7),
            })

        # 萤火虫
        for _ in range(6):
            self._fireflies.append({
                'x': random.uniform(30, 230),
                'y': random.uniform(20, 150),
                'radius': random.uniform(2, 4),
                'speed_x': random.uniform(-0.4, 0.4),
                'speed_y': random.uniform(-0.3, 0.3),
                'pulse': random.uniform(0, math.pi * 2),
                'pulse_speed': random.uniform(0.03, 0.07),
            })

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(35)

    def _tick(self):
        self._time += 1

        for leaf in self._leaves:
            leaf['y'] += leaf['speed']
            leaf['sway'] += leaf['sway_speed']
            leaf['rotation'] += leaf['rot_speed']
            leaf['x'] += math.sin(leaf['sway']) * 0.5
            if leaf['y'] > 250:
                leaf['y'] = -20
                leaf['x'] = random.uniform(0, 260)

        for ff in self._fireflies:
            ff['x'] += ff['speed_x']
            ff['y'] += ff['speed_y']
            ff['pulse'] += ff['pulse_speed']
            if ff['x'] < 0 or ff['x'] > 260:
                ff['speed_x'] *= -1
            if ff['y'] < 0 or ff['y'] > 200:
                ff['speed_y'] *= -1

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # 天空渐变
        sky_grad = QLinearGradient(0, 0, 0, h)
        sky_grad.setColorAt(0, QColor("#0D3B0E"))
        sky_grad.setColorAt(0.3, QColor("#1A3A1A"))
        sky_grad.setColorAt(0.7, QColor("#1B4D1B"))
        sky_grad.setColorAt(1, QColor("#0A2A0A"))
        painter.fillRect(0, 0, w, h, sky_grad)

        # 月亮
        moon_x = 200 + math.sin(self._time * 0.005) * 3
        moon_y = 40 + math.cos(self._time * 0.006) * 2
        moon_glow = QRadialGradient(QPointF(moon_x, moon_y), 55)
        moon_glow.setColorAt(0, QColor(255, 250, 220, 40))
        moon_glow.setColorAt(0.5, QColor(255, 250, 220, 15))
        moon_glow.setColorAt(1, QColor(255, 250, 220, 0))
        painter.setBrush(moon_glow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(moon_x, moon_y), 55, 55)

        moon_grad = QRadialGradient(QPointF(moon_x - 2, moon_y - 2), 20)
        moon_grad.setColorAt(0, QColor(255, 255, 240))
        moon_grad.setColorAt(0.7, QColor(255, 245, 210))
        moon_grad.setColorAt(1, QColor(255, 235, 180, 0))
        painter.setBrush(moon_grad)
        painter.drawEllipse(QPointF(moon_x, moon_y), 18, 18)

        # 远山层次
        painter.setPen(Qt.PenStyle.NoPen)
        mountain_layers = [
            (QColor(13, 55, 13), 0.5),
            (QColor(20, 70, 20), 0.7),
            (QColor(27, 85, 27), 0.85),
        ]
        for i, (color, y_factor) in enumerate(mountain_layers):
            painter.setBrush(color)
            path = QPainterPath()
            base_y = h * y_factor + 30
            path.moveTo(0, h)
            path.quadTo(w * 0.2, base_y - 25 + i * 10, w * 0.35, base_y - 10)
            path.quadTo(w * 0.5, base_y + 5, w * 0.65, base_y - 15)
            path.quadTo(w * 0.85, base_y - 5 + i * 5, w, base_y - 10)
            path.lineTo(w, h)
            path.closeSubpath()
            painter.drawPath(path)

        # 地面
        ground_grad = QLinearGradient(0, h - 30, 0, h)
        ground_grad.setColorAt(0, QColor(20, 60, 20))
        ground_grad.setColorAt(1, QColor(10, 40, 10))
        painter.setBrush(ground_grad)
        painter.drawRect(0, h - 30, w, 30)

        # 萤火虫
        for ff in self._fireflies:
            alpha = 0.3 + 0.3 * math.sin(ff['pulse'])
            c = QColor(180, 255, 150, int(alpha * 255))
            glow = QRadialGradient(QPointF(ff['x'], ff['y']), ff['radius'] * 3)
            glow.setColorAt(0, QColor(180, 255, 150, int(alpha * 200)))
            glow.setColorAt(1, QColor(180, 255, 150, 0))
            painter.setBrush(glow)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(ff['x'], ff['y']), ff['radius'] * 3, ff['radius'] * 3)
            painter.setBrush(QColor(220, 255, 200, int(alpha * 255)))
            painter.drawEllipse(QPointF(ff['x'], ff['y']), ff['radius'], ff['radius'])

        # 树木群
        trees = [
            (30, h - 45, 0.7, 0),
            (70, h - 55, 0.9, 1.5),
            (110, h - 40, 0.65, 3),
            (145, h - 50, 0.85, 1),
            (180, h - 42, 0.72, 2.5),
            (220, h - 48, 0.78, 0.5),
        ]

        for x, y, scale, phase in trees:
            sway = math.sin(self._time * 0.025 + phase) * 2.5
            self._draw_tree(painter, x + sway, y, scale)

        # 飘落叶片
        for leaf in self._leaves:
            painter.save()
            painter.translate(leaf['x'], leaf['y'])
            painter.rotate(leaf['rotation'])

            alpha = leaf['opacity'] * (0.6 + 0.4 * math.sin(leaf['sway']))
            c = QColor(100, 180, 100, int(alpha * 255))
            painter.setBrush(c)
            painter.setPen(Qt.PenStyle.NoPen)

            s = leaf['size']
            path = QPainterPath()
            path.moveTo(s * 0.5, 0)
            path.quadTo(s * 0.85, s * 0.25, s * 0.65, s * 0.6)
            path.quadTo(s * 0.5, s * 0.9, s * 0.5, s * 0.9)
            path.quadTo(s * 0.5, s * 0.9, s * 0.35, s * 0.6)
            path.quadTo(s * 0.15, s * 0.25, s * 0.5, 0)
            painter.drawPath(path)

            painter.restore()

        painter.end()

    def _draw_tree(self, painter, x, y, scale):
        """绘制单棵树 — 更丰富的细节"""
        painter.save()
        painter.translate(x, y)
        painter.scale(scale, scale)

        # 树干
        trunk_grad = QLinearGradient(-3, -30, 3, 0)
        trunk_grad.setColorAt(0, QColor(60, 40, 20))
        trunk_grad.setColorAt(0.5, QColor(80, 50, 25))
        trunk_grad.setColorAt(1, QColor(50, 30, 15))
        painter.setBrush(trunk_grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRect(-3, -28, 6, 28)

        # 树冠 5 层 — 更立体
        layer_colors = [
            ("#1A5C1A", "#2E7D32"),
            ("#1B6B1B", "#338A33"),
            ("#1F7A1F", "#3A9A3A"),
            ("#238823", "#43A047"),
            ("#2E9E2E", "#4CAF50"),
        ]

        base_y = -38
        for i, (dark, light) in enumerate(layer_colors):
            y_pos = base_y - i * 10
            size_x = 16 - i * 1.5
            size_y = 12 - i * 1.2

            crown_grad = QLinearGradient(0, y_pos - size_y, 0, y_pos + 2)
            crown_grad.setColorAt(0, QColor(light))
            crown_grad.setColorAt(0.6, QColor(dark))
            crown_grad.setColorAt(1, QColor(_darken_hex(dark, 20)))

            painter.setBrush(crown_grad)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(0, y_pos), size_x, size_y)

        painter.restore()


def _darken_hex(hex_color, amount):
    """将十六进制颜色变暗"""
    c = QColor(hex_color)
    c.setRed(max(0, c.red() - amount))
    c.setGreen(max(0, c.green() - amount))
    c.setBlue(max(0, c.blue() - amount))
    return c


# ═══════════════════════════════════════════════════════════
#  高级功能卡片
# ═══════════════════════════════════════════════════════════

class FeatureCard(QFrame):
    """带悬浮动效的高级功能卡片"""

    def __init__(self, emoji, title, desc, accent_color="#C8A951", parent=None):
        super().__init__(parent)
        self._accent = accent_color
        self._is_hovered = False
        self.setFixedSize(160, 110)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        # 阴影
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(12)
        shadow.setOffset(0, 2)
        shadow.setColor(QColor(0, 0, 0, 25))
        self.setGraphicsEffect(shadow)

        self._setup_style()
        self._build(emoji, title, desc)

    def _setup_style(self):
        self.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)

    def _build(self, emoji, title, desc):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        # 图标区
        icon_container = QFrame()
        icon_container.setFixedSize(44, 44)
        icon_container.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 {self._accent},
                    stop:1 {_lighten_hex(self._accent, 30)});
                border-radius: 12px;
            }}
        """)
        icon_layout = QVBoxLayout(icon_container)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label = QLabel(emoji)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setFont(QFont("", 20))
        icon_layout.addWidget(icon_label)
        layout.addWidget(icon_container)

        # 标题
        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        title_label.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(title_label)

        # 描述
        desc_label = QLabel(desc)
        desc_label.setFont(QFont("Microsoft YaHei", 9))
        desc_label.setStyleSheet(f"color: {C['text_secondary']};")
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)


def _lighten_hex(hex_color, amount):
    """将十六进制颜色变亮"""
    c = QColor(hex_color)
    c.setRed(min(255, c.red() + amount))
    c.setGreen(min(255, c.green() + amount))
    c.setBlue(min(255, c.blue() + amount))
    return c.name()


# ═══════════════════════════════════════════════════════════
#  首页主体
# ═══════════════════════════════════════════════════════════

class HomeWidget(QWidget):
    """首页 — 高级感设计"""

    def __init__(self, data_manager, reports_dir="dist/reports", parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self.reports_dir = reports_dir
        self._anim_started = False
        self._stat_targets = [0, 0, 0]
        self._setup_ui()

    def _setup_ui(self):
        # 根布局
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 背景色
        self.setStyleSheet("background: #0A0F0A;")

        # ── Hero 区域 ──
        hero = QFrame()
        hero.setFixedHeight(260)
        hero.setStyleSheet("background: transparent; border: none;")

        # 动态渐变背景层
        self._hero_gradient = AnimatedGradientWidget(hero)
        self._hero_particles = ParticleBackground(hero)

        # 让背景层随 hero 尺寸自动缩放
        def _resize_hero_bg(event):
            QFrame.resizeEvent(hero, event)
            self._hero_gradient.setGeometry(hero.rect())
            self._hero_particles.setGeometry(hero.rect())
        hero.resizeEvent = _resize_hero_bg

        # Hero 内容
        hero_content = QWidget(hero)
        hero_content.setStyleSheet("background: transparent;")
        hero_layout = QHBoxLayout(hero_content)
        hero_layout.setContentsMargins(50, 0, 50, 0)
        hero_layout.setSpacing(40)

        # 左侧文字区
        text_area = QWidget()
        text_area.setStyleSheet("background: transparent;")
        text_layout = QVBoxLayout(text_area)
        text_layout.setContentsMargins(0, 30, 0, 30)
        text_layout.setSpacing(10)

        # 顶部标签
        tag = QLabel("— 林业调查数字化平台 —")
        tag.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Light))
        tag.setStyleSheet(f"color: {C['gold_light']}; letter-spacing: 3px;")
        text_layout.addWidget(tag)

        # 主标题
        title = QLabel("伐区调查管理系统")
        title.setFont(QFont("Microsoft YaHei", 36, QFont.Weight.Bold))
        title.setStyleSheet("color: white;")
        text_layout.addWidget(title)

        # 副标题
        sub = QLabel("精准计算 · 智能分析 · 标准导出")
        sub.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Light))
        sub.setStyleSheet("color: rgba(255,255,255,0.7);")
        text_layout.addWidget(sub)

        # 分隔线
        divider = QFrame()
        divider.setFixedHeight(2)
        divider.setFixedWidth(60)
        divider.setStyleSheet(f"background: {C['gold']}; border-radius: 1px; border: none;")
        text_layout.addWidget(divider)

        # 统计数字区
        stats_row = QHBoxLayout()
        stats_row.setSpacing(32)

        self._stat_labels = []
        self._stat_desc_labels = []
        stat_labels = ["已处理小班", "计算记录", "导出报表"]

        for label in stat_labels:
            stat_widget = QWidget()
            stat_widget.setStyleSheet("background: transparent;")
            stat_layout = QVBoxLayout(stat_widget)
            stat_layout.setContentsMargins(0, 0, 0, 0)
            stat_layout.setSpacing(2)

            val_label = QLabel("0")
            val_label.setFont(QFont("Microsoft YaHei", 28, QFont.Weight.Bold))
            val_label.setStyleSheet(f"color: {C['gold_light']};")
            stat_layout.addWidget(val_label)
            self._stat_labels.append(val_label)

            lbl_label = QLabel(label)
            lbl_label.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Light))
            lbl_label.setStyleSheet("color: rgba(255,255,255,0.6);")
            stat_layout.addWidget(lbl_label)
            self._stat_desc_labels.append(lbl_label)

            stats_row.addWidget(stat_widget)

        stats_row.addStretch()
        text_layout.addLayout(stats_row)
        text_layout.addStretch()
        hero_layout.addWidget(text_area, 1)

        # 右侧树木景观
        tree_widget = TreeLandscapeWidget()
        tree_widget.setStyleSheet("background: transparent;")
        hero_layout.addWidget(tree_widget)

        layout.addWidget(hero)

        # ── 主内容区 ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: #0A0F0A;")
        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(40, 32, 40, 32)
        content_layout.setSpacing(24)

        # ── 快速开始按钮区 ──
        btn_section = self._create_section_card()
        btn_inner = QVBoxLayout(btn_section)
        btn_inner.setContentsMargins(32, 24, 32, 24)
        btn_inner.setSpacing(14)

        section_title = QLabel("快速开始")
        section_title.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        section_title.setStyleSheet(f"color: {C['text_primary']};")
        btn_inner.addWidget(section_title)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(14)

        self.btn_new = ModernButton("新建调查", color=C["forest_glow"])
        self.btn_new.setFixedHeight(52)
        self.btn_new.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Medium))
        self.btn_new.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new.setMinimumWidth(140)

        self.btn_history = GhostButton("历史记录")
        self.btn_history.setFixedHeight(52)
        self.btn_history.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Medium))
        self.btn_history.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_history.setMinimumWidth(140)
        self.btn_history.setStyleSheet(f"""
            QPushButton {{
                border-radius: 10px;
                border: 2px solid {C['forest_glow']};
                color: {C['forest_glow']};
                background: transparent;
                font-size: 14px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {C['primary_bg']};
                border-color: {C['gold']};
                color: {C['gold_dark']};
            }}
        """)

        self.btn_euca = GhostButton("桉树专项")
        self.btn_euca.setFixedHeight(52)
        self.btn_euca.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Medium))
        self.btn_euca.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_euca.setMinimumWidth(140)
        self.btn_euca.setStyleSheet(f"""
            QPushButton {{
                border-radius: 10px;
                border: 2px solid {C['gold']};
                color: {C['gold']};
                background: transparent;
                font-size: 14px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {C['gold_bg']};
                border-color: {C['gold_dark']};
                color: {C['gold_dark']};
            }}
        """)

        btn_row.addWidget(self.btn_new)
        btn_row.addWidget(self.btn_history)
        btn_row.addWidget(self.btn_euca)
        btn_row.addStretch()
        btn_inner.addLayout(btn_row)

        content_layout.addWidget(btn_section)

        # ── 功能模块卡片区 ──
        cards_section = self._create_section_card()
        cards_layout = QVBoxLayout(cards_section)
        cards_layout.setContentsMargins(32, 24, 32, 24)
        cards_layout.setSpacing(16)

        cards_title = QLabel("功能模块")
        cards_title.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        cards_title.setStyleSheet(f"color: {C['text_primary']};")
        cards_layout.addWidget(cards_title)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(16)

        card_configs = [
            ("📁", "模板管理", "导入和管理伐区模板", "#4CAF50"),
            ("📝", "数据录入", "录入调查数据", "#2196F3"),
            ("📊", "计算结果", "查看计算结果", "#FF9800"),
            ("📦", "报表导出", "导出标准报表", "#9C27B0"),
        ]

        self._feature_cards = []
        for emoji, title, desc, accent in card_configs:
            card = FeatureCard(emoji, title, desc, accent)
            self._feature_cards.append(card)
            cards_row.addWidget(card)

        cards_row.addStretch()
        cards_layout.addLayout(cards_row)

        content_layout.addWidget(cards_section)

        # ── 最近使用区域 ──
        recent_section = self._create_section_card()
        recent_layout = QVBoxLayout(recent_section)
        recent_layout.setContentsMargins(32, 24, 32, 24)
        recent_layout.setSpacing(12)

        recent_title = QLabel("最近使用")
        recent_title.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        recent_title.setStyleSheet(f"color: {C['text_primary']};")
        recent_layout.addWidget(recent_title)

        self.recent_list = QListWidget()
        self.recent_list.setStyleSheet(f"""
            QListWidget {{
                background: transparent;
                border: none;
                font-size: 13px;
                padding: 4px;
            }}
            QListWidget::item {{
                padding: 12px 16px;
                border-radius: 10px;
                margin: 3px 0;
                background: {C['bg']};
                border: 1px solid transparent;
            }}
            QListWidget::item:selected {{
                background: {C['primary_bg']};
                border: 1px solid {C['forest_soft']};
                color: {C['forest_deep']};
            }}
            QListWidget::item:hover {{
                background: {C['primary_bg']};
                border: 1px solid {C['forest_soft']};
            }}
        """)
        recent_layout.addWidget(self.recent_list)

        content_layout.addWidget(recent_section)
        content_layout.addStretch()

        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

    def _create_section_card(self):
        """创建统一的毛玻璃效果区域卡片"""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: rgba(255,255,255,0.95);
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['xl']}px;
            }}
        """)

        # 阴影
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 30))
        card.setGraphicsEffect(shadow)

        return card

    def showEvent(self, event):
        """页面显示时触发入场动画"""
        super().showEvent(event)
        self.refresh_stats()
        if not self._anim_started:
            self._anim_started = True
            # 延迟触发，等待布局完成
            QTimer.singleShot(100, self._play_entrance_animations)

    def refresh_stats(self):
        """从实际数据刷新首页统计数字"""
        try:
            history = self.data_manager.get_history_list()
            record_count = len(history)
            subcomp_count = 0
            for item in history:
                if 'all_subcomps_data' in item:
                    subcomp_count += len(item.get('all_subcomps_data', []))
                elif 'input_data' in item:
                    subcomp_count += 1

            report_count = 0
            if os.path.isdir(self.reports_dir):
                report_count = len([f for f in os.listdir(self.reports_dir)
                                    if f.lower().endswith('.pdf')])

            self._stat_targets = [subcomp_count, record_count, report_count]
            # 非动画状态下直接显示数值
            for label, target in zip(self._stat_labels, self._stat_targets):
                label.setText(str(target))
        except Exception as e:
            print(f"刷新首页统计失败: {e}")
            self._stat_targets = [0, 0, 0]

    def _play_entrance_animations(self):
        """播放入场动画序列"""
        # 统计数字滚动
        for label, target in zip(self._stat_labels, self._stat_targets):
            QTimer.singleShot(200, lambda l=label, t=target: count_up(l, t, duration=1200))

        # 功能卡片交错入场
        for i, card in enumerate(self._feature_cards):
            QTimer.singleShot(300 + i * 100, lambda c=card: fade_slide_up(c, duration=500))

    def _format_recent_item(self, item):
        """格式化历史记录为最近使用列表文本"""
        if 'all_subcomps_data' in item and item['all_subcomps_data']:
            basics = [sc['basic_info'] for sc in item['all_subcomps_data']]
            species = basics[0].get('优势树种', '未知')
            compartment = basics[0].get('林班', '')
            sub_comps = [str(b.get('小班号', '')) for b in basics if b.get('小班号')]
            sub_text = ','.join(sub_comps) if sub_comps else '未知'
            count = len(item['all_subcomps_data'])
            if count > 1:
                return f"{species}  |  林班{compartment} 小班{sub_text}  (共{count}个小班)"
            return f"{species}  |  林班{compartment} 小班{sub_text}"
        elif 'input_data' in item:
            bi = item['input_data']['basic_info']
            return f"{bi.get('优势树种', '未知')}  |  林班{bi.get('林班', '')} 小班{bi.get('小班号', '')}"
        return "未知数据"

    def refresh_recent(self):
        """刷新最近使用列表"""
        self.recent_list.clear()
        history = self.data_manager.get_history_list()
        for item in history[:5]:
            text = self._format_recent_item(item)
            icon = QListWidgetItem(text)
            icon.setData(Qt.ItemDataRole.UserRole, item)
            self.recent_list.addItem(icon)