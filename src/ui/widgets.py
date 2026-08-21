# -*- coding: utf-8 -*-
"""主窗口 - 整合所有页面模块 (支持多小班)"""

import sys
import os
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QListWidget, QStackedWidget, QStatusBar, QLabel, QListWidgetItem,
    QFileDialog, QMessageBox, QScrollArea, QFrame
)
from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtGui import QFont, QIcon

from src.ui.styles import C, RADIUS, nav_stylesheet, page_stylesheet
from src.ui.components.modern_widgets import (
    ModernButton, GhostButton, SecondaryButton, StatCard
)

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

from src.core.calculator import Calculator
from src.core.data_manager import DataManager
from src.core.app_config import AppConfig
from src.core.exporter import Exporter


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("伐区调查管理系统 V3.0")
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
        self.pending_edit_filename = None  # 历史记录编辑时保存原文件名

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── 左侧导航栏 ──
        self.nav_bar = QListWidget()
        self.nav_bar.setFixedWidth(210)
        self.nav_bar.setObjectName("navBar")
        self.nav_bar.setStyleSheet(nav_stylesheet())

        nav_items = [
            ("🏠  首页", 0),
            ("📁  模版库", 1),
            ("📝  数据录入", 2),
            ("📊  计算结果", 3),
            ("📈  图表分析", 4),
            ("💾  历史记录", 5),
            ("📤  报表导出", 6),
            ("🌲  桉树专项", 7),
            ("📖  操作指引", 8),
            ("⚙️  系统设置", 9),
        ]
        for text, idx in nav_items:
            item = QListWidgetItem(text)
            item.setSizeHint(QSize(200, 48))
            item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            self.nav_bar.addItem(item)

        main_layout.addWidget(self.nav_bar)

        # ── 右侧内容区 ──
        self.stack = QStackedWidget()
        self.stack.setStyleSheet(page_stylesheet())

        # 各页面
        self.home_widget = HomeWidget(self.data_manager, reports_dir=self.exporter.output_dir)
        self.template_widget = TemplateMgmtWidget(self.data_manager)
        self.entry_widget = DataEntryWidget(self.data_manager)
        self.calc_widget = CalculationPreviewWidget()
        self.chart_widget = self._build_chart_widget()
        self.history_widget = HistoryMgmtWidget(self.data_manager)
        self.export_widget = ExportWidget(self.exporter, app_config=self.app_config)
        self.settings_widget = SettingsWidget(
            self.app_config, self.calculator, self.data_manager
        )
        self.eucalyptus_widget = EucalyptusCalcWidget(
            self.data_manager, self.calculator, self.exporter
        )
        self.steps_widget = OperationStepsWidget()
        self.steps_widget.step_changed.connect(self._on_step_goto)

        pages = [
            self.home_widget,
            self.template_widget,
            self.entry_widget,
            self.calc_widget,
            self.chart_widget,
            self.history_widget,
            self.export_widget,
            self.eucalyptus_widget,
            self.steps_widget,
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
                background: {C['surface']};
                border-top: 1px solid {C['border_light']};
                color: {C['text_muted']};
                font-size: 11px;
            }}
        """)
        self.statusBar().showMessage("欢迎使用伐区调查管理系统 V3.0")

    def _build_chart_widget(self):
        """图表分析页 — 高级暗色森林主题，滚动图表"""
        return ChartAnalysisWidget()

    def _connect_signals(self):
        # 导航切换
        self.nav_bar.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav_bar.currentRowChanged.connect(self._on_nav_changed)
        self.nav_bar.setCurrentRow(0)

        # 计算按钮
        self.entry_widget.btn_calc.clicked.connect(self.perform_calculation)
        self.entry_widget.btn_save.clicked.connect(self.save_current_data)

        # 首页
        self.home_widget.btn_new.clicked.connect(lambda: self.nav_bar.setCurrentRow(1))
        self.home_widget.btn_history.clicked.connect(lambda: self.nav_bar.setCurrentRow(5))
        self.home_widget.btn_euca.clicked.connect(lambda: self.nav_bar.setCurrentRow(7))
        self.home_widget.recent_list.itemDoubleClicked.connect(self.load_from_recent)

        # 计算预览页按钮
        self.calc_widget.btn_recalc.clicked.connect(lambda: self.nav_bar.setCurrentRow(2))
        self.calc_widget.btn_export.clicked.connect(self.handle_export)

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
            lambda: self.nav_bar.setCurrentRow(1)
        )

    def _on_step_goto(self, action):
        """根据操作步骤跳转到对应页面"""
        nav_map = {
            "template": 1,
            "entry": 2,
            "calc": 3,
            "chart": 4,
            "export": 6,
        }
        if action in nav_map:
            self.nav_bar.setCurrentRow(nav_map[action])

    def _on_nav_changed(self, index):
        self.nav_bar.setStyleSheet(nav_stylesheet(index))
        if index == 0:
            self.home_widget.refresh_recent()
            self.home_widget.refresh_stats()

    def _on_settings_changed(self, config):
        self.data_manager.set_data_dir(config.resolve_data_dir())
        self.exporter.set_output_dir(config.resolve_report_dir())
        self.exporter.reload_personnel()
        self.calculator.reload_formulas()
        self.home_widget.reports_dir = self.exporter.output_dir
        self.export_widget.lbl_path.setText(self.exporter.output_dir)
        self.home_widget.refresh_stats()
        self.history_widget.refresh_history()

    # ── 业务方法 ──

    def save_current_data(self):
        all_data = self.entry_widget.gather_data_from_ui()
        if not all_data:
            QMessageBox.warning(self, "错误", "无有效数据可保存！")
            return
        
        self.all_subcomps_data = all_data

        # 如果是从历史记录编辑进入的，删除旧文件后再保存
        if self.pending_edit_filename:
            old_path = os.path.join(self.data_manager.data_dir, self.pending_edit_filename)
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception as e:
                    print(f"删除旧历史记录失败: {e}")
            self.pending_edit_filename = None

        self.data_manager.save_multi_subcomps(
            all_data,
            results=self.all_subcomps_results,
            summaries=self.all_subcomps_summary
        )
        QMessageBox.information(self, "保存成功", f"已保存 {len(all_data)} 个小班的数据！")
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
        """编辑历史记录：加载到录入页并记住原文件名，保存时覆盖旧记录"""
        if not item:
            return
        self.pending_edit_filename = item.get('filename')
        self.apply_history_item(item)
        self.statusBar().showMessage("已加载记录到数据录入页，修改后点击保存即可覆盖原记录")

    def apply_history_item(self, item):
        if not item:
            return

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

        self.nav_bar.setCurrentRow(2)
        QMessageBox.information(self, "加载成功", f"调查数据已加载，共 {len(all_data)} 个小班。")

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

        # 保存为一条多小班历史记录（不再拆成单条）
        self.data_manager.save_multi_subcomps(self.all_subcomps_data, all_results, all_summaries)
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
        self.nav_bar.setCurrentRow(3)
        self.statusBar().showMessage(f"计算成功！共 {len(all_results)} 个小班")
        
        QMessageBox.information(
            self, 
            "计算完成", 
            f"已成功计算 {len(all_results)} 个小班！\n\n"
            f"总计蓄积: {sum(s['total_accumulation'] for s in all_summaries.values()):.2f} m³\n"
            f"总出材量: {sum(s['total_output'] for s in all_summaries.values()):.2f} m³"
        )

    def gather_data_from_ui(self):
        """收集UI数据（兼容旧接口）"""
        all_data = self.entry_widget.gather_data_from_ui()
        if all_data:
            return all_data[0] if len(all_data) == 1 else None
        return None

    def update_calc_preview(self, results, summary):
        """更新计算预览"""
        if not results or not summary:
            self.calc_widget.card_acc.lbl_value.setText("0.00")
            self.calc_widget.card_ha.lbl_value.setText("0.00")
            self.calc_widget.card_out.lbl_value.setText("0.00")
            self.calc_widget.card_rate.lbl_value.setText("0.0%")
            self.calc_widget.table.setRowCount(0)
            return
        
        acc = summary.get('total_accumulation', 0.0)
        out = summary.get('total_output', 0.0)
        self.calc_widget.card_acc.lbl_value.setText(f"{round(acc):,}")
        self.calc_widget.card_ha.lbl_value.setText(f"{summary.get('vol_per_ha', 0.0):.2f}")
        self.calc_widget.card_out.lbl_value.setText(f"{round(out):,}")
        rate = summary.get('total_output_rate', 0.0)
        self.calc_widget.card_rate.lbl_value.setText(f"{rate*100:.1f}%")
        
        self.calc_widget.update_table(results)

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

        try:
            exported_files = []
            selected = [self.export_widget.list_reports.item(i)
                        for i in range(self.export_widget.list_reports.count())]
            for item in selected:
                if item.checkState() == Qt.CheckState.Checked:
                    name = item.text()
                    fp = ""
                    if "登记簿" in name:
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

            if is_preview:
                for f in exported_files:
                    os.startfile(f)
            else:
                QMessageBox.information(
                    self, "导出成功",
                    f"已成功导出 {len(exported_files)} 个报表至:\n{self.exporter.output_dir}"
                )
                # 只在目录存在时打开
                if os.path.exists(self.exporter.output_dir):
                    os.startfile(self.exporter.output_dir)

        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"导出过程中出错: {str(e)}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
