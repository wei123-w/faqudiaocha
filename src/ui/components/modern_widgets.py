# -*- coding: utf-8 -*-
"""可复用 UI 组件"""

from PyQt6.QtWidgets import (
    QPushButton, QLabel, QFrame, QVBoxLayout, QHBoxLayout,
    QLineEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QWidget, QSpinBox, QDoubleSpinBox, QStyle,
    QStyleOptionHeader
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QPalette

from src.ui.components._helpers import _lighten, _darken
from src.ui.styles import C, RADIUS, SHADOW


class ModernButton(QPushButton):
    """现代化按钮"""
    def __init__(self, text="", color=None, parent=None):
        super().__init__(text, parent)
        self._base_color = self._resolve_color(color)
        self._setup()

    @staticmethod
    def _resolve_color(color):
        """默认与主色按钮使用统一的按钮底色，保证深色主题下白字可读"""
        if not color:
            return C["button_bg"]
        if str(color).lower() == str(C["primary"]).lower():
            return C["button_bg"]
        return color

    def _setup(self):
        self.setFixedHeight(38)
        self.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Medium))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(self._get_style())

    def _get_style(self):
        c = self._base_color
        return f"""
            QPushButton {{
                background-color: {c};
                color: white;
                border: none;
                border-radius: {RADIUS['button']}px;
                padding: 0 18px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {_darken(c, 15)};
            }}
            QPushButton:pressed {{
                background-color: {_darken(c, 35)};
            }}
            QPushButton:disabled {{
                background-color: #B0BEC5;
                color: #FFFFFF;
            }}
        """

    def set_color(self, color):
        self._base_color = self._resolve_color(color)
        self.setStyleSheet(self._get_style())


class AccentButton(QPushButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setFixedHeight(38)
        self.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Medium))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {C['accent']};
                color: white;
                border: none;
                border-radius: {RADIUS['button']}px;
                padding: 0 18px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{ background-color: {_darken(C['accent'], 15)}; }}
            QPushButton:pressed {{ background-color: {_darken(C['accent'], 35)}; }}
        """)


class SecondaryButton(QPushButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setFixedHeight(38)
        self.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Medium))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {C['blue']};
                color: white;
                border: none;
                border-radius: {RADIUS['button']}px;
                padding: 0 18px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{ background-color: {_darken(C['blue'], 15)}; }}
            QPushButton:pressed {{ background-color: {_darken(C['blue'], 35)}; }}
        """)


class GhostButton(QPushButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setFixedHeight(38)
        self.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Medium))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {C['primary']};
                border: 1.5px solid {C['primary']};
                border-radius: {RADIUS['button']}px;
                padding: 0 18px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {C['primary_bg']};
            }}
            QPushButton:pressed {{
                background-color: rgba(27,94,32,0.15);
            }}
        """)


class StatCard(QFrame):
    """统计卡片"""
    def __init__(self, title="", value="", unit="", color=None, parent=None):
        super().__init__(parent)
        self._color = color or C["primary"]
        self.setObjectName("statCard")
        self.setFixedHeight(96)
        self.setStyleSheet(f"""
            QFrame#statCard {{
                background: {C['card']};
                border: 1px solid {C['card_border']};
                border-left: 3px solid {self._color};
                border-radius: {RADIUS['panel']}px;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 12, 8)
        layout.setSpacing(2)

        lbl_title = QLabel(title)
        lbl_title.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Medium))
        lbl_title.setStyleSheet(f"color: {C['text_secondary']};")
        layout.addWidget(lbl_title)
        self.lbl_title = lbl_title

        lbl_value = QLabel(value)
        lbl_value.setFont(QFont("Microsoft YaHei", 23, QFont.Weight.Bold))
        lbl_value.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(lbl_value)
        self.lbl_value = lbl_value

        lbl_unit = QLabel(unit)
        lbl_unit.setFont(QFont("Microsoft YaHei", 9, QFont.Weight.Normal))
        lbl_unit.setStyleSheet(f"color: {C['text_muted']};")
        layout.addWidget(lbl_unit)
        self.lbl_unit = lbl_unit

        layout.addStretch()

    @staticmethod
    def create_green(title, value, unit):
        return StatCard(title, value, unit, C["primary"])

    @staticmethod
    def create_blue(title, value, unit):
        return StatCard(title, value, unit, C["blue"])

    @staticmethod
    def create_accent(title, value, unit):
        return StatCard(title, value, unit, C["accent"])

    @staticmethod
    def create_teal(title, value, unit):
        return StatCard(title, value, unit, C["teal"])


