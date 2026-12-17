# -*- coding: utf-8 -*-
"""桉树专项计算页（增强版）"""

from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox,
    QGridLayout, QFrame, QScrollArea, QLineEdit, QHeaderView
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor

import geopandas as gpd
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Source Han Serif SC']
matplotlib.rcParams['axes.unicode_minus'] = False
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

from src.ui.components.modern_widgets import (
    ModernButton, ModernComboBox, ModernSpinBox, ModernDoubleSpinBox,
    StatCard, DataTable, GhostButton
)
from src.ui.components.toast import show_toast
from src.ui.components.empty_state import TableEmptyState
from src.ui.styles import C, RADIUS


def _card_frame():
    """统一的结果 / 参数卡片样式"""
    frame = QFrame()
    frame.setStyleSheet(f"""
        QFrame {{
            background: {C['card']};
            border: 1px solid {C['border_light']};
            border-radius: {RADIUS['card']}px;
        }}
    """)
    return frame


class EucalyptusCalcWidget(QWidget):
    """桉树专项计算 — SHP 矢量导入、字段映射、批量测算、图表与报表导出"""

    def __init__(self, data_manager, calculator, exporter, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self.calculator = calculator
        self.exporter = exporter
        self.gdf = None
        self.gdf_source_path = ""
        self.results = []
        self.summary = {}
        self._setup_ui()
        self._set_controls_enabled(False)

    # ─────────────────────────── UI 构建 ───────────────────────────

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:vertical { border: none; background: #ECEFF1; width: 6px; border-radius: 3px; }
            QScrollBar::handle:vertical { background: #90A4AE; border-radius: 3px; min-height: 32px; }
        """)
        outer.addWidget(scroll)

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        scroll.setWidget(content)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(16)

        # 标题
        title = QLabel("桉树专项计算")
        title.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(title)

        sub = QLabel("导入 SHP 矢量图层，自动匹配字段，批量测算面积、蓄积与出材量")
        sub.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Light))
        sub.setStyleSheet(f"color: {C['text_muted']};")
        layout.addWidget(sub)

        layout.addWidget(self._build_import_card())
        layout.addWidget(self._build_param_card())
        layout.addWidget(self._build_result_card())
        layout.addLayout(self._build_export_bar())

        layout.addStretch()
        self.table_empty.update_visibility()

    def _build_import_card(self):
        card = _card_frame()
        grid = QGridLayout(card)
        grid.setContentsMargins(20, 16, 20, 16)
        grid.setSpacing(12)

        btn_row = QHBoxLayout()
        self.btn_import = ModernButton("导入 SHP 图层", color=C["primary"])
        self.btn_import.clicked.connect(self.import_shp)
        self.btn_clear = GhostButton("清除数据")
        self.btn_clear.clicked.connect(self.clear_data)
        btn_row.addWidget(self.btn_import)
        btn_row.addWidget(self.btn_clear)
        btn_row.addStretch()
        grid.addLayout(btn_row, 0, 0, 1, 4)

        self.lbl_file = QLabel("未选择文件")
        self.lbl_file.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        grid.addWidget(self.lbl_file, 0, 4, 1, 2)

        grid.addWidget(QLabel("小班号字段:"), 1, 0)
        self.combo_id = ModernComboBox()
        grid.addWidget(self.combo_id, 1, 1)
        grid.addWidget(QLabel("株数字段:"), 1, 2)
        self.combo_count = ModernComboBox()
        grid.addWidget(self.combo_count, 1, 3)
        grid.addWidget(QLabel("平均胸径:"), 2, 0)
        self.combo_dbh = ModernComboBox()
        grid.addWidget(self.combo_dbh, 2, 1)
        grid.addWidget(QLabel("平均树高:"), 2, 2)
        self.combo_height = ModernComboBox()
        grid.addWidget(self.combo_height, 2, 3)

        self.lbl_field_hint = QLabel("导入后自动识别常用字段，也可手动调整。")
        self.lbl_field_hint.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px;")
        grid.addWidget(self.lbl_field_hint, 3, 0, 1, 6)

        return card

    def _build_param_card(self):
        card = _card_frame()
        grid = QGridLayout(card)
        grid.setContentsMargins(20, 14, 20, 14)
        grid.setSpacing(12)

        grid.addWidget(QLabel("<b>桉树类型:</b>"), 0, 0)
        self.combo_type = ModernComboBox()
        self.combo_type.addItems(["尾叶桉", "巨桉", "其他桉树"])
        grid.addWidget(self.combo_type, 0, 1)

        grid.addWidget(QLabel("<b>出材率模式:</b>"), 0, 2)
        self.combo_rate_mode = ModernComboBox()
        self.combo_rate_mode.addItems(["自动按径阶", "手动固定"])
        self.combo_rate_mode.currentIndexChanged.connect(self._on_rate_mode_changed)
        grid.addWidget(self.combo_rate_mode, 0, 3)

        grid.addWidget(QLabel("<b>固定出材率(%):</b>"), 0, 4)
        self.spin_rate = ModernSpinBox()
        self.spin_rate.setRange(1, 100)
        self.spin_rate.setValue(74)
        self.spin_rate.setEnabled(False)
        grid.addWidget(self.spin_rate, 0, 5)

        grid.addWidget(QLabel("<b>公顷株数:</b>"), 1, 0)
        self.spin_density = ModernSpinBox()
        self.spin_density.setRange(1, 10000)
        self.spin_density.setValue(1500)
        self.spin_density.setToolTip("无株数字段时按公顷株数估算株数")
        grid.addWidget(self.spin_density, 1, 1)

        grid.addWidget(QLabel("<b>默认胸径(cm):</b>"), 1, 2)
        self.spin_dbh = ModernDoubleSpinBox()
        self.spin_dbh.setRange(1.0, 60.0)
        self.spin_dbh.setDecimals(1)
        self.spin_dbh.setValue(14.7)
        self.spin_dbh.setToolTip("无胸径字段时使用的默认平均值")
        grid.addWidget(self.spin_dbh, 1, 3)

        grid.addWidget(QLabel("<b>默认树高(m):</b>"), 1, 4)
        self.spin_height = ModernDoubleSpinBox()
        self.spin_height.setRange(1.0, 50.0)
        self.spin_height.setDecimals(1)
        self.spin_height.setValue(12.1)
        self.spin_height.setToolTip("无树高字段时使用的默认平均值")
        grid.addWidget(self.spin_height, 1, 5)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_run = ModernButton("开始专项计算", color=C["accent"])
        self.btn_run.clicked.connect(self.run_calculation)
        btn_row.addWidget(self.btn_run)
        grid.addLayout(btn_row, 2, 0, 1, 6)

        return card

    def _build_result_card(self):
        card = _card_frame()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        # 统计卡片
        row1 = QHBoxLayout()
        row1.setSpacing(12)
        self.card_area = StatCard.create_green("总面积(亩)", "0.00", "亩")
        self.card_vol = StatCard.create_blue("总蓄积(m³)", "0.00", "m³")
        self.card_out = StatCard.create_accent("总出材(m³)", "0.00", "m³")
        self.card_count = StatCard.create_teal("总株数", "0", "株")
        row1.addWidget(self.card_area)
        row1.addWidget(self.card_vol)
        row1.addWidget(self.card_out)
        row1.addWidget(self.card_count)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(12)
        self.card_dbh = StatCard.create_green("平均胸径(cm)", "0.0", "cm")
        self.card_height = StatCard.create_blue("平均树高(m)", "0.0", "m")
        self.card_rate = StatCard.create_accent("平均出材率(%)", "0.0", "%")
        self.card_subcomp = StatCard.create_teal("涉及小班", "0", "个")
        row2.addWidget(self.card_dbh)
        row2.addWidget(self.card_height)
        row2.addWidget(self.card_rate)
        row2.addWidget(self.card_subcomp)
        layout.addLayout(row2)

        # 工具行：过滤 + 图表切换
        tool_row = QHBoxLayout()
        tool_row.addWidget(QLabel("筛选小班:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入小班号过滤...")
        self.search_input.setMinimumHeight(34)
        self.search_input.textChanged.connect(self._filter_rows)
        tool_row.addWidget(self.search_input)

        tool_row.addSpacing(8)
        tool_row.addWidget(QLabel("图表:"))
        self.combo_chart = ModernComboBox()
        self.combo_chart.addItems(["小班蓄积分布", "面积占比", "蓄积/出材对比", "单位面积蓄积趋势"])
        self.combo_chart.currentIndexChanged.connect(self._update_chart)
        tool_row.addWidget(self.combo_chart)
        sheet_label = QLabel("结果表")
        sheet_label.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px;")
        tool_row.addWidget(sheet_label)
        self.lbl_shown = QLabel("0 / 0")
        self.lbl_shown.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px;")
        tool_row.addWidget(self.lbl_shown)
        tool_row.addStretch()
        layout.addLayout(tool_row)

        # 结果表
        self.table = DataTable()
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels([
            "小班号", "面积(亩)", "面积(公顷)", "株数", "平均胸径(cm)",
            "平均树高(m)", "蓄积量(m³)", "出材量(m³)", "出材率(%)", "每公顷蓄积"
        ])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(180)
        # 列宽自适应：表头列宽自动拉伸以填充表格宽度
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.itemDoubleClicked.connect(self._show_detail)
        layout.addWidget(self.table)
        self.table_empty = TableEmptyState(
            self.table, "暂无桉树测算结果", "导入 SHP 图层并点击「开始专项计算」，结果会汇总到这里"
        )

        # 图表
        self.figure, self.ax = plt.subplots(figsize=(9, 4.5), dpi=100)
        self.figure.patch.set_facecolor(C["card"])
        self.ax.set_facecolor(C["card"])
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setStyleSheet(f"background: {C['card']}; border: none;")
        self.canvas.setMinimumHeight(320)
        layout.addWidget(self.canvas)

        return card

    def _build_export_bar(self):
        bar = QHBoxLayout()
        self.btn_copy = GhostButton("复制摘要")
        self.btn_copy.clicked.connect(self.copy_summary)
        self.btn_export = ModernButton("导出桉树专项报表")
        self.btn_export.clicked.connect(self.export_results)
        bar.addStretch()
        bar.addWidget(self.btn_copy)
        bar.addWidget(self.btn_export)
        return bar

    # ─────────────────────────── 控制状态 ───────────────────────────

    def _set_controls_enabled(self, enabled):
        for widget in [self.combo_id, self.combo_count, self.combo_dbh,
                       self.combo_height, self.combo_type, self.combo_rate_mode,
                       self.spin_density, self.spin_dbh, self.spin_height,
                       self.btn_run]:
            widget.setEnabled(enabled)
        self.spin_rate.setEnabled(enabled and self.combo_rate_mode.currentIndex() == 1)

    def _on_rate_mode_changed(self, index):
        self.spin_rate.setEnabled(self.gdf is not None and index == 1)

    def clear_data(self):
        self.gdf = None
        self.gdf_source_path = ""
        self.results = []
        self.summary = {}
        self.lbl_file.setText("未选择文件")
        self.lbl_file.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        self.lbl_field_hint.setText("导入后自动识别常用字段，也可手动调整。")
        for combo in [self.combo_id, self.combo_count, self.combo_dbh, self.combo_height]:
            combo.clear()
            combo.addItem("自动估算")
        self.table.setRowCount(0)
        self.lbl_shown.setText("0 / 0")
        self.table_empty.update_visibility()
        self.ax.clear()
        self.ax.set_axis_off()
        self.canvas.draw()
        self._reset_cards()
        self._set_controls_enabled(False)

    def _reset_cards(self):
        self.card_area.lbl_value.setText("0.00")
        self.card_vol.lbl_value.setText("0.00")
        self.card_out.lbl_value.setText("0.00")
        self.card_count.lbl_value.setText("0")
        self.card_dbh.lbl_value.setText("0.0")
        self.card_height.lbl_value.setText("0.0")
        self.card_rate.lbl_value.setText("0.0")
        self.card_subcomp.lbl_value.setText("0")

    # ─────────────────────────── 导入 ───────────────────────────

    def import_shp(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "选择 SHP 文件", "", "Shapefiles (*.shp)")
        if not file_path:
            return
        try:
            self.gdf = gpd.read_file(file_path)
            self.gdf_source_path = file_path
            valid = int(self.gdf.geometry.is_valid.sum()) if hasattr(self.gdf, "geometry") else len(self.gdf)
            self.lbl_file.setText(f"✓ {len(self.gdf)} 个几何对象，有效 {valid} 个")
            self.lbl_file.setStyleSheet(f"color: {C['success']}; font-size: 12px;")

            fields = list(self.gdf.columns)
            for combo in [self.combo_id, self.combo_count, self.combo_dbh, self.combo_height]:
                combo.blockSignals(True)
                combo.clear()
                combo.addItem("自动估算")
                combo.addItems(fields)
                combo.blockSignals(False)

            self._preselect_field(self.combo_id, ["小班", "id", "地块", "bh"])
            self._preselect_field(self.combo_count, ["株数", "株", "count", "数量"])
            self._preselect_field(self.combo_dbh, ["胸径", "dbh", "diameter", "d_"])
            self._preselect_field(self.combo_height, ["树高", "height", "高", "h_"])

            mapped = []
            if self.combo_id.currentIndex() > 0:
                mapped.append("小班号")
            if self.combo_count.currentIndex() > 0:
                mapped.append("株数")
            if self.combo_dbh.currentIndex() > 0:
                mapped.append("胸径")
            if self.combo_height.currentIndex() > 0:
                mapped.append("树高")
            hint = "已自动匹配 " + " / ".join(mapped) + "。未匹配的字段将使用默认值估算。" if mapped else "未识别到常用字段，将使用默认值估算，可手动调整。"
            self.lbl_field_hint.setText(hint)
            self.lbl_field_hint.setStyleSheet(f"color: {C['success']}; font-size: 11px;")

            self._set_controls_enabled(True)
            show_toast(self, f"已读取 {len(self.gdf)} 个小班，检测到 {len(fields)} 个属性字段")
        except Exception as e:
            self.gdf = None
            self.gdf_source_path = ""
            QMessageBox.critical(self, "错误", f"读取 SHP 失败: {str(e)}")

    def _preselect_field(self, combo, keywords):
        for i in range(1, combo.count()):
            text = combo.itemText(i)
            if any(k.lower() in text.lower() for k in keywords):
                combo.setCurrentIndex(i)
                return
        combo.setCurrentIndex(0)

    # ─────────────────────────── 计算 ───────────────────────────

    def run_calculation(self):
        if self.gdf is None:
            QMessageBox.warning(self, "提示", "请先导入 SHP 文件！")
            return

        try:
            id_col = self.combo_id.currentText()
            count_col = self.combo_count.currentText()
            dbh_col = self.combo_dbh.currentText()
            h_col = self.combo_height.currentText()
            euc_type = self.combo_type.currentText()
            rate_mode = self.combo_rate_mode.currentText()
            fixed_rate = self.spin_rate.value() / 100.0
            density = self.spin_density.value()
            default_dbh = self.spin_dbh.value()
            default_h = self.spin_height.value()

            self.results = []
            invalid = 0
            for idx, row in self.gdf.iterrows():
                try:
                    area_sqm = float(row.geometry.area)
                except Exception:
                    area_sqm = 0.0
                area_ha = area_sqm / 10000.0
                area_mu = area_sqm / 666.67
                if area_ha <= 0:
                    invalid += 1
                    continue

                sub_id = str(row[id_col]) if id_col in row and id_col != "自动估算" else str(idx + 1)

                if count_col == "自动估算" or count_col not in row:
                    count = int(area_ha * density)
                else:
                    try:
                        count = int(row[count_col])
                    except Exception:
                        count = int(area_ha * density)

                if dbh_col != "自动估算" and dbh_col in row:
                    try:
                        dbh = float(row[dbh_col])
                    except Exception:
                        dbh = default_dbh
                else:
                    dbh = default_dbh

                if h_col != "自动估算" and h_col in row:
                    try:
                        height = float(row[h_col])
                    except Exception:
                        height = default_h
                else:
                    height = default_h

                if count <= 0 or dbh <= 0:
                    invalid += 1
                    continue

                v_single = self.calculator.calculate_single_volume(euc_type, dbh, height)
                v_total = v_single * count
                rate = fixed_rate if rate_mode == "手动固定" else self.calculator.get_output_rate(euc_type, dbh)
                out_total = v_total * rate

                self.results.append({
                    "id": sub_id,
                    "area_mu": round(area_mu, 2),
                    "area_ha": round(area_ha, 4),
                    "count": count,
                    "dbh": round(dbh, 1),
                    "height": round(height, 1),
                    "vol": round(v_total, 2),
                    "out": round(out_total, 2),
                    "rate": round(rate * 100, 1),
                    "vol_ha": round(v_total / area_ha, 1) if area_ha > 0 else 0
                })

            if not self.results:
                QMessageBox.warning(self, "无有效数据", "没有可计算的小班，请检查字段映射或几何数据。")
                return

            self._compute_totals()
            self._fill_table()
            self._update_chart()
            self._save_history(euc_type)

            msg = f"已完成 {len(self.results)} 个小班的桉树专项计算"
            if invalid:
                msg += f" · 跳过 {invalid} 条无效几何 / 数据"
            show_toast(self, msg)

        except Exception as e:
            QMessageBox.critical(self, "计算错误", f"处理过程中出错: {str(e)}")

    def _compute_totals(self):
        total_area = sum(r["area_mu"] for r in self.results)
        total_vol = sum(r["vol"] for r in self.results)
        total_out = sum(r["out"] for r in self.results)
        total_count = sum(r["count"] for r in self.results)
        total_ha = sum(r["area_ha"] for r in self.results)
        avg_dbh = sum(r["dbh"] * r["count"] for r in self.results) / total_count if total_count else 0
        avg_h = sum(r["height"] * r["count"] for r in self.results) / total_count if total_count else 0
        avg_rate = total_out / total_vol * 100 if total_vol else 0

        self.summary = {
            "total_area_mu": total_area,
            "total_vol": total_vol,
            "total_out": total_out,
            "total_count": total_count,
            "total_ha": total_ha,
            "avg_dbh": avg_dbh,
            "avg_height": avg_h,
            "avg_rate": avg_rate,
            "subcomp_count": len(self.results)
        }

        self.card_area.lbl_value.setText(f"{total_area:.2f}")
        self.card_vol.lbl_value.setText(f"{round(total_vol):,}")
        self.card_out.lbl_value.setText(f"{round(total_out):,}")
        self.card_count.lbl_value.setText(f"{total_count:,}")
        self.card_dbh.lbl_value.setText(f"{avg_dbh:.1f}")
        self.card_height.lbl_value.setText(f"{avg_h:.1f}")
        self.card_rate.lbl_value.setText(f"{avg_rate:.1f}")
        self.card_subcomp.lbl_value.setText(str(len(self.results)))

    def _fill_table(self):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        for res in self.results:
            row = self.table.rowCount()
            self.table.insertRow(row)
            vals = [
                res["id"], f"{res['area_mu']:.2f}", f"{res['area_ha']:.3f}", str(res["count"]),
                f"{res['dbh']:.1f}", f"{res['height']:.1f}", f"{res['vol']:,.0f}",
                f"{res['out']:,.0f}", f"{res['rate']:.1f}", f"{res['vol_ha']:,.1f}"
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setData(Qt.ItemDataRole.UserRole, res)
                self.table.setItem(row, col, item)
        self.table.setSortingEnabled(True)
        self.table_empty.update_visibility()
        self._filter_rows(self.search_input.text())

    def _filter_rows(self, text):
        query = (text or "").strip().lower()
        shown = 0
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            key = item.text().lower() if item else ""
            visible = (query in key) if query else True
            self.table.setRowHidden(row, not visible)
            if visible:
                shown += 1
        self.lbl_shown.setText(f"{shown} / {self.table.rowCount()}")

    def _show_detail(self, item):
        res = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not res:
            return
        QMessageBox.information(
            self, f"小班 {res['id']} 详情",
            f"小班号：{res['id']}\n"
            f"面积：{res['area_mu']:.2f} 亩（{res['area_ha']:.4f} 公顷）\n"
            f"株数：{res['count']:,.0f} 株\n"
            f"平均胸径：{res['dbh']:.1f} cm\n"
            f"平均树高：{res['height']:.1f} m\n"
            f"蓄积量：{res['vol']:,.0f} m³\n"
            f"出材量：{res['out']:,.0f} m³\n"
            f"出材率：{res['rate']:.1f} %\n"
            f"每公顷蓄积：{res['vol_ha']:,.1f} m³"
        )

    # ─────────────────────────── 图表 ───────────────────────────

    def _update_chart(self):
        if not self.results:
            self.ax.clear()
            self.figure.patch.set_facecolor(C["card"])
            self.ax.set_facecolor(C["card"])
            self.ax.set_axis_off()
            self.ax.text(
                0.5, 0.5, "完成桉树专项计算后，图表将在这里展示",
                transform=self.ax.transAxes, ha="center", va="center",
                fontsize=12, color=C["text_muted"], fontname="Microsoft YaHei",
            )
            self.canvas.draw()
            return

        chart_type = self.combo_chart.currentIndex()
        self.ax.clear()
        self.ax.set_axis_on()
        self.figure.patch.set_facecolor(C["card"])
        self.ax.set_facecolor(C["card"])
        self.ax.set_axisbelow(True)
        self.ax.grid(axis="y", color="#E7ECE8", linewidth=0.8)
        self.ax.tick_params(axis="both", colors=C["text_secondary"], labelsize=9, length=0, pad=8)
        for side in ("top", "right"):
            self.ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            self.ax.spines[side].set_color(C["border"])
            self.ax.spines[side].set_linewidth(0.8)

        if chart_type == 0:
            ids = [r["id"] for r in self.results[:20]]
            vols = [r["vol"] for r in self.results[:20]]
            x = list(range(len(ids)))
            bars = self.ax.bar(
                x, vols, color=C["primary_light"], width=0.56,
                edgecolor="white", linewidth=1.2, zorder=3,
            )
            self._set_chart_categories(x, ids)
            self.ax.set_ylabel("蓄积量（立方米）", fontsize=10, color=C["text_secondary"], labelpad=10)
            self.ax.set_title("小班蓄积分布", fontsize=13, fontweight="bold", color=C["text_primary"], pad=16, fontname="Microsoft YaHei")
            for bar, v in zip(bars, vols):
                self.ax.annotate(
                    f"{v:,.0f}", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 6), textcoords="offset points", ha="center", va="bottom",
                    fontsize=9, color=C["text_primary"], fontname="Microsoft YaHei",
                )
            self.ax.margins(y=0.18)
        elif chart_type == 1:
            labels = [r["id"] for r in self.results[:12]]
            sizes = [r["area_mu"] for r in self.results[:12]]
            palette = [C["primary_light"], C["teal"], C["blue"], C["accent"], C["gold"], "#7B61A8"]
            wedges, _, _ = self.ax.pie(
                sizes, labels=None, autopct="%1.0f%%", pctdistance=0.78, startangle=90,
                colors=[palette[i % len(palette)] for i in range(len(sizes))],
                textprops={"fontsize": 9, "color": C["text_primary"], "fontname": "Microsoft YaHei"},
                wedgeprops={"width": 0.34, "edgecolor": "white", "linewidth": 2},
            )
            total_area = sum(sizes)
            self.ax.text(0, 0.06, f"{total_area:,.1f}", ha="center", va="center",
                         fontsize=16, fontweight="bold", color=C["text_primary"], fontname="Microsoft YaHei")
            self.ax.text(0, -0.17, "总面积（亩）", ha="center", va="center",
                         fontsize=9, color=C["text_muted"], fontname="Microsoft YaHei")
            self.ax.set_title("小班面积占比", fontsize=13, fontweight="bold", color=C["text_primary"], pad=16, fontname="Microsoft YaHei")
            self.ax.legend(
                wedges, [f"小班 {label}" for label in labels], loc="center left",
                bbox_to_anchor=(1.0, 0.5), frameon=False, fontsize=9,
                labelcolor=C["text_secondary"], prop={"family": "Microsoft YaHei", "size": 9},
            )
            self.ax.set_aspect("equal")
            self.figure.subplots_adjust(left=0.05, right=0.70, top=0.86, bottom=0.08)
        elif chart_type == 2:
            ids = [r["id"] for r in self.results[:15]]
            vols = [r["vol"] for r in self.results[:15]]
            outs = [r["out"] for r in self.results[:15]]
            x = list(range(len(ids)))
            self.ax.bar([i - 0.19 for i in x], vols, 0.34, label="蓄积量", color=C["primary_light"], edgecolor="white", linewidth=0.8, zorder=3)
            self.ax.bar([i + 0.19 for i in x], outs, 0.34, label="出材量", color=C["accent"], edgecolor="white", linewidth=0.8, zorder=3)
            self._set_chart_categories(x, ids)
            self.ax.set_ylabel("体积（立方米）", fontsize=10, color=C["text_secondary"], labelpad=10)
            self.ax.set_title("蓄积量与出材量对比", fontsize=13, fontweight="bold", color=C["text_primary"], pad=16, fontname="Microsoft YaHei")
            self.ax.legend(fontsize=9, frameon=False, loc="upper right", labelcolor=C["text_secondary"], prop={"family": "Microsoft YaHei", "size": 9})
            self.ax.margins(y=0.16)
        else:
            ids = [r["id"] for r in self.results[:20]]
            vol_ha = [r["vol_ha"] for r in self.results[:20]]
            x = list(range(len(ids)))
            self.ax.plot(
                x, vol_ha, marker="o", color=C["teal"], linewidth=2.4, markersize=6,
                markerfacecolor="white", markeredgewidth=2, zorder=3,
            )
            self._set_chart_categories(x, ids)
            self.ax.set_ylabel("每公顷蓄积（立方米 / 公顷）", fontsize=10, color=C["text_secondary"], labelpad=10)
            self.ax.set_title("单位面积蓄积趋势", fontsize=13, fontweight="bold", color=C["text_primary"], pad=16, fontname="Microsoft YaHei")
            for px, value in zip(x, vol_ha):
                self.ax.annotate(f"{value:,.1f}", (px, value), xytext=(0, 9), textcoords="offset points",
                                 ha="center", fontsize=8, color=C["text_secondary"], fontname="Microsoft YaHei")
            self.ax.margins(x=0.12, y=0.2)

        if chart_type != 1:
            self.figure.subplots_adjust(left=0.11, right=0.98, top=0.86, bottom=0.22)
        self.canvas.draw()

    def _set_chart_categories(self, positions, labels):
        self.ax.set_xticks(positions)
        rotation = 0 if len(labels) <= 4 else 30
        self.ax.set_xticklabels(labels, rotation=rotation, ha="right" if rotation else "center",
                                fontsize=9, color=C["text_secondary"], fontname="Microsoft YaHei")
        if len(labels) == 1:
            self.ax.set_xlim(-1.8, 1.8)
        elif labels:
            self.ax.set_xlim(-0.65, len(labels) - 0.35)

    # ─────────────────────────── 历史 / 导出 ───────────────────────────

    def _save_history(self, euc_type):
        total_ha = self.summary.get("total_ha", 0)
        history_data = {
            "basic_info": {
                "县(林场)": "田林县",
                "乡(分场)": "SHP导入",
                "村(站)": "",
                "林班": "多林班",
                "小班号": "多小班",
                "优势树种": euc_type,
                "小班面积(公顷)": total_ha,
                "species": euc_type
            },
            "survey_data": [],
            "update_info": {}
        }
        summary = {
            "total_accumulation": self.summary.get("total_vol", 0),
            "total_output": self.summary.get("total_out", 0),
            "vol_per_ha": self.summary.get("total_vol") / total_ha if total_ha else 0,
            "total_trees": self.summary.get("total_count", 0),
            "avg_dbh": self.summary.get("avg_dbh", 0),
            "avg_height": self.summary.get("avg_height", 0),
            "total_output_rate": self.summary.get("avg_rate", 0) / 100.0
        }
        try:
            self.data_manager.save_history(history_data, self.results, summary)
        except Exception as e:
            print(f"保存桉树历史失败: {e}")

    def copy_summary(self):
        if not self.results:
            QMessageBox.warning(self, "提示", "请先进行计算！")
            return
        s = self.summary
        text = (
            f"桉树专项计算结果\n"
            f"共 {s['subcomp_count']} 个小班\n"
            f"总面积：{s['total_area_mu']:,.2f} 亩\n"
            f"总株数：{s['total_count']:,.0f} 株\n"
            f"总蓄积：{s['total_vol']:,.0f} m³\n"
            f"总出材：{s['total_out']:,.0f} m³\n"
            f"平均胸径：{s['avg_dbh']:.1f} cm\n"
            f"平均树高：{s['avg_height']:.1f} m\n"
            f"平均出材率：{s['avg_rate']:.1f} %"
        )
        QApplication.clipboard().setText(text)
        show_toast(self, "汇总结果已复制到剪贴板")

    def export_results(self):
        if not self.results:
            QMessageBox.warning(self, "提示", "请先进行计算！")
            return
        import pandas as pd
        from PyQt6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getSaveFileName(
            self, "保存桉树专项统计表", "桉树专项调查统计表.xlsx", "Excel Files (*.xlsx)"
        )
        if not path:
            return

        detail_df = pd.DataFrame(self.results)
        detail_df.columns = ["小班号", "面积(亩)", "面积(公顷)", "株数", "平均胸径(cm)",
                             "平均树高(m)", "蓄积量(m³)", "出材量(m³)", "出材率(%)", "每公顷蓄积"]

        s = self.summary
        summary_rows = [
            ["统计项", "数值"],
            ["涉及小班", s.get("subcomp_count", 0)],
            ["总面积(亩)", f"{s.get('total_area_mu', 0):,.2f}"],
            ["总株数", f"{s.get('total_count', 0):,.0f}"],
            ["总蓄积(m³)", f"{s.get('total_vol', 0):,.2f}"],
            ["总出材(m³)", f"{s.get('total_out', 0):,.2f}"],
            ["平均胸径(cm)", f"{s.get('avg_dbh', 0):.1f}"],
            ["平均树高(m)", f"{s.get('avg_height', 0):.1f}"],
            ["平均出材率(%)", f"{s.get('avg_rate', 0):.1f}"],
        ]
        summary_df = pd.DataFrame(summary_rows[1:], columns=summary_rows[0])

        try:
            with pd.ExcelWriter(path, engine="openpyxl") as writer:
                summary_df.to_excel(writer, sheet_name="汇总", index=False)
                detail_df.to_excel(writer, sheet_name="明细", index=False)
            show_toast(self, f"汇总与明细已保存至 {path}")
        except Exception as e:
            # 引擎不可用时回退到单表导出
            try:
                detail_df.to_excel(path, index=False)
                show_toast(self, f"明细数据已保存至 {path}")
            except Exception as e2:
                QMessageBox.critical(self, "导出失败", f"{str(e)}\n{str(e2)}")
