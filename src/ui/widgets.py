# -*- coding: utf-8 -*-
"""主窗口 - 整合所有页面模块 (支持多小班)"""

import sys
import os
import json
import hashlib
from datetime import datetime
from src.core.updater import APP_VERSION
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QListWidget, QStackedWidget, QStatusBar, QLabel, QListWidgetItem,
    QFileDialog, QMessageBox, QScrollArea, QFrame, QGraphicsOpacityEffect
)
from PyQt6.QtCore import Qt, QSize, QRect, QTimer, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QFont, QIcon, QPainter, QColor, QPixmap, QLinearGradient, QPainterPath, QPen
from PyQt6.QtCore import QSettings

from src.ui.styles import (
    C, RADIUS, nav_stylesheet, page_stylesheet,
    apply_appearance, bg_mask_alpha,
)
from src.ui.components.modern_widgets import (
    ModernButton, GhostButton, SecondaryButton, StatCard
)
from src.ui.components.line_icons import line_icon
from src.ui.components.toast import show_toast
from src.ui.components.message_dialog import install_styled_dialogs
from src.ui.components.ai_assistant_widget import AIAssistantWidget
from src.ui.components.product_tour import ProductTourOverlay

# 导入各页面
from src.ui.pages.home_page import HomeWidget
from src.ui.pages.template_page import TemplateMgmtWidget
from src.ui.pages.data_entry_page import DataEntryWidget
from src.ui.pages.calc_result_page import CalculationPreviewWidget
from src.ui.pages.history_page import HistoryMgmtWidget
from src.ui.pages.export_page import ExportWidget
from src.ui.pages.settings_page import SettingsWidget
from src.ui.pages.eucalyptus_page import EucalyptusCalcWidget
from src.ui.pages.operation_steps import OperationStepsWidget
from src.ui.pages.chart_page import ChartAnalysisWidget
from src.ui.pages.map_view_page import MapViewPage
from src.ui.pages.project_page import ProjectPage
from src.ui.pages.forestry_calc_page import ForestryCalculationPage

from src.core.calculator import Calculator
from src.core.data_manager import DataManager
from src.core.app_config import AppConfig
from src.core.exporter import Exporter


