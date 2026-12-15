# -*- coding: utf-8 -*-
"""设置模块分组面板"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFormLayout,
    QFrame, QMessageBox, QGridLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QDoubleSpinBox, QScrollArea
)
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import (
    ModernButton, ModernLineEdit, ModernComboBox, ModernDoubleSpinBox, GhostButton
)
from src.ui.styles import C, RADIUS
from src.core.updater import APP_VERSION


def _panel_card(parent=None):
    card = QFrame(parent)
    card.setStyleSheet(f"""
        QFrame {{
            background: {C['card']};
            border: 1px solid {C['border_light']};
            border-radius: {RADIUS['card']}px;
        }}
    """)
    return card


def _panel_title(text):
    label = QLabel(text)
    label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
    label.setStyleSheet(f"color: {C['primary']};")
    return label


class GeneralSettingsPanel(QWidget):
    def __init__(self, app_config, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self._build_ui()
        self.load_values()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        card = _panel_card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(14)
        card_layout.addWidget(_panel_title("报表签名信息"))

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.inputs = {
            "county": ModernLineEdit(),
            "township": ModernLineEdit(),
            "village": ModernLineEdit(),
            "surveyor": ModernLineEdit(),
            "statistician": ModernLineEdit(),
        }
        labels = {
            "county": "县/林场",
            "township": "乡/分场",
            "village": "村/站",
            "surveyor": "默认调查员",
            "statistician": "默认统计员",
        }
        for key, label in labels.items():
            form.addRow(f"<b>{label}</b>", self.inputs[key])
        card_layout.addLayout(form)
        layout.addWidget(card)

        defaults_card = _panel_card()
        defaults_layout = QVBoxLayout(defaults_card)
        defaults_layout.setContentsMargins(24, 20, 24, 20)
        defaults_layout.setSpacing(14)
        defaults_layout.addWidget(_panel_title("录入默认值"))

        grid = QGridLayout()
        grid.setSpacing(12)
        self.default_inputs = {
            "default_species": ModernComboBox(),
            "default_forest_type": ModernComboBox(),
            "default_origin": ModernComboBox(),
            "default_cut_type": ModernComboBox(),
            "default_plot_area": ModernDoubleSpinBox(),
            "default_subcomp_area": ModernDoubleSpinBox(),
            "default_update_level": ModernComboBox(),
            "default_update_method": ModernComboBox(),
        }
        self.default_inputs["default_species"].addItems(["杉木", "松木", "桉树", "软阔"])
        self.default_inputs["default_forest_type"].addItems(["一般用材林", "生态公益林", "经济林", "薪炭林", "特用林"])
        self.default_inputs["default_origin"].addItems(["人工", "天然", "飞播"])
        self.default_inputs["default_cut_type"].addItems(["皆伐", "主伐", "抚育"])
        self.default_inputs["default_update_level"].addItems(["良", "合格", "不合格"])
        self.default_inputs["default_update_method"].addItems(["人工", "天然", "人工促进天然"])
        self.default_inputs["default_plot_area"].setRange(1, 10000)
        self.default_inputs["default_plot_area"].setSuffix(" m²")
        self.default_inputs["default_subcomp_area"].setRange(0.1, 1000)
        self.default_inputs["default_subcomp_area"].setSuffix(" 公顷")

        default_labels = {
            "default_species": "默认优势树种",
            "default_forest_type": "默认林种",
            "default_origin": "默认起源",
            "default_cut_type": "默认采伐类型",
            "default_plot_area": "默认样地面积",
            "default_subcomp_area": "默认小班面积",
            "default_update_level": "默认更新等级",
            "default_update_method": "默认更新方式",
        }
        for idx, (key, label) in enumerate(default_labels.items()):
            grid.addWidget(QLabel(label), idx // 2, (idx % 2) * 2)
            grid.addWidget(self.default_inputs[key], idx // 2, (idx % 2) * 2 + 1)
        defaults_layout.addLayout(grid)

        btn_row = QHBoxLayout()
        self.btn_save = ModernButton("保存常规设置", color=C["primary"])
        self.btn_restore = ModernButton("恢复默认", color=C["blue"])
        self.btn_save.clicked.connect(self.save_values)
        self.btn_restore.clicked.connect(self.restore_defaults)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_restore)
        btn_row.addStretch()
        defaults_layout.addLayout(btn_row)

        layout.addWidget(defaults_card)
        layout.addStretch()

    def load_values(self):
        general = self.app_config.get_general()
        for key, widget in self.inputs.items():
            widget.setText(str(general.get(key, "")))
        for key, widget in self.default_inputs.items():
            value = general.get(key, "")
            if isinstance(widget, ModernComboBox):
                index = widget.findText(str(value))
                if index >= 0:
                    widget.setCurrentIndex(index)
                else:
                    widget.setCurrentText(str(value))
            else:
                widget.setValue(float(value))

    def collect_values(self):
        values = {}
        for key, widget in self.inputs.items():
            values[key] = widget.text().strip()
        for key, widget in self.default_inputs.items():
            if isinstance(widget, ModernComboBox):
                values[key] = widget.currentText().strip()
            else:
                values[key] = widget.value()
        return values

    def save_values(self):
        ok, errors = self.app_config.set_general(self.collect_values())
        if not ok:
            QMessageBox.warning(self, "校验失败", "\n".join(errors))
            return
        if not self.app_config.save():
            QMessageBox.critical(self, "保存失败", "无法写入配置文件")
            return
        QMessageBox.information(self, "保存成功", "常规设置已保存")

    def restore_defaults(self):
        defaults = self.app_config.default_settings()["general"]
        ok, errors = self.app_config.set_general(defaults)
        if not ok:
            QMessageBox.warning(self, "校验失败", "\n".join(errors))
            return
        self.app_config.save()
        self.load_values()
        QMessageBox.information(self, "恢复成功", "常规设置已恢复默认")


class FormulaSettingsPanel(QWidget):
    def __init__(self, app_config, calculator, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.calculator = calculator
        self._species_cards = {}
        self._build_ui()
        self.load_values()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # 创建滚动区域，支持鼠标滚轮上下滚动
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        # 创建内容 widget
        scroll_content = QWidget()
        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(16)

        for species in ['杉木', '松木', '桉树', '软阔']:
            card = _panel_card()
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(20, 16, 20, 16)
            card_layout.setSpacing(10)
            card_layout.addWidget(_panel_title(f'{species}材积参数'))

            params = {}
            row = QHBoxLayout()
            for key in ['a', 'b', 'c']:
                spin = QDoubleSpinBox()
                spin.setDecimals(10)
                spin.setRange(0.0000000001, 1000)
                spin.setMinimumWidth(150)
                row.addWidget(QLabel(f'{key} ='))
                row.addWidget(spin)
                params[key] = spin
            row.addStretch()
            card_layout.addLayout(row)

            card_layout.addWidget(QLabel('总出材率（占蓄积量，%）'))
            output_table = QTableWidget()
            output_table.setColumnCount(2)
            output_table.setHorizontalHeaderLabels(['径阶', '比例'])
            output_table.horizontalHeader().setStretchLastSection(True)
            output_table.setMinimumHeight(120)
            card_layout.addWidget(output_table)

            output_btn_row = QHBoxLayout()
            btn_add_output = ModernButton('添加径阶行', color=C['blue'])
            btn_add_output.setFixedHeight(30)
            btn_add_output.clicked.connect(lambda _=False, t=output_table: self._add_rate_row(t))
            output_btn_row.addWidget(btn_add_output)
            btn_del_output = GhostButton('删除选中行')
            btn_del_output.setFixedHeight(30)
            btn_del_output.clicked.connect(lambda _=False, t=output_table: self._del_rate_row(t))
            output_btn_row.addWidget(btn_del_output)
            output_btn_row.addStretch()
            card_layout.addLayout(output_btn_row)

            card_layout.addWidget(QLabel('规格材率（占蓄积量，%）'))
            spec_table = QTableWidget()
            spec_table.setColumnCount(2)
            spec_table.setHorizontalHeaderLabels(['径阶', '比例'])
            spec_table.horizontalHeader().setStretchLastSection(True)
            spec_table.setMinimumHeight(120)
            card_layout.addWidget(spec_table)
            card_layout.addWidget(QLabel('小材率按“总出材率－规格材率”计算；两项比例均以该径阶蓄积量为基数。'))

            spec_btn_row = QHBoxLayout()
            btn_add_spec = ModernButton('添加径阶行', color=C['blue'])
            btn_add_spec.setFixedHeight(30)
            btn_add_spec.clicked.connect(lambda _=False, t=spec_table: self._add_rate_row(t))
            spec_btn_row.addWidget(btn_add_spec)
            btn_del_spec = GhostButton('删除选中行')
            btn_del_spec.setFixedHeight(30)
            btn_del_spec.clicked.connect(lambda _=False, t=spec_table: self._del_rate_row(t))
            spec_btn_row.addWidget(btn_del_spec)
            spec_btn_row.addStretch()
            card_layout.addLayout(spec_btn_row)

            self._species_cards[species] = {
                'params': params,
                'output_table': output_table,
                'spec_table': spec_table,
                'card': card,
            }
            content_layout.addWidget(card)

        btn_row = QHBoxLayout()
        self.btn_save = ModernButton('保存计算参数', color=C['primary'])
        self.btn_restore = ModernButton('恢复全部默认', color=C['blue'])
        self.btn_save.clicked.connect(self.save_values)
        self.btn_restore.clicked.connect(self.restore_defaults)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_restore)
        btn_row.addStretch()
        content_layout.addLayout(btn_row)

        scroll.setWidget(scroll_content)
        layout.addWidget(scroll, 1)

    def load_values(self):
        formulas = self.app_config.get_formulas()
        for species, data in formulas.items():
            card = self._species_cards.get(species)
            if not card:
                continue
            for key, spin in card["params"].items():
                spin.setValue(float(data.get(key, 0)))
            self._fill_rate_table(card["output_table"], data.get("output_rates", {}))
            self._fill_rate_table(card["spec_table"], data.get("spec_rates", {}))

    def _fill_rate_table(self, table, rates):
        table.setRowCount(0)
        for diameter in sorted(rates.keys(), key=_rate_sort_key):
            row = table.rowCount()
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(str(diameter)))
            table.setItem(row, 1, QTableWidgetItem(str(rates[diameter])))

    def collect_values(self):
        config = self.app_config.get_formulas()
        for species, card in self._species_cards.items():
            item = config.setdefault(species, {})
            item["type"] = "binary"
            for key, spin in card["params"].items():
                item[key] = spin.value()
            item["output_rates"] = self._collect_rate_table(card["output_table"])
            item["spec_rates"] = self._collect_rate_table(card["spec_table"])
        return config

    def _collect_rate_table(self, table):
        rates = {}
        for row in range(table.rowCount()):
            diameter_item = table.item(row, 0)
            rate_item = table.item(row, 1)
            if diameter_item and diameter_item.text().strip():
                rates[diameter_item.text().strip()] = float(rate_item.text() or 0)
        return rates

    def _add_rate_row(self, table):
        """在当前径阶表中追加一行"""
        row = table.rowCount()
        table.insertRow(row)
        table.setItem(row, 0, QTableWidgetItem(""))
        table.setItem(row, 1, QTableWidgetItem(""))
        table.scrollToBottom()

    def _del_rate_row(self, table):
        """删除当前表格中选中的行"""
        rows = sorted(set(index.row() for index in table.selectedIndexes()), reverse=True)
        for row in rows:
            table.removeRow(row)

    def save_values(self):
        try:
            config = self.collect_values()
        except (ValueError, AttributeError):
            QMessageBox.warning(self, "校验失败", "比例必须为数字")
            return
        if not self.app_config.save_formulas(config):
            QMessageBox.warning(self, "校验失败", "计算参数格式不正确")
            return
        self.calculator.reload_formulas()
        QMessageBox.information(self, "保存成功", "计算参数已保存并立即生效")

    def restore_defaults(self):
        self.app_config.restore_default_formulas()
        self.calculator.reload_formulas()
        self.load_values()
        QMessageBox.information(self, "恢复成功", "计算参数已恢复默认")


def _rate_sort_key(value):
    try:
        return (0, int(value))
    except (TypeError, ValueError):
        return (1, value)



class PathSettingsPanel(QWidget):
    def __init__(self, app_config, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self._build_ui()
        self.load_values()

    def _build_ui(self):
        from PyQt6.QtWidgets import QFileDialog
        self._file_dialog = QFileDialog

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        card = _panel_card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(14)
        card_layout.addWidget(_panel_title("数据、缓存与图层目录"))
        path_hint = QLabel("系统缓存目录保存图层恢复清单，图层目录保存 GeoPackage 副本；更改图层目录只影响之后添加的图层。")
        path_hint.setWordWrap(True)
        path_hint.setStyleSheet(f"font-size:11px;color:{C['text_muted']};")
        card_layout.addWidget(path_hint)

        self.path_inputs = {
            "data_dir": ModernLineEdit(),
            "report_dir": ModernLineEdit(),
            "cache_dir": ModernLineEdit(),
            "map_layer_dir": ModernLineEdit(),
        }
        path_labels = {
            "data_dir": "历史数据目录",
            "report_dir": "报表输出目录",
            "cache_dir": "系统缓存目录",
            "map_layer_dir": "地图图层保存目录",
        }
        for key, label in path_labels.items():
            row = QHBoxLayout()
            row.addWidget(QLabel(f"<b>{label}</b>"))
            row.addWidget(self.path_inputs[key], 1)
            choose = ModernButton("选择目录", color=C["blue"])
            choose.setFixedHeight(34)
            choose.clicked.connect(lambda _=False, k=key: self._choose_path(k))
            row.addWidget(choose)
            card_layout.addLayout(row)

        template_row = QHBoxLayout()
        template_row.addWidget(QLabel("<b>模板目录</b>"))
        self.lbl_template = QLabel(self.app_config.resolve_template_dir() or "由模板管理页维护")
        self.lbl_template.setStyleSheet(f"color: {C['text_secondary']};")
        self.lbl_template.setWordWrap(True)
        template_row.addWidget(self.lbl_template, 1)
        btn_template = ModernButton("前往模板管理", color=C["teal"])
        btn_template.setFixedHeight(34)
        btn_template.clicked.connect(self._open_template_page)
        template_row.addWidget(btn_template)
        card_layout.addLayout(template_row)

        btn_row = QHBoxLayout()
        self.btn_save = ModernButton("保存路径设置", color=C["primary"])
        self.btn_save.clicked.connect(self.save_values)
        btn_row.addWidget(self.btn_save)
        btn_row.addStretch()
        card_layout.addLayout(btn_row)

        layout.addWidget(card)
        layout.addStretch()

    def load_values(self):
        paths = self.app_config.get_paths()
        self.path_inputs["data_dir"].setText(str(paths.get("data_dir", "data")))
        self.path_inputs["report_dir"].setText(str(paths.get("report_dir", "dist/reports")))
        self.path_inputs["cache_dir"].setText(str(paths.get("cache_dir", "cache")))
        self.path_inputs["map_layer_dir"].setText(str(paths.get("map_layer_dir", "data/map_layers")))
        self.lbl_template.setText(self.app_config.resolve_template_dir() or "由模板管理页维护")

    def _choose_path(self, key):
        current = self.app_config.resolve_path(self.path_inputs[key].text())
        selected = self._file_dialog.getExistingDirectory(self, "选择目录", current or self.app_config.base_dir)
        if selected:
            self.path_inputs[key].setText(selected)

    def _open_template_page(self):
        from src.ui.pages.settings_page import SettingsWidget
        widget = self.parent()
        while widget is not None and not isinstance(widget, SettingsWidget):
            widget = widget.parent()
        if widget is not None:
            widget.open_template_page.emit()

    def save_values(self):
        values = {
            "data_dir": self.path_inputs["data_dir"].text().strip(),
            "report_dir": self.path_inputs["report_dir"].text().strip(),
            "cache_dir": self.path_inputs["cache_dir"].text().strip(),
            "map_layer_dir": self.path_inputs["map_layer_dir"].text().strip(),
            "template_dir": self.app_config.get_paths().get("template_dir", ""),
        }
        ok, errors = self.app_config.set_paths(values)
        if not ok:
            QMessageBox.warning(self, "校验失败", "\n".join(errors))
            return
        if not self.app_config.save():
            QMessageBox.critical(self, "保存失败", "无法写入配置文件")
            return
        self.load_values()
        QMessageBox.information(self, "保存成功", "路径设置已保存并同步到当前程序")



class MaintenanceSettingsPanel(QWidget):
    def __init__(self, app_config, data_manager, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.data_manager = data_manager
        self._build_ui()

    def _build_ui(self):
        from PyQt6.QtWidgets import QFileDialog
        self._file_dialog = QFileDialog

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        card = _panel_card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(12)
        card_layout.addWidget(_panel_title("数据维护"))

        self.btn_backup = ModernButton("立即备份历史数据", color=C["primary"])
        self.btn_restore = ModernButton("从备份恢复", color=C["blue"])
        self.btn_clear = ModernButton("清理全部历史", color=C["error"])
        self.btn_recreate = ModernButton("重新生成默认模板", color=C["teal"])
        self.btn_restore_settings = ModernButton("恢复全部默认设置", color=C["warning"])

        self.btn_backup.clicked.connect(self._backup)
        self.btn_restore.clicked.connect(self._restore)
        self.btn_clear.clicked.connect(self._clear_history)
        self.btn_recreate.clicked.connect(self._recreate_templates)
        self.btn_restore_settings.clicked.connect(self._restore_settings)

        for button in [self.btn_backup, self.btn_restore, self.btn_clear,
                       self.btn_recreate, self.btn_restore_settings]:
            card_layout.addWidget(button)

        about = QLabel(
            f"伐区调查管理系统 V{APP_VERSION}\n"
            "本地存储 · 离线运行 · 标准报表导出"
        )
        about.setStyleSheet(f"color: {C['text_muted']};")
        about.setWordWrap(True)
        card_layout.addWidget(about)

        layout.addWidget(card)
        layout.addStretch()

    def _backup(self):
        path, _ = self._file_dialog.getSaveFileName(
            self, "选择备份保存路径", "Forestry_Backup.zip", "Zip Files (*.zip)"
        )
        if not path:
            return
        if self.app_config.backup_history_to_zip(path):
            QMessageBox.information(self, "备份成功", f"备份已保存至:\n{path}")
        else:
            QMessageBox.critical(self, "备份失败", "无法写入备份文件")

    def _restore(self):
        path, _ = self._file_dialog.getOpenFileName(
            self, "选择备份文件", "", "Zip Files (*.zip)"
        )
        if not path:
            return
        reply = QMessageBox.question(
            self, "确认恢复",
            "恢复备份会覆盖当前历史数据目录中的同名 JSON 文件，是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if self.app_config.restore_history_from_zip(path):
            QMessageBox.information(self, "恢复成功", "历史数据已恢复")
        else:
            QMessageBox.critical(self, "恢复失败", "备份文件无效或包含不安全路径")

    def _clear_history(self):
        reply = QMessageBox.question(
            self, "确认清理",
            "确定要删除历史数据目录中的所有 JSON 记录吗？此操作不可恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        count = self.app_config.clear_history()
        QMessageBox.information(self, "清理完成", f"已删除 {count} 条历史记录")

    def _recreate_templates(self):
        self.data_manager.create_default_templates()
        QMessageBox.information(self, "模板已生成", "缺失的默认 Excel 模板已补全")

    def _restore_settings(self):
        reply = QMessageBox.question(
            self, "确认恢复默认",
            "将恢复常规设置、路径和公式参数，但不会删除历史数据，是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.app_config.restore_default_settings()
        self.app_config.restore_default_formulas()
        QMessageBox.information(self, "恢复完成", "设置已恢复默认")
