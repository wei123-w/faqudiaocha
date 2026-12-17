# -*- coding: utf-8 -*-
"""统一消息对话框 — 圆角卡片、主题配色、中文按钮

仅替换原生 QMessageBox 的外观与按钮文字，调用方式、返回值与原先完全一致。
"""

from PyQt6.QtCore import QEvent, QPoint, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
    QLabel, QMessageBox, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from src.ui.components._helpers import _qc
from src.ui.styles import C, FONT_FAMILY, RADIUS, body_font_px

StandardButton = QMessageBox.StandardButton

# 类型 → 强调色令牌 / 图标符号
_KIND_ACCENT = {
    "info": "primary",
    "question": "primary",
    "warning": "warning",
    "error": "error",
}
_GLYPH = {"info": "i", "question": "?", "warning": "!", "error": "✕"}

# 标准按钮 → 中文文案
_LABELS = {
    StandardButton.Ok: "确定",
    StandardButton.Save: "保存",
    StandardButton.SaveAll: "全部保存",
    StandardButton.Open: "打开",
    StandardButton.Yes: "是",
    StandardButton.YesToAll: "全部是",
    StandardButton.No: "否",
    StandardButton.NoToAll: "全部否",
    StandardButton.Abort: "中止",
    StandardButton.Retry: "重试",
    StandardButton.Ignore: "忽略",
    StandardButton.Cancel: "取消",
    StandardButton.Close: "关闭",
    StandardButton.Discard: "不保存",
    StandardButton.Apply: "应用",
    StandardButton.Reset: "重置",
    StandardButton.Help: "帮助",
}

# 从左到右的排列顺序：否定类在左，肯定类在右
_ORDER = (
    StandardButton.Yes, StandardButton.YesToAll, StandardButton.Ok,
    StandardButton.Save, StandardButton.SaveAll, StandardButton.Apply,
    StandardButton.Open, StandardButton.Retry, StandardButton.Ignore,
    StandardButton.Reset, StandardButton.No, StandardButton.NoToAll,
    StandardButton.Cancel, StandardButton.Discard, StandardButton.Abort,
    StandardButton.Close, StandardButton.Help,
)

_ACCEPT = {
    StandardButton.Yes, StandardButton.YesToAll, StandardButton.Ok,
    StandardButton.Save, StandardButton.SaveAll, StandardButton.Apply,
    StandardButton.Open, StandardButton.Retry, StandardButton.Ignore,
    StandardButton.Reset,
}


def _requested(buttons, std):
    """判断某标准按钮是否包含在 buttons 组合中"""
    try:
        return bool(int(buttons) & int(std))
    except (TypeError, ValueError):
        return False


