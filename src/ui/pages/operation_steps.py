# -*- coding: utf-8 -*-
"""操作步骤模块 — 引导用户完成伐区调查全流程"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QPushButton, QScrollArea, QSizePolicy, QProgressBar
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor

from src.ui.styles import C, RADIUS
from src.ui.components._helpers import _lighten, _darken
from src.ui.components.line_icons import line_icon


def _tint(color, strength):
    """把强调色按 strength 比例混入当前主题的卡片底色（浅色=白，深色=深底）"""
    base = QColor(color)
    surface = QColor(C["surface"])
    keep = max(0.0, min(1.0, strength))
    r = round(base.red() * keep + surface.red() * (1 - keep))
    g = round(base.green() * keep + surface.green() * (1 - keep))
    b = round(base.blue() * keep + surface.blue() * (1 - keep))
    return QColor(r, g, b).name()


# ─── 步骤数据定义 ─────────────────────────────────────────────
STEPS = [
    {
        "num": 1,
        "icon": "template",
        "title": "选择调查模板",
        "subtitle": "导入数据源",
        "color": "primary",
        "desc": "从本地文件夹中选择包含 DBF 数据的调查文件夹，或导入 Excel 模板。系统会自动解析伐区小班数据和检尺数据。",
        "detail": [
            "支持杉木、松木、桉树等多种树种模板",
            "自动识别县、乡、村、林班、小班等字段",
            "支持批量导入多个调查文件夹"
        ],
        "action": "template",   # 跳转到对应页面
    },
    {
        "num": 2,
        "icon": "entry",
        "title": "填写调查数据",
        "subtitle": "录入与编辑",
        "color": "blue",
        "desc": "在数据录入页填写小班基础信息、标准地检尺数据和迹地更新信息。系统提供步骤向导，逐级引导你完成录入。",
        "detail": [
            "基础信息：县/乡/村、林班/小班号、树种、面积、郁闭度等",
            "检尺数据：径阶、用材/半用材/薪材株数、实测胸径树高",
            "更新信息：更新等级、方式、树种和时间"
        ],
        "action": "entry",
    },
    {
        "num": 3,
        "icon": "result",
        "title": "一键精准计算",
        "subtitle": "材积与出材",
        "color": "accent",
        "desc": "点击「一键精准计算」按钮，系统自动根据设定的材积公式计算各径阶蓄积量、出材量和出材率。",
        "detail": [
            "采用田林县二元材积公式：V = a × D^b × H^c",
            "支持按径阶分级计算，精确到小数点后4位",
            "出材率根据树种和径阶自动匹配官方参数"
        ],
        "action": "calc",
    },
    {
        "num": 4,
        "icon": "chart",
        "title": "图表可视化分析",
        "subtitle": "结果展示",
        "color": "teal",
        "desc": "在图表分析页查看各径阶蓄积量和出材量的对比柱状图，直观了解林分结构和材积分布情况。",
        "detail": [
            "径阶-蓄积量柱状图：一目了然看各径阶材积分布",
            "蓄积量与出材量双柱对比：直观评估经济价值",
            "图表随计算结果自动更新"
        ],
        "action": "chart",
    },
    {
        "num": 5,
        "icon": "export",
        "title": "导出标准报表",
        "subtitle": "生成正式文档",
        "color": "#7B1FA2",
        "desc": "选择需要导出的报表类型，系统生成符合官方格式要求的 PDF 报表，可直接用于调查成果归档。",
        "detail": [
            "《伐区调查及林木检尺登记簿》",
            "《伐区调查设计汇总表（皆伐）》",
            "《按树种统计汇总表》《每公顷蓄积量统计表》"
        ],
        "action": "export",
    },
]


class StepCard(QFrame):
    """单个步骤卡片"""

    def __init__(self, step_data, is_active=False, is_completed=False, parent=None):
        super().__init__(parent)
        self._step = step_data
        self._is_active = is_active
        self._is_completed = is_completed
        self.setFixedHeight(126)
        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 左侧状态条
        self.status_bar = QFrame()
        self.status_bar.setFixedWidth(4)
        layout.addWidget(self.status_bar)

        # 内容区
        self.content_frame = QFrame()
        self.content_frame.setObjectName("stepContent")
        c_layout = QHBoxLayout(self.content_frame)
        c_layout.setContentsMargins(18, 14, 20, 14)
        c_layout.setSpacing(16)

        # 步骤序号圆圈
        self.circle = QFrame()
        self.circle.setObjectName("stepNumber")
        self.circle.setFixedSize(38, 38)
        circle_layout = QVBoxLayout(self.circle)
        circle_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.num_label = QLabel(str(self._step["num"]))
        self.num_label.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        circle_layout.addWidget(self.num_label)
        c_layout.addWidget(self.circle)

        # 图标
        self.icon_badge = QFrame()
        self.icon_badge.setObjectName("stepIconBadge")
        self.icon_badge.setFixedSize(40, 40)
        icon_layout = QVBoxLayout(self.icon_badge)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_layout.addWidget(self.icon_label)
        c_layout.addWidget(self.icon_badge)

        # 文字信息
        text_layout = QVBoxLayout()
        text_layout.setSpacing(6)

        title_row = QHBoxLayout()
        self.title_label = QLabel(self._step["title"])
        self.title_label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        title_row.addWidget(self.title_label)

        self.check_label = QLabel("✓")
        self.check_label.setFont(QFont("Microsoft YaHei", 12))
        self.check_label.setStyleSheet(f"color: {C['success']};")
        title_row.addWidget(self.check_label)
        title_row.addStretch()
        text_layout.addLayout(title_row)

        self.subtitle_label = QLabel(self._step["subtitle"])
        self.subtitle_label.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Medium))
        text_layout.addWidget(self.subtitle_label)

        self.desc_label = QLabel(self._step["desc"])
        self.desc_label.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Normal))
        self.desc_label.setWordWrap(True)
        self.desc_label.setMaximumHeight(38)
        text_layout.addWidget(self.desc_label)

        c_layout.addLayout(text_layout)
        layout.addWidget(self.content_frame)
        self._apply_state()

    def set_state(self, is_active, is_completed):
        self._is_active = is_active
        self._is_completed = is_completed
        self._apply_state()

    def _apply_state(self):
        raw_color = self._step["color"]
        color = C.get(raw_color, raw_color)
        is_active = self._is_active
        is_completed = self._is_completed
        if is_active:
            status_color = color
        elif is_completed:
            status_color = _lighten(color, 0.6)
        else:
            status_color = C["border"]
        self.status_bar.setStyleSheet(f"background: {status_color}; border-radius: 2px 0 0 2px;")
        background = _tint(color, 0.12) if is_active else C["surface"]
        border = _tint(color, 0.48) if is_active else C["border_light"]
        hover_border = _tint(color, 0.35) if is_active else C["border"]
        self.content_frame.setStyleSheet(f"""
            QFrame#stepContent {{
                background: {background};
                border: 1px solid {border};
                border-radius: {RADIUS['card']}px;
                border-left: none;
            }}
            QFrame#stepContent:hover {{ border-color: {hover_border}; }}
        """)
        number_bg = color if is_active else C['primary_bg'] if is_completed else C["border_light"]
        number_fg = "white" if is_active else C['primary'] if is_completed else C['text_muted']
        self.circle.setStyleSheet(f"QFrame#stepNumber {{ background: {number_bg}; border-radius: 19px; }}")
        self.num_label.setStyleSheet(f"color: {number_fg}; border: none; background: transparent;")
        self.icon_badge.setStyleSheet(f"QFrame#stepIconBadge {{ background: {_tint(color, 0.18)}; border-radius: {RADIUS['card']}px; }}")
        self.icon_label.setPixmap(line_icon(self._step["icon"], color, 22).pixmap(22, 22))
        self.title_label.setStyleSheet(f"color: {C['text_primary']}; border: none; background: transparent;")
        self.subtitle_label.setStyleSheet(f"color: {color if is_active else C['text_muted']}; border: none; background: transparent;")
        self.desc_label.setStyleSheet(f"color: {C['text_secondary']}; border: none; background: transparent;")
        self.check_label.setVisible(is_completed)


class OperationStepsWidget(QWidget):
    """操作步骤引导页"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_step = 0
        self._completed_steps = set()
        self._cards = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 24)
        layout.setSpacing(16)

        # ── 页面标题 ──
        title_row = QHBoxLayout()
        title_lbl = QLabel("操作指引")
        title_lbl.setFont(QFont("Microsoft YaHei", 22, QFont.Weight.Bold))
        title_lbl.setStyleSheet(f"color: {C['text_primary']};")
        title_row.addWidget(title_lbl)

        sub_lbl = QLabel("按照以下步骤完成伐区调查全流程")
        sub_lbl.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Light))
        sub_lbl.setStyleSheet(f"color: {C['text_muted']};")
        title_row.addWidget(sub_lbl)
        title_row.addStretch()
        layout.addLayout(title_row)

        progress_row = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, len(STEPS) - 1)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{ background: {C['border_light']}; border: none; border-radius: 4px; }}
            QProgressBar::chunk {{ background: {C['primary_light']}; border-radius: 4px; }}
        """)
        self.progress_label = QLabel(f"第 1 步 / 共 {len(STEPS)} 步")
        self.progress_label.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Medium))
        self.progress_label.setStyleSheet(f"color: {C['text_secondary']};")
        progress_row.addWidget(self.progress_bar, 1)
        progress_row.addWidget(self.progress_label)
        layout.addLayout(progress_row)

        # ── 步骤卡片列表 ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content = QWidget()
        self.steps_layout = QVBoxLayout(scroll_content)
        self.steps_layout.setContentsMargins(0, 6, 0, 0)
        self.steps_layout.setSpacing(10)

        for step in STEPS:
            card = StepCard(step)
            self._cards.append(card)
            self.steps_layout.addWidget(card)

        self.steps_layout.addStretch()
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        # ── 底部操作栏 ──
        self._build_bottom_bar(layout)

    def _build_bottom_bar(self, parent_layout):
        bottom = QFrame()
        bottom.setFixedHeight(64)
        bottom.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border-top: 1px solid {C['border_light']};
            }}
        """)
        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.setContentsMargins(28, 10, 28, 10)
        bottom_layout.setSpacing(12)

        self.btn_prev = QPushButton("上一步")
        self.btn_prev.setFixedHeight(40)
        self.btn_prev.setFixedWidth(100)
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev.setStyleSheet(self._btn_ghost_style())
        self.btn_prev.clicked.connect(self._prev_step)
        self.btn_prev.setEnabled(False)

        self.btn_next = QPushButton("下一步")
        self.btn_next.setFixedHeight(40)
        self.btn_next.setFixedWidth(100)
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.setStyleSheet(self._btn_primary_style())
        self.btn_next.clicked.connect(self._next_step)

        self.btn_goto = QPushButton("跳转到该步骤")
        self.btn_goto.setFixedHeight(40)
        self.btn_goto.setFixedWidth(130)
        self.btn_goto.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_goto.setStyleSheet(self._btn_secondary_style())
        self.btn_goto.clicked.connect(self._goto_step)

        bottom_layout.addWidget(self.btn_prev)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.btn_goto)
        bottom_layout.addWidget(self.btn_next)

        parent_layout.addWidget(bottom)
        self._update_bottom_bar()

    def _btn_ghost_style(self):
        return f"""
            QPushButton {{
                background: transparent;
                color: {C['text_secondary']};
                border: 1.5px solid {C['border']};
                border-radius: 6px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{ background: {C['bg']}; border-color: {C['text_muted']}; }}
            QPushButton:disabled {{ color: {C['text_muted']}; border-color: {C['border_light']}; background: transparent; }}
        """

    def _btn_primary_style(self):
        return f"""
            QPushButton {{
                background: {C['button_bg']};
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{ background: {_darken(C['button_bg'], 15)}; }}
            QPushButton:pressed {{ background: {_darken(C['button_bg'], 35)}; }}
        """

    def _btn_secondary_style(self):
        return f"""
            QPushButton {{
                background: transparent;
                color: {C['primary']};
                border: 1.5px solid {C['primary']};
                border-radius: 6px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{ background: {C['primary_bg']}; }}
            QPushButton:pressed {{ background: {C['table_sel']}; }}
        """

    def _update_bottom_bar(self):
        self.btn_prev.setEnabled(self._current_step > 0)
        if self._current_step < len(STEPS) - 1:
            self.btn_next.setText("下一步")
            self.btn_next.setStyleSheet(self._btn_primary_style())
        else:
            self.btn_next.setText("完成")
            self.btn_next.setStyleSheet(f"""
                QPushButton {{
                    background: {C['success']};
                    color: white;
                    border: none;
                    border-radius: 6px;
                    font-size: 12px;
                    font-weight: 500;
                }}
                QPushButton:hover {{ background: {_darken(C['success'], 15)}; }}
            """)
        self.btn_goto.setText(f"跳转到该步骤")

        # 更新步骤卡片状态
        for i, card in enumerate(self._cards):
            card.set_state(
                is_active=(i == self._current_step),
                is_completed=(i in self._completed_steps)
            )

        # 更新进度条
        self.progress_bar.setValue(self._current_step)
        self.progress_label.setText(f"第 {self._current_step + 1} 步 / 共 {len(STEPS)} 步")

    def _prev_step(self):
        if self._current_step > 0:
            self._completed_steps.add(self._current_step - 1)
            self._current_step -= 1
            self._update_bottom_bar()

    def _next_step(self):
        if self._current_step < len(STEPS) - 1:
            self._completed_steps.add(self._current_step)
            self._current_step += 1
            self._update_bottom_bar()
        else:
            # 最后一步完成
            self._completed_steps.add(self._current_step)
            self._current_step = 0
            self._update_bottom_bar()

    def _goto_step(self):
        step = STEPS[self._current_step]
        action = step["action"]
        # Emit signal to main window
        if hasattr(self, "step_changed"):
            self.step_changed.emit(action)

    step_changed = __import__('PyQt6.QtCore', fromlist=['pyqtSignal']).pyqtSignal(str)
