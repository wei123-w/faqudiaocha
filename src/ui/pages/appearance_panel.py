# -*- coding: utf-8 -*-
"""外观设置面板 — 主题、字号与背景透明度"""

from PyQt6.QtCore import Qt, QRectF, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea,
    QSlider, QPushButton, QButtonGroup, QMessageBox, QSizePolicy,
)

from src.ui.styles import (
    C, RADIUS, LIGHT_THEME, DARK_THEME, THEME_LABELS,
    APPEARANCE_DEFAULTS, FONT_SIZE_CHOICES,
    load_appearance, save_appearance,
)
from src.ui.components.modern_widgets import ModernButton, GhostButton
from src.ui.components.toast import show_toast


def _card():
    frame = QFrame()
    frame.setStyleSheet(f"""
        QFrame {{
            background: {C['card']};
            border: 1px solid {C['border_light']};
            border-radius: {RADIUS['card']}px;
        }}
    """)
    return frame


def _title(text):
    label = QLabel(text)
    label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
    label.setStyleSheet(f"color: {C['primary']};")
    return label


def _hint(text):
    label = QLabel(text)
    label.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
    label.setWordWrap(True)
    return label


class _ThemePreview(QWidget):
    """主题缩略预览：侧栏 + 内容块的小型示意"""

    def __init__(self, palette, parent=None):
        super().__init__(parent)
        self._p = palette
        self.setFixedHeight(98)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        painter.setPen(QPen(QColor(self._p["border"]), 1))
        painter.setBrush(QColor(self._p["bg"]))
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 10, 10)

        painter.setPen(Qt.PenStyle.NoPen)

        # 侧边栏
        side_w = max(34, int(w * 0.2))
        painter.setBrush(QColor(self._p["card"]))
        painter.drawRoundedRect(QRectF(6, 6, side_w, h - 12), 7, 7)
        painter.setBrush(QColor(self._p["nav_sel_start"]))
        painter.drawRoundedRect(QRectF(11, 14, side_w - 10, 9), 4, 4)
        for i in range(3):
            painter.setBrush(QColor(self._p["nav_icon"]))
            painter.setOpacity(0.65)
            painter.drawRoundedRect(QRectF(11, 30 + i * 12, side_w - 10, 5), 2, 2)
        painter.setOpacity(1.0)

        # 内容区：标题条 + 两张卡片
        left = side_w + 14
        content_w = w - left - 8
        painter.setBrush(QColor(self._p["surface"]))
        painter.drawRoundedRect(QRectF(left, 10, content_w, 16), 5, 5)
        painter.setBrush(QColor(self._p["card"]))
        card_w = (content_w - 8) / 2
        painter.drawRoundedRect(QRectF(left, 34, card_w, h - 46), 6, 6)
        painter.drawRoundedRect(QRectF(left + card_w + 8, 34, card_w, h - 46), 6, 6)

        painter.setBrush(QColor(self._p["primary"]))
        painter.drawRoundedRect(QRectF(left + 7, 41, max(14, card_w * 0.4), 5), 2, 2)
        painter.setBrush(QColor(self._p["text_muted"]))
        painter.drawRoundedRect(QRectF(left + 7, 52, max(20, card_w * 0.62), 4), 2, 2)

        painter.setBrush(QColor(self._p["gold"]))
        painter.drawRoundedRect(QRectF(left + card_w + 15, 41, 10, 5), 2, 2)
        painter.setBrush(QColor(self._p["text_muted"]))
        painter.drawRoundedRect(QRectF(left + card_w + 15, 52, max(20, card_w * 0.5), 4), 2, 2)
        painter.end()


