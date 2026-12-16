# -*- coding: utf-8 -*-
"""首页 — 对齐原型：山林照片 Hero、快捷入口卡片、功能模块、最近使用"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QFrame, QScrollArea, QSizePolicy, QPushButton
)
from PyQt6.QtCore import Qt, QTimer, QRectF, pyqtSignal, QVariantAnimation
from PyQt6.QtGui import (
    QFont, QPainter, QColor, QLinearGradient, QPainterPath, QPixmap
)
from datetime import datetime
import os

from src.ui.components.modern_widgets import GhostButton
from src.ui.components.line_icons import LineIcon
from src.ui.styles import C
from src.ui.animations import count_up


# ─── 配色（跟随当前主题） ───────────────────────────────────
def _ink():
    return C["home_ink"]          # 主文字


def _ink_sub():
    return C["home_ink_sub"]      # 次级文字


def _green():
    return C["home_green"]        # 主绿色


def _action_card_qss(primary=False):
    """快捷入口卡片样式"""
    if primary:
        return f"""
            QPushButton#homeActionCardPrimary {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {C['home_green_soft']}, stop:1 {C['home_green_deep']});
                border: 1px solid {C['home_green_deep']};
                border-radius: 14px;
            }}
            QPushButton#homeActionCardPrimary:hover {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #55D79B, stop:1 #22A76E);
            }}
            QPushButton#homeActionCardPrimary:pressed {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #37B279, stop:1 #178253);
            }}
        """
    return f"""
        QPushButton#homeActionCard {{
            background: {C['home_card_bg']};
            border: 1px solid {C['home_card_border']};
            border-radius: 14px;
        }}
        QPushButton#homeActionCard:hover {{
            background: {C['home_card_hover']};
            border: 1px solid {C['home_card_border_hover']};
        }}
        QPushButton#homeActionCard:pressed {{
            background: {C['home_card_pressed']};
        }}
    """


def _icon_box_qss(primary=False):
    """卡片左侧图标底座样式"""
    if primary:
        return """
            QFrame { background: rgba(255,255,255,48);
                     border: 1px solid rgba(255,255,255,80); border-radius: 12px; }
        """
    return f"""
        QFrame {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                    stop:0 {C['home_icon_bg1']}, stop:1 {C['home_icon_bg2']});
                 border: 1px solid {C['home_icon_border']}; border-radius: 12px; }}
    """


def _make_icon_box(icon_name, primary):
    box = QFrame()
    box.setFixedSize(44, 44)
    box.setStyleSheet(_icon_box_qss(primary))
    inner = QVBoxLayout(box)
    inner.setContentsMargins(0, 0, 0, 0)
    inner.setAlignment(Qt.AlignmentFlag.AlignCenter)
    inner.addWidget(LineIcon(icon_name, "#FFFFFF" if primary else _green(), 24),
                    alignment=Qt.AlignmentFlag.AlignCenter)
    return box


# ═══════════════════════════════════════════════════════════
#  快捷入口卡片
# ═══════════════════════════════════════════════════════════

class HomeActionCard(QPushButton):
    """快速开始入口卡片：图标底座 + 标题 + 描述 + 右侧箭头"""

    def __init__(self, icon_name, title, description, primary=False, parent=None):
        super().__init__(parent)
        self._primary = primary
        self.setObjectName("homeActionCardPrimary" if primary else "homeActionCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(84)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setStyleSheet(_action_card_qss(primary))
        self._build(icon_name, title, description)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._primary:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        w, h = self.width(), self.height()
        # 右下山林剪影装饰
        for alpha, offset in ((26, 0), (16, 16)):
            path = QPainterPath()
            path.moveTo(w * 0.52, h)
            path.cubicTo(w * 0.66, h - 46 - offset, w * 0.82, h - 18 - offset, w, h - 34 - offset)
            path.lineTo(w, h)
            path.closeSubpath()
            painter.setBrush(QColor(255, 255, 255, alpha))
            painter.drawPath(path)
        painter.end()

    def _build(self, icon_name, title, description):
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)
        row.addWidget(_make_icon_box(icon_name, self._primary))

        text_box = QVBoxLayout()
        text_box.setSpacing(3)
        heading = QLabel(title)
        heading.setStyleSheet(
            "color:#FFFFFF;font-size:14px;font-weight:700;background:transparent;"
            if self._primary else
            f"color:{_ink()};font-size:14px;font-weight:700;background:transparent;"
        )
        detail = QLabel(description)
        detail.setStyleSheet(
            "color:rgba(255,255,255,215);font-size:11px;background:transparent;"
            if self._primary else
            f"color:{_ink_sub()};font-size:11px;background:transparent;"
        )
        text_box.addWidget(heading)
        text_box.addWidget(detail)
        row.addLayout(text_box, 1)

        arrow = QLabel("›")
        arrow.setStyleSheet(
            "color:rgba(255,255,255,225);font-size:22px;font-weight:600;background:transparent;"
            if self._primary else
            f"color:{C['home_arrow']};font-size:22px;font-weight:600;background:transparent;"
        )
        row.addWidget(arrow)


class FeatureCard(QFrame):
    """功能模块卡片：与快捷入口同款视觉，带点击信号"""

    clicked = pyqtSignal()

    def __init__(self, icon_name, title, desc, parent=None):
        super().__init__(parent)
        self.setObjectName("homeFeatureCard")
        self.setMinimumHeight(84)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(f"""
            QFrame#homeFeatureCard {{
                background: {C['home_card_bg']};
                border: 1px solid {C['home_card_border']};
                border-radius: 14px;
            }}
            QFrame#homeFeatureCard:hover {{
                background: {C['home_card_hover']};
                border: 1px solid {C['home_card_border_hover']};
            }}
        """)
        self._build(icon_name, title, desc)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def _build(self, icon_name, title, desc):
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)
        row.addWidget(_make_icon_box(icon_name, False))

        text_box = QVBoxLayout()
        text_box.setSpacing(3)
        title_label = QLabel(title)
        title_label.setStyleSheet(f"color:{_ink()};font-size:14px;font-weight:700;background:transparent;")
        desc_label = QLabel(desc)
        desc_label.setStyleSheet(f"color:{_ink_sub()};font-size:11px;background:transparent;")
        text_box.addWidget(title_label)
        text_box.addWidget(desc_label)
        row.addLayout(text_box, 1)

        arrow = QLabel("›")
        arrow.setStyleSheet(f"color:{C['home_arrow']};font-size:22px;font-weight:600;background:transparent;")
        row.addWidget(arrow)


# ═══════════════════════════════════════════════════════════
#  Hero 照片横幅
# ═══════════════════════════════════════════════════════════

class HeroBanner(QFrame):
    """Hero 照片横幅 — 多张山林照片自动轮播 + 淡入淡出切换。"""

    index_changed = pyqtSignal(int)

    def __init__(self, image_paths, parent=None, interval=6000):
        super().__init__(parent)
        self._images = [QPixmap(p) for p in image_paths]
        self._images = [p for p in self._images if not p.isNull()]
        self._index = 0
        self._prev_index = 0
        self._fade = 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setStyleSheet("background: transparent;")

        self._fade_anim = QVariantAnimation(self)
        self._fade_anim.setDuration(650)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.valueChanged.connect(self._on_fade_changed)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.next_image)
        if len(self._images) > 1:
            self._timer.start(interval)

    # ── 轮播控制 ──
    def count(self):
        return len(self._images)

    def current_index(self):
        return self._index

    def next_image(self):
        if len(self._images) > 1:
            self.set_index((self._index + 1) % len(self._images))

    def restart_auto(self):
        """重置自动轮播计时（手动切换后调用，避免刚切换就再次切换）"""
        if len(self._images) > 1:
            self._timer.start()

    def set_index(self, index):
        if not self._images:
            return
        index = index % len(self._images)
        if index == self._index:
            return
        self._prev_index = self._index
        self._index = index
        self._fade = 0.0
        self._fade_anim.stop()
        self._fade_anim.start()
        self.index_changed.emit(self._index)

    def _on_fade_changed(self, value):
        self._fade = float(value)
        self.update()

    # ── 绘制 ──
    def _draw_photo(self, painter, pixmap, opacity, w, h):
        painter.setOpacity(opacity)
        scaled = pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = max(0, (scaled.width() - w) // 2)
        y = max(0, (scaled.height() - h) // 2)
        painter.drawPixmap(0, 0, scaled.copy(x, y, w, h))
        painter.setOpacity(1.0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 20, 20)
        painter.setClipPath(path)

        if not self._images:
            painter.fillRect(0, 0, w, h, QColor("#2E9E68"))
        elif self._fade >= 1.0:
            self._draw_photo(painter, self._images[self._index], 1.0, w, h)
        else:
            self._draw_photo(painter, self._images[self._prev_index], 1.0, w, h)
            self._draw_photo(painter, self._images[self._index], self._fade, w, h)

        # 浅色薄雾罩：让深色标题清晰（对齐原型）
        painter.fillRect(0, 0, w, h, QColor(240, 252, 246, 116))
        left_grad = QLinearGradient(0, 0, w * 0.66, 0)
        left_grad.setColorAt(0.0, QColor(240, 252, 246, 152))
        left_grad.setColorAt(1.0, QColor(240, 252, 246, 0))
        painter.fillRect(0, 0, w, h, left_grad)

        painter.end()


# ═══════════════════════════════════════════════════════════
#  首页主体
# ═══════════════════════════════════════════════════════════

class HomeWidget(QWidget):
    """首页 — 对齐薄荷绿原型布局"""

    def __init__(self, data_manager, reports_dir="dist/reports", parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self.reports_dir = reports_dir
        self._anim_started = False
        self._stat_targets = [0, 0, 0]
        self._setup_ui()

    # ─────────────── 构建 ───────────────

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 0, 20, 6)
        root.setSpacing(0)
        self.setStyleSheet("background: transparent;")

        root.addWidget(self._build_topbar())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(f"""
            QScrollArea {{ border: none; background: transparent; }}
            QScrollArea > QWidget > QWidget {{ background: transparent; }}
            QScrollBar:vertical {{ border: none; background: {C['scroll_track']};
                                   width: 6px; border-radius: 3px; }}
            QScrollBar::handle:vertical {{ background: {C['scroll_handle']}; border-radius: 3px; min-height: 32px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; border: none; }}
        """)
        scroll.viewport().setAutoFillBackground(False)
        scroll.viewport().setStyleSheet("background: transparent;")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        content.setAutoFillBackground(False)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 16)
        layout.setSpacing(12)

        layout.addWidget(self._build_hero())
        layout.addWidget(self._build_quick_section())
        layout.addWidget(self._build_modules_section())
        layout.addWidget(self._build_recent_section())
        layout.addStretch()

        scroll.setWidget(content)
        root.addWidget(scroll, 1)

    def _build_topbar(self):
        bar = QWidget()
        bar.setFixedHeight(46)
        bar.setStyleSheet("background: transparent;")
        row = QHBoxLayout(bar)
        row.setContentsMargins(6, 0, 6, 0)
        row.setSpacing(10)
        row.addStretch()

        dot = QLabel("●")
        dot.setStyleSheet(f"color:{_green()};font-size:10px;background:transparent;")
        row.addWidget(dot)

        online = QLabel("系统在线")
        online.setStyleSheet(f"color:{_ink()};font-size:12px;background:transparent;")
        row.addWidget(online)

        row.addWidget(self._topbar_divider())

        self.clock_label = QLabel()
        self.clock_label.setStyleSheet(f"color:{_ink_sub()};font-size:12px;background:transparent;")
        row.addWidget(self.clock_label)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._refresh_clock)
        self._clock_timer.start(1000)
        self._refresh_clock()
        return bar

    @staticmethod
    def _topbar_divider():
        line = QLabel("|")
        line.setStyleSheet(f"color:{C['home_divider']};font-size:12px;background:transparent;")
        return line

    def _build_hero(self):
        # src/ui/pages/home_page.py → 上溯四级到项目根目录
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__)))))
        hero_paths = [
            os.path.join(project_root, "assets", "home-hero.png"),
            os.path.join(project_root, "assets", "hero-2.png"),
        ]
        hero = HeroBanner(hero_paths)
        hero.setFixedHeight(196)
        self._hero = hero

        lay = QVBoxLayout(hero)
        lay.setContentsMargins(36, 22, 34, 14)
        lay.setSpacing(4)

        title = QLabel("伐区调查管理系统")
        title.setFont(QFont("Microsoft YaHei", 30, QFont.Weight.Bold))
        title.setStyleSheet("color:#0F4F35;background:transparent;")
        lay.addWidget(title)

        sub = QLabel("— 精准调查 · 科学管理 · 绿色发展 —")
        sub.setStyleSheet("color:#2C6A50;font-size:14px;background:transparent;")
        lay.addWidget(sub)

        lay.addStretch()

        # 统计项：玻璃质感小卡片（对齐原型）
        stats_row = QHBoxLayout()
        stats_row.setSpacing(10)
        self._stat_labels = []
        self._stat_desc_labels = []
        stat_configs = (("tree", "已处理小班"), ("chart", "计算记录"), ("export", "导出报表"))
        for icon_name, caption in stat_configs:
            stats_row.addWidget(self._hero_stat(icon_name, caption))
        stats_row.addStretch()
        lay.addLayout(stats_row)

        lay.addSpacing(10)

        # 轮播指示点：数量与照片数量一致，可点击切换
        self._hero_dots = []
        dots_row = QHBoxLayout()
        dots_row.setSpacing(6)
        for i in range(max(1, hero.count())):
            dot = QPushButton()
            dot.setFixedSize(9, 9)
            dot.setCursor(Qt.CursorShape.PointingHandCursor)
            dot.setFlat(True)
            dot.clicked.connect(lambda _=False, idx=i: self._switch_hero(idx))
            dots_row.addWidget(dot)
            self._hero_dots.append(dot)
        dots_row.addStretch()
        lay.addLayout(dots_row)
        self._sync_hero_dots(0)
        hero.index_changed.connect(self._sync_hero_dots)
        return hero

    def _switch_hero(self, index):
        """点击指示点切换 Hero 照片，并重置自动轮播节奏"""
        if not hasattr(self, "_hero"):
            return
        self._hero.set_index(index)
        self._hero.restart_auto()

    def _sync_hero_dots(self, active_index):
        for i, dot in enumerate(getattr(self, "_hero_dots", [])):
            if i == active_index:
                dot.setStyleSheet("""
                    QPushButton { background: #1E9A62; border: none; border-radius: 5px; }
                """)
            else:
                dot.setStyleSheet("""
                    QPushButton { background: rgba(30,120,80,90); border: none; border-radius: 4px; }
                    QPushButton:hover { background: rgba(30,120,80,150); }
                """)

    def _hero_stat(self, icon_name, caption):
        """玻璃质感统计小卡片：图标 + 数值 + 说明"""
        tile = QFrame()
        tile.setObjectName("heroStatTile")
        tile.setStyleSheet("""
            QFrame#heroStatTile {
                background: rgba(255,255,255,150);
                border: 1px solid rgba(255,255,255,220);
                border-radius: 14px;
            }
        """)
        tile.setFixedWidth(188)
        row = QHBoxLayout(tile)
        row.setContentsMargins(13, 11, 16, 11)
        row.setSpacing(11)

        icon_box = QFrame()
        icon_box.setFixedSize(40, 40)
        icon_box.setStyleSheet("""
            QFrame { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                        stop:0 #FFFFFF, stop:1 #DDF3E7);
                     border: 1px solid rgba(120,200,165,0.45); border-radius: 11px; }
        """)
        box_lay = QVBoxLayout(icon_box)
        box_lay.setContentsMargins(0, 0, 0, 0)
        box_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_lay.addWidget(LineIcon(icon_name, _green(), 22), alignment=Qt.AlignmentFlag.AlignCenter)

        box = QVBoxLayout()
        box.setSpacing(0)
        value = QLabel("0")
        value.setFont(QFont("Microsoft YaHei", 21, QFont.Weight.Bold))
        value.setStyleSheet("color:#12402C;background:transparent;")
        caption_label = QLabel(caption)
        caption_label.setStyleSheet("color:#3F6B58;font-size:11px;background:transparent;")
        box.addWidget(value)
        box.addWidget(caption_label)

        row.addWidget(icon_box)
        row.addLayout(box)

        self._stat_labels.append(value)
        self._stat_desc_labels.append(caption_label)
        return tile

    def _build_quick_section(self):
        card = self._create_section_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 14, 20, 16)
        lay.setSpacing(12)
        lay.addWidget(self._section_heading("⚡", "快速开始", "一键进入核心功能，开启高效工作"))

        row = QHBoxLayout()
        row.setSpacing(12)
        self.btn_new = HomeActionCard("tree", "新建调查", "开始新的伐区调查", primary=True)
        self.btn_history = HomeActionCard("history", "历史记录", "查看历史调查数据")
        self.btn_euca = HomeActionCard("chart", "桉树专项", "专项数据计算与分析")
        self.btn_tour = HomeActionCard("measure", "产品导览", "快速了解系统功能")
        for button in (self.btn_new, self.btn_history, self.btn_euca, self.btn_tour):
            row.addWidget(button, 1)
        lay.addLayout(row)
        return card

    def _build_modules_section(self):
        card = self._create_section_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 14, 20, 16)
        lay.setSpacing(12)
        lay.addWidget(self._section_heading("▦", "功能模块", "多种专业功能，满足不同工作需求"))

        row = QHBoxLayout()
        row.setSpacing(12)
        card_configs = [
            ("template", "模板管理", "导入和管理伐区模板"),
            ("entry", "数据录入", "录入调查数据"),
            ("result", "计算结果", "查看计算结果"),
            ("export", "报表导出", "导出标准报表"),
        ]
        self.feature_cards = []
        for icon_name, title, desc in card_configs:
            feature = FeatureCard(icon_name, title, desc)
            row.addWidget(feature, 1)
            self.feature_cards.append(feature)
        lay.addLayout(row)
        return card

    def _build_recent_section(self):
        card = self._create_section_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 14, 20, 16)
        lay.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(self._section_heading("◷", "最近使用", "快速继续上次的工作"))
        header.addStretch()
        self.btn_recent_all = GhostButton("查看全部  ›")
        self.btn_recent_all.setFixedHeight(32)
        self.btn_recent_all.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {_green()};
                border: 1px solid rgba(63,193,131,0.65);
                border-radius: 16px;
                padding: 0 14px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: rgba(63,193,131,0.12);
            }}
        """)
        header.addWidget(self.btn_recent_all)
        lay.addLayout(header)

        self.recent_empty = self._build_empty_state()
        lay.addWidget(self.recent_empty)

        self.recent_list = QListWidget()
        self.recent_list.setStyleSheet(f"""
            QListWidget {{
                background: transparent;
                border: none;
                font-size: 13px;
                padding: 2px;
            }}
            QListWidget::item {{
                padding: 10px 12px;
                border-radius: 10px;
                margin: 2px 0;
                color: {_ink()};
                background: {C['home_list_bg']};
                border: 1px solid transparent;
            }}
            QListWidget::item:selected {{
                background: {C['home_list_sel']};
                border: 1px solid {C['home_list_border']};
                color: {_ink()};
            }}
            QListWidget::item:hover {{
                background: {C['home_list_hover']};
                border: 1px solid {C['home_list_border']};
            }}
        """)
        lay.addWidget(self.recent_list)
        return card

    def _build_empty_state(self):
        widget = QWidget()
        widget.setMinimumHeight(112)
        widget.setStyleSheet(f"""
            QWidget {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                        stop:0 {C['home_empty_bg1']}, stop:1 {C['home_empty_bg2']});
                      border-radius: 12px; }}
        """)
        lay = QVBoxLayout(widget)
        lay.setContentsMargins(0, 18, 0, 18)
        lay.setSpacing(8)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(LineIcon("history", C["home_empty_icon"], 34), alignment=Qt.AlignmentFlag.AlignCenter)
        label = QLabel("暂无最近使用记录")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(f"color:{_ink_sub()};font-size:12px;background:transparent;")
        lay.addWidget(label, alignment=Qt.AlignmentFlag.AlignCenter)
        return widget

    @staticmethod
    def _section_heading(icon_text, title, description):
        widget = QWidget()
        widget.setStyleSheet("background:transparent;")
        row = QHBoxLayout(widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        icon = QLabel(icon_text)
        icon.setStyleSheet(f"color:{_green()};font-size:18px;font-weight:700;background:transparent;")
        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei", 15, QFont.Weight.Bold))
        title_label.setStyleSheet(f"color:{_ink()};background:transparent;")
        description_label = QLabel(description)
        description_label.setStyleSheet(f"color:{_ink_sub()};font-size:11px;background:transparent;")
        row.addWidget(icon)
        row.addWidget(title_label)
        row.addWidget(description_label)
        row.addStretch()
        return widget

    @staticmethod
    def _create_section_card():
        """首页内容分区卡片"""
        card = QFrame()
        card.setObjectName("homeSectionCard")
        card.setStyleSheet(f"""
            QFrame#homeSectionCard {{
                background: {C['home_section_bg']};
                border: 1px solid {C['home_card_border']};
                border-radius: 18px;
            }}
        """)
        return card

    # ─────────────── 数据刷新 ───────────────

    def _refresh_clock(self):
        self.clock_label.setText(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_stats()
        if not self._anim_started:
            self._anim_started = True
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
            for label, target in zip(self._stat_labels, self._stat_targets):
                label.setText(str(target))
        except Exception as e:
            print(f"刷新首页统计失败: {e}")
            self._stat_targets = [0, 0, 0]

    def _play_entrance_animations(self):
        """统计数字滚动入场"""
        for label, target in zip(self._stat_labels, self._stat_targets):
            QTimer.singleShot(200, lambda l=label, t=target: count_up(l, t, duration=1200))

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
            entry = QListWidgetItem(text)
            entry.setData(Qt.ItemDataRole.UserRole, item)
            self.recent_list.addItem(entry)
        has_recent = self.recent_list.count() > 0
        self.recent_empty.setVisible(not has_recent)
        self.recent_list.setVisible(has_recent)
