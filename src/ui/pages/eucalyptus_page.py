# -*- coding: utf-8 -*-
"""桉树专项计算页（整合版）"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox,
    QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox,
    QGridLayout, QFrame, QComboBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

from src.ui.components.modern_widgets import (
    ModernButton, ModernComboBox, ModernSpinBox, StatCard, DataTable
)
from src.ui.styles import C, RADIUS


class EucalyptusCalcWidget(QWidget):
    def __init__(self, data_manager, calculator, exporter, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self.calculator = calculator
        self.exporter = exporter
        self.gdf = None
        self.results = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(16)

        title = QLabel("桉树专项计算（SHP图层导入）")
        title.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(title)

        # 导入区
        import_card = QFrame()
        import_card.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        import_layout = QGridLayout(import_card)
        import_layout.setContentsMargins(20, 16, 20, 16)
        import_layout.setSpacing(12)

        self.btn_import = ModernButton("导入 SHP 图层", color=C["primary"])
        self.btn_import.clicked.connect(self.import_shp)
        import_layout.addWidget(self.btn_import, 0, 0, 1, 2)

        self.lbl_file = QLabel("未选择文件")
        self.lbl_file.setStyleSheet(f"color: {C['text_muted']}; font-size: 12px;")
        import_layout.addWidget(self.lbl_file, 0, 2, 1, 2)

        import_layout.addWidget(QLabel("小班号字段:"), 1, 0)
        self.combo_id = ModernComboBox()
        import_layout.addWidget(self.combo_id, 1, 1)
        import_layout.addWidget(QLabel("株数字段:"), 1, 2)
        self.combo_count = ModernComboBox()
        import_layout.addWidget(self.combo_count, 1, 3)
        import_layout.addWidget(QLabel("平均胸径:"), 2, 0)
        self.combo_dbh = ModernComboBox()
        import_layout.addWidget(self.combo_dbh, 2, 1)
        import_layout.addWidget(QLabel("平均树高:"), 2, 2)
        self.combo_height = ModernComboBox()
        import_layout.addWidget(self.combo_height, 2, 3)

        layout.addWidget(import_card)

        # 参数配置区
        param_card = QFrame()
        param_card.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        param_layout = QHBoxLayout(param_card)
        param_layout.setContentsMargins(20, 14, 20, 14)
        param_layout.setSpacing(16)

        param_layout.addWidget(QLabel("<b>桉树类型:</b>"))
        self.combo_type = ModernComboBox()
        self.combo_type.addItems(["尾叶桉", "巨桉", "其他桉树"])
        param_layout.addWidget(self.combo_type)

        param_layout.addWidget(QLabel("<b>预设出材率(%):</b>"))
        self.spin_rate = ModernSpinBox()
        self.spin_rate.setRange(1, 100)
        self.spin_rate.setValue(74)
        param_layout.addWidget(self.spin_rate)

        param_layout.addStretch()

        self.btn_run = ModernButton("开始专项计算", color=C["accent"])
        self.btn_run.clicked.connect(self.run_calculation)
        param_layout.addWidget(self.btn_run)

        layout.addWidget(param_card)

        # 结果区
        result_card = QFrame()
        result_card.setStyleSheet(f"""
            QFrame {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        result_layout = QVBoxLayout(result_card)
        result_layout.setContentsMargins(20, 16, 20, 16)
        result_layout.setSpacing(12)

        # 统计卡片
        cards_row = QHBoxLayout()
        self.card_area = StatCard.create_green("总面积(亩)", "0.00", "亩")
        self.card_vol = StatCard.create_blue("总蓄积(m³)", "0.00", "m³")
        self.card_out = StatCard.create_accent("总出材(m³)", "0.00", "m³")
        cards_row.addWidget(self.card_area)
        cards_row.addWidget(self.card_vol)
        cards_row.addWidget(self.card_out)
        result_layout.addLayout(cards_row)

        # 结果表格
        self.table = DataTable()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(["小班号", "面积(亩)", "面积(公顷)", "株数", "蓄积量", "出材量", "每公顷蓄积"])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for i in range(7):
            self.table.setColumnWidth(i, 110)
        result_layout.addWidget(self.table)

        # 图表
        self.figure, self.ax = plt.subplots(figsize=(6, 3))
        self.canvas = FigureCanvas(self.figure)
        result_layout.addWidget(self.canvas)

        layout.addWidget(result_card)

        # 导出按钮
        self.btn_export = ModernButton("导出桉树专项报表", color=C["blue"])
        self.btn_export.clicked.connect(self.export_results)
        layout.addWidget(self.btn_export)
        layout.addStretch()

    def import_shp(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "选择 SHP 文件", "", "Shapefiles (*.shp)")
        if file_path:
            try:
                self.gdf = gpd.read_file(file_path)
                self.lbl_file.setText(f"✓ {len(self.gdf)} 个几何对象")
                self.lbl_file.setStyleSheet(f"color: {C['success']}; font-size: 12px;")

                fields = list(self.gdf.columns)
                for combo in [self.combo_id, self.combo_count, self.combo_dbh, self.combo_height]:
                    combo.clear()
                    combo.addItems(["自动估算"] + fields)

                for combo in [self.combo_id]:
                    for i in range(combo.count()):
                        if "ID" in combo.itemText(i).upper() or "小班" in combo.itemText(i):
                            combo.setCurrentIndex(i + 1)  # +1 for "自动估算"

                QMessageBox.information(self, "导入成功", f"已读取 {len(self.gdf)} 个小班数据。")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"读取 SHP 失败: {str(e)}")

    def run_calculation(self):
        if self.gdf is None:
            QMessageBox.warning(self, "提示", "请先导入 SHP 文件！")
            return

        try:
            self.results = []
            id_col = self.combo_id.currentText()
            count_col = self.combo_count.currentText()
            dbh_col = self.combo_dbh.currentText()
            h_col = self.combo_height.currentText()
            euc_type = self.combo_type.currentText()
            rate = self.spin_rate.value() / 100.0

            total_area_mu = 0
            total_vol = 0
            total_out = 0

            for idx, row in self.gdf.iterrows():
                area_sqm = row.geometry.area
                area_ha = area_sqm / 10000.0
                area_mu = area_sqm / 666.67

                sub_id = str(row[id_col]) if id_col in row else str(idx + 1)

                if count_col == "自动估算" or count_col not in row:
                    count = int(area_ha * 1500)
                else:
                    count = int(row[count_col])

                dbh = float(row[dbh_col]) if dbh_col != "自动估算" and dbh_col in row else 14.72
                height = float(row[h_col]) if h_col != "自动估算" and h_col in row else 12.1

                v_single = self.calculator.calculate_single_volume(euc_type, dbh, height)
                v_total = v_single * count
                out_total = v_total * rate

                self.results.append({
                    "id": sub_id,
                    "area_mu": area_mu,
                    "area_ha": area_ha,
                    "count": count,
                    "vol": v_total,
                    "out": out_total,
                    "vol_ha": v_total / area_ha if area_ha > 0 else 0
                })
                total_area_mu += area_mu
                total_vol += v_total
                total_out += out_total

            # 更新UI
            self.card_area.lbl_value.setText(f"{total_area_mu:.2f}")
            self.card_vol.lbl_value.setText(f"{round(total_vol):,}")
            self.card_out.lbl_value.setText(f"{round(total_out):,}")

            self.table.setRowCount(0)
            for res in self.results:
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(res['id']))
                self.table.setItem(row, 1, QTableWidgetItem(f"{res['area_mu']:.2f}"))
                self.table.setItem(row, 2, QTableWidgetItem(f"{res['area_ha']:.3f}"))
                self.table.setItem(row, 3, QTableWidgetItem(str(res['count'])))
                self.table.setItem(row, 4, QTableWidgetItem(f"{round(res['vol']):,}"))
                self.table.setItem(row, 5, QTableWidgetItem(f"{round(res['out']):,}"))
                self.table.setItem(row, 6, QTableWidgetItem(f"{res['vol_ha']:.1f}"))

            # 图表
            self.ax.clear()
            ids = [r['id'] for r in self.results[:15]]
            vols = [r['vol'] for r in self.results[:15]]
            self.ax.bar(ids, vols, color=C['primary'])
            self.ax.set_title("桉树小班蓄积分布", fontsize=12, fontweight='bold')
            self.ax.set_ylabel("蓄积量 (m³)", fontsize=10)
            self.figure.tight_layout()
            self.canvas.draw()

            # 保存历史
            history_data = {
                "basic_info": {
                    "县(林场)": "田林县",
                    "乡(分场)": "SHP导入",
                    "村(站)": "",
                    "林班": "多林班",
                    "小班号": "多小班",
                    "优势树种": euc_type,
                    "小班面积(公顷)": total_area_mu / 15.0,
                    "species": euc_type
                },
                "survey_data": [],
                "update_info": {}
            }
            summary = {
                "total_accumulation": total_vol,
                "total_output": total_out,
                "vol_per_ha": total_vol / (total_area_mu / 15.0) if total_area_mu > 0 else 0
            }
            self.data_manager.save_history(history_data, self.results, summary)

            QMessageBox.information(self, "计算完成", f"已完成 {len(self.results)} 个小班的桉树专项计算。")

        except Exception as e:
            QMessageBox.critical(self, "计算错误", f"处理过程中出错: {str(e)}")

    def export_results(self):
        if not self.results:
            QMessageBox.warning(self, "提示", "请先进行计算！")
            return
        from PyQt6.QtWidgets import QFileDialog
        import pandas as pd
        path, _ = QFileDialog.getSaveFileName(
            self, "保存桉树专项统计表", "桉树专项调查统计表.xlsx", "Excel Files (*.xlsx)"
        )
        if path:
            df = pd.DataFrame(self.results)
            df.columns = ["小班号", "面积(亩)", "面积(公顷)", "株数", "蓄积量", "出材量", "每公顷蓄积"]
            df.to_excel(path, index=False)
            QMessageBox.information(self, "导出成功", f"结果已保存至:\n{path}")
