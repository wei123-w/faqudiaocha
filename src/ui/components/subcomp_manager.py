# -*- coding: utf-8 -*-
"""小班管理器组件"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QMessageBox, QScrollArea
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import ModernButton, GhostButton
from src.ui.styles import C, RADIUS


class SubcompManager(QWidget):
    """小班管理器 - 管理多个小班的添加/删除/切换"""
    
    subcomp_added = pyqtSignal(int)  # 小班添加信号
    subcomp_removed = pyqtSignal(int)  # 小班删除信号
    subcomp_selected = pyqtSignal(int)  # 小班选中信号
    save_requested = pyqtSignal()  # 保存当前录入数据到本地会话

    def __init__(self, app_config=None, parent=None):
        super().__init__(parent)
        self.subcomps = []  # 存储所有小班卡片
        self.app_config = app_config
        self._sync_connections = []
        self._active_index = 0
        self._chips = []
        self._quick_syncing = False
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 工具栏
        toolbar = QFrame()
        toolbar.setFixedHeight(48)
        toolbar.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border-bottom: 1px solid {C['border']};
            }}
        """)
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(16, 0, 16, 0)
        
        self.btn_add = ModernButton("+ 添加新小班", color=C["primary"])
        self.btn_add.setFixedHeight(36)
        self.btn_add.clicked.connect(self.add_subcomp)
        toolbar_layout.addWidget(self.btn_add)
        
        toolbar_layout.addStretch()

        self.btn_save_session = ModernButton("保存数据")
        self.btn_save_session.setFixedHeight(36)
        self.btn_save_session.setToolTip("保存当前录入的数据到本地，下次启动程序会自动恢复到数据录入页")
        self.btn_save_session.clicked.connect(self.save_requested.emit)
        toolbar_layout.addWidget(self.btn_save_session)

        self.btn_import_dbf = GhostButton("导入DBF")
        self.btn_import_dbf.setFixedHeight(36)
        self.btn_import_dbf.clicked.connect(self.import_dbf)
        toolbar_layout.addWidget(self.btn_import_dbf)
        
        self.btn_import_excel = GhostButton("导入Excel")
        self.btn_import_excel.setFixedHeight(36)
        self.btn_import_excel.clicked.connect(self.import_excel)
        toolbar_layout.addWidget(self.btn_import_excel)
        
        layout.addWidget(toolbar)
        
        # 小班快速定位
        quick_bar = QFrame()
        quick_bar.setFixedHeight(46)
        quick_bar.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border-bottom: 1px solid {C['border']};
            }}
        """)
        quick_row = QHBoxLayout(quick_bar)
        quick_row.setContentsMargins(16, 0, 16, 0)
        quick_row.setSpacing(8)
        quick_label = QLabel("快速定位")
        quick_label.setStyleSheet(f"color:{C['text_secondary']};font-size:11px;border:none;background:transparent;")
        quick_row.addWidget(quick_label)
        
        self.quick_scroll = QScrollArea()
        self.quick_scroll.setWidgetResizable(True)
        self.quick_scroll.setFixedHeight(32)
        self.quick_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.quick_scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        self.quick_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.quick_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.quick_container = QWidget()
        self.quick_container.setStyleSheet("background: transparent;")
        self.quick_layout = QHBoxLayout(self.quick_container)
        self.quick_layout.setContentsMargins(0, 0, 0, 0)
        self.quick_layout.setSpacing(6)
        self.quick_layout.addStretch()
        self.quick_scroll.setWidget(self.quick_container)
        quick_row.addWidget(self.quick_scroll, 1)
        
        layout.addWidget(quick_bar)
        
        # 小班列表容器（内部滚动，工具栏与快速定位保持固定）
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background: transparent;")
        self.scroll_layout = QVBoxLayout(self.cards_container)
        self.scroll_layout.setContentsMargins(16, 16, 16, 16)
        self.scroll_layout.setSpacing(16)
        self.scroll_layout.addStretch()
        self.scroll_area.setWidget(self.cards_container)
        
        layout.addWidget(self.scroll_area, 1)
        
        # 默认创建3个空小班模板
        for _ in range(3):
            self.add_subcomp()
    
    # ─────────── 小班快速定位 ───────────

    def _refresh_quick_nav(self):
        """重建顶部小班定位按钮（纯导航，不影响录入数据）"""
        layout = getattr(self, "quick_layout", None)
        if layout is None:
            return
        self._quick_syncing = True
        try:
            while layout.count() > 1:
                item = layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            self._chips = []
            for index in range(len(self.subcomps)):
                chip = QPushButton(f"小班 #{index + 1}")
                chip.setCheckable(True)
                chip.setFixedHeight(26)
                chip.setCursor(Qt.CursorShape.PointingHandCursor)
                chip.setStyleSheet(f"""
                    QPushButton {{
                        background: {C['surface']};
                        color: {C['text_secondary']};
                        border: 1px solid {C['border']};
                        border-radius: 6px;
                        padding: 0 10px;
                        font-size: 11px;
                    }}
                    QPushButton:hover {{
                        border-color: {C['primary_light']};
                        color: {C['primary']};
                    }}
                    QPushButton:checked {{
                        background: {C['primary']};
                        color: white;
                        border-color: {C['primary']};
                        font-weight: 600;
                    }}
                """)
                chip.clicked.connect(lambda _=False, i=index: self.focus_subcomp(i))
                layout.insertWidget(layout.count() - 1, chip)
                self._chips.append(chip)
        finally:
            self._quick_syncing = False
        self._sync_active_chip()
    
    def _sync_active_chip(self):
        for index, chip in enumerate(self._chips):
            chip.setChecked(index == self._active_index)
    
    def focus_subcomp(self, index):
        """展开并滚动到指定小班卡片"""
        if index < 0 or index >= len(self.subcomps):
            return
        card = self.subcomps[index]
        card.set_collapsed(False)
        self._active_index = index
        self._sync_active_chip()
        # 滚动到卡片顶部，避免长卡片只露出中段
        bar = self.scroll_area.verticalScrollBar()
        bar.setValue(max(0, card.y() - 12))

    def add_subcomp(self, subcomp_id=None):
        """添加新小班"""
        from src.ui.pages.subcomp_card import SubcompCard
        
        if subcomp_id is None:
            subcomp_id = len(self.subcomps) + 1
        
        # 确保 subcomp_card 是有效的 SubcompCard 实例
        subcomp_card = SubcompCard(
            subcomp_id=subcomp_id,
            data_manager=None,
            app_config=self.app_config,
        )


        # 连接到删除信号
        if hasattr(subcomp_card, 'data_changed'):
            subcomp_card.data_changed.connect(self._on_data_changed)
        
        # 添加到布局
        self.scroll_layout.insertWidget(self.scroll_layout.count() - 1, subcomp_card)
        self.subcomps.append(subcomp_card)

        # 后续小班默认沿用第一个小班的乡、村和林龄；用户仍可单独修改。
        if len(self.subcomps) > 1:
            self._copy_basic_fields(self.subcomps[0], subcomp_card)
        self._setup_basic_info_sync()
        
        self._refresh_quick_nav()
        self.subcomp_added.emit(subcomp_id)
        return subcomp_card
    
    def remove_subcomp(self, index):
        """删除指定索引的小班"""
        if len(self.subcomps) <= 1:
            QMessageBox.warning(self, "提示", "至少保留一个小班！", QMessageBox.StandardButton.Ok)
            return False
        
        subcomp = self.subcomps[index]
        subcomp.deleteLater()
        self.scroll_layout.removeWidget(subcomp)
        self.subcomps.pop(index)
        
        # 重新编号
        for i, sc in enumerate(self.subcomps):
            sc.subcomp_id = i + 1

        # 若删除了作为同步源的首个小班，则改由新的首个小班继续联动。
        self._setup_basic_info_sync()
        
        self._active_index = min(self._active_index, len(self.subcomps) - 1)
        self._refresh_quick_nav()
        self.subcomp_removed.emit(index)
        return True
    
    def get_all_data(self):
        """获取所有小班的完整数据"""
        all_data = []
        for i, sc in enumerate(self.subcomps):
            data = sc.gather_data()
            if data:
                all_data.append(data)
            else:
                print(f"[DEBUG] get_all_data: 小班 #{i+1} gather_data() 返回 None!")
        print(f"[DEBUG] get_all_data: self.subcomps 有 {len(self.subcomps)} 个卡片, 收集到 {len(all_data)} 个数据")
        return all_data
    
    def fill_all_data(self, all_subcomps_data):
        """填充所有小班数据"""
        if not all_subcomps_data:
            return
        
        print(f"[DEBUG] fill_all_data: 收到 {len(all_subcomps_data)} 个小班数据, 当前有 {len(self.subcomps)} 个卡片")
        
        # 清空现有（直接移除，不触发删除警告）
        while len(self.subcomps) > 0:
            subcomp = self.subcomps[0]
            self.scroll_layout.removeWidget(subcomp)
            subcomp.deleteLater()
            self.subcomps.pop(0)
        
        print(f"[DEBUG] fill_all_data: 清空后 self.subcomps 有 {len(self.subcomps)} 个卡片")
        self._active_index = 0
        
        # 添加新数据
        for i, data in enumerate(all_subcomps_data):
            self.add_subcomp()
            self.subcomps[-1].fill_data(data)
            print(f"[DEBUG] fill_all_data: 第{i+1}个小班卡片创建完成, id={self.subcomps[-1].subcomp_id}")
        
        print(f"[DEBUG] fill_all_data: 完成, self.subcomps 有 {len(self.subcomps)} 个卡片")
        
        # 首个小班的基础字段变化时，同步到其他小班。
        self._setup_basic_info_sync()

    def append_all_data(self, items):
        """追加小班数据，不清除或替换现有卡片。"""
        for item in items or []:
            card = self.add_subcomp()
            card.fill_data(item)
    
    def _setup_basic_info_sync(self):
        """监听第一个小班的乡、村、林龄，并同步到其他小班。"""
        for signal, callback in self._sync_connections:
            try:
                signal.disconnect(callback)
            except (TypeError, RuntimeError):
                pass
        self._sync_connections.clear()

        if len(self.subcomps) < 2:
            return
        first = self.subcomps[0]
        if not hasattr(first, "inputs_basic"):
            return

        township = first.inputs_basic.get("乡(分场)")
        village = first.inputs_basic.get("村(站)")
        age = first.inputs_basic.get("林龄")

        if township is not None:
            callback = lambda _value: self._sync_basic_fields(first, include_village=True)
            township.currentTextChanged.connect(callback)
            self._sync_connections.append((township.currentTextChanged, callback))
        if village is not None:
            callback = lambda _value: self._sync_field_to_all("村(站)", first)
            village.currentTextChanged.connect(callback)
            self._sync_connections.append((village.currentTextChanged, callback))
        if age is not None:
            callback = lambda _value: self._sync_field_to_all("林龄", first)
            age.valueChanged.connect(callback)
            self._sync_connections.append((age.valueChanged, callback))

    def _sync_basic_fields(self, source_subcomp, include_village=False):
        """同步乡；乡发生变化时同时更新村选项并同步村值。"""
        township_source = source_subcomp.inputs_basic.get("乡(分场)")
        if township_source is None:
            return
        township_value = township_source.currentText()

        for target in self.subcomps[1:]:
            target_inputs = getattr(target, "inputs_basic", {})
            township_target = target_inputs.get("乡(分场)")
            village_target = target_inputs.get("村(站)")
            if township_target is not None:
                township_target.blockSignals(True)
                try:
                    township_target.setCurrentText(township_value)
                finally:
                    township_target.blockSignals(False)
                # 乡的变化会刷新村列表；信号被阻断时显式刷新一次。
                target._update_villages(township_value)

            if include_village and village_target is not None:
                village_source = source_subcomp.inputs_basic.get("村(站)")
                if village_source is not None:
                    self._set_widget_value(village_target, village_source.currentText())

    def _copy_basic_fields(self, source_subcomp, target_subcomp):
        """新建小班时复制乡、村和林龄初始值。"""
        source_inputs = getattr(source_subcomp, "inputs_basic", {})
        target_inputs = getattr(target_subcomp, "inputs_basic", {})
        township_source = source_inputs.get("乡(分场)")
        township_target = target_inputs.get("乡(分场)")
        if township_source is not None and township_target is not None:
            township_value = township_source.currentText()
            township_target.blockSignals(True)
            try:
                township_target.setCurrentText(township_value)
            finally:
                township_target.blockSignals(False)
            target_subcomp._update_villages(township_value)

        for field_key in ("村(站)", "林龄"):
            source = source_inputs.get(field_key)
            target = target_inputs.get(field_key)
            if source is not None and target is not None:
                value = source.currentText() if hasattr(source, "currentText") else source.value()
                self._set_widget_value(target, value)
    
    def _sync_field_to_all(self, field_key, source_subcomp):
        """将源小班的指定字段同步到所有其他小班"""
        source_widget = source_subcomp.inputs_basic.get(field_key)
        if not source_widget:
            return
        source_val = (source_widget.currentText() if hasattr(source_widget, "currentText")
                      else source_widget.value() if hasattr(source_widget, "value")
                      else source_widget.text())
        
        for subcomp in self.subcomps[1:]:
            target_widget = subcomp.inputs_basic.get(field_key)
            if not target_widget:
                continue
            self._set_widget_value(target_widget, source_val)

    @staticmethod
    def _set_widget_value(widget, value):
        """在阻断联动信号的情况下设置下拉框或数值控件。"""
        previous_block_state = widget.blockSignals(True)
        try:
            if hasattr(widget, "setCurrentText"):
                widget.setCurrentText(str(value))
            elif hasattr(widget, "setValue"):
                current_value = widget.value()
                numeric_value = float(value)
                widget.setValue(int(numeric_value) if isinstance(current_value, int) else numeric_value)
            elif hasattr(widget, "setText"):
                widget.setText(str(value))
        finally:
            widget.blockSignals(previous_block_state)

    def _on_data_changed(self):
        """数据变更处理"""
        pass
    
    def import_dbf(self):
        """从DBF文件导入"""
        from PyQt6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择DBF文件", "", "DBF Files (*.dbf)"
        )
        if file_path:
            QMessageBox.information(self, "提示", f"DBF导入功能开发中: {file_path}")
    
    def import_excel(self):
        """从Excel文件导入"""
        from PyQt6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择Excel文件", "", "Excel Files (*.xlsx *.xls)"
        )
        if file_path:
            QMessageBox.information(self, "提示", f"Excel导入功能开发中: {file_path}")
    
    def clear_all(self):
        """清空所有小班"""
        reply = QMessageBox.question(
            self, "确认清空",
            "确定要清空所有小班数据吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            while len(self.subcomps) > 0:
                self.remove_subcomp(0)
            self.add_subcomp()