class _ThemeCard(QFrame):
    """可选主题卡片"""

    clicked = pyqtSignal(str)

    def __init__(self, key, palette, name, description, parent=None):
        super().__init__(parent)
        self._key = key
        self._selected = False
        self.setObjectName("themeCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(186)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(9)

        layout.addWidget(_ThemePreview(palette))

        head = QHBoxLayout()
        head.setSpacing(6)
        self._name = QLabel(name)
        self._name.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        head.addWidget(self._name)
        head.addStretch()
        self._check = QLabel("✓")
        self._check.setFixedWidth(16)
        head.addWidget(self._check)
        layout.addLayout(head)

        desc = QLabel(description)
        desc.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px;")
        desc.setWordWrap(True)
        layout.addWidget(desc)
        self._update_style()

    def key(self):
        return self._key

    def set_selected(self, selected):
        self._selected = bool(selected)
        self._update_style()

    def _update_style(self):
        if self._selected:
            background = C["primary_bg"]
            border = C["primary_light"]
            width = 2
            self._name.setStyleSheet(f"color: {C['primary']}; background: transparent;")
            self._check.setStyleSheet(
                f"color: {C['primary']}; font-size: 14px; font-weight: 700; background: transparent;"
            )
        else:
            background = C["surface"]
            border = C["border"]
            width = 1
            self._name.setStyleSheet(f"color: {C['text_primary']}; background: transparent;")
            self._check.setStyleSheet("color: transparent; background: transparent;")
        self.setStyleSheet(f"""
            QFrame#themeCard {{
                background: {background};
                border: {width}px solid {border};
                border-radius: {RADIUS['card']}px;
            }}
        """)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self._key)
        super().mouseReleaseEvent(event)


class _SizeButton(QPushButton):
    """字号选项按钮"""

    def __init__(self, value, label, parent=None):
        super().__init__(label, parent)
        self.value = value
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(58)
        self.setMinimumWidth(96)
        self.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Medium))
        self.setStyleSheet(f"""
            QPushButton {{
                background: {C['surface']};
                color: {C['text_secondary']};
                border: 1px solid {C['border']};
                border-radius: {RADIUS['card']}px;
                padding: 0 16px;
            }}
            QPushButton:hover {{
                border: 1px solid {C['primary_light']};
                color: {C['primary_mid']};
            }}
            QPushButton:checked {{
                background: {C['primary_bg']};
                color: {C['primary']};
                border: 2px solid {C['primary_light']};
                font-weight: 700;
            }}
        """)


