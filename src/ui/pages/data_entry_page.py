# -*- coding: utf-8 -*-
"""数据录入页 - 支持多小班录入"""

import json
import os
from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea,
    QFormLayout, QGroupBox, QPushButton, QHeaderView, QTableWidgetItem,
    QMessageBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import (
    ModernButton, ModernLineEdit, ModernComboBox,
    ModernSpinBox, ModernDoubleSpinBox, DataTable, StepIndicator,
    GhostButton
)
from src.ui.components.subcomp_manager import SubcompManager
from src.ui.styles import C, RADIUS


class DataEntryWidget(QWidget):
    def __init__(self, data_manager, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self.all_subcomps_data = []  # 存储所有小班的完整数据
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 顶部标题栏
        title_bar = QFrame()
        title_bar.setFixedHeight(50)
        title_bar.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border-bottom: 1px solid {C['border']};
            }}
        """)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(24, 0, 24, 0)
        
        title = QLabel("数据录入")
        title.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']};")
        title_layout.addWidget(title)
        
        subtitle = QLabel("支持多小班连续录入，每个小班独立计算")
        subtitle.setFont(QFont("Microsoft YaHei", 10))
        subtitle.setStyleSheet(f"color: {C['text_muted']};")
        title_layout.addWidget(subtitle)
        
        title_layout.addStretch()
        
        # 操作按钮
        self.btn_import_dbf = GhostButton("导入DBF")
        self.btn_import_dbf.setFixedHeight(34)
        self.btn_import_dbf.clicked.connect(self.import_dbf)
        title_layout.addWidget(self.btn_import_dbf)
        
        self.btn_import_excel = GhostButton("导入Excel")
        self.btn_import_excel.setFixedHeight(34)
        self.btn_import_excel.clicked.connect(self.import_excel)
        title_layout.addWidget(self.btn_import_excel)

        self.btn_batch_import = GhostButton("批量导入")
        self.btn_batch_import.setFixedHeight(34)
        self.btn_batch_import.clicked.connect(self.batch_import)
        title_layout.addWidget(self.btn_batch_import)

        self.btn_data_quality = GhostButton("数据质检")
        self.btn_data_quality.setFixedHeight(34)
        self.btn_data_quality.clicked.connect(self.check_data_quality)
        title_layout.addWidget(self.btn_data_quality)
        
        layout.addWidget(title_bar)
        
        # 主内容区
        main_scroll = QScrollArea()
        main_scroll.setWidgetResizable(True)
        main_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        main_content = QWidget()
        main_layout = QVBoxLayout(main_content)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 小班管理器
        self.subcomp_manager = SubcompManager(
            app_config=self.data_manager.app_config if self.data_manager else None
        )
        self.subcomp_manager.save_requested.connect(self.save_session)
        main_layout.addWidget(self.subcomp_manager)
        
        main_scroll.setWidget(main_content)
        layout.addWidget(main_scroll)
        
        # 底部操作栏
        self._build_footer(layout)
    
    def _build_footer(self, parent_layout):
        """构建底部操作栏"""
        footer = QFrame()
        footer.setFixedHeight(60)
        footer.setStyleSheet(f"""
            QFrame {{
                background: {C['card']};
                border-top: 1px solid {C['border_light']};
            }}
        """)
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(36, 10, 36, 10)
        footer_layout.setSpacing(12)
        
        self.btn_clear = GhostButton("清空所有")
        self.btn_save = ModernButton("保存数据", color=C["blue"])
        self.btn_calc = ModernButton("一键精准计算", color=C["accent"])
        
        self.btn_clear.clicked.connect(self.clear_all)
        self.btn_save.clicked.connect(self.save_data)
        self.btn_calc.clicked.connect(self.perform_calculation)
        
        footer_layout.addWidget(self.btn_clear)
        footer_layout.addStretch()
        footer_layout.addWidget(self.btn_save)
        footer_layout.addWidget(self.btn_calc)
        
        parent_layout.addWidget(footer)
    
    def import_dbf(self):
        """从DBF文件导入（支持多小班）"""
        from PyQt6.QtWidgets import QFileDialog
        from src.core.data_manager import DataManager
        
        # 选择伐区小班数据文件
        fqxbsj_path, _ = QFileDialog.getOpenFileName(
            self, "选择伐区小班数据文件 (fqxbsj.dbf)", "", "DBF Files (*.dbf)"
        )
        if not fqxbsj_path:
            return
        
        # 选择伐区样地数据文件
        fqydsj_path, _ = QFileDialog.getOpenFileName(
            self, "选择伐区样地数据文件 (fqydsj.dbf)", "", "DBF Files (*.dbf)"
        )
        if not fqydsj_path:
            return
        
        try:
            dm = DataManager()
            result = dm.load_data_from_dbf(fqxbsj_path, fqydsj_path)
            if result:
                # result 是多小班列表，使用 fill_all_data 一次性填充所有小班
                self.subcomp_manager.fill_all_data(result)
                QMessageBox.information(self, "导入成功", f"成功导入 {len(result)} 个小班数据！")
            else:
                QMessageBox.warning(self, "导入失败", "未能从DBF文件中读取到有效数据。")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导入失败: {e}")
            import traceback
            traceback.print_exc()
    
    def import_excel(self):
        """从Excel文件导入"""
        from PyQt6.QtWidgets import QFileDialog
        from src.core.data_manager import DataManager
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择Excel文件", "", "Excel Files (*.xlsx *.xls)"
        )
        if not file_path:
            return
        try:
            dm = DataManager()
            result = dm.load_data_from_excel(file_path)
            if result:
                # Excel 导入为单个小班，替换现有数据
                self.subcomp_manager.fill_all_data([result])
                QMessageBox.information(self, "导入成功", "Excel数据导入成功！")
            else:
                QMessageBox.warning(self, "导入失败", "未能从Excel文件中读取到有效数据。")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导入失败: {e}")
            import traceback
            traceback.print_exc()

    def batch_import(self):
        """使用独立向导导入多个表格，并将通过预览的数据追加到当前录入区。"""
        from src.ui.dialogs.batch_import_dialog import BatchImportDialog
        dialog = BatchImportDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        imported = dialog.imported_items()
        if not imported:
            return
        existing = self.gather_data_from_ui()

        def key(item):
            basic = item.get("basic_info", {})
            return tuple(str(basic.get(name, "")).strip() for name in ("县(林场)", "乡(分场)", "林班", "小班号"))

        seen = {key(item) for item in existing}
        unique, duplicate_count = [], 0
        for item in imported:
            item_key = key(item)
            if item_key in seen:
                duplicate_count += 1
                continue
            seen.add(item_key)
            unique.append(item)
        if duplicate_count:
            reply = QMessageBox.question(
                self, "发现重复小班",
                f"导入数据中有 {duplicate_count} 个小班与当前录入内容重复。\n选择“是”跳过重复项并继续；选择“否”取消整批导入。",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        if not unique:
            QMessageBox.information(self, "无需导入", "没有可追加的新小班，当前录入内容未改变。")
            return
        self.subcomp_manager.append_all_data(unique)
        QMessageBox.information(self, "导入完成", f"已追加 {len(unique)} 个小班。" + (f"跳过重复项 {duplicate_count} 个。" if duplicate_count else ""))

    def check_data_quality(self):
        """打开只读质检报告，不改写当前录入数据。"""
        from src.ui.dialogs.data_quality_dialog import DataQualityDialog
        DataQualityDialog(self.gather_data_from_ui(), self).exec()
    
    def gather_data_from_ui(self):
        """收集所有小班数据"""
        all_data = self.subcomp_manager.get_all_data()
        return all_data
    
    def save_data(self):
        """保存数据"""
        all_data = self.gather_data_from_ui()
        if not all_data:
            QMessageBox.warning(self, "提示", "请先录入数据！")
            return
        
        self.all_subcomps_data = all_data
        QMessageBox.information(self, "成功", f"已保存 {len(all_data)} 个小班的数据！")

    # ─────────── 本地会话（重启后恢复） ───────────

    def _session_path(self):
        """当前录入数据的本地会话文件（放在 session 子目录，避免被历史记录列表读取）"""
        app_config = getattr(self.data_manager, "app_config", None)
        if app_config is not None:
            base_dir = app_config.resolve_data_dir()
        else:
            from src.core.app_config import _default_base_dir
            base_dir = os.path.join(_default_base_dir(), "data")
        return os.path.join(base_dir, "session", "current.json")

    def save_session(self):
        """保存当前录入数据到本地，下次启动自动恢复（不写入历史记录）"""
        all_data = self.gather_data_from_ui()
        if not all_data:
            QMessageBox.warning(self, "提示", "当前没有可保存的数据。")
            return

        payload = {
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "all_subcomps_data": all_data,
        }
        path = self._session_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except OSError as e:
            QMessageBox.warning(self, "保存失败", f"无法写入本地数据文件：\n{path}\n\n{e}")
            return

        self.all_subcomps_data = all_data
        QMessageBox.information(
            self, "已保存",
            f"已保存 {len(all_data)} 个小班的数据。\n下次启动程序会自动恢复到数据录入页。"
        )

    def restore_session(self):
        """启动时恢复上次保存的录入数据，返回 (是否恢复, 保存时间, 小班数)"""
        path = self._session_path()
        if not os.path.exists(path):
            return False, "", 0

        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except (OSError, ValueError):
            return False, "", 0

        all_data = payload.get("all_subcomps_data") if isinstance(payload, dict) else None
        if not isinstance(all_data, list) or not all_data:
            return False, "", 0

        self.fill_data(all_data)
        self.all_subcomps_data = all_data
        return True, str(payload.get("saved_at", "")), len(all_data)
    
    def perform_calculation(self):
        """执行计算"""
        all_data = self.gather_data_from_ui()
        print(f"[DEBUG] data_entry.perform_calculation: gather_data_from_ui 返回 {len(all_data)} 个小班")
        if not all_data:
            QMessageBox.warning(self, "提示", "请先录入数据！")
            return
        
        # 通知主窗口进行计算
        from PyQt6.QtWidgets import QApplication
        main_win = QApplication.instance().activeWindow()
        if main_win and hasattr(main_win, 'on_calculation_requested'):
            main_win.on_calculation_requested(all_data)
        else:
            print(f"[DEBUG] data_entry.perform_calculation: 找不到 main_win 或 on_calculation_requested!")
    
    def clear_all(self):
        """清空所有数据"""
        reply = QMessageBox.question(
            self, "确认清空",
            "确定要清空所有数据吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.subcomp_manager.clear_all()
    
    def fill_data(self, all_subcomps_data):
        """填充多小班数据（兼容单数据和多数据）"""
        if isinstance(all_subcomps_data, dict):
            # 单个数据，包装成列表
            all_subcomps_data = [all_subcomps_data]
        elif not isinstance(all_subcomps_data, list):
            all_subcomps_data = []
        self.subcomp_manager.fill_all_data(all_subcomps_data)
    
    def get_subcomp_count(self):
        """获取小班数量"""
        return len(self.subcomp_manager.subcomps)
