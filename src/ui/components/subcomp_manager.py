# -*- coding: utf-8 -*-
"""小班管理器组件"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QMessageBox
)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import ModernButton, GhostButton
from src.ui.styles import C, RADIUS


class SubcompManager(QWidget):
    """小班管理器 - 管理多个小班的添加/删除/切换"""
    
    subcomp_added = pyqtSignal(int)  # 小班添加信号
    subcomp_removed = pyqtSignal(int)  # 小班删除信号
    subcomp_selected = pyqtSignal(int)  # 小班选中信号
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.subcomps = []  # 存储所有小班卡片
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
        
        self.btn_import_dbf = GhostButton("导入DBF")
        self.btn_import_dbf.setFixedHeight(36)
        self.btn_import_dbf.clicked.connect(self.import_dbf)
        toolbar_layout.addWidget(self.btn_import_dbf)
        
        self.btn_import_excel = GhostButton("导入Excel")
        self.btn_import_excel.setFixedHeight(36)
        self.btn_import_excel.clicked.connect(self.import_excel)
        toolbar_layout.addWidget(self.btn_import_excel)
        
        layout.addWidget(toolbar)
        
        # 小班列表容器
        self.scroll_area = QFrame()
        self.scroll_layout = QVBoxLayout(self.scroll_area)
        self.scroll_layout.setContentsMargins(16, 16, 16, 16)
        self.scroll_layout.setSpacing(16)
        
        layout.addWidget(self.scroll_area)
        
        # 默认创建3个空小班模板
        for _ in range(3):
            self.add_subcomp()
    
    def add_subcomp(self, subcomp_id=None):
        """添加新小班"""
        from src.ui.pages.subcomp_card import SubcompCard
        
        if subcomp_id is None:
            subcomp_id = len(self.subcomps) + 1
        
        # 确保 subcomp_card 是有效的 SubcompCard 实例
        subcomp_card = SubcompCard(subcomp_id=subcomp_id, data_manager=None)
        
        # 设置不同的小班面积（公顷），标准地面积保持600m²不变
        # 根据广西田林县实际，小班面积通常在0.1-5公顷之间
        base_area = 0.1 + (subcomp_id - 1) * 0.1  # 0.1, 0.2, 0.3... 公顷
        if hasattr(subcomp_card, 'inputs_basic') and '小班面积(公顷)' in subcomp_card.inputs_basic:
            subcomp_card.inputs_basic['小班面积(公顷)'].setValue(base_area)
        
        # 连接到删除信号
        if hasattr(subcomp_card, 'data_changed'):
            subcomp_card.data_changed.connect(self._on_data_changed)
        
        # 添加到布局
        self.scroll_layout.addWidget(subcomp_card)
        self.subcomps.append(subcomp_card)
        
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
        
        # 添加新数据
        for i, data in enumerate(all_subcomps_data):
            self.add_subcomp()
            self.subcomps[-1].fill_data(data)
            print(f"[DEBUG] fill_all_data: 第{i+1}个小班卡片创建完成, id={self.subcomps[-1].subcomp_id}")
        
        print(f"[DEBUG] fill_all_data: 完成, self.subcomps 有 {len(self.subcomps)} 个卡片")
        
        # 联动同步：第一个小班的县/乡镇/村变更时，自动同步到所有其他小班
        self._setup_basic_info_sync()
    
    def _setup_basic_info_sync(self):
        """设置第一个小班的县/乡镇/村联动同步"""
        if len(self.subcomps) < 2:
            return
        first = self.subcomps[0]
        if not hasattr(first, 'inputs_basic'):
            return
        
        # 断开之前的连接（避免重复触发）
        if not hasattr(self, '_sync_connections'):
            self._sync_connections = []
        for conn in self._sync_connections:
            try:
                first.inputs_basic.get("县(林场)", None).currentTextChanged.disconnect(conn)
            except (TypeError, AttributeError):
                pass
            try:
                first.inputs_basic.get("乡(分场)", None).currentTextChanged.disconnect(conn)
            except (TypeError, AttributeError):
                pass
        self._sync_connections.clear()
        
        def sync_county(_text):
            self._sync_field_to_all("县(林场)", first)
        
        def sync_township(_text):
            self._sync_field_to_all("乡(分场)", first)
            # 乡镇变了，村也要同步
            self._sync_field_to_all("村(站)", first)
        
        # 连接信号
        county_widget = first.inputs_basic.get("县(林场)")
        township_widget = first.inputs_basic.get("乡(分场)")
        if county_widget:
            county_widget.currentTextChanged.connect(sync_county)
            self._sync_connections.append(sync_county)
        if township_widget:
            township_widget.currentTextChanged.connect(sync_township)
            self._sync_connections.append(sync_township)
    
    def _sync_field_to_all(self, field_key, source_subcomp):
        """将源小班的指定字段同步到所有其他小班"""
        source_widget = source_subcomp.inputs_basic.get(field_key)
        if not source_widget:
            return
        source_val = (source_widget.currentText() if hasattr(source_widget, 'currentText') 
                      else source_widget.text() if hasattr(source_widget, 'text')
                      else str(source_widget.value()))
        
        for i, subcomp in enumerate(self.subcomps):
            if i == 0:
                continue  # 跳过源小班
            target_widget = subcomp.inputs_basic.get(field_key)
            if not target_widget:
                continue
            # 阻断信号避免递归触发
            target_widget.blockSignals(True)
            if hasattr(target_widget, 'setCurrentText'):
                idx = target_widget.findText(source_val)
                if idx >= 0:
                    target_widget.setCurrentIndex(idx)
                else:
                    target_widget.setCurrentText(source_val)
            elif hasattr(target_widget, 'setText'):
                target_widget.setText(source_val)
            target_widget.blockSignals(False)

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