class AppearanceSettingsPanel(QWidget):
    """外观设置：主题、字号、背景透明度"""

    def __init__(self, app_config=None, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self._theme = APPEARANCE_DEFAULTS["theme"]
        self._font_size = APPEARANCE_DEFAULTS["font_size"]
        self._opacity = APPEARANCE_DEFAULTS["bg_opacity"]
        self._build_ui()
        self.load_values()

    # ─────────── 界面 ───────────

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(16)

        layout.addWidget(self._build_theme_card())
        layout.addWidget(self._build_font_card())
        layout.addWidget(self._build_background_card())
        layout.addWidget(self._build_footer())
        layout.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def _build_theme_card(self):
        card = _card()
        box = QVBoxLayout(card)
        box.setContentsMargins(22, 18, 22, 20)
        box.setSpacing(6)

        box.addWidget(_title("主题"))
        box.addWidget(_hint("选择界面配色方案。浅色薄荷为默认风格，深色森林适合夜间查看。"))

        row = QHBoxLayout()
        row.setSpacing(14)
        self._theme_cards = {}
        for key, palette, desc in (
            ("light", LIGHT_THEME, "清爽通透的薄荷绿，适合日常办公"),
            ("dark", DARK_THEME, "低亮度的深林夜色，适合长时间查看"),
        ):
            theme_card = _ThemeCard(key, palette, THEME_LABELS[key], desc)
            theme_card.clicked.connect(self._on_theme_picked)
            row.addWidget(theme_card, 1)
            self._theme_cards[key] = theme_card
        box.addSpacing(8)
        box.addLayout(row)
        return card

    def _build_font_card(self):
        card = _card()
        box = QVBoxLayout(card)
        box.setContentsMargins(22, 18, 22, 20)
        box.setSpacing(6)

        box.addWidget(_title("界面字号"))
        box.addWidget(_hint("调整页面正文、列表与表单的整体字号，标题字号保持不变。"))
        box.addSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(10)
        self._size_group = QButtonGroup(self)
        self._size_group.setExclusive(True)
        self._size_buttons = {}
        for value, label in ((12, "小 12"), (13, "标准 13"), (14, "大 14")):
            button = _SizeButton(value, label)
            button.clicked.connect(lambda _checked=False, v=value: self._set_font_size(v))
            self._size_group.addButton(button)
            row.addWidget(button)
            self._size_buttons[value] = button
        row.addStretch()
        box.addLayout(row)
        return card

    def _build_background_card(self):
        card = _card()
        box = QVBoxLayout(card)
        box.setContentsMargins(22, 18, 22, 20)
        box.setSpacing(6)

        box.addWidget(_title("背景图片透明度"))
        box.addWidget(_hint("数值越高，背景画面越清晰；数值越低，内容区域越素净。"))
        box.addSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(14)

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(60, 100)
        self._opacity_slider.setSingleStep(5)
        self._opacity_slider.setPageStep(5)
        self._opacity_slider.setFixedHeight(24)
        self._opacity_slider.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                height: 6px;
                background: {C['border_light']};
                border-radius: 3px;
            }}
            QSlider::sub-page:horizontal {{
                height: 6px;
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {C['primary_mid']}, stop:1 {C['primary_light']});
                border-radius: 3px;
            }}
            QSlider::handle:horizontal {{
                width: 16px;
                height: 16px;
                margin: -6px 0;
                background: {C['surface']};
                border: 2px solid {C['primary_light']};
                border-radius: 8px;
            }}
        """)
        self._opacity_slider.valueChanged.connect(self._on_opacity_changed)
        row.addWidget(self._opacity_slider, 1)

        self._opacity_value = QLabel("80%")
        self._opacity_value.setFixedWidth(52)
        self._opacity_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._opacity_value.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        self._opacity_value.setStyleSheet(f"color: {C['primary_mid']};")
        row.addWidget(self._opacity_value)

        box.addLayout(row)
        return card

    def _build_footer(self):
        footer = QWidget()
        footer.setStyleSheet("background: transparent;")
        row = QHBoxLayout(footer)
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(12)

        note = QLabel("主题、字号与背景透明度将在重启软件后生效")
        note.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        row.addWidget(note)
        row.addStretch()

        self._btn_reset = GhostButton("恢复默认")
        self._btn_reset.setFixedHeight(38)
        self._btn_reset.clicked.connect(self._on_reset)
        row.addWidget(self._btn_reset)

        self._btn_save = ModernButton("保存设置")
        self._btn_save.setFixedHeight(38)
        self._btn_save.clicked.connect(self._on_save)
        row.addWidget(self._btn_save)
        return footer

    # ─────────── 交互 ───────────

    def _on_theme_picked(self, key):
        self._theme = key if key in self._theme_cards else APPEARANCE_DEFAULTS["theme"]
        self._sync_theme_cards()

    def _sync_theme_cards(self):
        for key, card in self._theme_cards.items():
            card.set_selected(key == self._theme)

    def _set_font_size(self, value):
        self._font_size = value if value in FONT_SIZE_CHOICES else APPEARANCE_DEFAULTS["font_size"]
        self._sync_size_buttons()

    def _sync_size_buttons(self):
        button = self._size_buttons.get(self._font_size)
        if button and not button.isChecked():
            button.setChecked(True)

    def _on_opacity_changed(self, value):
        self._opacity = int(value)
        self._opacity_value.setText(f"{self._opacity}%")

    def _on_reset(self):
        self._theme = APPEARANCE_DEFAULTS["theme"]
        self._font_size = APPEARANCE_DEFAULTS["font_size"]
        self._opacity = APPEARANCE_DEFAULTS["bg_opacity"]
        self._sync_theme_cards()
        self._sync_size_buttons()
        self._opacity_slider.setValue(self._opacity)
        self._opacity_value.setText(f"{self._opacity}%")

    def _on_save(self):
        try:
            save_appearance(self._theme, self._font_size, self._opacity)
        except Exception as exc:
            QMessageBox.warning(self, "保存失败", f"外观设置保存失败：{exc}")
            return
        show_toast(self, "外观设置已保存，重启软件后生效", duration=3200)

    # ─────────── 数据加载 ───────────

    def load_values(self):
        values = load_appearance()
        self._theme = values["theme"]
        self._font_size = values["font_size"]
        self._opacity = values["bg_opacity"]
        self._sync_theme_cards()
        self._sync_size_buttons()
        self._opacity_slider.blockSignals(True)
        self._opacity_slider.setValue(self._opacity)
        self._opacity_slider.blockSignals(False)
        self._opacity_value.setText(f"{self._opacity}%")
