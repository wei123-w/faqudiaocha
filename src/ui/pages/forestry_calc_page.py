# -*- coding: utf-8 -*-
"""林地树木与车辆木材计算工作台。"""

import csv
import io
import json
import math
import os
import re
from datetime import datetime

from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, QDoubleSpinBox,
    QFileDialog, QMessageBox, QDialog, QFormLayout, QDialogButtonBox,
    QAbstractItemView, QScrollArea, QLineEdit, QDateEdit
)

from src.core.forestry_calculations import (
    area_to_square_meters, calculate_stand, diameter_count_volume, net_weight_tons, tree_volume, truck_space_volume
)
from src.ui.styles import C
from src.ui.components.modern_widgets import ModernButton, GhostButton, StatCard


TREE_FIELDS = ["树种", "胸径(cm)", "树高(m)"]
LOG_FIELDS = ["径阶直径(cm)", "根数", "类别"]


def _card(title, subtitle=""):
    frame = QFrame()
    frame.setObjectName("forestryCard")
    frame.setStyleSheet(f"QFrame#forestryCard{{background:{C['card']};border:1px solid {C['border']};border-radius:14px;}}")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(10)
    heading = QLabel(title)
    heading.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
    heading.setStyleSheet(f"color:{C['primary']};")
    layout.addWidget(heading)
    if subtitle:
        note = QLabel(subtitle)
        note.setWordWrap(True)
        note.setStyleSheet(f"color:{C['text_secondary']};font-size:11px;")
        layout.addWidget(note)
    return frame, layout


def _number_input(maximum=100000000, decimals=2, minimum=0):
    field = QDoubleSpinBox()
    field.setRange(minimum, maximum)
    field.setDecimals(decimals)
    field.setMinimumHeight(36)
    field.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
    field.setStyleSheet(f"QDoubleSpinBox{{background:{C['surface']};border:1px solid {C['border']};border-radius:7px;padding:5px 9px;color:{C['text_primary']};}} QDoubleSpinBox:focus{{border:2px solid {C['primary_light']};}}")
    return field


def _setup_data_table(table, headers):
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    table.setAlternatingRowColors(True)
    table.setStyleSheet(f"QTableWidget{{background:{C['surface']};border:1px solid {C['border']};border-radius:9px;gridline-color:{C['border_light']};alternate-background-color:{C['table_alt']};}} QHeaderView::section{{background:{C['table_header_bg']};color:{C['primary']};padding:8px;border:0;border-bottom:1px solid {C['border']};font-weight:600;}}")


def _cell(table, row, col, value):
    table.setItem(row, col, QTableWidgetItem(str(value)))


def _read_table_file(path):
    suffix = os.path.splitext(path)[1].lower()
    if suffix in (".xlsx", ".xls"):
        import pandas as pd
        frame = pd.read_excel(path, dtype=object)
        headers = [str(x).strip() for x in frame.columns]
        rows = [["" if v is None else str(v) for v in row] for row in frame.fillna("").values.tolist()]
        return headers, rows
    raw = open(path, "rb").read()
    content = None
    for encoding in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            content = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if content is None:
        raise ValueError("无法识别文本编码，请另存为 UTF-8 或 ANSI 编码后再导入。")
    sample = content[:4096]
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = None
    if delimiter:
        rows = list(csv.reader(io.StringIO(content), delimiter=delimiter))
    else:
        rows = [re.split(r"\s+", line.strip()) for line in content.splitlines() if line.strip()]
    if not rows:
        raise ValueError("文件中没有可导入的数据。")
    headers, records = rows[0], rows[1:]
    if not any(str(h).strip() for h in headers):
        headers = [f"列{i + 1}" for i in range(max(map(len, rows)))]
        records = rows
    return [str(h).strip() or f"列{i + 1}" for i, h in enumerate(headers)], records


