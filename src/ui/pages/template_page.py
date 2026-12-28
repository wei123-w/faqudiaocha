# -*- coding: utf-8 -*-
"""模板管理页 — 支持多路径列表、本地文件夹追加、持久化"""

import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QFileDialog, QMessageBox, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import ModernButton, GhostButton, DangerButton
from src.ui.components.toast import show_toast
from src.ui.styles import C, RADIUS


def _lighten(hex_color, ratio=0.9):
    from PyQt6.QtGui import QColor
    c = QColor(hex_color)
    r = min(255, int(c.red() + (255 - c.red()) * (1 - ratio)))
    g = min(255, int(c.green() + (255 - c.green()) * (1 - ratio)))
    b = min(255, int(c.blue() + (255 - c.blue()) * (1 - ratio)))
    return f"#{r:02X}{g:02X}{b:02X}"


class TemplateMgmtWidget(QWidget):
    def __init__(self, data_manager, app_config=None, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self.app_config = app_config
        self._template_dirs = []  # 所有已添加的模板目录路径列表
        self._load_dirs()
        self._setup_ui()
        self.refresh_templates()

    # ─────────── 持久化 ───────────

    def _config_path(self):
        """模板目录配置文件：与 app_settings.json 同目录（源码 / 打包运行都能持久化）"""
        if self.app_config is not None:
            return self.app_config.template_dirs_path
        from src.core.app_config import _default_base_dir
        return os.path.join(_default_base_dir(), "config", "template_dirs.json")

    def _legacy_config_path(self):
        """早期版本误写到 src/config 下的文件，用于一次性迁移"""
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return os.path.join(project_root, "config", "template_dirs.json")

    def _load_dirs(self):
        """从配置文件加载已保存的模板目录列表"""
        import json
        path = self._config_path()
        loaded = None
        for candidate in (path, self._legacy_config_path()):
            if not os.path.exists(candidate):
                continue
            try:
                with open(candidate, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list) and data:
                    loaded = data
                    break
            except (OSError, ValueError):
                continue

        if loaded:
            # 保留全部记录，目录暂时不存在也不删除（避免外接盘未挂载时丢失）
            self._template_dirs = [str(d) for d in loaded if isinstance(d, str)]
            if not os.path.exists(path):
                self._save_dirs()

        if not self._template_dirs:
            # 默认目录
            default = r"D:\Visual\项目\小鱼伐区调查计算系统\标准地"
            if os.path.isdir(default):
                self._template_dirs = [default]

    def _save_dirs(self):
        """保存模板目录列表到配置文件"""
        import json
        path = self._config_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self._template_dirs, f, indent=2, ensure_ascii=False)
            return True
        except OSError as e:
            QMessageBox.warning(self, "保存失败", f"模板目录无法写入配置文件：\n{path}\n\n{e}")
            return False

    # ─────────── UI ───────────

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 24)
        layout.setSpacing(16)

        title = QLabel("模板管理")
        title.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(title)

        sub = QLabel("选择包含 DBF 数据的调查文件夹，系统将自动解析并导入")
        sub.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Light))
        sub.setStyleSheet(f"color: {C['text_muted']};")
        layout.addWidget(sub)

        list_label = QLabel("已添加的调查文件夹")
        list_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.DemiBold))
        list_label.setStyleSheet(f"color: {C['text_secondary']}; margin-top: 8px;")
        layout.addWidget(list_label)

        self.external_list = QListWidget()
        self.external_list.setStyleSheet(f"""
            QListWidget {{
                background: {C['surface']};
                border: 1px solid {C['border']};
                border-radius: {RADIUS['panel']}px;
                font-size: 12px;
                padding: 4px;
            }}
            QListWidget::item {{
                padding: 10px 12px;
                border-radius: 4px;
                margin: 2px 0;
            }}
            QListWidget::item:selected {{
                background: {C['primary_bg']};
                color: {C['primary']};
            }}
            QListWidget::item:hover {{
                background: rgba(27,94,32,0.06);
            }}
        """)
        layout.addWidget(self.external_list)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.btn_add = ModernButton("从本地选择文件夹", color=C["primary"])
        self.btn_add.clicked.connect(self.add_local_directory)

        self.btn_open = GhostButton("打开选中模板")
        self.btn_open.clicked.connect(self.open_template)

        self.btn_open_folder = GhostButton("打开所在文件夹")
        self.btn_open_folder.setToolTip("在资源管理器中打开选中模板所在的文件夹位置")
        self.btn_open_folder.clicked.connect(self.open_selected_folder)

        self.btn_remove = DangerButton("移除选中")
        self.btn_remove.clicked.connect(self.remove_directory)

        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_open)
        btn_row.addWidget(self.btn_open_folder)
        btn_row.addWidget(self.btn_remove)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        info_card = QFrame()
        info_card.setStyleSheet(f"""
            QFrame {{
                background: {C['primary_bg']};
                border: 1px solid {_lighten(C['primary'], 0.8)};
                border-radius: {RADIUS['panel']}px;
            }}
        """)
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(16, 16, 16, 16)
        info_layout.setSpacing(8)

        info_title = QLabel("\U0001f4a1 使用说明")
        info_title.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        info_title.setStyleSheet(f"color: {C['primary']};")
        info_layout.addWidget(info_title)

        info_text = (
            "1. 选择一个包含 fqxbsj.dbf 和 fqydsj.dbf 的文件夹<br/>"
            "2. 系统会自动解析伐区小班数据和检尺数据<br/>"
            "3. 导入后可直接在数据录入页查看和编辑<br/>"
            "4. 支持杉木、松木、桉树等多种树种模板<br/>"
            "5. 可添加多个文件夹，方便管理不同乡镇的调查数据"
        )
        info_lbl = QLabel(info_text)
        info_lbl.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Normal))
        info_lbl.setStyleSheet(f"color: {C['text_secondary']};")
        info_lbl.setWordWrap(True)
        info_layout.addWidget(info_lbl)

        layout.addWidget(info_card)
        layout.addStretch()

    # ─────────── 核心逻辑 ───────────

    def refresh_templates(self):
        """刷新列表：遍历所有已添加的目录，显示包含 DBF 的子文件夹"""
        self.external_list.clear()

        # 先按目录分组，显示每个目录下的有效子文件夹
        for dir_path in self._template_dirs:
            if not os.path.isdir(dir_path):
                continue

            # 目录本身有 DBF → 直接显示
            has_dbf = os.path.exists(os.path.join(dir_path, "fqxbsj.dbf"))
            if has_dbf:
                item = QListWidgetItem(f"\U0001f4c1 {os.path.basename(dir_path)}")
                item.setData(Qt.ItemDataRole.UserRole, dir_path)
                item.setData(Qt.ItemDataRole.UserRole + 1, dir_path)  # 实际路径
                item.setToolTip(dir_path)
                self.external_list.addItem(item)

            # 子目录扫描
            try:
                for entry in os.scandir(dir_path):
                    if entry.is_dir() and os.path.exists(os.path.join(entry.path, "fqxbsj.dbf")):
                        # 避免重复（如果父目录本身已显示）
                        if entry.path == dir_path:
                            continue
                        item = QListWidgetItem(f"\U0001f4c1 {os.path.basename(dir_path)} / {entry.name}")
                        item.setData(Qt.ItemDataRole.UserRole, entry.path)
                        item.setToolTip(entry.path)
                        self.external_list.addItem(item)
            except PermissionError:
                continue

        if self.external_list.count() == 0:
            item = QListWidgetItem("（暂无模板，请从本地选择调查文件夹）")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            item.setForeground(Qt.GlobalColor.gray)
            self.external_list.addItem(item)

    def add_local_directory(self):
        """从本地选择文件夹并追加到模板列表"""
        dir_path = QFileDialog.getExistingDirectory(self, "选择包含伐区 DBF 数据的文件夹")
        if not dir_path:
            return

        # 检查是否包含 DBF
        has_fqxbsj = os.path.exists(os.path.join(dir_path, "fqxbsj.dbf"))
        has_fqydsj = os.path.exists(os.path.join(dir_path, "fqydsj.dbf"))

        if not has_fqxbsj:
            reply = QMessageBox.question(
                self, "提示",
                "所选文件夹中未找到 fqxbsj.dbf，可能不是有效的调查文件夹。\n\n是否仍然添加？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                return

        # 避免重复添加
        if dir_path in self._template_dirs:
            QMessageBox.information(self, "提示", "该文件夹已在列表中。")
            return

        self._template_dirs.append(dir_path)
        if self._save_dirs():
            self.refresh_templates()
            show_toast(self, f"模板文件夹已添加到列表并保存：{dir_path}")

    def remove_directory(self):
        """从列表中移除选中的模板目录"""
        item = self.external_list.currentItem()
        if not item:
            return
        if not item.flags() & Qt.ItemFlag.ItemIsSelectable:
            return

        dir_path = item.data(Qt.ItemDataRole.UserRole)
        if not dir_path:
            return

        # 找到对应的顶层目录
        parent_dir = item.data(Qt.ItemDataRole.UserRole + 1) or dir_path
        if parent_dir in self._template_dirs:
            reply = QMessageBox.question(
                self, "确认移除",
                f"确定要从列表中移除\n{os.path.basename(parent_dir)}\n吗？\n\n（不会删除实际文件）",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self._template_dirs.remove(parent_dir)
                self._save_dirs()
                self.refresh_templates()

    def open_selected_folder(self):
        """在资源管理器中打开选中模板所在的文件夹"""
        item = self.external_list.currentItem()
        if not item:
            QMessageBox.information(self, "提示", "请先选择一个模板文件夹。")
            return
        if not item.flags() & Qt.ItemFlag.ItemIsSelectable:
            return

        dir_path = item.data(Qt.ItemDataRole.UserRole)
        if not dir_path:
            return
        if not os.path.isdir(dir_path):
            QMessageBox.warning(self, "文件夹不存在", f"该文件夹已不存在：\n{dir_path}")
            return

        try:
            os.startfile(dir_path)
        except OSError as e:
            QMessageBox.warning(self, "无法打开", f"无法打开文件夹：\n{dir_path}\n\n{e}")

    def open_template(self):
        """打开选中的模板并加载数据"""
        item = self.external_list.currentItem()
        if not item:
            QMessageBox.information(self, "提示", "请先选择一个模板文件夹。")
            return
        if not item.flags() & Qt.ItemFlag.ItemIsSelectable:
            return

        dir_path = item.data(Qt.ItemDataRole.UserRole)
        if not dir_path:
            return

        self.load_folder_as_template(dir_path)

    def load_folder_as_template(self, dir_path):
        """从指定文件夹加载 DBF 数据"""
        fqxbsj = os.path.join(dir_path, "fqxbsj.dbf")
        fqydsj = os.path.join(dir_path, "fqydsj.dbf")

        if not os.path.exists(fqxbsj) or not os.path.exists(fqydsj):
            QMessageBox.warning(self, "错误", "所选文件夹中未找到配套的 fqxbsj.dbf 和 fqydsj.dbf")
            return

        data = self.data_manager.load_data_from_dbf(fqxbsj, fqydsj)
        if data:
            main_win = self.window()
            main_win.apply_history_item({'all_subcomps_data': data, 'results': [], 'summary': {}})
            # 记录模板来源，保存数据时把增删改同步回该文件夹的 DBF
            main_win.current_template_dir = dir_path
            main_win.nav_bar.setCurrentRow(3)  # 跳转到「数据录入」
            show_toast(main_win, f"已成功加载 {len(data)} 个小班的数据")
        else:
            QMessageBox.warning(self, "错误", "数据解析失败，请检查 DBF 文件格式。")