class ModernLineEdit(QLineEdit):
    def __init__(self, placeholder="", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setMinimumHeight(36)
        self.setStyleSheet(f"""
            QLineEdit {{
                background: {C['surface']};
                border: 1.5px solid {C['border']};
                border-radius: {RADIUS['input']}px;
                padding: 0 12px;
                font-size: 13px;
                color: {C['text_primary']};
            }}
            QLineEdit:focus {{
                border-color: {C['primary']};
                border-width: 2px;
                padding: 0 11px;
            }}
            QLineEdit:hover {{
                border-color: {C['text_muted']};
            }}
            QLineEdit:disabled {{
                background: {C['border_light']};
                color: {C['text_muted']};
            }}
        """)


class ModernComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(36)
        self.setFont(QFont("Microsoft YaHei", 10))
        self.setStyleSheet(f"""
            QComboBox {{
                background: {C['surface']};
                border: 1.5px solid {C['border']};
                border-radius: {RADIUS['input']}px;
                padding: 0 12px;
                font-size: 13px;
                font-family: "Microsoft YaHei";
                color: {C['text_primary']};
            }}
            QComboBox:focus {{
                border-color: {C['primary']};
                border-width: 2px;
                padding: 0 11px;
            }}
            QComboBox:hover {{
                border-color: {C['text_muted']};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 32px;
            }}
            QComboBox::down-arrow {{
                width: 0;
                height: 0;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid {C['text_secondary']};
                margin-right: 10px;
            }}
            QComboBox::down-arrow:hover {{
                border-top-color: {C['primary_mid']};
            }}
            QComboBox::down-arrow:pressed {{
                border-top-color: {C['primary']};
            }}
            QComboBox QAbstractItemView {{
                background: {C['surface']};
                border: 1px solid {C['border']};
                border-radius: {RADIUS['input']}px;
                font-family: "Microsoft YaHei";
                font-size: 13px;
                color: {C['text_primary']};
                selection-background-color: {C['primary_bg']};
                selection-color: {C['primary']};
                outline: none;
                padding: 4px;
            }}
            QComboBox QAbstractItemView::item {{
                min-height: 28px;
                padding: 4px 12px;
            }}
        """)


class ModernSpinBox(QSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(36)
        self.setStyleSheet(f"""
            QSpinBox {{
                background: {C['surface']};
                border: 1.5px solid {C['border']};
                border-radius: {RADIUS['input']}px;
                padding: 0 12px;
                font-size: 13px;
                color: {C['text_primary']};
            }}
            QSpinBox:focus {{
                border-color: {C['primary']};
                border-width: 2px;
            }}
            QSpinBox::up-button, QSpinBox::down-button {{
                width: 22px;
                background: {C['border_light']};
                border: none;
                border-radius: 4px;
            }}
            QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
                background: {C['primary_bg']};
            }}
            QSpinBox QAbstractItemView {{
                border: none;
            }}
        """)


class ModernDoubleSpinBox(QDoubleSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(36)
        self.setStyleSheet(f"""
            QDoubleSpinBox {{
                background: {C['surface']};
                border: 1.5px solid {C['border']};
                border-radius: {RADIUS['input']}px;
                padding: 0 12px;
                font-size: 13px;
                color: {C['text_primary']};
            }}
            QDoubleSpinBox:focus {{
                border-color: {C['primary']};
                border-width: 2px;
            }}
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
                width: 22px;
                background: {C['border_light']};
                border: none;
                border-radius: 4px;
            }}
        """)


class PageHeader(QFrame):
    """页面标题栏"""
    def __init__(self, title, subtitle="", parent=None):
        super().__init__(parent)
        self.setObjectName("pageHeader")
        self.setFixedHeight(56)
        self.setStyleSheet(f"""
            QFrame#pageHeader {{
                background: {C['surface']};
                border: none;
                border-bottom: 1px solid {C['border_light']};
            }}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(12)

        bar = QFrame()
        bar.setFixedWidth(4)
        bar.setFixedHeight(28)
        bar.setStyleSheet(f"background: {C['primary']}; border-radius: 2px;")
        layout.addWidget(bar)

        lbl_title = QLabel(title)
        lbl_title.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        lbl_title.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(lbl_title)

        if subtitle:
            lbl_sub = QLabel(subtitle)
            lbl_sub.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Light))
            lbl_sub.setStyleSheet(f"color: {C['text_muted']};")
            layout.addWidget(lbl_sub)

        layout.addStretch()


class NoWrapHeaderView(QHeaderView):
    """自定义表头视图：强制文字单行显示，禁止换行"""
    def paintSection(self, painter, rect, logicalIndex):
        if not rect.isValid():
            return
        painter.save()
        # 获取表头文字
        text = str(self.model().headerData(logicalIndex, self.orientation(),
                    Qt.ItemDataRole.DisplayRole) or "")
        # 绘制默认背景（但清空文字，不让默认绘制画换行文字）
        opt = QStyleOptionHeader()
        self.initStyleOption(opt)
        opt.rect = rect
        opt.section = logicalIndex
        opt.text = ""
        self.style().drawControl(QStyle.ControlElement.CE_Header, opt, painter, self)
        # 用单行方式手动绘制文字，居中
        if text:
            painter.setPen(QColor("white"))
            painter.drawText(
                rect.adjusted(6, 0, -6, 0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextSingleLine,
                text
            )
        painter.restore()


class DataTable(QTableWidget):
    """美化数据表格"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            QTableWidget {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['panel']}px;
                gridline-color: {C['border_light']};
                selection-background-color: {C['primary_bg']};
                selection-color: {C['primary']};
                font-size: 12px;
            }}
            QTableWidget::item {{
                padding: 6px 10px;
                border: none;
            }}
            QTableWidget::item:selected {{
                background: {C['primary_bg']};
                color: {C['primary']};
            }}
            QTableWidget::item:hover {{
                background: rgba(27,94,32,0.04);
            }}
            QHeaderView::section {{
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 {C['thead_top']},
                    stop:1 {C['thead_bottom']});
                color: white;
                border: none;
                border-bottom: 2px solid {C['primary']};
                padding: 8px 10px;
                font-size: 12px;
                font-weight: 600;
            }}
            QHeaderView::section:first {{
                border-top-left-radius: {RADIUS['panel']}px;
            }}
            QHeaderView::section:last {{
                border-top-right-radius: {RADIUS['panel']}px;
            }}
            QScrollBar:vertical {{
                border: none;
                background: {C['border_light']};
                width: 5px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: {C['text_muted']};
                border-radius: 3px;
                min-height: 24px;
            }}
            QScrollBar::add-line, QScrollBar::sub-line {{
                border: none;
                height: 0px;
            }}
        """)
        self.setAlternatingRowColors(True)
        self.verticalHeader().setVisible(False)
        # 替换默认表头为不换行表头
        self.setHorizontalHeader(NoWrapHeaderView(Qt.Orientation.Horizontal, self))
        self.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed)

    def setHorizontalHeaderLabels(self, labels):
        """重写：确保 setHorizontalHeaderLabels 后仍然使用 NoWrapHeaderView"""
        super().setHorizontalHeaderLabels(labels)
        self._ensure_no_wrap_header()

    def setColumnCount(self, columns):
        """重写：确保 setColumnCount 后仍然使用 NoWrapHeaderView"""
        super().setColumnCount(columns)
        self._ensure_no_wrap_header()

    def _ensure_no_wrap_header(self):
        """确保当前表头是 NoWrapHeaderView 实例"""
        if not isinstance(self.horizontalHeader(), NoWrapHeaderView):
            self.setHorizontalHeader(NoWrapHeaderView(Qt.Orientation.Horizontal, self))
            self.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)


class StepIndicator(QFrame):
    """步骤指示器"""
    def __init__(self, steps, current=0, parent=None):
        super().__init__(parent)
        self._steps = steps
        self._current = current
        self.setFixedHeight(40)
        self._build_ui()

    def _build_ui(self):
        # Remove existing layout if any
        if self.layout():
            old_layout = self.layout()
            old_layout.parent().setParent(None)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(0)

        for i, step in enumerate(self._steps):
            # 步骤圆圈
            circle = QFrame()
            circle.setObjectName("stepIndicatorCircle")
            circle.setFixedWidth(28)
            circle.setFixedHeight(28)
            circle.setStyleSheet(f"""
                QFrame#stepIndicatorCircle {{
                    background: {'#4CAF50' if i <= self._current else '#B0BEC5'};
                    border-radius: 14px;
                    color: white;
                }}
            """)
            circle_layout = QVBoxLayout(circle)
            circle_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl = QLabel(str(i + 1))
            lbl.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Bold))
            lbl.setStyleSheet("color: white;")
            circle_layout.addWidget(lbl)
            layout.addWidget(circle)

            # 连接线
            if i < len(self._steps) - 1:
                line = QFrame()
                line.setObjectName("stepIndicatorLine")
                line.setFixedHeight(2)
                line.setFixedWidth(60)
                line.setStyleSheet(f"""
                    QFrame#stepIndicatorLine {{
                        background: {'#4CAF50' if i < self._current else '#B0BEC5'};
                        border-radius: 1px;
                    }}
                """)
                layout.addWidget(line)

            # 步骤文字
            lbl_step = QLabel(step)
            lbl_step.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Normal if i != self._current else QFont.Weight.Bold))
            lbl_step.setStyleSheet(f"color: {'#2E7D32' if i <= self._current else '#90A4AE'}; padding-left: 4px;")
            layout.addWidget(lbl_step)

            if i < len(self._steps) - 1:
                layout.addSpacing(16)

    def set_current(self, current):
        self._current = current
        self._build_ui()