class ColumnMapDialog(QDialog):
    """导入预览与字段映射，确认后才将数据写入表格。"""
    def __init__(self, headers, rows, fields, aliases, parent=None):
        super().__init__(parent)
        self.setWindowTitle("核对导入字段")
        self.resize(780, 560)
        self.headers, self.rows, self.fields = headers, rows, fields
        self.setStyleSheet(f"QDialog{{background:{C['bg']};}} QLabel{{color:{C['text_primary']};}} QComboBox{{background:{C['surface']};border:1px solid {C['border']};border-radius:7px;padding:6px;min-height:28px;}}")
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.addWidget(QLabel(f"识别到 {len(rows)} 行数据。请核对列对应关系；未映射的字段会留空。"))
        form = QFormLayout()
        self.maps = {}
        for field in fields:
            combo = QComboBox()
            combo.addItem("不导入", -1)
            for index, header in enumerate(headers):
                combo.addItem(header, index)
            candidates = aliases.get(field, [])
            found = next((i for i, h in enumerate(headers) if h.strip().lower() in {x.lower() for x in candidates}), None)
            if found is None and field in fields and len(headers) == len(fields):
                found = fields.index(field)
            if found is not None:
                combo.setCurrentIndex(found + 1)
            self.maps[field] = combo
            form.addRow(field, combo)
        root.addLayout(form)
        preview = QTableWidget(min(8, len(rows)), len(headers))
        preview.setHorizontalHeaderLabels(headers)
        preview.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row, values in enumerate(rows[:8]):
            for col, value in enumerate(values[:len(headers)]):
                _cell(preview, row, col, value)
        root.addWidget(preview, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("确认导入")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def mapped_rows(self):
        result = []
        for row in self.rows:
            record = {}
            for field, combo in self.maps.items():
                index = combo.currentData()
                record[field] = row[index] if index is not None and index >= 0 and index < len(row) else ""
            result.append(record)
        return result


class ForestryCalculationPage(QWidget):
    def __init__(self, data_manager, calculator, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self.calculator = calculator
        self._build_ui()
        self._load_recent()

    def _build_ui(self):
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 18, 24, 22)
        page.setSpacing(14)
        hero = QFrame()
        hero.setStyleSheet("QFrame{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0B3517,stop:1 #1D6840);border-radius:16px;}")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(24, 18, 24, 18)
        title_box = QVBoxLayout()
        title = QLabel("林地树木计算")
        title.setFont(QFont("Microsoft YaHei", 22, QFont.Weight.Bold))
        title.setStyleSheet("color:white;")
        desc = QLabel("样地株数 · 立木材积 · 车辆装载方数与重量")
        desc.setStyleSheet("color:#D6E7DB;font-size:13px;")
        title_box.addWidget(title)
        title_box.addWidget(desc)
        hero_layout.addLayout(title_box)
        hero_layout.addStretch()
        badge = QLabel("独立工作台　|　不改变现有伐区计算")
        badge.setStyleSheet("color:#F3E4B6;background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.25);border-radius:10px;padding:10px 14px;")
        hero_layout.addWidget(badge)
        page.addWidget(hero)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"QTabWidget::pane{{border:0;}} QTabBar::tab{{background:{C['bg']};color:{C['text_secondary']};padding:10px 22px;margin-right:5px;border-radius:8px;font-size:13px;}} QTabBar::tab:selected{{background:{C['button_bg']};color:white;font-weight:600;}}")
        self.tabs.addTab(self._build_stand_tab(), "林地株数与材积")
        self.tabs.addTab(self._build_truck_tab(), "车辆方数与吨数")
        self.tabs.addTab(self._build_history_tab(), "计算记录")
        page.addWidget(self.tabs, 1)

    def _build_stand_tab(self):
        tab = QWidget()
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(2, 12, 8, 8)
        root.setSpacing(14)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        area_card, area_layout = _card("标准地与调查信息", "常用标准地可直接选择；断面积按实测胸径计算，蓄积按逐株胸径和树高计算。")
        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("标准地规格"))
        self.plot_preset = QComboBox()
        self.plot_preset.addItems(["20 × 20 米（400 m²）", "30 × 30 米（900 m²）", "40 × 40 米（1600 m²）", "自定义"])
        preset_row.addWidget(self.plot_preset)
        preset_row.addSpacing(14)
        preset_row.addWidget(QLabel("长（米）"))
        self.plot_length = _number_input(10000, 2, 1)
        self.plot_length.setValue(20)
        preset_row.addWidget(self.plot_length)
        preset_row.addWidget(QLabel("宽（米）"))
        self.plot_width = _number_input(10000, 2, 1)
        self.plot_width.setValue(20)
        preset_row.addWidget(self.plot_width)
        preset_row.addWidget(QLabel("标准地面积（m²）"))
        self.area = _number_input(100000000, 2)
        self.area.setReadOnly(True)
        self.area.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        preset_row.addWidget(self.area)
        self.area_unit = QComboBox()
        self.area_unit.addItem("平方米")
        self.area_unit.hide()
        preset_row.addStretch()
        area_layout.addLayout(preset_row)

        meta_row = QHBoxLayout()
        self.default_species = QComboBox()
        species_names = ["杉木", "松木", "桉树", "杂木"]
        species_names.extend(name for name in sorted(self.calculator.formulas) if name not in species_names)
        species_names.extend(name for name in self._load_custom_models() if name not in species_names)
        self.default_species.addItems(species_names)
        self.plot_code = QLineEdit()
        self.plot_code.setPlaceholderText("样地号")
        self.plot_location = QLineEdit()
        self.plot_location.setPlaceholderText("勘查地点")
        self.survey_date = QDateEdit()
        self.survey_date.setCalendarPopup(True)
        self.survey_date.setDisplayFormat("yyyy-MM-dd")
        self.survey_date.setDate(QDate.currentDate())
        meta_row.addWidget(QLabel("默认树种")); meta_row.addWidget(self.default_species)
        meta_row.addWidget(QLabel("样地号")); meta_row.addWidget(self.plot_code, 1)
        meta_row.addWidget(QLabel("勘查地点")); meta_row.addWidget(self.plot_location, 2)
        meta_row.addWidget(QLabel("勘查时间")); meta_row.addWidget(self.survey_date)
        area_layout.addLayout(meta_row)
        root.addWidget(area_card)

        data_card, data_layout = _card("逐木检尺记录", "每行记录一株树木。录入树种、胸径和树高后，径阶、单株断面积和单株材积自动计算。")
        toolbar = QHBoxLayout()
        self.tree_add = GhostButton("＋ 添加单株")
        self.tree_remove = GhostButton("删除选中行")
        self.tree_import = GhostButton("导入 TXT / 表格 / CSV")
        self.tree_clear = GhostButton("清空")
        self.model_button = GhostButton("材积模型参数")
        for button in (self.tree_add, self.tree_remove, self.tree_import, self.model_button, self.tree_clear):
            toolbar.addWidget(button)
        toolbar.addStretch()
        data_layout.addLayout(toolbar)
        self.tree_table = QTableWidget(0, 7)
        _setup_data_table(self.tree_table, ["树号", "树种", "胸径(cm)", "树高(m)", "径阶(cm)", "单株断面积(m²)", "单株材积(m³)"])
        for column in (0, 4, 5, 6):
            self.tree_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.tree_table.setMinimumHeight(340)
        self.tree_table.verticalHeader().setDefaultSectionSize(30)
        data_layout.addWidget(self.tree_table, 1)
        root.addWidget(data_card, 1)

        summary_card, summary_layout = _card("径阶汇总", "按 2 cm 径阶汇总株数、标准断面积、实际断面积合计和材积。")
        self.class_table = QTableWidget(0, 5)
        _setup_data_table(self.class_table, ["径阶(cm)", "株数", "单株断面积(m²)", "断面积合计(m²)", "材积合计(m³)"])
        self.class_table.setMinimumHeight(220)
        self.class_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        summary_layout.addWidget(self.class_table)
        root.addWidget(summary_card)

        toolbar_result = QHBoxLayout()
        self.tree_hint = QLabel("株数和断面积可直接按逐木测量汇总；杂木暂按软阔类参数估算材积。")
        self.tree_hint.setStyleSheet(f"color:{C['text_secondary']};")
        self.tree_calc = ModernButton("计算样地汇总")
        toolbar_result.addWidget(self.tree_hint, 1)
        toolbar_result.addWidget(self.tree_calc)
        root.addLayout(toolbar_result)

        result_card, result_layout = _card("样地计算结果", "样地蓄积来自逐株计算；每公顷指标由样地面积换算。")
        self.stand_result = QLabel("录入逐木胸径和树高后计算")
        self.stand_result.setWordWrap(True)
        self.stand_result.setMinimumHeight(84)
        self.stand_result.setStyleSheet(f"background:{C['table_alt']};border-radius:10px;padding:14px;color:{C['text_primary']};font-size:13px;")
        result_layout.addWidget(self.stand_result)
        root.addWidget(result_card)

        self.plot_preset.currentIndexChanged.connect(self._on_plot_preset_changed)
        self.plot_length.valueChanged.connect(self._update_plot_area)
        self.plot_width.valueChanged.connect(self._update_plot_area)
        self._on_plot_preset_changed(self.plot_preset.currentIndex())
        self.tree_add.clicked.connect(self._add_tree_measurement)
        self.tree_remove.clicked.connect(self._remove_tree_measurements)
        self.tree_import.clicked.connect(self._import_tree_rows)
        self.model_button.clicked.connect(self._edit_custom_models)
        self.tree_clear.clicked.connect(self._clear_tree_measurements)
        self.tree_calc.clicked.connect(self._calculate_stand)
        self.tree_table.itemChanged.connect(self._refresh_tree_derived)
        self._add_tree_measurement()
        return tab

    def _on_plot_preset_changed(self, index):
        presets = {0: (20, 20), 1: (30, 30), 2: (40, 40)}
        if index in presets:
            width, height = presets[index]
            self.plot_length.blockSignals(True)
            self.plot_width.blockSignals(True)
            self.plot_length.setValue(width)
            self.plot_width.setValue(height)
            self.plot_length.blockSignals(False)
            self.plot_width.blockSignals(False)
            self.plot_length.setEnabled(False)
            self.plot_width.setEnabled(False)
        else:
            self.plot_length.setEnabled(True)
            self.plot_width.setEnabled(True)
        self._update_plot_area()

    def _update_plot_area(self, *_):
        if hasattr(self, "area"):
            self.area.setValue(self.plot_length.value() * self.plot_width.value())

    def _add_tree_measurement(self, values=None):
        row = self.tree_table.rowCount()
        self.tree_table.blockSignals(True)
        self.tree_table.insertRow(row)
        default = [str(row + 1), self.default_species.currentText(), "", "", "", "", ""]
        if values:
            default[1] = values.get("树种", "") or self.default_species.currentText()
            default[2] = values.get("胸径(cm)", "")
            default[3] = values.get("树高(m)", "")
        for col, value in enumerate(default):
            cell = QTableWidgetItem(str(value))
            if col in (0, 4, 5, 6):
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.tree_table.setItem(row, col, cell)
        self.tree_table.blockSignals(False)
        self._refresh_tree_derived()

    def _remove_tree_measurements(self):
        self._remove_rows(self.tree_table)
        self._renumber_tree_rows()
        self._refresh_tree_derived()

    def _clear_tree_measurements(self):
        self.tree_table.setRowCount(0)
        self.class_table.setRowCount(0)
        self._add_tree_measurement()

    def _renumber_tree_rows(self):
        self.tree_table.blockSignals(True)
        for row in range(self.tree_table.rowCount()):
            self.tree_table.item(row, 0).setText(str(row + 1))
        self.tree_table.blockSignals(False)

    def _refresh_tree_derived(self, *_):
        if not hasattr(self, "tree_table"):
            return
        self.tree_table.blockSignals(True)
        formulas = self._formula_snapshot()
        for row in range(self.tree_table.rowCount()):
            if any(self.tree_table.item(row, col) is None for col in range(7)):
                continue
            try:
                diameter = float(self.tree_table.item(row, 2).text().replace(",", ""))
                if diameter <= 0:
                    raise ValueError
                diameter_class = int((diameter + 1.0) // 2.0 * 2)
                basal_area = math.pi * (diameter / 200.0) ** 2
                self.tree_table.item(row, 4).setText(str(diameter_class))
                self.tree_table.item(row, 5).setText(f"{basal_area:.5f}")
                species = self.tree_table.item(row, 1).text().strip() or self.default_species.currentText()
                height_text = self.tree_table.item(row, 3).text().strip()
                volume = tree_volume(species, diameter, float(height_text), formulas) if height_text else None
                self.tree_table.item(row, 6).setText(f"{volume:.5f}" if volume is not None else "")
            except (ValueError, AttributeError):
                for col in (4, 5, 6):
                    self.tree_table.item(row, col).setText("")
        self.tree_table.blockSignals(False)

    def _build_truck_tab(self):
        tab = QWidget()
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(2, 12, 8, 8)
        root.setSpacing(14)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        intro = QLabel("每车独立录入，不依赖固定车型。可计算车厢空间方、原木实积和过磅净重；没有实测重量时可用密度参数估算。")
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color:{C['text_secondary']};background:{C['surface']};border:1px solid {C['border']};border-radius:10px;padding:12px 16px;")
        root.addWidget(intro)

        dimensions, dims_layout = _card("车辆与装载尺寸", "车厢空间方仅表示外廓容积；不能直接等同于木材实积。")
        grid = QGridLayout()
        self.truck_length = _number_input()
        self.truck_width = _number_input()
        self.truck_height = _number_input()
        self.truck_name = QLineEdit()
        self.truck_name.setPlaceholderText("可填车牌、车次或备注（选填）")
        for widget in (self.truck_name,):
            widget.setMinimumHeight(36)
        grid.addWidget(QLabel("车辆 / 车次"), 0, 0); grid.addWidget(self.truck_name, 0, 1, 1, 3)
        grid.addWidget(QLabel("车厢长度（米）"), 1, 0); grid.addWidget(self.truck_length, 1, 1)
        grid.addWidget(QLabel("车厢宽度（米）"), 1, 2); grid.addWidget(self.truck_width, 1, 3)
        grid.addWidget(QLabel("装载高度（米）"), 1, 4); grid.addWidget(self.truck_height, 1, 5)
        dims_layout.addLayout(grid)
        root.addWidget(dimensions)

        log_card, log_layout = _card("原木径阶与根数", "默认列出 2、4、6、8……40 cm 双数径阶，2 和 4 标记为幼树。填写根数即可汇总；木段长度统一填写一次。")
        length_row = QHBoxLayout()
        length_row.addWidget(QLabel("统一木段长度（米）"))
        self.common_log_length = _number_input(100, 2)
        self.common_log_length.setValue(3)
        length_row.addWidget(self.common_log_length)
        length_note = QLabel("按单一直径圆柱估算，未计入梢径收缩")
        length_note.setStyleSheet(f"color:{C['text_secondary']};")
        length_row.addWidget(length_note)
        length_row.addStretch()
        log_layout.addLayout(length_row)
        toolbar = QHBoxLayout()
        self.log_add = GhostButton("＋ 添加径阶")
        self.log_remove = GhostButton("删除选中行")
        self.log_import = GhostButton("导入 TXT / 表格 / CSV")
        self.log_clear = GhostButton("清空")
        for button in (self.log_add, self.log_remove, self.log_import, self.log_clear): toolbar.addWidget(button)
        toolbar.addStretch()
        log_layout.addLayout(toolbar)
        self.log_table = QTableWidget(0, 3)
        _setup_data_table(self.log_table, LOG_FIELDS)
        self.log_table.setMinimumHeight(560)
        self.log_table.verticalHeader().setDefaultSectionSize(28)
        log_layout.addWidget(self.log_table, 1)
        root.addWidget(log_card, 1)

        weight_card, weight_layout = _card("称重与估算参数", "有地磅数据时优先使用净重；密度估算仅用于现场参考，需按树种和含水状态校准。")
        weight_row = QHBoxLayout()
        self.gross_weight = _number_input(1000000, 1)
        self.tare_weight = _number_input(1000000, 1)
        self.density = _number_input(3000, 1)
        weight_row.addWidget(QLabel("毛重（千克）")); weight_row.addWidget(self.gross_weight)
        weight_row.addWidget(QLabel("皮重（千克）")); weight_row.addWidget(self.tare_weight)
        weight_row.addWidget(QLabel("估算密度（千克/立方米）")); weight_row.addWidget(self.density)
        weight_layout.addLayout(weight_row)
        root.addWidget(weight_card)

        footer = QHBoxLayout()
        footer.addStretch()
        self.truck_calc = ModernButton("计算本车数据")
        footer.addWidget(self.truck_calc)
        root.addLayout(footer)
        result_card, result_layout = _card("本车计算结果")
        self.truck_result = QLabel("填写任一类数据后计算；所有结果会注明计量口径。")
        self.truck_result.setWordWrap(True)
        self.truck_result.setMinimumHeight(70)
        self.truck_result.setStyleSheet(f"background:{C['table_alt']};border-radius:10px;padding:14px;font-size:13px;")
        result_layout.addWidget(self.truck_result)
        root.addWidget(result_card)

        self.log_add.clicked.connect(self._append_truck_diameter_row)
        self.log_remove.clicked.connect(lambda: self._remove_rows(self.log_table))
        self.log_clear.clicked.connect(lambda: self.log_table.setRowCount(0))
        self.log_import.clicked.connect(self._import_log_rows)
        self.truck_calc.clicked.connect(self._calculate_truck)
        for diameter in range(2, 42, 2):
            self._append_truck_diameter_row(diameter)
        return tab

    def _build_history_tab(self):
        tab = QWidget()
        root = QVBoxLayout(tab)
        root.setContentsMargins(2, 12, 2, 2)
        card, layout = _card("最近计算记录", "记录保存在当前历史数据目录下，不会写入或覆盖现有伐区调查历史文件。")
        self.history_table = QTableWidget(0, 5)
        _setup_data_table(self.history_table, ["时间", "类型", "对象 / 车次", "关键结果", "文件"])
        self.history_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.history_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        layout.addWidget(self.history_table, 1)
        root.addWidget(card, 1)
        self.history_delete = GhostButton("删除选中记录")
        self.history_refresh = GhostButton("刷新记录")
        self.history_export = ModernButton("导出选中记录")
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(self.history_delete)
        actions.addWidget(self.history_refresh)
        actions.addWidget(self.history_export)
        root.addLayout(actions)
        self.history_delete.clicked.connect(self._delete_selected_records)
        self.history_refresh.clicked.connect(self._load_recent)
        self.history_export.clicked.connect(self._export_selected_record)
        return tab

    @staticmethod
    def _append_row(table, values):
        row = table.rowCount()
        table.insertRow(row)
        for col, value in enumerate(values):
            _cell(table, row, col, value)

    def _append_truck_diameter_row(self, diameter=None, count="0"):
        if diameter is None:
            last = 0
            if self.log_table.rowCount():
                try:
                    last = int(float(self.log_table.item(self.log_table.rowCount() - 1, 0).text()))
                except (AttributeError, ValueError):
                    pass
            diameter = last + 2
        diameter = int(diameter)
        row = self.log_table.rowCount()
        self.log_table.insertRow(row)
        values = [str(diameter), str(count), "幼树" if diameter in (2, 4) else "常规"]
        for col, value in enumerate(values):
            item = QTableWidgetItem(value)
            if col in (0, 2):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if diameter in (2, 4):
                item.setBackground(QColor(C["primary_bg"]))
                item.setToolTip("幼树径阶")
            self.log_table.setItem(row, col, item)

    @staticmethod
    def _remove_rows(table):
        rows = sorted({index.row() for index in table.selectionModel().selectedRows()}, reverse=True)
        for row in rows:
            table.removeRow(row)

    def _import(self, fields, aliases):
        path, _ = QFileDialog.getOpenFileName(self, "导入测量数据", "", "数据文件 (*.txt *.csv *.xlsx *.xls)")
        if not path:
            return None
        try:
            headers, rows = _read_table_file(path)
        except Exception as exc:
            QMessageBox.warning(self, "导入失败", str(exc))
            return None
        recognized = {name.lower() for names in aliases.values() for name in names}
        if not any(header.strip().lower() in recognized for header in headers):
            rows = [headers] + rows
            width = max((len(row) for row in rows), default=0)
            headers = [f"列{i + 1}" for i in range(width)]
            rows = [list(row) + [""] * (width - len(row)) for row in rows]
        dialog = ColumnMapDialog(headers, rows, fields, aliases, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.mapped_rows()

    def _import_tree_rows(self):
        aliases = {
            "树种": ["树种", "检尺树种", "species"],
            "胸径(cm)": ["胸径", "胸径(cm)", "径阶", "径阶(cm)", "diameter", "d"],
            "树高(m)": ["树高", "树高(m)", "height", "h"],
        }
        rows = self._import(TREE_FIELDS, aliases)
        for item in rows or []:
            self._add_tree_measurement(item)
        self._refresh_tree_derived()

    def _import_log_rows(self):
        aliases = {
            "径阶直径(cm)": ["直径", "直径(cm)", "胸径", "胸径(cm)", "径阶", "径阶(cm)", "径阶直径(cm)", "diameter", "d"],
            "根数": ["根数", "数量", "株数", "count", "number"],
        }
        rows = self._import(LOG_FIELDS[:2], aliases)
        for item in rows or []:
            try:
                diameter_value = float(str(item.get("径阶直径(cm)", "")).strip())
            except ValueError:
                diameter_value = -1
            if diameter_value <= 0 or not diameter_value.is_integer() or int(diameter_value) % 2:
                QMessageBox.warning(self, "径阶格式", f"导入直径“{item.get('径阶直径(cm)', '')}”无效，请使用 2、4、6 等双数径阶。该行已跳过。")
                continue
            self._append_truck_diameter_row(int(diameter_value), item.get("根数") or "0")

    def _table_records(self, table, fields):
        records = []
        for row in range(table.rowCount()):
            values = [table.item(row, col).text().strip() if table.item(row, col) else "" for col in range(table.columnCount())]
            if not any(values):
                continue
            records.append(dict(zip(fields, values)))
        return records

    def _formula_snapshot(self):
        formulas = json.loads(json.dumps(self.calculator.formulas, ensure_ascii=False))
        formulas.update(self._load_custom_models())
        return formulas

    def _model_path(self):
        folder = os.path.join(self.data_manager.data_dir, "tree_calculations")
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, "custom_models.json")

    def _load_custom_models(self):
        try:
            with open(self._model_path(), "r", encoding="utf-8") as stream:
                models = json.load(stream)
            return models if isinstance(models, dict) else {}
        except (OSError, ValueError):
            return {}

    def _edit_custom_models(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("林地树木计算 · 自定义材积模型")
        dialog.resize(850, 500)
        dialog.setStyleSheet(f"QDialog{{background:{C['bg']};}} QLabel{{color:{C['text_primary']};}}")
        layout = QVBoxLayout(dialog)
        intro = QLabel("仅管理本模块的自定义树种参数，不会修改系统设置中的现有计算参数。公式形式：V = a × Dᵇ × Hᶜ；D 为厘米，H 为米，V 为立方米。")
        intro.setWordWrap(True)
        intro.setStyleSheet(f"background:{C['surface']};border:1px solid {C['border']};border-radius:9px;padding:10px;color:{C['text_secondary']};")
        layout.addWidget(intro)
        table = QTableWidget(0, 5)
        _setup_data_table(table, ["树种名称", "系数 a", "指数 b", "指数 c", "参数来源 / 备注"])
        table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        for species, model in self._load_custom_models().items():
            row = table.rowCount()
            table.insertRow(row)
            for col, value in enumerate([species, model.get("a", ""), model.get("b", ""), model.get("c", ""), model.get("source", "")]):
                _cell(table, row, col, value)
        layout.addWidget(table, 1)
        actions = QHBoxLayout()
        add = GhostButton("＋ 添加树种模型")
        remove = GhostButton("删除选中模型")
        actions.addWidget(add)
        actions.addWidget(remove)
        actions.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("保存模型")
        actions.addWidget(buttons)
        layout.addLayout(actions)
        add.clicked.connect(lambda: self._append_row(table, ["", "", "", "", ""]))
        remove.clicked.connect(lambda: self._remove_rows(table))
        buttons.rejected.connect(dialog.reject)

        def save_models():
            models = {}
            try:
                for row in range(table.rowCount()):
                    values = [table.item(row, col).text().strip() if table.item(row, col) else "" for col in range(5)]
                    if not any(values):
                        continue
                    name = values[0]
                    if not name or name in self.calculator.formulas:
                        raise ValueError(f"第{row + 1}行树种名称为空，或与现有树种“{name}”重名。")
                    coeffs = [float(x) for x in values[1:4]]
                    if any(not math.isfinite(x) or x <= 0 for x in coeffs):
                        raise ValueError(f"第{row + 1}行的 a、b、c 参数必须大于零。")
                    models[name] = {"type": "binary", "a": coeffs[0], "b": coeffs[1], "c": coeffs[2], "source": values[4]}
            except ValueError as exc:
                QMessageBox.warning(dialog, "模型参数有误", str(exc))
                return
            path = self._model_path()
            temporary = path + ".tmp"
            with open(temporary, "w", encoding="utf-8") as stream:
                json.dump(models, stream, ensure_ascii=False, indent=2)
            os.replace(temporary, path)
            current = self.default_species.currentText()
            known = list(dict.fromkeys(["杉木", "松木", "桉树", "杂木", *self.calculator.formulas.keys(), *models.keys()]))
            self.default_species.clear()
            self.default_species.addItems(known)
            if current in known:
                self.default_species.setCurrentText(current)
            dialog.accept()

        buttons.accepted.connect(save_models)

    def _calculate_stand(self):
        normalized = []
        for row in range(self.tree_table.rowCount()):
            species = self.tree_table.item(row, 1).text().strip() or self.default_species.currentText()
            diameter_text = self.tree_table.item(row, 2).text().strip()
            height_text = self.tree_table.item(row, 3).text().strip()
            if not diameter_text and not height_text:
                continue
            try:
                normalized.append({"species": species, "diameter": float(diameter_text.replace(",", "")), "height": float(height_text.replace(",", "")), "count": 1})
            except (ValueError, AttributeError):
                QMessageBox.warning(self, "数据不完整", f"第 {row + 1} 行请同时填写有效的胸径和树高。")
                return
        try:
            result = calculate_stand(self.area.value(), self.area_unit.currentText(), normalized, self._formula_snapshot())
        except ValueError as exc:
            QMessageBox.warning(self, "无法计算", str(exc))
            return
        self.class_table.setRowCount(len(result["diameter_classes"]))
        for index, summary in enumerate(result["diameter_classes"]):
            values = [summary["diameter_class"], f"{summary['count']:.0f}", f"{summary['unit_basal_area']:.5f}", f"{summary['basal_area']:.5f}", f"{summary['volume']:.4f}"]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.class_table.setItem(index, col, cell)
        self.stand_result.setText(
            f"标准地：{self.plot_length.value():g} × {self.plot_width.value():g} m（{result['area_m2']:.2f} m²）\n"
            f"实测株数：{result['tree_count']:,.0f} 株　　每亩：{result['trees_per_mu']:,.1f} 株　　每公顷：{result['trees_per_ha']:,.1f} 株\n"
            f"样地断面积：{result['basal_area']:.4f} m²　　每公顷断面积：{result['basal_area_per_ha']:.4f} m²/ha\n"
            f"样地蓄积：{result['volume']:.4f} m³　　每亩：{result['volume_per_mu']:.4f} m³/亩　　每公顷：{result['volume_per_ha']:.4f} m³/ha\n"
            f"平均胸径：{result['average_diameter']:.2f} cm　　平均树高：{result['average_height']:.2f} m"
        )
        if self.forest_area.value() > 0:
            forest_mu = area_to_square_meters(self.forest_area.value(), self.forest_area_unit.currentText()) / 666.6666666667
            estimated_count = result["trees_per_mu"] * forest_mu
            estimated_volume = result["volume_per_mu"] * forest_mu
            result["forest_area_mu"] = forest_mu
            result["estimated_forest_count"] = estimated_count
            result["estimated_forest_volume"] = estimated_volume
            self.stand_result.setText(self.stand_result.text() + f"\n按林地面积推算：{estimated_count:,.0f} 株　　约 {estimated_volume:,.3f} m³（推算值）")
        custom_models = self._load_custom_models()
        custom_used = sorted({x["species"] for x in result["details"] if x["species"] in custom_models})
        notes = []
        if any(x["species"] == "杂木" for x in result["details"]):
            notes.append("杂木按软阔类系数估算")
        if custom_used:
            notes.append("本模块自定义模型：" + "、".join(custom_used))
        warning = "；".join(notes)
        if warning:
            self.stand_result.setText(self.stand_result.text() + f"\n模型提示：{warning}。")
        result["plot_metadata"] = {"plot_code": self.plot_code.text().strip(), "location": self.plot_location.text().strip(), "survey_date": self.survey_date.date().toString("yyyy-MM-dd"), "length_m": self.plot_length.value(), "width_m": self.plot_width.value()}
        self._save_record({"type": "林地样地", "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "name": self.plot_code.text().strip() or "标准地样地", "summary": f"{result['trees_per_mu']:.1f} 株/亩；{result['volume']:.4f} m³/ha", "result": result, "formula_snapshot": self._formula_snapshot(), "warning": warning})

    def _calculate_truck(self):
        parts = []
        result = {"truck": self.truck_name.text().strip(), "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
        dims = [self.truck_length.value(), self.truck_width.value(), self.truck_height.value()]
        if all(value > 0 for value in dims):
            result["space_m3"] = truck_space_volume(*dims)
            parts.append(f"车厢空间容积：{result['space_m3']:.3f} m³（外廓容积，不等同木材实积）")
        logs = self._table_records(self.log_table, LOG_FIELDS)
        logs_with_count = [row for row in logs if str(row.get("根数", "")).strip() not in ("", "0", "0.0")]
        if logs_with_count:
            total = 0.0
            try:
                for index, row in enumerate(logs_with_count, 1):
                    diameter = float(row["径阶直径(cm)"])
                    if diameter <= 0 or not diameter.is_integer() or int(diameter) % 2:
                        raise ValueError("直径必须使用 2、4、6 等双数径阶。")
                    total += diameter_count_volume(self.common_log_length.value(), diameter, float(row["根数"]))
            except ValueError as exc:
                QMessageBox.warning(self, "原木数据有误", f"第{index}行：{exc}")
                return
            result["solid_m3"] = total
            parts.append(f"按径阶与根数估算木材体积：{total:.3f} m³（统一长度 {self.common_log_length.value():.2f} m，按单一直径圆柱估算）")
            if self.density.value() > 0:
                result["estimated_tons"] = total * self.density.value() / 1000.0
                parts.append(f"按输入密度估算重量：{result['estimated_tons']:.3f} 吨（密度 {self.density.value():.1f} kg/m³；仅供估算）")
        if self.gross_weight.value() > 0 or self.tare_weight.value() > 0:
            try:
                result["net_tons"] = net_weight_tons(self.gross_weight.value(), self.tare_weight.value())
            except ValueError as exc:
                QMessageBox.warning(self, "称重数据有误", str(exc))
                return
            parts.append(f"过磅净重：{result['net_tons']:.3f} 吨（毛重减皮重）")
        if not parts:
            QMessageBox.information(self, "缺少数据", "请填写车厢尺寸、导入或录入原木明细，或填写毛重和皮重。")
            return
        self.truck_result.setText("\n".join(parts))
        summary = "；".join(x for x in (f"空间 {result['space_m3']:.2f} m³" if "space_m3" in result else "", f"实积 {result['solid_m3']:.2f} m³" if "solid_m3" in result else "", f"净重 {result['net_tons']:.2f} 吨" if "net_tons" in result else "") if x)
        self._save_record({"type": "车辆装载", "created_at": result["created_at"], "name": result["truck"] or "未命名车次", "summary": summary, "result": result})

    def _history_path(self):
        folder = os.path.join(self.data_manager.data_dir, "tree_calculations")
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, "history.json")

    def _save_record(self, record):
        path = self._history_path()
        try:
            with open(path, "r", encoding="utf-8") as stream:
                records = json.load(stream)
            if not isinstance(records, list):
                records = []
        except (OSError, ValueError):
            records = []
        records.insert(0, record)
        temporary = path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as stream:
            json.dump(records[:500], stream, ensure_ascii=False, indent=2)
        os.replace(temporary, path)
        self.latest_result = record
        self._load_recent()

    def _load_recent(self):
        try:
            with open(self._history_path(), "r", encoding="utf-8") as stream:
                records = json.load(stream)
        except (OSError, ValueError):
            records = []
        self.latest_result = records[0] if records else None
        self.history_table.setRowCount(min(len(records), 500))
        for row, item in enumerate(records[:500]):
            values = [item.get("created_at", ""), item.get("type", ""), item.get("name", ""), item.get("summary", ""), "林地树木计算记录"]
            for col, value in enumerate(values):
                _cell(self.history_table, row, col, value)
            self.history_table.item(row, 0).setData(Qt.ItemDataRole.UserRole, item)

    def _delete_selected_records(self):
        rows = sorted({index.row() for index in self.history_table.selectionModel().selectedRows()}, reverse=True)
        if not rows:
            QMessageBox.information(self, "提示", "请先在计算记录表中选中要删除的记录。")
            return
        answer = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除选中的 {len(rows)} 条计算记录吗？此操作无法撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        path = self._history_path()
        try:
            with open(path, "r", encoding="utf-8") as stream:
                records = json.load(stream)
            if not isinstance(records, list):
                records = []
            for row in rows:
                if 0 <= row < len(records):
                    records.pop(row)
            temporary = path + ".tmp"
            with open(temporary, "w", encoding="utf-8") as stream:
                json.dump(records, stream, ensure_ascii=False, indent=2)
            os.replace(temporary, path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "删除失败", f"计算记录未能删除：{exc}")
            return
        self._load_recent()
        QMessageBox.information(self, "删除完成", f"已删除 {len(rows)} 条计算记录。")

    def ai_summary(self):
        """给助手提供本模块最近结果，只读传递，不触发重新计算。"""
        if not getattr(self, "latest_result", None):
            return {}
        result = dict(self.latest_result.get("result", {}))
        result["forestry_calculation_type"] = self.latest_result.get("type", "")
        result["forestry_calculation_name"] = self.latest_result.get("name", "")
        return result

    def _export_selected_record(self):
        row = self.history_table.currentRow()
        if row < 0 or not self.history_table.item(row, 0):
            QMessageBox.information(self, "提示", "请先选择一条计算记录。")
            return
        record = self.history_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        path, _ = QFileDialog.getSaveFileName(self, "导出计算记录", f"{record.get('type', '树木计算')}_{record.get('created_at', '').replace(':', '-')}.csv", "CSV 文件 (*.csv)")
        if not path:
            return
        result = record.get("result", {})
        rows = []
        labels = {
            "tree_count": ("样地株数", "株"), "trees_per_mu": ("每亩株数", "株/亩"),
            "trees_per_ha": ("每公顷株数", "株/公顷"), "volume": ("样地蓄积", "立方米"),
            "volume_per_mu": ("每亩蓄积", "立方米/亩"), "volume_per_ha": ("每公顷蓄积", "立方米/公顷"),
            "basal_area": ("样地断面积", "平方米"), "basal_area_per_ha": ("每公顷断面积", "平方米/公顷"),
            "estimated_forest_count": ("林地推算株数", "株"), "estimated_forest_volume": ("林地推算蓄积", "立方米"),
            "space_m3": ("车厢空间容积", "立方米"), "solid_m3": ("原木实积", "立方米"),
            "net_tons": ("过磅净重", "吨"), "estimated_tons": ("估算重量", "吨"),
        }
        for key, (label, unit) in labels.items():
            if key in result:
                rows.append(("汇总", label, result[key], unit))
        for index, item in enumerate(result.get("details", []), 1):
            rows.append(("样木明细", f"第{index}行 {item['species']} 胸径{item['diameter']}cm 树高{item['height']}m", item["total_volume"], "立方米"))
        if not rows:
            rows.append(("说明", "计算摘要", record.get("summary", ""), ""))
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["类别", "项目", "数值", "单位"])
                writer.writerows(rows)
            QMessageBox.information(self, "导出完成", f"计算记录已导出到：\n{path}")
        except OSError as exc:
            QMessageBox.warning(self, "导出失败", str(exc))