class ApplicationShell(QWidget):
    """全局森林背景承载层，页面控件绘制在柔和背景之上。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        resource_root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) )
        self.background = QPixmap(os.path.join(resource_root, "assets", "app-background.png"))
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = self.rect()
        if not self.background.isNull():
            scaled = self.background.scaled(rect.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            x = max(0, (scaled.width() - rect.width()) // 2)
            y = max(0, (scaled.height() - rect.height()) // 2)
            source_rect = QRect(x, y, rect.width(), rect.height())
            painter.drawPixmap(rect, scaled, source_rect)
            mask = QColor(C["app_mask"])
            mask.setAlpha(bg_mask_alpha())
            painter.fillRect(rect, mask)
        else:
            painter.fillRect(rect, QColor(C["bg"]))


class SidebarBackdrop(QWidget):
    """左侧导航背景：薄荷渐变 + 底部水墨山峦，对齐原型侧边栏。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(C["sidebar_top"]))
        grad.setColorAt(0.55, QColor(C["sidebar_mid"]))
        grad.setColorAt(1.0, QColor(C["sidebar_bottom"]))
        painter.fillRect(0, 0, w, h, grad)

        # 底部水墨山峦层次
        layers = [
            (QColor(*C["sidebar_mtn1"]), 0.76),
            (QColor(*C["sidebar_mtn2"]), 0.85),
            (QColor(*C["sidebar_mtn3"]), 0.93),
        ]
        painter.setPen(Qt.PenStyle.NoPen)
        for color, ratio in layers:
            base = h * ratio
            path = QPainterPath()
            path.moveTo(0, h)
            path.lineTo(0, base)
            path.cubicTo(w * 0.26, base - 30, w * 0.44, base + 16, w * 0.68, base - 10)
            path.cubicTo(w * 0.84, base - 28, w * 0.94, base + 8, w, base - 6)
            path.lineTo(w, h)
            path.closeSubpath()
            painter.setBrush(color)
            painter.drawPath(path)

        # 右侧细分隔线
        painter.setPen(QPen(QColor(*C["sidebar_divider"]), 1))
        painter.drawLine(w - 1, 0, w - 1, h)
        painter.end()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        # 先应用已保存的外观设置，再构建界面
        apply_appearance(QApplication.instance())
        # 提示框统一使用主题化样式（只影响外观，调用方式与返回值不变）
        install_styled_dialogs()
        self.setWindowTitle(f"伐区调查管理系统 V{APP_VERSION}")
        # 设置应用图标
        icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "assets", "app-icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.resize(1300, 850)
        self.setMinimumSize(1000, 650)

        # 核心模块
        self.app_config = AppConfig()
        self.data_manager = DataManager(app_config=self.app_config)
        self.data_manager.create_default_templates()
        self.calculator = Calculator(app_config=self.app_config)
        self.exporter = Exporter(app_config=self.app_config)

        # 多小班数据存储
        self.all_subcomps_data = []  # 所有小班的原始数据
        self.all_subcomps_results = {}  # 每个小班的计算结果 {id: results}
        self.all_subcomps_summary = {}  # 每个小班的汇总 {id: summary}
        self.current_data = None
        self.current_results = None
        self.current_summary = None
        self.current_history_path = ""

        self._setup_ui()
        self._connect_signals()
        self._tour_auto_checked = False
        self._tour_overlay = None
        self._product_tour_active = False
        self._restore_entry_session()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._tour_auto_checked:
            self._tour_auto_checked = True
            QTimer.singleShot(700, self._show_first_run_tour)

    @staticmethod
    def _tour_settings():
        return QSettings("Xiaoyu", "FellingSurvey")

    def _show_first_run_tour(self):
        if self._tour_settings().value("product_tour/completed", False, type=bool):
            return
        self.start_product_tour()

    def start_product_tour(self):
        if self._tour_overlay and self._tour_overlay.isVisible():
            self._tour_overlay.raise_()
            return
        self._product_tour_active = True
        self._tour_overlay = ProductTourOverlay(
            self.centralWidget(), self.nav_bar, self.stack,
            on_close=self._save_tour_state
        )
        self._tour_overlay.start()

    def _save_tour_state(self, completed):
        self._product_tour_active = False
        self._tour_overlay = None
        if completed:
            settings = self._tour_settings()
            settings.setValue("product_tour/completed", True)

    def _show_module_first_visit_tour(self, index):
        if (
            self._product_tour_active
            or self.nav_bar.currentRow() != index
            or index <= 0
            or index >= self.stack.count()
        ):
            return
        settings = self._tour_settings()
        key = f"product_tour/module_{index}_seen"
        if settings.value(key, False, type=bool):
            return
        item = self.nav_bar.item(index)
        module_name = item.text() if item else "当前模块"
        descriptions = {
            1: "在地图画布中浏览底图和矢量图层，右侧面板提供图层管理、筛选与小班信息。",
            2: "模板库用于选择、导入和维护调查模板，便于后续按模板录入数据。",
            3: "数据录入页按小班组织基础信息、检尺数据和更新信息，录入内容由你决定何时保存。",
            4: "计算结果页展示已完成计算的汇总与明细，可从这里复核结果。",
            5: "图表分析把计算结果转成可视化图形，帮助查看径阶和材积分布。",
            6: "历史记录用于查找、载入或管理已保存的调查记录。",
            7: "调查项目按年度、任务或林场组织工作，并查看项目进度。",
            8: "报表导出用于选择报表类型、预览并生成调查成果文件。",
            9: "桉树专项提供对应调查数据的专项计算与结果查看。",
            10: "操作指引按步骤说明从模板准备到报表导出的常用流程。",
            11: "林地树木计算包含样地测树、车辆方数与吨数，以及独立的计算记录。",
            12: "系统设置用于管理系统路径、计算参数、缓存与其他偏好。",
        }
        steps = [(index, module_name, descriptions.get(index, f"这里是{module_name}，可在本页面查看并使用相关功能。"), "page_header")]

        def mark_module_seen(_completed):
            settings.setValue(key, True)
            self._product_tour_active = False
            self._tour_overlay = None

        self._product_tour_active = True
        self._tour_overlay = ProductTourOverlay(
            self.centralWidget(), self.nav_bar, self.stack,
            steps=steps, on_close=mark_module_seen
        )
        self._tour_overlay.start()

    def _setup_ui(self):
        central = ApplicationShell()
        central.setObjectName("applicationShell")
        central.setStyleSheet("QWidget#applicationShell { background: transparent; }")
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── 左侧导航栏 ──
        sidebar = SidebarBackdrop()
        sidebar.setFixedWidth(220)
        sidebar.setStyleSheet("background: transparent;")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 16, 12, 10)
        sidebar_layout.setSpacing(6)

        brand = QWidget()
        brand.setFixedHeight(108)
        brand.setStyleSheet("background:transparent;")
        brand_layout = QVBoxLayout(brand)
        brand_layout.setContentsMargins(8, 2, 8, 6)
        brand_layout.setSpacing(4)
        brand_icon = QLabel()
        brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_icon.setFixedSize(54, 54)
        brand_icon.setPixmap(line_icon("tree", C["brand_icon_color"], 30).pixmap(QSize(32, 32)))
        brand_icon.setStyleSheet(f"""
            QLabel {{ background: {C['brand_icon_bg']};
                     border: 1px solid {C['brand_icon_border']}; border-radius: 27px; }}
        """)
        brand_row = QHBoxLayout()
        brand_row.addStretch()
        brand_row.addWidget(brand_icon)
        brand_row.addStretch()
        brand_title = QLabel("伐区调查管理系统")
        brand_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_title.setStyleSheet(
            f"color:{C['brand_title']};font-size:15px;font-weight:700;background:transparent;"
        )
        brand_subtitle = QLabel("林业 · 智慧 · 高效")
        brand_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_subtitle.setStyleSheet(
            f"color:{C['brand_subtitle']};font-size:10px;background:transparent;"
        )
        brand_layout.addLayout(brand_row)
        brand_layout.addWidget(brand_title)
        brand_layout.addWidget(brand_subtitle)
        sidebar_layout.addWidget(brand)

        self.nav_bar = QListWidget()
        self.nav_bar.setFrameShape(QFrame.Shape.NoFrame)
        self.nav_bar.setFixedWidth(196)
        self.nav_bar.setObjectName("navBar")
        self.nav_bar.setIconSize(QSize(18, 18))
        self.nav_bar.setSpacing(0)
        self.nav_bar.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav_bar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav_bar.setStyleSheet(nav_stylesheet())

        self._nav_items = [
            ("首页", "home"), ("伐区空间分布图", "map"), ("模板库", "template"), ("数据录入", "entry"),
            ("计算结果", "result"), ("图表分析", "chart"), ("历史记录", "history"),
            ("调查项目", "project"), ("报表导出", "export"), ("桉树专项", "tree"), ("操作指引", "guide"),
            ("林地树木计算", "measure"), ("系统设置", "settings"),
        ]
        for text, icon_name in self._nav_items:
            item = QListWidgetItem(text)
            item.setIcon(line_icon(icon_name, C["nav_icon"], 18))
            item.setSizeHint(QSize(178, 42))
            item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            self.nav_bar.addItem(item)

        sidebar_layout.addWidget(self.nav_bar, 1)
        sidebar_layout.addWidget(self._build_sidebar_motto())
        main_layout.addWidget(sidebar)

        # ── 右侧内容区 ──
        self.stack = QStackedWidget()
        self.stack.setStyleSheet(page_stylesheet() + " QStackedWidget { background: transparent; }")

        # 各页面
        self.home_widget = HomeWidget(self.data_manager, reports_dir=self.exporter.output_dir)
        self.template_widget = TemplateMgmtWidget(self.data_manager, self.app_config)
        self.entry_widget = DataEntryWidget(self.data_manager)
        self.calc_widget = CalculationPreviewWidget()
        self.chart_widget = self._build_chart_widget()
        self.history_widget = HistoryMgmtWidget(self.data_manager)
        self.project_widget = ProjectPage(self.data_manager)
        self.forestry_calc_widget = ForestryCalculationPage(self.data_manager, self.calculator)
        self.export_widget = ExportWidget(self.exporter, app_config=self.app_config)
        self.settings_widget = SettingsWidget(
            self.app_config, self.calculator, self.data_manager
        )
        self.eucalyptus_widget = EucalyptusCalcWidget(
            self.data_manager, self.calculator, self.exporter
        )
        self.steps_widget = OperationStepsWidget()
        self.steps_widget.step_changed.connect(self._on_step_goto)
        self.map_widget = MapViewPage(
            quality_data_provider=self.entry_widget.gather_data_from_ui,
            app_config=self.app_config,
        )

        pages = [
            self.home_widget,
            self.map_widget,
            self.template_widget,
            self.entry_widget,
            self.calc_widget,
            self.chart_widget,
            self.history_widget,
            self.project_widget,
            self.export_widget,
            self.eucalyptus_widget,
            self.steps_widget,
            self.forestry_calc_widget,
            self.settings_widget,
        ]
        for page in pages:
            self.stack.addWidget(page)

        main_layout.addWidget(self.stack)

        # ── 状态栏 ──
        self.setStatusBar(QStatusBar())
        self.statusBar().setFixedHeight(28)
        self.statusBar().setStyleSheet(f"""
            QStatusBar {{
                background: {C['status_bg']};
                border-top: 1px solid {C['status_border']};
                color: {C['status_text']};
                font-size: 12px;
                padding-left: 10px;
            }}
        """)
        self.statusBar().showMessage(f"欢迎使用伐区调查管理系统 V{APP_VERSION}")

        self.ai_assistant = AIAssistantWidget(
            central,
            self.app_config,
            self.nav_bar,
            data_provider=self.entry_widget.gather_data_from_ui,
            summary_provider=lambda: self.forestry_calc_widget.ai_summary() if self.nav_bar.currentRow() == 11 else self.current_summary,
            navigate=self.nav_bar.setCurrentRow,
            formula_provider=lambda: self.calculator.formulas,
            all_summaries_provider=lambda: self.all_subcomps_summary,
        )

    @staticmethod
    def _build_sidebar_motto():
        """侧边栏底部标语 — 对齐原型的手写体风格"""
        box = QWidget()
        box.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(6, 8, 6, 6)
        lay.setSpacing(3)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {C['motto_line']}; border: none;")
        lay.addWidget(line)

        motto = QLabel("守护绿水青山\n共建美好家园")
        motto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = QFont("KaiTi", 13, QFont.Weight.Bold)
        if not QFont("KaiTi").exactMatch():
            font = QFont("Microsoft YaHei", 12, QFont.Weight.Bold)
        motto.setFont(font)
        motto.setStyleSheet(f"color:{C['motto_text']};background:transparent;padding-top:6px;")
        lay.addWidget(motto)
        return box

    def _refresh_nav_icons(self, selected_index):
        """选中项图标反白，未选中保持深绿，配合绿色渐变色块"""
        for i, (_, icon_name) in enumerate(self._nav_items):
            item = self.nav_bar.item(i)
            if not item:
                continue
            color = C["nav_icon_active"] if i == selected_index else C["nav_icon"]
            item.setIcon(line_icon(icon_name, color, 18))

    def _build_chart_widget(self):
        """图表分析页 — 高级暗色森林主题，滚动图表"""
        return ChartAnalysisWidget()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        assistant = getattr(self, "ai_assistant", None)
        if assistant:
            assistant.reposition()

    def _connect_signals(self):
        # 导航切换
        self.nav_bar.currentRowChanged.connect(self._switch_page)
        self.nav_bar.currentRowChanged.connect(self._on_nav_changed)
        self.nav_bar.setCurrentRow(0)

        # 计算按钮：已经在 data_entry_page.py 中连接到 perform_calculation，
        # 由 data_entry_page.perform_calculation 通知主窗口，避免重复弹窗
        self.entry_widget.btn_save.clicked.connect(self.save_current_data)

        # 首页
        self.home_widget.btn_new.clicked.connect(lambda: self.nav_bar.setCurrentRow(2))
        self.home_widget.btn_history.clicked.connect(lambda: self.nav_bar.setCurrentRow(6))
        self.home_widget.btn_euca.clicked.connect(lambda: self.nav_bar.setCurrentRow(9))
        self.home_widget.btn_tour.clicked.connect(self.start_product_tour)
        self.home_widget.btn_recent_all.clicked.connect(lambda: self.nav_bar.setCurrentRow(6))
        self.home_widget.dashboard.open_history.connect(lambda: self.nav_bar.setCurrentRow(6))
        self.home_widget.recent_list.itemDoubleClicked.connect(self.load_from_recent)

        # 计算预览页按钮
        self.calc_widget.btn_recalc.clicked.connect(lambda: self.nav_bar.setCurrentRow(3))
        self.calc_widget.btn_export.clicked.connect(self.handle_export)
        self.calc_widget.subcomp_selected.connect(self._on_calc_subcomp_selected)

        # 导出页
        self.export_widget.btn_export.clicked.connect(self.handle_export)
        self.export_widget.btn_preview.clicked.connect(self.handle_export)

        # 历史页
        self.history_widget.btn_load.clicked.connect(self.load_from_history)
        self.history_widget.btn_delete.clicked.connect(self.delete_history)
        self.history_widget.edit_requested.connect(self.edit_history)

        # 快捷键
        from PyQt6.QtGui import QShortcut, QKeySequence
        QShortcut(QKeySequence("Ctrl+S"), self, self.save_current_data)
        QShortcut(QKeySequence("F5"), self, self.perform_calculation)
        QShortcut(QKeySequence("Ctrl+E"), self, self.handle_export)

        self.app_config.add_listener(self._on_settings_changed)
        self.settings_widget.open_template_page.connect(
            lambda: self.nav_bar.setCurrentRow(2)
        )

    def _on_step_goto(self, action):
        """根据操作步骤跳转到对应页面"""
        nav_map = {
            "template": 2,
            "entry": 3,
            "calc": 4,
            "chart": 5,
            "export": 8,
            "map": 1,
        }
        if action in nav_map:
            self.nav_bar.setCurrentRow(nav_map[action])

    def _switch_page(self, index):
        """切换页面并做 150ms 淡入过渡（纯视觉，不影响任何数据流）"""
        self.stack.setCurrentIndex(index)
        self._fade_in_page(self.stack.widget(index))

    def _fade_in_page(self, page):
        """给刚切到的页面加一次性淡入动画，结束后立刻移除特效"""
        if page is None:
            return
        # 含 WebEngine 的页面跳过整页透明度过渡，避免渲染闪烁
        try:
            from PyQt6.QtWebEngineWidgets import QWebEngineView
            if page.findChild(QWebEngineView) is not None:
                return
        except ImportError:
            pass
        previous = getattr(self, "_fade_page", None)
        if previous is not None and previous is not page:
            try:
                previous.setGraphicsEffect(None)
            except RuntimeError:
                pass
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        self._fade_page = page
        anim = QPropertyAnimation(effect, b"opacity", page)
        anim.setDuration(150)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim = anim

        def _finish():
            anim.stop()
            if self._fade_page is page:
                try:
                    page.setGraphicsEffect(None)
                except RuntimeError:
                    pass
                self._fade_page = None
            anim.deleteLater()

        anim.finished.connect(_finish)
        anim.start()

    def _on_nav_changed(self, index):
        self.nav_bar.setStyleSheet(nav_stylesheet(index))
        self._refresh_nav_icons(index)
        if index == 0:
            self.home_widget.refresh_recent()
            self.home_widget.refresh_stats()
        elif index == 1:
            self.map_widget.refresh_quality_status()
        elif index == 7:
            self.project_widget.refresh()
        if index > 0 and not self._product_tour_active:
            QTimer.singleShot(120, lambda target=index: self._show_module_first_visit_tour(target))

    def _on_settings_changed(self, config):
        self.data_manager.set_data_dir(config.resolve_data_dir())
        self.exporter.set_output_dir(config.resolve_report_dir())
        self.exporter.reload_personnel()
        self.calculator.reload_formulas()
        self.home_widget.reports_dir = self.exporter.output_dir
        self.export_widget.lbl_path.setText(self.exporter.output_dir)
        self.home_widget.refresh_stats()
        self.history_widget.refresh_history()
        self.project_widget.refresh()

    # ── 业务方法 ──

    def _restore_entry_session(self):
        """启动时恢复上次点击「保存数据」保存的录入内容"""
        restored, saved_at, count = self.entry_widget.restore_session()
        if not restored:
            return
        self.all_subcomps_data = self.entry_widget.all_subcomps_data
        self.nav_bar.setCurrentRow(3)
        suffix = f"（保存于 {saved_at}）" if saved_at else ""
        self.statusBar().showMessage(f"已恢复上次保存的数据：{count} 个小班{suffix}", 10000)

    def save_current_data(self):
        all_data = self.entry_widget.gather_data_from_ui()
        if not all_data:
            QMessageBox.warning(self, "错误", "无有效数据可保存！")
            return
        
        self.all_subcomps_data = all_data

        # 再次保存时写回原来的历史记录（同一任务不新增记录）
        self.current_history_path = self.data_manager.save_multi_subcomps(
            all_data,
            results=self.all_subcomps_results,
            summaries=self.all_subcomps_summary,
            calculation=self._calculation_metadata(),
            current_path=self.current_history_path,
        )
        show_toast(self, f"已保存 {len(all_data)} 个小班的数据")
        self.home_widget.refresh_recent()
        self.home_widget.refresh_stats()
        self.history_widget.refresh_history()
        self.statusBar().showMessage(f"已保存 {len(all_data)} 个小班数据")

    def load_from_recent(self, item):
        self.apply_history_item(item.data(Qt.ItemDataRole.UserRole))

    def load_from_history(self):
        items = self.history_widget.get_selected_items()
        if not items:
            QMessageBox.warning(self, "提示", "请先选中一条历史记录！")
            return
        if len(items) > 1:
            QMessageBox.information(self, "提示", f"已选中 {len(items)} 条记录，将加载第一条。")
        self.apply_history_item(items[0])

    def delete_history(self):
        items = self.history_widget.get_selected_items()
        if not items:
            QMessageBox.warning(self, "提示", "请先选中要删除的历史记录！")
            return
        names = "\n".join(item['filename'] for item in items[:8])
        if len(items) > 8:
            names += f"\n... 等 {len(items)} 条"
        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除选中的 {len(items)} 条记录吗？\n{names}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            for item in items:
                file_path = os.path.join(self.data_manager.data_dir, item['filename'])
                if os.path.exists(file_path):
                    try:
                        os.remove(file_path)
                    except Exception as e:
                        print(f"删除历史记录失败: {e}")
            self.history_widget.refresh_history()
            self.home_widget.refresh_recent()
            self.home_widget.refresh_stats()

    def edit_history(self, item):
        """编辑历史记录：加载到录入页，再次保存/计算时写回原记录"""
        if not item:
            return
        self.apply_history_item(item)
        self.statusBar().showMessage("已加载记录到数据录入页，修改后保存或重新计算都会覆盖原记录")

    def apply_history_item(self, item):
        if not item:
            return
        filename = item.get("filename", "")
        self.current_history_path = os.path.join(self.data_manager.data_dir, filename) if filename else ""

        # 支持多小班数据
        if 'all_subcomps_data' in item:
            all_data = item['all_subcomps_data']
        elif 'input_data' in item:
            all_data = item['input_data']
            if not isinstance(all_data, list):
                all_data = [all_data]
        else:
            return

        self.all_subcomps_data = all_data

        # 加载到UI
        self.entry_widget.fill_data(all_data)

        # 加载计算结果（兼容旧单条记录和新多小班记录）
        def _int_key(k):
            try:
                return int(k)
            except (ValueError, TypeError):
                return k

        results = item.get('results', {})
        summaries = item.get('summaries', {})

        if isinstance(results, dict) and results and isinstance(summaries, dict) and summaries:
            # 新多小班格式：{id: results_list}
            self.all_subcomps_results = {_int_key(k): v for k, v in results.items()}
            self.all_subcomps_summary = {_int_key(k): v for k, v in summaries.items()}
        elif isinstance(results, list):
            # 旧单条格式：results 是列表
            self.all_subcomps_results = {}
            self.all_subcomps_summary = {}
            if all_data:
                first_id = all_data[0].get('id', 0)
                self.all_subcomps_results[first_id] = results
                self.all_subcomps_summary[first_id] = item.get('summary', {})
        else:
            self.all_subcomps_results = {}
            self.all_subcomps_summary = {}

        # 显示第一个小班的计算结果
        if self.all_subcomps_summary:
            first_id = list(self.all_subcomps_summary.keys())[0]
            self.current_results = self.all_subcomps_results.get(first_id, [])
            self.current_summary = self.all_subcomps_summary[first_id]
        else:
            self.current_results = []
            self.current_summary = {}
        self.update_calc_preview(self.current_results, self.current_summary)
        self.update_chart(self.current_results, self.current_summary)

        self.nav_bar.setCurrentRow(3)
        show_toast(self, f"调查数据已加载，共 {len(all_data)} 个小班")

    def on_calculation_requested(self, all_data):
        """从数据录入页触发的计算请求"""
        print(f"[DEBUG] on_calculation_requested: 收到 {len(all_data)} 个小班数据")
        for i, item in enumerate(all_data):
            print(f"[DEBUG]   小班#{i+1}: id={item.get('id')}, 小班号={item.get('basic_info', {}).get('小班号', '?')}")
        self.all_subcomps_data = all_data
        self.perform_multi_calculation()

    def perform_calculation(self):
        """执行计算（单个小班兼容模式）"""
        all_data = self.entry_widget.gather_data_from_ui()
        if not all_data:
            QMessageBox.warning(self, "错误", "请先录入有效的调查数据！")
            return

        self.all_subcomps_data = all_data
        self.perform_multi_calculation()

    def perform_multi_calculation(self):
        """批量计算所有小班"""
        print(f"[DEBUG] perform_multi_calculation: all_subcomps_data 有 {len(self.all_subcomps_data)} 项")
        for i, item in enumerate(self.all_subcomps_data):
            print(f"[DEBUG]   小班#{i+1}: id={item.get('id')}, 小班号={item.get('basic_info', {}).get('小班号', '?')}, 径阶数={len(item.get('survey_data', []))}")
        
        all_results = {}
        all_summaries = {}
        
        for item in self.all_subcomps_data:
            try:
                errors = self.data_manager.validate_data(item)
                if errors:
                    QMessageBox.critical(self, "数据校验失败", f"小班 #{item['id']}: \n" + "\n".join(errors))
                    continue
                
                results, summary = self.calculator.calculate_batch(
                    item['basic_info'], item['survey_data']
                )
                all_results[item['id']] = results
                all_summaries[item['id']] = summary

            except Exception as e:
                print(f"计算小班 {item['id']} 失败: {e}")
                continue
        
        if not all_results:
            QMessageBox.warning(self, "计算失败", "没有成功计算的小班数据！")
            return
        
        # 保存到内存
        self.all_subcomps_results = all_results
        self.all_subcomps_summary = all_summaries

        # 保存为一条多小班历史记录（同一任务覆盖原记录，不重复新增）
        self.current_history_path = self.data_manager.save_multi_subcomps(
            self.all_subcomps_data,
            all_results,
            all_summaries,
            calculation=self._calculation_metadata(),
            current_path=self.current_history_path,
        )
        self.home_widget.refresh_recent()
        self.home_widget.refresh_stats()
        self.history_widget.refresh_history()

        # 显示第一个小班的计算结果
        first_id = list(all_results.keys())[0]
        self.current_results = all_results[first_id]
        self.current_summary = all_summaries[first_id]

        self.update_calc_preview(self.current_results, self.current_summary)
        self.update_chart(self.current_results, self.current_summary)

        # 更新导航栏状态
        self.nav_bar.setCurrentRow(4)
        self.statusBar().showMessage(f"计算成功！共 {len(all_results)} 个小班")
        
        total_acc = sum(s['total_accumulation'] for s in all_summaries.values())
        total_out = sum(s['total_output'] for s in all_summaries.values())
        show_toast(
            self,
            f"已计算 {len(all_results)} 个小班 · 蓄积 {total_acc:.2f} m³ · 出材 {total_out:.2f} m³",
        )

    def _calculation_metadata(self):
        """生成可追溯的本次计算参数快照。"""
        snapshot = self.calculator.formulas
        serialized = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return {
            "calculated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "formula_version": hashlib.sha256(serialized.encode("utf-8")).hexdigest(),
            "formula_snapshot": snapshot,
        }

    def gather_data_from_ui(self):
        """收集UI数据（兼容旧接口）"""
        all_data = self.entry_widget.gather_data_from_ui()
        if all_data:
            return all_data[0] if len(all_data) == 1 else None
        return None

    def update_calc_preview(self, results, summary):
        """更新计算结果页：全场合计 + 各小班结果卡 + 选中小班的径阶明细"""
        items = self._calc_result_items()
        if not results or not summary or not items:
            self.calc_widget.update_subcomps([])
            return

        focus_id = None
        for sc_id, item_summary in self.all_subcomps_summary.items():
            if item_summary is summary:
                focus_id = sc_id
                break
        self.calc_widget.update_subcomps(items, focus_id=focus_id)

    def _calc_result_items(self):
        """把各小班的原始数据、计算结果和汇总组装成结果卡数据（只读展示用）"""
        items = []
        for data in self.all_subcomps_data:
            sc_id = data.get('id')
            summary = self.all_subcomps_summary.get(sc_id)
            results = self.all_subcomps_results.get(sc_id)
            if not summary or not results:
                continue
            basic = data.get('basic_info') or {}
            try:
                area = float(basic.get('小班面积(公顷)', 0) or 0)
            except (TypeError, ValueError):
                area = 0.0
            species = str(basic.get('优势树种', '') or '')
            components = [f"{area:.2f} 公顷"]
            if species:
                components.append(species)
            forest = basic.get('林班', '')
            if str(forest).strip():
                components.append(f"{forest} 林班")
            items.append({
                'id': sc_id,
                'title': f"小班 #{sc_id}",
                'meta': ' · '.join(components),
                'species': species,
                'area': area,
                'summary': summary,
                'results': results,
            })
        return items

    def _on_calc_subcomp_selected(self, sc_id):
        """切换查看的小班：只更新当前引用，不重新计算、不影响导出"""
        results = self.all_subcomps_results.get(sc_id)
        summary = self.all_subcomps_summary.get(sc_id)
        if not results or not summary:
            return
        self.current_results = results
        self.current_summary = summary

    def update_chart(self, results, summary):
        """更新图表分析页"""
        self.chart_widget.update_charts(results, summary, self.all_subcomps_summary)

    def handle_export(self):
        """处理导出请求"""
        print(f"[DEBUG] handle_export: all_subcomps_data 有 {len(self.all_subcomps_data)} 项")
        print(f"[DEBUG] handle_export: all_subcomps_results 有 {len(self.all_subcomps_results)} 项")
        print(f"[DEBUG] handle_export: all_subcomps_summary 有 {len(self.all_subcomps_summary)} 项")
        for i, item in enumerate(self.all_subcomps_data):
            print(f"[DEBUG] handle_export: all_subcomps_data[{i}] id={item.get('id')}, 小班号={item.get('basic_info', {}).get('小班号', '?')}")
        
        if not self.all_subcomps_data:
            QMessageBox.warning(self, "无数据", "请先录入并计算数据后再导出报表！")
            return

        sender = self.sender()
        is_preview = (sender == self.export_widget.btn_preview)

        # 构建多小班列表
        subcomp_list = []
        for i, item in enumerate(self.all_subcomps_data):
            sc_id = item.get('id', i)
            results = self.all_subcomps_results.get(sc_id, [])
            summary = self.all_subcomps_summary.get(sc_id, {})
            subcomp_list.append({
                'data': item,
                'results': results,
                'summary': summary
            })
        
        print(f"[DEBUG] handle_export: subcomp_list 有 {len(subcomp_list)} 项")

        # 报表按小班号从小到大排列（与录入页的小班顺序无关）
        def _plot_no_key(entry):
            raw = entry['data'].get('basic_info', {}).get('小班号', '')
            raw = str(raw if raw is not None else '').strip()
            try:
                return (0, float(raw), '')
            except ValueError:
                return (1, 0.0, raw)

        subcomp_list.sort(key=_plot_no_key)

        # 导出前让用户选择保存位置（预览直接打开生成的文件，不需要选择）
        original_dir = self.exporter.output_dir
        dest_dir = original_dir
        if not is_preview:
            chosen_dir = QFileDialog.getExistingDirectory(
                self, "选择报表保存位置", original_dir or os.getcwd()
            )
            if not chosen_dir:
                return
            dest_dir = chosen_dir
            try:
                self.exporter.set_output_dir(dest_dir)
            except OSError as e:
                QMessageBox.warning(self, "无法保存", f"所选保存位置不可用：\n{dest_dir}\n\n{e}")
                return

        try:
            exported_files = []
            selected = [self.export_widget.list_reports.item(i)
                        for i in range(self.export_widget.list_reports.count())]
            selected += [self.export_widget.list_extra_reports.item(i)
                         for i in range(self.export_widget.list_extra_reports.count())]
            for item in selected:
                if item.checkState() == Qt.CheckState.Checked:
                    name = item.text()
                    fp = ""
                    if "简易伐区调查设计表" in name:
                        fp = self.exporter.generate_excel_simple_design(subcomp_list)
                    elif "皆伐树种表" in name:
                        fp = self.exporter.generate_excel_cutover_species_table(subcomp_list)
                    elif "登记簿" in name:
                        fp = self.exporter.generate_pdf_registration(subcomp_list)
                    elif "按树种" in name:
                        fp = self.exporter.generate_pdf_summary_by_species(subcomp_list)
                    elif "汇总表（皆伐）" in name and "按树种" not in name:
                        fp = self.exporter.generate_pdf_summary_general(subcomp_list)
                    elif "统计表" in name:
                        fp = self.exporter.generate_pdf_statistics(subcomp_list)
                    if fp:
                        exported_files.append(fp)

            if not exported_files:
                QMessageBox.warning(self, "未选择", "请至少选择一个报表！")
                return

            if not is_preview and self.current_history_path:
                self.data_manager.update_history_exports(self.current_history_path, exported_files)

            if is_preview:
                # 系统未关联该格式的默认打开程序时，退回到打开文件所在文件夹，不影响导出结果
                failed = []
                for f in exported_files:
                    try:
                        os.startfile(f)
                    except OSError:
                        failed.append(f)
                if failed:
                    opened_dir = False
                    try:
                        os.startfile(os.path.dirname(failed[0]))
                        opened_dir = True
                    except OSError:
                        pass
                    if opened_dir:
                        show_toast(self, "报表已生成，当前系统没有可打开该格式的程序，已打开文件所在文件夹")
                    else:
                        QMessageBox.information(
                            self, "报表已生成",
                            "报表已生成，但当前系统没有可打开该格式的程序：\n\n" + "\n".join(failed)
                        )
            else:
                show_toast(self, f"已成功导出 {len(exported_files)} 个报表至 {dest_dir}")
                # 只在目录存在时打开
                if os.path.exists(dest_dir):
                    try:
                        os.startfile(dest_dir)
                    except OSError:
                        pass

        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"导出过程中出错: {str(e)}")
            import traceback
            traceback.print_exc()
        finally:
            # 还原为系统设置的默认输出目录，避免临时选择改动配置
            if dest_dir != original_dir:
                try:
                    self.exporter.set_output_dir(original_dir)
                except OSError:
                    pass


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