class MessageDialog(QDialog):
    """主题化提示/确认对话框（无边框圆角卡片）"""

    def __init__(self, parent=None, title="", text="", buttons=StandardButton.Ok,
                 default_button=StandardButton.NoButton, kind="info"):
        super().__init__(parent)
        self._kind = kind if kind in _KIND_ACCENT else "info"
        self._chosen = StandardButton.NoButton
        self._escape_button = StandardButton.NoButton
        self._overlay = None
        self._drag_origin = None
        self._default_button = None

        self.setWindowTitle(str(title) or "提示")
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self._build(str(title), str(text), buttons, default_button)

    # ── 构建界面 ──
    def _build(self, title, text, buttons, default_button):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)

        self._card = QFrame()
        self._card.setObjectName("messageCard")
        self._card.setStyleSheet(f"""
            QFrame#messageCard {{
                background: {C['surface']};
                border: 1px solid {C['border']};
                border-radius: 14px;
            }}
        """)
        shadow = QGraphicsDropShadowEffect(self._card)
        shadow.setBlurRadius(42)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(0, 0, 0, 78))
        self._card.setGraphicsEffect(shadow)
        outer.addWidget(self._card)

        column = QVBoxLayout(self._card)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self._build_header(title))
        column.addWidget(self._build_body(text, buttons))
        column.addWidget(self._build_footer(buttons, default_button))

        content_width = self._content_width(title, text)
        self._card.setFixedWidth(content_width)
        self.setFixedWidth(content_width + 40)
        self.layout().activate()
        self.adjustSize()

    def _build_header(self, title):
        header = QWidget()
        header.setStyleSheet("background: transparent;")
        row = QHBoxLayout(header)
        row.setContentsMargins(22, 20, 14, 0)
        row.setSpacing(11)

        icon = QLabel()
        icon.setFixedSize(32, 32)
        icon.setStyleSheet("background: transparent;")
        icon.setPixmap(self._icon_pixmap(32))
        row.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)

        label = QLabel(str(title) or "提示")
        label.setStyleSheet(
            f"color: {C['text_primary']}; font-size: {body_font_px() + 3}px;"
            f"font-weight: 600; background: transparent;"
        )
        row.addWidget(label, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)

        close = QPushButton("✕")
        close.setFixedSize(26, 26)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setToolTip("关闭")
        close.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {C['text_muted']};
                border: none;
                border-radius: 6px;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background: {C['primary_bg']};
                color: {C['primary']};
            }}
        """)
        close.clicked.connect(self._on_close_clicked)
        row.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)

        header.installEventFilter(self)
        return header

    def _build_body(self, text, buttons):
        box = QWidget()
        box.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(22, 12, 22, 22)
        layout.setSpacing(0)

        body = QLabel(text)
        body.setTextFormat(Qt.TextFormat.PlainText)
        body.setWordWrap(True)
        body.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        body.setStyleSheet(
            f"color: {C['text_secondary']}; font-size: {body_font_px()}px;"
            f"background: transparent;"
        )
        body.installEventFilter(self)
        layout.addWidget(body)
        return box

    def _build_footer(self, buttons, default_button):
        box = QWidget()
        box.setStyleSheet("background: transparent;")
        layout = QHBoxLayout(box)
        layout.setContentsMargins(22, 0, 22, 20)
        layout.setSpacing(10)
        layout.addStretch(1)

        wanted = [std for std in _ORDER if _requested(buttons, std)]
        if not wanted:
            wanted = [StandardButton.Ok]

        default = default_button if _requested(buttons, default_button) else StandardButton.NoButton
        if default == StandardButton.NoButton:
            default = next((std for std in wanted if std in _ACCEPT), wanted[-1])

        rejects = [std for std in wanted if std not in _ACCEPT]
        accepts = [std for std in wanted if std in _ACCEPT]

        for std in rejects + accepts:
            primary = std in _ACCEPT
            button = self._make_button(std, primary, std == default)
            layout.addWidget(button)
            if std == default:
                self._default_button = button

        # ESC 与右上角关闭：优先取消类按钮，没有则等同默认按钮
        self._escape_button = rejects[0] if rejects else default
        return box

    def _make_button(self, std, primary, is_default):
        button = QPushButton(_LABELS.get(std, "确定"))
        button.setFixedHeight(36)
        button.setMinimumWidth(84)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFont(QFont(FONT_FAMILY, 10))
        if primary:
            button.setStyleSheet(f"""
                QPushButton {{
                    background: {C['button_bg']};
                    color: #FFFFFF;
                    border: none;
                    border-radius: {RADIUS['button']}px;
                    padding: 0 20px;
                    font-size: 12px;
                    font-weight: 500;
                }}
                QPushButton:hover {{ background: {C['primary_mid']}; }}
                QPushButton:pressed {{ background: {C['primary_dark']}; }}
            """)
        else:
            button.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {C['text_secondary']};
                    border: 1px solid {C['border']};
                    border-radius: {RADIUS['button']}px;
                    padding: 0 20px;
                    font-size: 12px;
                    font-weight: 500;
                }}
                QPushButton:hover {{
                    background: {C['primary_bg']};
                    color: {C['primary']};
                    border-color: {C['primary_light']};
                }}
                QPushButton:pressed {{ background: {C['table_sel']}; }}
            """)
        button.setDefault(is_default)
        button.setAutoDefault(is_default)
        button.clicked.connect(lambda _=False, value=std: self._finish(value))
        return button

    def _content_width(self, title, text):
        """按最长一行估算卡片宽度，短提示更紧凑、长提示自动换行"""
        body_font = QFont(FONT_FAMILY)
        body_font.setPixelSize(body_font_px())
        body_metrics = QFontMetricsF(body_font)
        title_font = QFont(FONT_FAMILY)
        title_font.setPixelSize(body_font_px() + 3)
        title_metrics = QFontMetricsF(title_font)

        longest = 0.0
        for line in text.split("\n"):
            longest = max(longest, body_metrics.horizontalAdvance(line))
        longest = max(longest, title_metrics.horizontalAdvance(title or "提示") + 92)
        return int(min(520, max(320, longest + 46)))

    # ── 图标 ──
    def _icon_pixmap(self, size):
        accent = _qc(C[_KIND_ACCENT[self._kind]])
        scale = 2
        canvas = int(size * scale)
        pixmap = QPixmap(canvas, canvas)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        background = QColor(accent)
        background.setAlpha(36)
        painter.setBrush(background)
        painter.drawEllipse(QRectF(0, 0, canvas, canvas))

        painter.setPen(QPen(accent, 1))
        glyph_font = QFont(FONT_FAMILY)
        glyph_font.setPixelSize(int(canvas * 0.52))
        glyph_font.setWeight(QFont.Weight.Bold)
        painter.setFont(glyph_font)
        painter.drawText(QRectF(0, 0, canvas, canvas),
                         Qt.AlignmentFlag.AlignCenter, _GLYPH[self._kind])
        painter.end()

        pixmap.setDevicePixelRatio(scale)
        return pixmap

    # ── 交互 ──
    def show_modal(self):
        self.exec()
        return self._chosen

    def _finish(self, std):
        self._chosen = std if std != StandardButton.NoButton else StandardButton.Ok
        self.accept()

    def _on_close_clicked(self):
        self._finish(self._escape_button)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._finish(self._escape_button)
            return
        super().keyPressEvent(event)

    def done(self, result):
        # Alt+F4 / 关闭窗口时与 ESC 行为一致，返回取消类按钮而不是空值
        if self._chosen == StandardButton.NoButton:
            self._chosen = self._escape_button
        self._detach_overlay()
        super().done(result)

    def eventFilter(self, obj, event):
        if obj is self._card:
            return False
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            return False
        if self._drag_origin is not None and event.type() == QEvent.Type.MouseMove:
            if event.buttons() & Qt.MouseButton.LeftButton:
                self.move(event.globalPosition().toPoint() - self._drag_origin)
        elif event.type() == QEvent.Type.MouseButtonRelease:
            self._drag_origin = None
        return super().eventFilter(obj, event)

    # ── 居中与遮罩 ──
    def showEvent(self, event):
        super().showEvent(event)
        self._center_on_parent()
        self._attach_overlay()
        if self._default_button is not None:
            self._default_button.setFocus()

    def _center_on_parent(self):
        parent = self.parentWidget()
        if parent is not None:
            anchor = parent.window()
            geo = anchor.frameGeometry() if anchor is not None else None
        else:
            geo = None
        if geo is None or not geo.isValid():
            screen = QApplication.primaryScreen()
            if screen is None:
                return
            geo = screen.availableGeometry()
        size = self.frameGeometry().size()
        if size.isEmpty():
            size = self.size()
        self.move(geo.center() - QPoint(size.width() // 2, size.height() // 2))

    def _attach_overlay(self):
        parent = self.parentWidget()
        host = parent.window() if parent is not None else None
        if host is None or host is self:
            return
        try:
            overlay = QWidget(host)
            overlay.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            overlay.setStyleSheet("background: rgba(8, 22, 16, 0.22);")
            overlay.setGeometry(host.rect())
            overlay.show()
            overlay.raise_()
            self._overlay = overlay
        except RuntimeError:
            self._overlay = None

    def _detach_overlay(self):
        overlay = self._overlay
        self._overlay = None
        if overlay is None:
            return
        try:
            overlay.hide()
            overlay.deleteLater()
        except RuntimeError:
            pass


# ─────────── QMessageBox 静态方法替换 ───────────

_INSTALLED = False


def _show(kind, parent, title, text, buttons, default_button):
    dialog = MessageDialog(
        parent if isinstance(parent, QWidget) else None,
        title, text,
        buttons if buttons is not None else StandardButton.Ok,
        default_button if default_button is not None else StandardButton.NoButton,
        kind,
    )
    return dialog.show_modal()


def install_styled_dialogs():
    """把 QMessageBox 的静态提示替换为主题化对话框（幂等）"""
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    def information(parent=None, title="", text="", buttons=StandardButton.Ok,
                    defaultButton=StandardButton.NoButton, **kwargs):
        return _show("info", parent, title, text,
                     kwargs.pop("buttons", buttons), kwargs.pop("default_button", defaultButton))

    def warning(parent=None, title="", text="", buttons=StandardButton.Ok,
                defaultButton=StandardButton.NoButton, **kwargs):
        return _show("warning", parent, title, text,
                     kwargs.pop("buttons", buttons), kwargs.pop("default_button", defaultButton))

    def critical(parent=None, title="", text="", buttons=StandardButton.Ok,
                 defaultButton=StandardButton.NoButton, **kwargs):
        return _show("error", parent, title, text,
                     kwargs.pop("buttons", buttons), kwargs.pop("default_button", defaultButton))

    def question(parent=None, title="", text="",
                 buttons=StandardButton.Yes | StandardButton.No,
                 defaultButton=StandardButton.NoButton, **kwargs):
        return _show("question", parent, title, text,
                     kwargs.pop("buttons", buttons), kwargs.pop("default_button", defaultButton))

    QMessageBox.information = staticmethod(information)
    QMessageBox.warning = staticmethod(warning)
    QMessageBox.critical = staticmethod(critical)
    QMessageBox.question = staticmethod(question)
