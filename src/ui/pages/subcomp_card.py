# -*- coding: utf-8 -*-
"""单个小班的录入卡片组件"""

import copy

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea,
    QFormLayout, QGroupBox, QPushButton, QHeaderView, QTableWidgetItem,
    QMessageBox, QTabWidget, QAbstractItemView, QApplication
)
from PyQt6.QtCore import Qt, QEvent, pyqtSignal
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import (
    ModernButton, ModernLineEdit, ModernComboBox,
    ModernSpinBox, ModernDoubleSpinBox, DataTable, GhostButton
)
from src.ui.styles import C, RADIUS


# 复制的小班数据剪贴板：点击“复制”后，可在新增的小班中“粘贴小班数据”
_subcomp_clipboard = {"data": None, "source_id": None}


class SubcompCard(QFrame):
    """单个小班的录入卡片"""

    data_changed = pyqtSignal()  # 数据变更信号
    delete_requested = pyqtSignal(object)  # 请求管理器移除当前卡片

    def __init__(self, subcomp_id=1, data_manager=None, app_config=None, parent=None):
        super().__init__(parent)
        self.subcomp_id = subcomp_id
        self.data_manager = data_manager
        self.app_config = app_config
        self._setup_ui()
        self._apply_default_settings()
    
    def _setup_ui(self):
        self.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border: 1px solid {C['border']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 标题栏
        header = self._build_header()
        layout.addWidget(header)
        
        # 内容区
        self._content = QWidget()
        content = self._content
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 16, 24, 16)
        content_layout.setSpacing(16)
        
        # 标签页导航
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{
                border: none;
                top: -1px;
            }}
            QTabBar::tab {{
                background: {C['bg']};
                color: {C['text_secondary']};
                border: 1px solid {C['border']};
                border-bottom: none;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: {RADIUS['tab']}px;
                border-top-right-radius: {RADIUS['tab']}px;
                font-size: 12px;
                font-weight: 500;
            }}
            QTabBar::tab:selected {{
                background: {C['card']};
                color: {C['primary']};
                border-bottom: 2px solid {C['primary']};
                font-weight: 600;
            }}
            QTabBar::tab:hover:!selected {{
                background: {C['primary_bg']};
                color: {C['primary']};
            }}
        """)
        
        # 基础信息页
        self.tab_basic = self._build_basic_tab()
        self.tabs.addTab(self.tab_basic, "基础信息")
        
        # 检尺数据页
        self.tab_survey = self._build_survey_tab()
        self.tabs.addTab(self.tab_survey, "检尺数据")
        
        # 更新信息页
        self.tab_update = self._build_update_tab()
        self.tabs.addTab(self.tab_update, "更新信息")
        
        content_layout.addWidget(self.tabs)
        
        # 快捷操作按钮
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.btn_paste = GhostButton("粘贴小班数据")
        self.btn_paste.setToolTip("把刚复制的小班数据粘贴到当前小班")
        self.btn_paste.setEnabled(_subcomp_clipboard["data"] is not None)
        self.btn_paste.clicked.connect(self.paste_subcomp)
        btn_row.addWidget(self.btn_paste)

        self.btn_delete_selection = GhostButton("删除选中")
        self.btn_delete_selection.setToolTip("点击表格左侧行号删除整行；点击字段表头删除该字段列。基础字段受保护。")
        self.btn_delete_selection.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: #B42318;
                border: 1.5px solid #D92D20;
                border-radius: {RADIUS['button']}px;
                padding: 0 18px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{ background: #FEF3F2; }}
            QPushButton:pressed {{ background: #FEE4E2; }}
        """)
        self.btn_delete_selection.clicked.connect(self.delete_selected_rows_or_columns)
        btn_row.addWidget(self.btn_delete_selection)
        
        self.btn_prefill = GhostButton("预设径阶")
        self.btn_prefill.clicked.connect(self.prefill_diameter_classes)
        btn_row.addWidget(self.btn_prefill)
        
        self.btn_clear_row = GhostButton("清空表格")
        self.btn_clear_row.clicked.connect(self.clear_table)
        btn_row.addWidget(self.btn_clear_row)
        
        self.btn_add_row = ModernButton("+ 新增行", color=C["primary"])
        self.btn_add_row.clicked.connect(self._add_survey_row)
        btn_row.addWidget(self.btn_add_row)
        
        content_layout.addLayout(btn_row)
        
        layout.addWidget(content)
        
        # 底部状态栏
        # 预填充检尺模板数据
        self._fill_default_survey()
        
        self.status_bar = QLabel(f"小班 #{self.subcomp_id} | 已填充模板")
        self.status_bar.setFixedHeight(28)
        self.status_bar.setStyleSheet(f"""
            QLabel {{
                background: {C['bg']};
                color: {C['text_muted']};
                font-size: 11px;
                padding: 0 12px;
            }}
        """)
        layout.addWidget(self.status_bar)

        self._install_wheel_guard()

    def eventFilter(self, obj, event):
        """输入框不响应鼠标滚轮；滚轮转交给外层滚动区域，保证数据录入页面始终能上下滑动"""
        if event.type() == QEvent.Type.Wheel:
            scroll_area = self._enclosing_scroll_area(obj)
            if scroll_area is not None:
                QApplication.sendEvent(scroll_area.viewport(), event)
            return True
        return super().eventFilter(obj, event)

    @staticmethod
    def _enclosing_scroll_area(widget):
        """向上查找最近的 QScrollArea，用于转交滚轮事件"""
        parent = widget.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea):
                return parent
            parent = parent.parentWidget()
        return None

    def _install_wheel_guard(self):
        """输入框忽略鼠标滚轮，避免滚动页面时误改数值"""
        widgets = list(self.inputs_basic.values()) + list(self.inputs_update.values())
        widgets.append(self.inp_plot_area)
        for widget in widgets:
            widget.installEventFilter(self)
            if isinstance(widget, ModernComboBox):
                line_edit = widget.lineEdit()
                if line_edit is not None:
                    line_edit.installEventFilter(self)

    def _apply_default_settings(self):
        """使用常规设置填充新增小班的默认值"""
        if self.app_config is None:
            return
        general = self.app_config.get_general()
        text_defaults = {
            "县(林场)": general.get("county", ""),
            "乡(分场)": general.get("township", ""),
            "村(站)": general.get("village", ""),
            "优势树种": general.get("default_species", ""),
            "林种": general.get("default_forest_type", ""),
            "起源": general.get("default_origin", ""),
            "采伐类型": general.get("default_cut_type", ""),
        }
        for key, value in text_defaults.items():
            widget = self.inputs_basic.get(key)
            if widget is None or not value:
                continue
            if isinstance(widget, ModernComboBox):
                index = widget.findText(str(value))
                if index >= 0:
                    widget.setCurrentIndex(index)
                else:
                    widget.setCurrentText(str(value))
            elif isinstance(widget, ModernLineEdit):
                widget.setText(str(value))

        try:
            self.inp_plot_area.setValue(float(general.get("default_plot_area", 600)))
        except (TypeError, ValueError):
            pass
        try:
            self.inputs_basic["小班面积(公顷)"].setValue(
                float(general.get("default_subcomp_area", 0.2))
            )
        except (TypeError, ValueError):
            pass

        update_defaults = {
            "更新等级": general.get("default_update_level", ""),
            "更新方式": general.get("default_update_method", ""),
        }
        for key, value in update_defaults.items():
            widget = self.inputs_update.get(key)
            if widget is None or not value:
                continue
            index = widget.findText(str(value))
            if index >= 0:
                widget.setCurrentIndex(index)
            else:
                widget.setCurrentText(str(value))
    
    def _build_header(self):
        """构建卡片标题栏"""
        header = QFrame()
        header.setFixedHeight(44)
        header.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 {C['primary_bg']},
                    stop:1 {C['surface']});
                border-bottom: 1px solid {C['border']};
                border-radius: {RADIUS['card']}px {RADIUS['card']}px 0 0;
            }}
        """)
        
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 16, 0)
        
        # 折叠/展开
        self._collapsed = False
        self.btn_collapse = QPushButton("▾")
        self.btn_collapse.setFixedSize(22, 22)
        self.btn_collapse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_collapse.setToolTip("折叠该小班，只保留标题行")
        self.btn_collapse.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {C['text_secondary']};
                border: none;
                border-radius: 4px;
                font-size: 13px;
            }}
            QPushButton:hover {{ background: {C['primary_bg']}; color: {C['primary']}; }}
        """)
        self.btn_collapse.clicked.connect(self.toggle_collapsed)
        layout.addWidget(self.btn_collapse)
        
        # 序号标签
        id_label = QLabel(f"小班 #{self.subcomp_id}")
        id_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        id_label.setStyleSheet(f"color: {C['primary']};")
        layout.addWidget(id_label)
        
        # 折叠后的摘要（展开时隐藏）
        self.lbl_summary = QLabel("")
        self.lbl_summary.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px;")
        self.lbl_summary.setVisible(False)
        layout.addWidget(self.lbl_summary)
        
        layout.addStretch()
        
        # 快捷按钮
        self.btn_copy = GhostButton("复制")
        self.btn_copy.setFixedHeight(30)
        self.btn_copy.clicked.connect(self.copy_subcomp)
        layout.addWidget(self.btn_copy)
        
        self.btn_delete = GhostButton("删除")
        self.btn_delete.setFixedHeight(30)
        self.btn_delete.setStyleSheet(f"""
            QPushButton {{
                color: {C['error']};
                border-color: {C['error']};
            }}
            QPushButton:hover {{
                background: {C['error']}22;
            }}
        """)
        self.btn_delete.clicked.connect(self._confirm_delete)
        layout.addWidget(self.btn_delete)
        
        return header
    
    # ─────────── 折叠 / 摘要 ───────────
    
    def toggle_collapsed(self):
        self.set_collapsed(not self._collapsed)
    
    def set_collapsed(self, collapsed):
        """折叠时只保留标题行；表格与表单控件仍在，数据不受影响。"""
        self._collapsed = bool(collapsed)
        content = getattr(self, "_content", None)
        if content is not None:
            try:
                content.setVisible(not self._collapsed)
            except RuntimeError:
                # 卡片正在被管理器销毁时，Qt 包装对象可能已失效。
                return
        bar = getattr(self, "status_bar", None)
        if bar is not None:
            bar.setVisible(not self._collapsed)
        self.btn_collapse.setText("▸" if self._collapsed else "▾")
        self.btn_collapse.setToolTip("展开该小班" if self._collapsed else "折叠该小班，只保留标题行")
        if self._collapsed:
            self.lbl_summary.setText(self._summary_text())
        self.lbl_summary.setVisible(self._collapsed)
    
    def _summary_text(self):
        """折叠状态下显示的关键信息摘要（只读，不改动任何录入数据）"""
        def value_of(key):
            widget = self.inputs_basic.get(key)
            if widget is None:
                return ""
            if hasattr(widget, "currentText"):
                return str(widget.currentText()).strip()
            if hasattr(widget, "text"):
                return str(widget.text()).strip()
            return ""
        
        rows = 0
        diameter_col = self._column_index("径阶(cm)")
        for index in range(self.table.rowCount()):
            item = self.table.item(index, diameter_col) if diameter_col >= 0 else None
            if item and item.text().strip():
                rows += 1
        
        parts = []
        code = value_of("小班号")
        if code:
            parts.append(f"小班号 {code}")
        forest = value_of("林班")
        if forest:
            parts.append(f"{forest} 林班")
        species = value_of("优势树种")
        if species:
            parts.append(species)
        parts.append(f"{rows} 条检尺")
        return " · ".join(parts)
    
    def _build_basic_tab(self):
        """构建基础信息表单"""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['panel']}px;
            }}
        """)
        layout = QFormLayout(card)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(12)
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        
        self.inputs_basic = {
            "县(林场)": ModernComboBox(),
            "乡(分场)": ModernComboBox(),
            "村(站)": ModernComboBox(),
            "林班": ModernLineEdit("15"),
            "小班号": ModernLineEdit("138"),
            "小班面积(公顷)": ModernDoubleSpinBox(),
            "林权证号": ModernLineEdit(),
            "优势树种": ModernComboBox(),
            "林种": ModernComboBox(),
            "起源": ModernComboBox(),
            "林龄": ModernSpinBox(),
            "郁闭度": ModernDoubleSpinBox(),
            "平均冠幅": ModernDoubleSpinBox(),
            "散生木株数": ModernSpinBox(),
            "散生木蓄积": ModernDoubleSpinBox(),
            "采伐类型": ModernComboBox(),
            "采伐次数": ModernSpinBox(),
        }
        
        # 初始化下拉框
        self.inputs_basic["县(林场)"].addItems(["田林县", "雅长林场", "钦廉林场", "六万林场"])
        self.inputs_basic["县(林场)"].setEditable(True)
        
        self.townships = {
            "乐里镇": ["乐里村", "新建村", "新昌村", "百花寨村", "新宁村", "风洞村", "文化村", "田平村", "弄平村", "启文村", "那光村", "那色村"],
            "旧州镇": ["旧州村", "板坚村", "那度村", "平满村", "者务村", "平林村", "广龙村", "央白村", "平保村", "南合村", "板仰村", "示甫村", "徕周村", "者念村"],
            "定安镇": ["定安村", "渭密村", "八新村", "那雄村", "那门村", "央荣村", "八来村", "常井村"],
            "六隆镇": ["六隆村", "能良村", "太阳村", "央光村", "百怀村", "粉屯村", "小榄村", "门屯村", "中屯村", "供央村", "下维村", "平细村", "周马村", "板图村", "六功村"],
            "浪平镇": ["浪平村", "弄阳村", "央村", "塘合村", "委贵村", "弄陀村", "西华村", "小坳村", "江洞村"],
            "潞城瑶族乡": ["潞城村", "旺吉村", "红旗村", "营盘村", "丰厚村", "八洞村", "平板村", "弄读村", "各烟村", "丰防村", "渭祥村", "平合村", "三瑶村"],
            "利周瑶族乡": ["和平村", "平布村", "亮福村", "百达村", "爱善村", "福祥村", "囊老村", "老山村", "凡昌村"],
            "平塘乡": ["龙果怀村", "兴六村", "平塘村", "同祥村", "茅草坪村", "龙歪村", "毛坡田村", "渭各村", "六池村", "平吉村"],
            "八桂瑶族乡": ["八桂村", "八高村", "八江村", "平六村", "八修村", "渭标村", "六丹村", "弄瓦村", "果卜村", "者达村", "岩林村", "谭合村"],
            "八渡瑶族乡": ["那囊村", "六章村", "那利村", "东朋村", "八渡村", "博峨村", "合塘村", "六林村", "那骂村", "顶孟村", "者塘村"],
            "那比乡": ["那比村", "六音村", "六帮村", "普农村", "那腊村"],
            "高龙乡": ["者车村", "高郭村", "弄南村", "渭山村", "新寨村", "渭荣村", "达尧村"],
            "百乐乡": ["百乐村", "板干村", "根标村", "八洞村"],
            "者苗乡": ["者苗村", "者化村", "渭龙村", "八中村", "百隆村", "八亨村", "六恒村"],
        }
        self.inputs_basic["乡(分场)"].addItems(self.townships.keys())
        self.inputs_basic["乡(分场)"].setEditable(True)
        self.inputs_basic["乡(分场)"].currentTextChanged.connect(self._update_villages)
        
        self.inputs_basic["村(站)"].setEditable(True)
        self._update_villages(self.inputs_basic["乡(分场)"].currentText())
        
        self.inputs_basic["优势树种"].addItems(["杉木", "松木", "桉树", "软阔"])
        self.inputs_basic["林种"].addItems(["一般用材林", "生态公益林", "经济林", "薪炭林", "特用林"])
        self.inputs_basic["林种"].setEditable(True)
        self.inputs_basic["起源"].addItems(["人工", "天然", "飞播"])
        self.inputs_basic["起源"].setEditable(True)
        self.inputs_basic["采伐类型"].addItems(["皆伐", "主伐", "抚育"])
        self.inputs_basic["采伐次数"].setRange(1, 10)
        self.inputs_basic["采伐次数"].setValue(1)
        self.inputs_basic["小班面积(公顷)"].setRange(0, 1000)
        self.inputs_basic["郁闭度"].setRange(0, 1.0)
        self.inputs_basic["郁闭度"].setSingleStep(0.1)
        self.inputs_basic["平均冠幅"].setRange(0, 50)
        self.inputs_basic["平均冠幅"].setSingleStep(0.1)
        self.inputs_basic["平均冠幅"].setSuffix(" m")
        self.inputs_basic["散生木株数"].setRange(0, 99999)
        self.inputs_basic["散生木蓄积"].setRange(0, 99999)
        self.inputs_basic["散生木蓄积"].setDecimals(4)
        self.inputs_basic["散生木蓄积"].setSuffix(" m³")
        
        # 连接变更信号
        for widget in self.inputs_basic.values():
            if isinstance(widget, ModernComboBox):
                widget.currentTextChanged.connect(self._on_data_changed)
            elif isinstance(widget, ModernSpinBox):
                widget.valueChanged.connect(self._on_data_changed)
            elif isinstance(widget, ModernDoubleSpinBox):
                widget.valueChanged.connect(self._on_data_changed)
            elif isinstance(widget, ModernLineEdit):
                widget.textChanged.connect(self._on_data_changed)
        
        for label, widget in self.inputs_basic.items():
            layout.addRow(f"<b>{label}</b>", widget)
        
        return card
    
    def _build_survey_tab(self):
        """构建检尺数据表格"""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['panel']}px;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)
        
        # 标准地面积：先选标准地号，再输入该标准地的面积，自动填入检尺数据中同一标准地号的所有行
        info_row = QHBoxLayout()
        info_row.addWidget(QLabel("<b>标准地号:</b>"))
        self.combo_plot_no = ModernComboBox()
        self.combo_plot_no.setMinimumWidth(72)
        self.combo_plot_no.addItems(["1"])
        info_row.addWidget(self.combo_plot_no)

        info_row.addWidget(QLabel("<b>标准地面积（平方米）:</b>"))
        self.inp_plot_area = ModernDoubleSpinBox()
        self.inp_plot_area.setRange(0, 10000)
        self.inp_plot_area.setValue(600)
        self.inp_plot_area.setSuffix(" m²")
        info_row.addWidget(self.inp_plot_area)

        hint = QLabel("选择标准地号并输入面积后，自动填入该标准地号的所有检尺行")
        hint.setStyleSheet(f"color:{C['text_muted']};font-size:11px;")
        info_row.addWidget(hint)
        info_row.addStretch()
        layout.addLayout(info_row)

        self._plot_area_syncing = False
        self.combo_plot_no.currentTextChanged.connect(self._sync_plot_area_input)
        self.inp_plot_area.valueChanged.connect(self._apply_plot_area_to_rows)

        # 表格 — 14列（标准地面积按标准地号逐行保存）
        self.table = DataTable()
        self.table.setColumnCount(14)
        self.table.setHorizontalHeaderLabels([
            "标准地号", "标准地面积", "检尺树种", "径阶(cm)", "检尺类型",
            "用材株数", "半用材株数", "薪材株数",
            "胸径1", "树高1", "胸径2", "树高2", "胸径3", "树高3"
        ])
        self.table.setRowCount(20)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.verticalHeader().setVisible(True)
        self.table.verticalHeader().sectionClicked.connect(self.table.selectRow)
        self.table.horizontalHeader().sectionClicked.connect(self.table.selectColumn)
        self.table.itemChanged.connect(self._on_table_item_changed)
        # 不拉伸列宽，允许横向滚动
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        # 设置合理的默认列宽（充分利用右侧空间）
        col_defaults = [80, 90, 100, 90, 90, 85, 85, 85, 75, 75, 75, 75, 75, 75]
        for i, w in enumerate(col_defaults):
            self.table.setColumnWidth(i, w)
        layout.addWidget(self.table)
        
        return card
    
    def _build_update_tab(self):
        """构建更新信息表单"""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['panel']}px;
            }}
        """)
        layout = QFormLayout(card)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(12)
        
        self.inputs_update = {
            "更新等级": ModernComboBox(),
            "更新方式": ModernComboBox(),
            "更新树种": ModernComboBox(),
            "更新时间": ModernLineEdit(),
        }
        self.inputs_update["更新等级"].addItems(["良", "合格", "不合格"])
        method_combo = self.inputs_update["更新方式"]
        method_combo.addItems(["人工", "天然", "人工促进天然", "植苗"])
        # 更新方式支持手动输入（输入内容不自动加入下拉列表）
        method_combo.setEditable(True)
        method_combo.setInsertPolicy(ModernComboBox.InsertPolicy.NoInsert)
        method_combo.lineEdit().setPlaceholderText("可手动输入")
        method_combo.setStyleSheet(method_combo.styleSheet() + f"""
            QComboBox QLineEdit {{
                background: transparent;
                border: none;
                padding: 0;
                color: {C['text_primary']};
                selection-background-color: {C['primary_bg']};
                selection-color: {C['primary']};
            }}
        """)
        self.inputs_update["更新树种"].addItems(["杉木", "松木", "桉树", "软阔"])
        
        for widget in self.inputs_update.values():
            if isinstance(widget, ModernComboBox):
                widget.currentTextChanged.connect(self._on_data_changed)
            elif isinstance(widget, ModernLineEdit):
                widget.textChanged.connect(self._on_data_changed)
        
        for label, widget in self.inputs_update.items():
            layout.addRow(f"<b>{label}</b>", widget)
        
        return card
    
    def _fill_default_survey(self):
        """预填充标准径阶模板数据（使用广西田林实际数据）"""
        self.table.setRowCount(0)
        
        # 列序: 标准地号, 标准地面积, 检尺树种, 径阶, 检尺类型, 用材, 半用材, 薪材, 胸径1, 树高1, 胸径2, 树高2, 胸径3, 树高3
        default_data = [
            (1, "杉木", 6, "采伐", 5, 4, 0, "6.8", "8.5", "6.3", "8.6", "6.4", "8.1"),
            (1, "杉木", 8, "采伐", 12, 7, 0, "8.9", "9.7", "8.8", "9.9", "8.1", "9.3"),
            (1, "杉木", 10, "采伐", 16, 0, 0, "10.8", "10.6", "10.2", "10.8", "10.7", "10.8"),
            (1, "杉木", 12, "采伐", 24, 0, 0, "12.6", "11.8", "12.9", "11.7", "12.3", "11.4"),
            (1, "杉木", 14, "采伐", 19, 0, 0, "14.0", "12.5", "14.8", "12.2", "14.1", "12.6"),
            (1, "杉木", 16, "采伐", 9, 0, 0, "16.9", "13.8", "16.1", "13.7", "16.8", "13.3"),
            (1, "杉木", 18, "采伐", 3, 0, 0, "18.7", "14.5", "18.0", "14.6", "18.2", "14.8"),
        ]
        
        default_area = self._format_area(self.inp_plot_area.value())
        self._plot_area_syncing = True
        for rd in default_data:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self._set_table_item(row, "标准地号", rd[0])
            self._set_table_item(row, "标准地面积", default_area)
            self._set_table_item(row, "检尺树种", rd[1])
            self._set_table_item(row, "径阶(cm)", rd[2])
            self._set_table_item(row, "检尺类型", rd[3])
            self._set_table_item(row, "用材株数", rd[4])
            self._set_table_item(row, "半用材株数", rd[5])
            self._set_table_item(row, "薪材株数", rd[6])
            self._set_table_item(row, "胸径1", rd[7])
            self._set_table_item(row, "树高1", rd[8])
            self._set_table_item(row, "胸径2", rd[9])
            self._set_table_item(row, "树高2", rd[10])
            self._set_table_item(row, "胸径3", rd[11])
            self._set_table_item(row, "树高3", rd[12])
        self._plot_area_syncing = False
        if hasattr(self, "combo_plot_no"):
            self._refresh_plot_no_combo()
        
        # 不触发 _on_data_changed，避免 status_bar 未定义
        if hasattr(self, 'status_bar'):
            self.status_bar.setText(f"小班 #{self.subcomp_id} | 已填充模板")
    
    def _update_villages(self, township):
        """更新村庄下拉框"""
        self.inputs_basic["村(站)"].clear()
        if township in self.townships:
            self.inputs_basic["村(站)"].addItems(self.townships[township])
    
    def _on_data_changed(self):
        """数据变更时更新状态栏"""
        self.status_bar.setText(f"小班 #{self.subcomp_id} | 已修改")
        if getattr(self, "_collapsed", False):
            self.lbl_summary.setText(self._summary_text())
        self.data_changed.emit()
    
    def prefill_diameter_classes(self):
        """预设径阶（2-40cm）"""
        area_text = self._format_area(self.inp_plot_area.value())
        self._plot_area_syncing = True
        self.table.setRowCount(0)
        columns = {self._column_index(name): value for name, value in (
            ("标准地号", "1"), ("标准地面积", area_text),
            ("检尺树种", ""), ("检尺类型", ""),
            ("用材株数", "0"), ("半用材株数", "0"), ("薪材株数", "0"),
        ) if self._column_index(name) >= 0}
        for d in range(2, 42, 2):
            row = self.table.rowCount()
            self.table.insertRow(row)
            for col, value in columns.items():
                self.table.setItem(row, col, QTableWidgetItem(value))
            diameter_col = self._column_index("径阶(cm)")
            if diameter_col >= 0:
                self.table.setItem(row, diameter_col, QTableWidgetItem(str(d)))
            for col in range(self.table.columnCount()):
                if self.table.horizontalHeaderItem(col).text() in ("胸径1", "树高1", "胸径2", "树高2", "胸径3", "树高3"):
                    self.table.setItem(row, col, QTableWidgetItem(""))
        self._plot_area_syncing = False
        self._refresh_plot_no_combo()
        self._on_data_changed()

    def _column_index(self, name):
        for column in range(self.table.columnCount()):
            header = self.table.horizontalHeaderItem(column)
            if header and header.text() == name:
                return column
        return -1

    def _set_table_item(self, row, name, value):
        column = self._column_index(name)
        if column >= 0:
            self.table.setItem(row, column, QTableWidgetItem(str(value)))

    def _format_area(self, value):
        """标准地面积显示：整数不带小数"""
        try:
            number = float(value)
        except (TypeError, ValueError):
            return ""
        return str(int(number)) if number.is_integer() else f"{number:g}"

    def _refresh_plot_no_combo(self):
        """按表格中的标准地号刷新顶部下拉框"""
        std_col = self._column_index("标准地号")
        if std_col < 0 or not hasattr(self, "combo_plot_no"):
            return
        numbers = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, std_col)
            text = item.text().strip() if item else ""
            if text and text not in numbers:
                numbers.append(text)
        try:
            numbers.sort(key=lambda x: float(x))
        except ValueError:
            numbers.sort()
        if not numbers:
            numbers = ["1"]
        current = self.combo_plot_no.currentText().strip()
        self._plot_area_syncing = True
        self.combo_plot_no.clear()
        self.combo_plot_no.addItems(numbers)
        if current in numbers:
            self.combo_plot_no.setCurrentText(current)
        self._plot_area_syncing = False
        self._sync_plot_area_input()

    def _sync_plot_area_input(self, *args):
        """切换到某个标准地号时，把该标准地已有的面积带到输入框"""
        if getattr(self, "_plot_area_syncing", False):
            return
        std_no = self.combo_plot_no.currentText().strip()
        std_col = self._column_index("标准地号")
        area_col = self._column_index("标准地面积")
        if not std_no or std_col < 0 or area_col < 0:
            return
        for row in range(self.table.rowCount()):
            std_item = self.table.item(row, std_col)
            if std_item is None or std_item.text().strip() != std_no:
                continue
            area_item = self.table.item(row, area_col)
            text = area_item.text().strip() if area_item else ""
            try:
                number = float(text)
            except ValueError:
                return
            self._plot_area_syncing = True
            self.inp_plot_area.setValue(number)
            self._plot_area_syncing = False
            return

    def _apply_plot_area_to_rows(self, *args):
        """把输入框的面积填入当前标准地号的所有检尺行"""
        if getattr(self, "_plot_area_syncing", False):
            return
        std_no = self.combo_plot_no.currentText().strip()
        std_col = self._column_index("标准地号")
        area_col = self._column_index("标准地面积")
        if not std_no or std_col < 0 or area_col < 0:
            return
        text = self._format_area(self.inp_plot_area.value())
        changed = False
        self._plot_area_syncing = True
        for row in range(self.table.rowCount()):
            std_item = self.table.item(row, std_col)
            if std_item is None or std_item.text().strip() != std_no:
                continue
            area_item = self.table.item(row, area_col)
            if area_item is None:
                self.table.setItem(row, area_col, QTableWidgetItem(text))
                changed = True
            elif area_item.text().strip() != text:
                area_item.setText(text)
                changed = True
        self._plot_area_syncing = False
        if changed:
            self._on_data_changed()

    def _add_survey_row(self):
        """新增检尺行：自动带上当前选中的标准地号与标准地面积"""
        row = self.table.rowCount()
        self.table.insertRow(row)
        self._plot_area_syncing = True
        std_no = self.combo_plot_no.currentText().strip() or "1"
        self._set_table_item(row, "标准地号", std_no)
        self._set_table_item(row, "标准地面积", self._format_area(self.inp_plot_area.value()))
        self._plot_area_syncing = False

    def _on_table_item_changed(self, item):
        """表格里手改标准地号时，同步刷新标准地号下拉框"""
        if getattr(self, "_plot_area_syncing", False):
            return
        std_col = self._column_index("标准地号")
        if std_col >= 0 and item.column() == std_col:
            self._refresh_plot_no_combo()

    def delete_selected_rows_or_columns(self):
        """删除选中的检尺行，或删除选中的实测字段列。"""
        selection = self.table.selectionModel()
        selected_columns = sorted({index.column() for index in selection.selectedColumns()})
        selected_rows = sorted({index.row() for index in selection.selectedRows()})

        if selected_columns:
            protected = [self.table.horizontalHeaderItem(col).text() for col in selected_columns if col < 8]
            if protected:
                QMessageBox.warning(
                    self, "无法删除字段",
                    "标准地号、标准地面积、树种、径阶、检尺类型和株数是计算必需字段，不能删除。\n"
                    "请只选择胸径或树高实测字段列。"
                )
                return
            names = [self.table.horizontalHeaderItem(col).text() for col in selected_columns]
            reply = QMessageBox.question(
                self, "确认删除字段列",
                f"确定删除选中的 {len(selected_columns)} 个字段列吗？\n列名：{'、'.join(names)}\n此操作不可恢复。",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            for column in reversed(selected_columns):
                self.table.removeColumn(column)
            self._on_data_changed()
            return

        if selected_rows:
            reply = QMessageBox.question(
                self, "确认删除检尺行",
                f"确定删除选中的 {len(selected_rows)} 行检尺数据吗？此操作不可恢复。",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            for row in reversed(selected_rows):
                self.table.removeRow(row)
            self._refresh_plot_no_combo()
            self._on_data_changed()
            return

        QMessageBox.information(self, "尚未选择数据", "点击表格左侧行号选择整行，或点击字段表头选择整列后再删除。")
    
    def clear_table(self):
        """清空检尺表格"""
        self.table.setRowCount(0)
        self._on_data_changed()
    
    def _confirm_delete(self):
        """确认删除当前小班"""
        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除小班 #{self.subcomp_id} 吗？\n此操作不可恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.delete_requested.emit(self)
    
    def copy_subcomp(self):
        """复制当前小班数据到剪贴板，可在新小班中“粘贴小班数据”"""
        data = self.gather_data()
        if not data:
            return None
        _subcomp_clipboard["data"] = copy.deepcopy(data)
        _subcomp_clipboard["source_id"] = self.subcomp_id
        self.status_bar.setText(
            f"小班 #{self.subcomp_id} | 已复制，点击“+ 添加新小班”后可粘贴"
        )
        self._refresh_paste_buttons()
        return data

    def paste_subcomp(self):
        """把复制的小班数据粘贴到当前小班（覆盖当前全部录入内容）"""
        data = _subcomp_clipboard["data"]
        if not data:
            QMessageBox.information(self, "提示", "还没有复制任何小班，请先点击小班卡片右上角的“复制”。")
            return
        self.fill_data(copy.deepcopy(data))
        source_id = _subcomp_clipboard["source_id"]
        self.status_bar.setText(f"小班 #{self.subcomp_id} | 已粘贴小班 #{source_id} 的数据")
        self.data_changed.emit()

    def _refresh_paste_buttons(self):
        """同步所有小班的“粘贴小班数据”按钮可用状态"""
        ready = _subcomp_clipboard["data"] is not None
        parent = self.parentWidget()
        cards = parent.findChildren(SubcompCard) if parent is not None else []
        for card in cards or [self]:
            card.btn_paste.setEnabled(ready)
    
    def gather_data(self):
        """收集当前小班的完整数据"""
        try:
            print(f"[DEBUG] gather_data: 开始收集 subcomp_id={self.subcomp_id}")
            basic = {}
            for key, widget in self.inputs_basic.items():
                if isinstance(widget, ModernLineEdit):
                    basic[key] = widget.text()
                elif isinstance(widget, ModernComboBox):
                    basic[key] = widget.currentText()
                elif isinstance(widget, (ModernSpinBox, ModernDoubleSpinBox)):
                    basic[key] = widget.value()
            
            basic['plot_area'] = self.inp_plot_area.value()
            basic['species'] = basic.get('优势树种', '杉木')
            
            # 收集检尺数据
            survey = []
            std_col = self._column_index("标准地号")
            area_col = self._column_index("标准地面积")
            species_col = self._column_index("检尺树种")
            diameter_col = self._column_index("径阶(cm)")
            type_col = self._column_index("检尺类型")
            used_col = self._column_index("用材株数")
            half_col = self._column_index("半用材株数")
            fuel_col = self._column_index("薪材株数")
            for i in range(self.table.rowCount()):
                d_item = self.table.item(i, diameter_col) if diameter_col >= 0 else None
                if not d_item or not d_item.text().strip():
                    continue
                
                d_text = d_item.text().strip()
                try:
                    std_id = (self.table.item(i, std_col) or QTableWidgetItem("1")).text()
                    # 标准地面积：逐行读取，留空时用顶部输入框的面积
                    row_area = 0.0
                    if area_col >= 0:
                        area_text = (self.table.item(i, area_col) or QTableWidgetItem("")).text().strip()
                        try:
                            row_area = float(area_text)
                        except ValueError:
                            row_area = 0.0
                    if row_area <= 0:
                        row_area = float(basic['plot_area'] or 0)
                    # 检尺树种 — 默认使用优势树种
                    survey_species = (self.table.item(i, species_col) or QTableWidgetItem("")).text().strip()
                    if not survey_species:
                        survey_species = basic.get('优势树种', '杉木')
                    # 检尺类型 — 默认"采伐"
                    survey_type = (self.table.item(i, type_col) or QTableWidgetItem("")).text().strip()
                    if not survey_type:
                        survey_type = "采伐"
                    u_count = int((self.table.item(i, used_col) or QTableWidgetItem("0")).text().strip() or 0)
                    h_count = int((self.table.item(i, half_col) or QTableWidgetItem("0")).text().strip() or 0)
                    f_count = int((self.table.item(i, fuel_col) or QTableWidgetItem("0")).text().strip() or 0)
                    
                    if u_count + h_count + f_count == 0:
                        continue
                    
                    samples = []
                    for sample_no in range(1, 4):
                        d_col = self._column_index(f"胸径{sample_no}")
                        h_col = self._column_index(f"树高{sample_no}")
                        if d_col < 0 or h_col < 0:
                            continue
                        d_val = (self.table.item(i, d_col) or QTableWidgetItem("")).text().strip()
                        h_val = (self.table.item(i, h_col) or QTableWidgetItem("")).text().strip()
                        if d_val and h_val:
                            try:
                                samples.append((float(d_val), float(h_val)))
                            except ValueError:
                                pass
                    
                    survey.append({
                        "标准地号": int(std_id),
                        "标准地面积": row_area,
                        "plot_area": row_area,
                        "径阶(cm)": float(d_text),
                        "检尺树种": survey_species,
                        "检尺类型": survey_type,
                        "用材株数": u_count,
                        "半用材株数": h_count,
                        "薪材株数": f_count,
                        "species": survey_species,
                        "diameter_class": float(d_text),
                        "count_used": u_count,
                        "count_half": h_count,
                        "count_fuel": f_count,
                        "samples": samples,
                    })
                except ValueError:
                    continue

            # 样地总面积 = 各标准地面积之和（不同标准地面积可以不同）
            plot_areas = {}
            for row in survey:
                plot_areas[row["标准地号"]] = float(row["plot_area"])
            if plot_areas:
                basic['plot_area'] = round(sum(plot_areas.values()), 2)
            
            # 收集更新信息
            update = {}
            for key, widget in self.inputs_update.items():
                if isinstance(widget, ModernLineEdit):
                    update[key] = widget.text()
                elif isinstance(widget, ModernComboBox):
                    update[key] = widget.currentText()
            
            result = {
                "id": self.subcomp_id,
                "basic_info": basic,
                "survey_data": survey,
                "survey_columns": [
                    self.table.horizontalHeaderItem(column).text()
                    for column in range(self.table.columnCount())
                    if self.table.horizontalHeaderItem(column)
                ],
                "update_info": update
            }
            print(f"[DEBUG] gather_data: 返回 subcomp_id={self.subcomp_id}, 小班号={basic.get('小班号', '?')}, 径阶数={len(survey)}")
            return result
        except Exception as e:
            print(f"收集数据错误: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def fill_data(self, data):
        """填充数据到表单"""
        try:
            print(f"[DEBUG] fill_data: card_id={self.subcomp_id}, 小班号={data.get('basic_info', {}).get('小班号', '?')}, 径阶数={len(data.get('survey_data', []))}")
            basic = data.get("basic_info", {})
            for key, widget in self.inputs_basic.items():
                val = basic.get(key, "")
                # 兼容 DBF 数据的 key 差异（县/林场 vs 县(林场)）
                if not val:
                    alt_key = key.replace("(", "/").replace(")", "")
                    val = basic.get(alt_key, "")
                if isinstance(widget, ModernLineEdit):
                    widget.setText(str(val))
                elif isinstance(widget, ModernComboBox):
                    if val:
                        index = widget.findText(str(val))
                        if index >= 0:
                            widget.setCurrentIndex(index)
                        else:
                            widget.setCurrentText(str(val))
                elif isinstance(widget, (ModernSpinBox, ModernDoubleSpinBox)):
                    try:
                        widget.setValue(float(val))
                    except:
                        pass
            
            if 'plot_area' in basic:
                self.inp_plot_area.setValue(float(basic['plot_area']))
            
            survey = data.get("survey_data", [])
            columns = data.get("survey_columns")
            if columns:
                self.table.setColumnCount(len(columns))
                self.table.setHorizontalHeaderLabels(columns)
            # 兼容旧记录：没有“标准地面积”列时补上一列
            if self._column_index("标准地面积") < 0:
                self.table.insertColumn(1)
                self.table.setHorizontalHeaderItem(1, QTableWidgetItem("标准地面积"))
                self.table.setColumnWidth(1, 90)
            self._plot_area_syncing = True
            self.table.setRowCount(0)
            for r in survey:
                row = self.table.rowCount()
                self.table.insertRow(row)
                std_id = r.get("标准地号", r.get("BZDH", 1))
                row_area = r.get("标准地面积", r.get("plot_area", ""))
                area_text = self._format_area(row_area) if row_area not in (None, "") else ""
                d_class = r.get("径阶(cm)", r.get("JJ", ""))
                survey_species = r.get("检尺树种", r.get("species", ""))
                survey_type = r.get("检尺类型", "")
                u_count = r.get("用材株数", r.get("YCZS", 0))
                h_count = r.get("半用材株数", r.get("BYCZS", 0))
                f_count = r.get("薪材株数", r.get("XCZS", 0))

                def fmt_sample(v):
                    if v is None or v == "" or v == 0 or v == 0.0 or str(v).strip() in ("0", "0.0"):
                        return ""
                    return str(v)

                # 兼容两种样本存储方式：分列键 或 samples 列表
                samples = r.get("samples", [])
                if samples and len(samples) >= 1:
                    d1 = fmt_sample(samples[0][0])
                    h1 = fmt_sample(samples[0][1])
                else:
                    d1 = fmt_sample(r.get("胸径1", r.get("D1", "")))
                    h1 = fmt_sample(r.get("树高1", r.get("H1", "")))
                if samples and len(samples) >= 2:
                    d2 = fmt_sample(samples[1][0])
                    h2 = fmt_sample(samples[1][1])
                else:
                    d2 = fmt_sample(r.get("胸径2", r.get("D2", "")))
                    h2 = fmt_sample(r.get("树高2", r.get("H2", "")))
                if samples and len(samples) >= 3:
                    d3 = fmt_sample(samples[2][0])
                    h3 = fmt_sample(samples[2][1])
                else:
                    d3 = fmt_sample(r.get("胸径3", r.get("D3", "")))
                    h3 = fmt_sample(r.get("树高3", r.get("H3", "")))
                
                for name, value in (
                    ("标准地号", std_id), ("标准地面积", area_text),
                    ("检尺树种", survey_species),
                    ("径阶(cm)", d_class), ("检尺类型", survey_type),
                    ("用材株数", u_count), ("半用材株数", h_count), ("薪材株数", f_count),
                    ("胸径1", d1), ("树高1", h1), ("胸径2", d2),
                    ("树高2", h2), ("胸径3", d3), ("树高3", h3),
                ):
                    self._set_table_item(row, name, value)
            self._plot_area_syncing = False
            self._refresh_plot_no_combo()
            
            update = data.get("update_info", {})
            for key, widget in self.inputs_update.items():
                val = update.get(key, "")
                if isinstance(widget, ModernLineEdit):
                    widget.setText(str(val))
                elif isinstance(widget, ModernComboBox):
                    idx = widget.findText(str(val))
                    if idx >= 0:
                        widget.setCurrentIndex(idx)
                    else:
                        widget.setCurrentText(str(val))
            
            self.status_bar.setText(f"小班 #{self.subcomp_id} | 数据已加载")
        except Exception as e:
            print(f"填充数据错误: {e}")
