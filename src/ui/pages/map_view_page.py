# -*- coding: utf-8 -*-
"""天地图小班定位与矢量图层查看页。"""

import html
import json
import math
import os
import shutil
import uuid
from collections import defaultdict
from urllib.parse import quote

import geopandas as gpd
import pandas as pd
from shapely.geometry import box, mapping, shape

from PyQt6.QtCore import QObject, Qt, QUrl, QItemSelectionModel, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QComboBox, QDoubleSpinBox, QFileDialog, QMessageBox, QFrame,
    QGridLayout, QGroupBox, QTabWidget, QListWidget, QListWidgetItem,
    QSplitter, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QColorDialog, QInputDialog, QMenu
)
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView

from src.core.credential_store import CredentialStore, CredentialStoreError
from src.core.data_quality import DataQualityChecker
from src.ui.styles import C, table_stylesheet
from src.ui.components.toast import show_toast


_KEY_NAME = "tianditu-map-tk"
_CENTER = (106.23, 24.29)  # 田林县附近；导入图层后自动缩放到图层范围。


class _MapCredentialStore(CredentialStore):
    """使用与 AI 凭据分开的 Windows 凭据命名空间。"""

    TARGET_PREFIX = "ForestSurveySystem/Map/"


def _native(value):
    """将常见的 numpy / pandas 属性值转换为 JSON 可序列化类型。"""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            pass
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


class _MapBridge(QObject):
    feature_selected = pyqtSignal(str, str)
    selection_bounds = pyqtSignal(float, float, float, float)
    map_error = pyqtSignal(str)

    @pyqtSlot(str, str)
    def selectFeature(self, layer_id, row_id):
        self.feature_selected.emit(layer_id, row_id)

    @pyqtSlot(float, float, float, float)
    def selectBounds(self, west, south, east, north):
        self.selection_bounds.emit(west, south, east, north)

    @pyqtSlot(str)
    def reportError(self, message):
        self.map_error.emit(message)


class MapViewPage(QWidget):
    """管理矢量图层并编辑内存副本，源文件仅在另存为时输出新文件。"""

    def __init__(self, parent=None, quality_data_provider=None, app_config=None):
        super().__init__(parent)
        self._quality_data_provider = quality_data_provider
        self.app_config = app_config
        self._gdf = None
        self._results_by_id = {}
        self._result_id_field = ""
        self._features = []
        self._source_name = ""
        self._source_path = ""
        self._default_species = "未填写"
        self._load_error_shown = False
        self._web_ready = False
        self._location_permission_granted = False
        self._layers = []
        self._active_layer_id = None
        self._updating_table = False
        self._table_row_ids = []
        self._selection_layer_id = None
        self._selection_ids = set()
        self._build_ui()
        self._manifest_path = self._get_manifest_path()
        self._restore_persisted_layers()
        self._load_saved_key()
        if self.app_config:
            self.app_config.add_listener(self._on_app_config_changed)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        heading = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("伐区空间分布图")
        title.setStyleSheet(f"font-size:20px;font-weight:700;color:{C['text_primary']}")
        subtitle = QLabel("小班空间定位 · 专题分级着色 · 质检状态查看")
        subtitle.setStyleSheet(f"font-size:11px;color:{C['text_muted']}")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        heading.addLayout(title_box)
        heading.addStretch()
        self.btn_eucalyptus = QPushButton("载入桉树专项图层")
        self.btn_import = QPushButton("＋ 添加矢量图层")
        self.btn_select_subcomps = QPushButton("框选小班")
        self.btn_select_subcomps.setCheckable(True)
        self.btn_select_subcomps.setEnabled(False)
        self.btn_clear_selection = QPushButton("清除选择")
        self.btn_clear_selection.setEnabled(False)
        for button in (self.btn_eucalyptus, self.btn_import, self.btn_select_subcomps, self.btn_clear_selection):
            button.setMinimumHeight(36)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet("QPushButton{background:#fff;border:1px solid #cbd9cf;border-radius:9px;padding:0 12px;color:#244936;font-weight:600} QPushButton:hover{background:#eef6ef;border-color:#78a486}")
        self.btn_eucalyptus.clicked.connect(self.load_eucalyptus_source)
        self.btn_import.clicked.connect(self.import_shapefile)
        heading.addWidget(self.btn_eucalyptus)
        heading.addWidget(self.btn_import)
        heading.addWidget(self.btn_select_subcomps)
        heading.addWidget(self.btn_clear_selection)
        root.addLayout(heading)

        body = QHBoxLayout()
        body.setSpacing(10)
        root.addLayout(body, 1)

        self.web = QWebEngineView()
        self.web.setMinimumWidth(300)
        self.web.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        self.web.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        self.channel = QWebChannel(self.web.page())
        self.bridge = _MapBridge(self)
        self.channel.registerObject("mapBridge", self.bridge)
        self.web.page().setWebChannel(self.channel)
        self.web.loadFinished.connect(self._on_map_loaded)
        self.web.page().featurePermissionRequested.connect(self._on_feature_permission_requested)
        self.bridge.feature_selected.connect(self._show_feature)
        self.bridge.selection_bounds.connect(self._select_features_in_bounds)
        self.bridge.map_error.connect(self._show_map_error)
        self._show_map_placeholder()

        center_splitter = QSplitter(Qt.Orientation.Vertical)
        self.center_splitter = center_splitter
        center_splitter.setChildrenCollapsible(False)
        center_splitter.addWidget(self.web)
        table_panel = QFrame()
        self.table_panel = table_panel
        table_panel.setStyleSheet("QFrame{background:#fff;border:1px solid #e0e8e2;border-radius:10px}")
        table_layout = QVBoxLayout(table_panel)
        table_layout.setContentsMargins(10, 8, 10, 8)
        table_layout.setSpacing(6)
        table_toolbar = QHBoxLayout()
        table_title = QLabel("属性表")
        table_title.setStyleSheet("font-weight:700;color:#244936")
        table_toolbar.addWidget(table_title)
        table_help = QLabel("双击单元格可编辑 · 选择记录可定位地图")
        table_help.setStyleSheet("font-size:10px;color:#829087")
        table_toolbar.addWidget(table_help)
        self.lbl_table_layer = QLabel("未选择图层")
        self.lbl_table_layer.setStyleSheet("font-size:10px;color:#829087")
        table_toolbar.addWidget(self.lbl_table_layer)
        table_toolbar.addStretch(1)
        self.table_search = QLineEdit()
        self.table_search.setPlaceholderText("搜索属性…")
        self.table_search.setMaximumWidth(220)
        table_toolbar.addWidget(self.table_search)
        table_layout.addLayout(table_toolbar)
        field_toolbar = QHBoxLayout()
        self.btn_add_field = QPushButton("新增字段")
        self.btn_rename_field = QPushButton("重命名字段")
        self.btn_delete_field = QPushButton("删除字段")
        self.btn_save_layer = QPushButton("另存为 GeoPackage")
        self.btn_close_table = QPushButton("收起属性表")
        for button in (self.btn_add_field, self.btn_rename_field, self.btn_delete_field, self.btn_save_layer, self.btn_close_table):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet("QPushButton{background:#f5f8f5;border:1px solid #dce6de;border-radius:7px;padding:5px 8px;color:#31543c} QPushButton:hover{background:#eaf3eb}")
            field_toolbar.addWidget(button)
        table_layout.addLayout(field_toolbar)
        self.attribute_table = QTableWidget(0, 0)
        self.attribute_table.setAlternatingRowColors(True)
        self.attribute_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.attribute_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.attribute_table.setSortingEnabled(True)
        self.attribute_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.attribute_table.horizontalHeader().setStretchLastSection(True)
        self.attribute_table.verticalHeader().setVisible(False)
        self.attribute_table.setStyleSheet(table_stylesheet())
        table_layout.addWidget(self.attribute_table, 1)
        center_splitter.addWidget(table_panel)
        center_splitter.setCollapsible(1, True)
        center_splitter.setSizes([1000, 0])
        table_panel.hide()
        body.addWidget(center_splitter, 1)

        self.right_tabs = QTabWidget()
        self.right_tabs.setFixedWidth(310)
        self.right_tabs.setStyleSheet("QTabWidget::pane{border:1px solid #e0e8e2;border-radius:10px;background:#fff} QTabBar::tab{padding:8px 12px;color:#607166;background:#f3f6f3;border:1px solid #e2e9e3;border-bottom:0;border-top-left-radius:7px;border-top-right-radius:7px} QTabBar::tab:selected{background:#fff;color:#174b2b;font-weight:700}")
        self.layer_page = QWidget()
        layer_layout = QVBoxLayout(self.layer_page)
        layer_layout.setContentsMargins(10, 10, 10, 10)
        layer_layout.setSpacing(7)
        layer_heading = QLabel("图层目录")
        layer_heading.setStyleSheet("font-weight:700;color:#244936")
        layer_layout.addWidget(layer_heading)
        self.layer_list = QListWidget()
        self.layer_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.layer_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.layer_list.setStyleSheet("QListWidget{border:1px solid #e4ebe5;border-radius:8px;padding:3px} QListWidget::item{padding:8px 5px;border-bottom:1px solid #f0f3f0} QListWidget::item:selected{background:#eaf3eb;color:#174b2b;border-radius:5px}")
        layer_layout.addWidget(self.layer_list, 1)
        layer_hint = QLabel("右键图层可打开操作菜单")
        layer_hint.setStyleSheet("font-size:10px;color:#829087;padding:4px")
        layer_layout.addWidget(layer_hint)
        self.lbl_layer = QLabel("尚未载入图层")
        self.lbl_layer.setWordWrap(True)
        self.lbl_layer.setStyleSheet("color:#748278;font-size:10px;padding:4px")
        layer_layout.addWidget(self.lbl_layer)
        self.right_tabs.addTab(self.layer_page, "图层")

        filter_page = QWidget()
        filter_layout = QVBoxLayout(filter_page)
        filter_layout.setContentsMargins(12, 12, 12, 12)
        filter_layout.setSpacing(7)
        filter_layout.addWidget(self._small_label("树种"))
        self.species_filter = QComboBox()
        self.species_filter.addItem("全部树种")
        filter_layout.addWidget(self.species_filter)
        filter_layout.addWidget(self._small_label("面积范围（公顷）"))
        self.area_min = QDoubleSpinBox()
        self.area_min.setRange(0, 1_000_000)
        self.area_min.setDecimals(2)
        self.area_min.setSpecialValueText("最小值")
        self.area_max = QDoubleSpinBox()
        self.area_max.setRange(0, 1_000_000)
        self.area_max.setDecimals(2)
        self.area_max.setSpecialValueText("最大值")
        area_row = QHBoxLayout()
        area_row.addWidget(self.area_min)
        area_row.addWidget(self.area_max)
        filter_layout.addLayout(area_row)
        filter_layout.addWidget(self._small_label("蓄积量范围（立方米）"))
        self.vol_min = QDoubleSpinBox()
        self.vol_min.setRange(0, 100_000_000)
        self.vol_min.setDecimals(1)
        self.vol_min.setSpecialValueText("最小值")
        self.vol_max = QDoubleSpinBox()
        self.vol_max.setRange(0, 100_000_000)
        self.vol_max.setDecimals(1)
        self.vol_max.setSpecialValueText("最大值")
        vol_row = QHBoxLayout()
        vol_row.addWidget(self.vol_min)
        vol_row.addWidget(self.vol_max)
        filter_layout.addLayout(vol_row)
        filter_layout.addWidget(self._small_label("专题着色"))
        self.color_mode = QComboBox()
        self.color_mode.addItems(["按蓄积量", "按面积", "按出材量", "按树种", "按质检状态", "统一颜色"])
        filter_layout.addWidget(self.color_mode)
        filter_layout.addWidget(self._small_label("分级方式"))
        self.classification_method = QComboBox()
        self.classification_method.addItems(["等距分级", "分位数分级"])
        filter_layout.addWidget(self.classification_method)
        filter_layout.addWidget(self._small_label("分级数"))
        self.class_count = QComboBox()
        self.class_count.addItems(["3 级", "5 级", "7 级"])
        self.class_count.setCurrentText("5 级")
        filter_layout.addWidget(self.class_count)
        filter_layout.addWidget(self._small_label("天地图底图"))
        self.basemap_type = QComboBox()
        self.basemap_type.addItems(["矢量底图", "卫星影像", "卫星影像 + 道路地名"])
        self.basemap_type.setCurrentIndex(2)
        filter_layout.addWidget(self.basemap_type)
        self.btn_filter = QPushButton("应用筛选")
        self.btn_filter.setStyleSheet("QPushButton{background:#174b2b;color:white;border:0;border-radius:8px;padding:9px;font-weight:600} QPushButton:hover{background:#23633a}")
        self.btn_filter.clicked.connect(self._apply_filters)
        filter_layout.addWidget(self.btn_filter)
        self.lbl_count = QLabel("等待图层数据")
        self.lbl_count.setStyleSheet("font-size:10px;color:#849188")
        filter_layout.addWidget(self.lbl_count)
        filter_layout.addStretch(1)

        key_group = QGroupBox("天地图密钥")
        key_group.setStyleSheet("QGroupBox{border:1px solid #e1e9e3;border-radius:9px;margin-top:8px;padding:9px 7px 7px;color:#577060;font-size:11px} QGroupBox::title{subcontrol-origin:margin;left:8px;padding:0 3px}")
        key_layout = QVBoxLayout(key_group)
        key_layout.setContentsMargins(5, 5, 5, 5)
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("粘贴天地图 tk")
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        key_layout.addWidget(self.key_input)
        key_buttons = QHBoxLayout()
        self.btn_save_key = QPushButton("安全保存")
        self.btn_clear_key = QPushButton("清除")
        key_buttons.addWidget(self.btn_save_key)
        key_buttons.addWidget(self.btn_clear_key)
        key_layout.addLayout(key_buttons)
        self.lbl_key = QLabel("密钥仅保存在本机凭据管理器")
        self.lbl_key.setWordWrap(True)
        self.lbl_key.setStyleSheet("font-size:9px;color:#829087")
        key_layout.addWidget(self.lbl_key)
        self.btn_save_key.clicked.connect(self.save_key)
        self.btn_clear_key.clicked.connect(self.clear_key)
        filter_layout.addWidget(key_group)
        self.right_tabs.addTab(filter_page, "筛选")

        detail_page = QWidget()
        right_layout = QVBoxLayout(detail_page)
        right_layout.setContentsMargins(12, 12, 12, 12)
        right_layout.setSpacing(8)
        detail_title = QLabel("小班详情")
        detail_title.setStyleSheet("font-weight:700;color:#244936")
        right_layout.addWidget(detail_title)
        self.detail_name = QLabel("选择地图中的小班")
        self.detail_name.setWordWrap(True)
        self.detail_name.setStyleSheet("font-size:14px;font-weight:700;color:#1b4a2d;background:#f2f7f2;border:1px solid #e1ebe2;border-radius:9px;padding:10px")
        right_layout.addWidget(self.detail_name)
        self.detail_grid = QGridLayout()
        self.detail_grid.setHorizontalSpacing(8)
        self.detail_grid.setVerticalSpacing(10)
        right_layout.addLayout(self.detail_grid)
        self.detail_note = QLabel("载入图层后，点击边界可查看属性与调查结果。")
        self.detail_note.setWordWrap(True)
        self.detail_note.setStyleSheet("font-size:10px;color:#819087;padding-top:8px;border-top:1px solid #edf1ee")
        right_layout.addWidget(self.detail_note)
        right_layout.addStretch(1)
        self.right_tabs.addTab(detail_page, "小班详情")
        body.addWidget(self.right_tabs)

        self._refresh_details({})
        self.layer_list.currentRowChanged.connect(self._set_active_layer_by_row)
        self.layer_list.itemChanged.connect(self._toggle_layer_visibility)
        self.layer_list.customContextMenuRequested.connect(self._show_layer_context_menu)
        self.table_search.textChanged.connect(self._filter_attribute_table)
        self.attribute_table.cellChanged.connect(self._edit_attribute_cell)
        self.attribute_table.itemSelectionChanged.connect(self._table_selection_changed)
        self.btn_add_field.clicked.connect(self._add_field)
        self.btn_rename_field.clicked.connect(self._rename_field)
        self.btn_delete_field.clicked.connect(self._delete_field)
        self.btn_save_layer.clicked.connect(self._save_active_layer)
        self.btn_close_table.clicked.connect(self._close_attribute_table)
        for widget in (self.species_filter, self.color_mode):
            widget.currentIndexChanged.connect(self._apply_filters)
        self.basemap_type.currentIndexChanged.connect(self._set_basemap)
        self.classification_method.currentIndexChanged.connect(self._refresh_map_features)
        self.class_count.currentIndexChanged.connect(self._refresh_map_features)
        self.btn_select_subcomps.toggled.connect(self._toggle_rectangle_selection)
        self.btn_clear_selection.clicked.connect(self._clear_feature_selection)

    @staticmethod
    def _small_label(text):
        label = QLabel(text)
        label.setStyleSheet("font-size:10px;color:#7b8980;margin-top:3px")
        return label

    def _load_saved_key(self):
        try:
            if _MapCredentialStore().get_secret(_KEY_NAME):
                self.lbl_key.setText("已配置 · 密钥安全保存在本机")
                self._render_map()
        except CredentialStoreError as exc:
            self.lbl_key.setText(str(exc))

    def save_key(self):
        key = self.key_input.text().strip()
        if not key:
            QMessageBox.information(self, "需要密钥", "请粘贴天地图控制台提供的 tk。")
            return
        try:
            _MapCredentialStore().set_secret(_KEY_NAME, key)
            self.key_input.clear()
            self.lbl_key.setText("已配置 · 密钥安全保存在本机")
            self._render_map()
        except CredentialStoreError as exc:
            QMessageBox.warning(self, "保存失败", str(exc))

    def clear_key(self):
        try:
            _MapCredentialStore().delete_secret(_KEY_NAME)
            self.key_input.clear()
            self.lbl_key.setText("密钥已清除")
            self._show_map_placeholder("请配置天地图密钥后加载在线底图。")
        except CredentialStoreError as exc:
            QMessageBox.warning(self, "清除失败", str(exc))

    def load_eucalyptus_source(self):
        parent = self.parentWidget()
        while parent and not hasattr(parent, "eucalyptus_widget"):
            parent = parent.parentWidget()
        source = getattr(parent, "eucalyptus_widget", None) if parent else None
        if source is None or source.gdf is None:
            QMessageBox.information(self, "暂无桉树图层", "请先在桉树专项中导入 SHP 图层，再返回这里载入。")
            return
        self._gdf = source.gdf.copy()
        self._source_name = "桉树专项图层"
        self._source_path = getattr(source, "gdf_source_path", "") or ""
        self._default_species = source.combo_type.currentText()
        self._results_by_id = {str(row.get("id")): row for row in (source.results or [])}
        self._result_id_field = source.combo_id.currentText() if source.combo_id.currentText() != "自动估算" else ""
        self._prepare_layer()

    def import_shapefile(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择矢量图层", "", "矢量图层 (*.shp *.geojson *.json *.gpkg)"
        )
        if not paths:
            return
        for path in paths:
            try:
                self._gdf = gpd.read_file(path)
                self._source_name = os.path.splitext(os.path.basename(path))[0]
                self._source_path = path
                self._default_species = "未填写"
                self._results_by_id = {}
                self._result_id_field = ""
                self._prepare_layer()
            except Exception as exc:
                QMessageBox.critical(self, "图层读取失败", f"无法读取图层：\n{path}\n{exc}")

    def _prepare_layer(self, persist=True):
        if self._gdf is None or self._gdf.empty:
            QMessageBox.information(self, "空图层", "图层中没有可显示的要素。")
            return
        if self._gdf.crs is None:
            QMessageBox.warning(self, "缺少坐标系", "该图层没有坐标系信息，无法准确叠加到天地图。请先在 GIS 软件中为图层定义正确坐标系并保存。")
            return
        try:
            geographic = self._gdf.to_crs("EPSG:4326")
            area_gdf = self._gdf.to_crs("EPSG:6933") if self._gdf.crs.is_geographic else self._gdf
        except Exception as exc:
            QMessageBox.warning(self, "坐标转换失败", f"无法将图层转换到地图坐标系：\n{exc}")
            return

        columns = [str(column) for column in self._gdf.columns if column != self._gdf.geometry.name]
        id_field = self._result_id_field or self._guess_field(columns, ("小班", "地块", "编号", "bh", "id"))
        species_field = self._guess_field(columns, ("树种", "优势树种", "species"))
        area_field = self._guess_field(columns, ("面积公顷", "面积ha", "area_ha", "公顷", "面积"))
        volume_field = self._guess_field(columns, ("蓄积", "volume", "vol"))
        count_field = self._guess_field(columns, ("株数", "数量", "count"))
        map_fields = {
            "id": id_field, "species": species_field, "area": area_field,
            "volume": volume_field, "count": count_field,
            "county": self._guess_field(columns, ("县(林场)", "县（林场）", "县", "林场", "county", "xian")),
            "township": self._guess_field(columns, ("乡(分场)", "乡（分场）", "乡", "分场", "township", "town")),
            "forest": self._guess_field(columns, ("林班", "linban", "forest")),
        }
        self._features = []
        for pos, (idx, row) in enumerate(geographic.iterrows()):
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue
            area_geom = area_gdf.loc[idx].geometry
            if area_field:
                area_value = self._numeric(row.get(area_field))
                area_lower = area_field.lower()
                if "平方米" in area_field or "m2" in area_lower or "sqm" in area_lower:
                    area_ha = area_value / 10000
                elif "亩" in area_field or "mu" in area_lower:
                    area_ha = area_value / 15
                else:
                    area_ha = area_value
            else:
                area_ha = abs(float(area_geom.area)) / 10_000
            raw_id = row.get(id_field) if id_field else idx
            small_id = str(_native(raw_id) if raw_id is not None else pos + 1)
            result = self._results_by_id.get(small_id, {})
            props = {str(col): _native(row[col]) for col in columns}
            props.update({
                "__map_index": len(self._features), "__row_id": str(idx), "__id": small_id,
                "__species": str(_native(row.get(species_field)) or self._default_species) if species_field else self._default_species,
                "__area_ha": float(result.get("area_ha", area_ha) or 0),
                "__vol": float(result.get("vol", self._numeric(row.get(volume_field))) or 0),
                "__count": int(result.get("count", self._numeric(row.get(count_field))) or 0),
                "__out": float(result.get("out", 0) or 0),
            })
            self._features.append({"type": "Feature", "geometry": mapping(geom), "properties": props})
        if not self._features:
            QMessageBox.information(self, "没有可显示的几何", "所选图层未包含有效空间要素。")
            return

        layer_id = uuid.uuid4().hex
        for feature in self._features:
            feature["properties"]["__layer_id"] = layer_id
        layer = {
            "id": layer_id, "name": self._source_name or "未命名图层",
            "source": self._source_path, "gdf": self._gdf.copy(),
            "features": list(self._features), "visible": True,
            "color": "#23834a", "crs": self._gdf.crs,
            "default_species": self._default_species,
            "fields": map_fields,
            "storage_path": "",
            "results_by_id": self._serializable_results(self._results_by_id),
        }
        self._layers.append(layer)
        self._active_layer_id = layer_id
        if persist:
            self._persist_layer(layer, show_error=True)
        self._refresh_quality_status(refresh_map=False)
        self.btn_select_subcomps.setEnabled(True)
        self._activate_layer(layer)
        self._refresh_layer_list(select_id=layer_id)
        self._apply_filters()

    @staticmethod
    def _guess_field(columns, keywords):
        for column in columns:
            lowered = column.lower().replace("_", "")
            if any(key.lower().replace("_", "") in lowered for key in keywords):
                return column
        return ""

    @staticmethod
    def _numeric(value):
        try:
            number = float(value)
            return number if math.isfinite(number) else 0.0
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _set_filter_bounds(low, high, values):
        if not values:
            low.blockSignals(True)
            high.blockSignals(True)
            low.setRange(0, 1)
            high.setRange(0, 1)
            low.setValue(0)
            high.setValue(1)
            low.blockSignals(False)
            high.blockSignals(False)
            return
        low.blockSignals(True)
        high.blockSignals(True)
        upper = max(max(values) * 1.2, 1)
        low.setRange(0, upper)
        high.setRange(0, upper)
        low.setValue(0)
        high.setValue(upper)
        low.blockSignals(False)
        high.blockSignals(False)

    def _visible_features(self):
        selected_species = self.species_filter.currentText()
        area_low, area_high = self.area_min.value(), self.area_max.value()
        vol_low, vol_high = self.vol_min.value(), self.vol_max.value()
        result = []
        for feature in getattr(self, "_all_features", self._features):
            props = feature["properties"]
            area, volume = props.get("__area_ha", 0), props.get("__vol", 0)
            if selected_species != "全部树种" and props.get("__species") != selected_species:
                continue
            if area_low and area < area_low or area_high and area > area_high:
                continue
            if vol_low and volume < vol_low or vol_high and volume > vol_high:
                continue
            result.append(feature)
        return result

    def _apply_filters(self, *_):
        layer = self._active_layer()
        if layer is None:
            return
        self._all_features = layer["features"]
        self._features = self._visible_features()
        layer["filtered_features"] = self._features
        self._update_feature_count_label(layer, self._features)
        self._refresh_layer_list(select_id=layer["id"])
        self._refresh_attribute_table()
        if self._selection_layer_id == layer["id"]:
            self._apply_selected_row_ids(layer, list(self._selection_ids))
        self._refresh_map_features()

    def _update_feature_count_label(self, layer, features):
        statuses = [feature["properties"].get("__quality_status", "未质检") for feature in features]
        checked_count = sum(status != "未质检" for status in statuses)
        error_count = sum(status == "错误" for status in statuses)
        reminder_count = sum(status == "提醒" for status in statuses)
        unchecked_count = len(features) - checked_count
        self.lbl_count.setText(
            f"筛选后 {len(features)} / {len(layer['features'])} 个小班　·　"
            f"已质检 {checked_count}　错误 {error_count}　提醒 {reminder_count}　未关联 {unchecked_count}"
        )

    def _active_layer(self):
        return next((layer for layer in self._layers if layer["id"] == self._active_layer_id), None)

    def _activate_layer(self, layer):
        if self._selection_layer_id and self._selection_layer_id != layer["id"]:
            self._clear_feature_selection()
        self._active_layer_id = layer["id"]
        self._gdf = layer["gdf"]
        self._source_name = layer["name"]
        self._source_path = layer["source"]
        self._default_species = layer.get("default_species", "未填写")
        self._results_by_id = layer.get("results_by_id", {})
        self._result_id_field = layer.get("fields", {}).get("id", "")
        self._all_features = layer["features"]
        self._features = layer.get("filtered_features", layer["features"])
        columns = [str(c) for c in layer["gdf"].columns if c != layer["gdf"].geometry.name]
        species_field = self._guess_field(columns, ("树种", "优势树种", "species"))
        species = sorted({str(_native(v) or "未填写") for v in layer["gdf"][species_field]}) if species_field else [self._default_species]
        self.species_filter.blockSignals(True)
        self.species_filter.clear()
        self.species_filter.addItem("全部树种")
        self.species_filter.addItems(species)
        self.species_filter.blockSignals(False)
        self._set_filter_bounds(self.area_min, self.area_max, [f["properties"]["__area_ha"] for f in layer["features"] if f["properties"]["__area_ha"] > 0])
        self._set_filter_bounds(self.vol_min, self.vol_max, [f["properties"]["__vol"] for f in layer["features"] if f["properties"]["__vol"] > 0])
        self._refresh_details({})
        self._refresh_attribute_table()

    def _refresh_layer_list(self, select_id=None):
        if not hasattr(self, "layer_list"):
            return
        self.layer_list.blockSignals(True)
        self.layer_list.clear()
        selected_row = -1
        for row, layer in enumerate(self._layers):
            item = QListWidgetItem(f"{layer['name']}  ·  {len(layer['features'])}")
            item.setData(Qt.ItemDataRole.UserRole, layer["id"])
            item.setCheckState(Qt.CheckState.Checked if layer["visible"] else Qt.CheckState.Unchecked)
            swatch = QPixmap(12, 12)
            swatch.fill(QColor(layer["color"]))
            item.setIcon(QIcon(swatch))
            item.setForeground(QColor(layer["color"]) if layer["visible"] else QColor("#929b95"))
            item.setToolTip(
                f"来源：{layer['source'] or '桉树专项内存图层'}\n"
                f"恢复副本：{layer.get('storage_path') or '尚未保存'}\n坐标系：{layer['crs']}"
            )
            self.layer_list.addItem(item)
            if layer["id"] == (select_id or self._active_layer_id):
                selected_row = row
        if selected_row >= 0:
            self.layer_list.setCurrentRow(selected_row)
        self.layer_list.blockSignals(False)
        active = self._active_layer()
        if active:
            self.lbl_layer.setText(f"{active['name']}\n{len(active['features'])} 个要素 · {active['crs']}")
        else:
            self.lbl_layer.setText("尚未载入图层")

    def _set_active_layer_by_row(self, row):
        if 0 <= row < len(self._layers):
            layer = self._layers[row]
            if self._selection_layer_id and self._selection_layer_id != layer["id"]:
                self._clear_feature_selection()
            self._activate_layer(layer)
            self._apply_filters()

    def _toggle_layer_visibility(self, item):
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        layer = next((entry for entry in self._layers if entry["id"] == layer_id), None)
        if layer:
            layer["visible"] = item.checkState() == Qt.CheckState.Checked
            if not layer["visible"] and layer_id == self._selection_layer_id:
                self._clear_feature_selection()
            self._save_layer_manifest()
            self._refresh_map_features()

    def _show_layer_context_menu(self, position):
        item = self.layer_list.itemAt(position)
        if item is None:
            return
        self.layer_list.setCurrentItem(item)
        menu = QMenu(self)
        rename_action = menu.addAction("重命名图层")
        menu.addSeparator()
        up_action = menu.addAction("上移图层")
        down_action = menu.addAction("下移图层")
        color_action = menu.addAction("设置图层颜色…")
        menu.addSeparator()
        zoom_action = menu.addAction("缩放至图层")
        table_action = menu.addAction("打开属性表")
        menu.addSeparator()
        remove_action = menu.addAction("移除图层")
        selected = menu.exec(self.layer_list.viewport().mapToGlobal(position))
        actions = {
            rename_action: self._rename_active_layer,
            up_action: lambda: self._move_active_layer(-1),
            down_action: lambda: self._move_active_layer(1),
            color_action: self._change_layer_color,
            zoom_action: self._zoom_active_layer,
            table_action: self._open_active_layer_table,
            remove_action: self._remove_active_layer,
        }
        callback = actions.get(selected)
        if callback:
            callback()

    def _rename_active_layer(self):
        layer = self._active_layer()
        if not layer:
            return
        name, ok = QInputDialog.getText(self, "重命名图层", "图层名称：", text=layer["name"])
        if ok and name.strip():
            layer["name"] = name.strip()
            self._source_name = layer["name"]
            self._save_layer_manifest()
            self._refresh_layer_list()
            self.lbl_table_layer.setText(layer["name"])

    def _move_active_layer(self, offset):
        layer = self._active_layer()
        if not layer:
            return
        old = self._layers.index(layer)
        new = old + offset
        if not 0 <= new < len(self._layers):
            return
        self._layers[old], self._layers[new] = self._layers[new], self._layers[old]
        self._save_layer_manifest()
        self._refresh_layer_list(select_id=layer["id"])
        self._refresh_map_features()

    def _change_layer_color(self):
        layer = self._active_layer()
        if not layer:
            return
        from PyQt6.QtGui import QColor
        color = QColorDialog.getColor(QColor(layer["color"]), self, "选择图层颜色")
        if color.isValid():
            layer["color"] = color.name()
            self.color_mode.setCurrentText("统一颜色")
            self._save_layer_manifest()
            self._refresh_map_features()

    def _zoom_active_layer(self):
        layer = self._active_layer()
        if not layer or layer["gdf"].empty:
            return
        try:
            bounds = layer["gdf"].to_crs("EPSG:4326").total_bounds.tolist()
            payload = json.dumps([float(v) for v in bounds])
            self.web.page().runJavaScript(f"window.zoomToBounds({payload});")
        except Exception as exc:
            QMessageBox.warning(self, "无法缩放图层", str(exc))

    def _open_active_layer_table(self):
        if self._active_layer():
            self._refresh_attribute_table()
            self.table_panel.show()
            height = max(self.center_splitter.height(), 600)
            self.center_splitter.setSizes([int(height * 0.68), int(height * 0.32)])
            self.attribute_table.setFocus()

    def _close_attribute_table(self):
        self.table_panel.hide()
        self.center_splitter.setSizes([max(self.center_splitter.height(), 1), 0])

    def _remove_active_layer(self):
        layer = self._active_layer()
        if not layer:
            return
        answer = QMessageBox.question(
            self, "移除图层",
            f"从当前地图中移除“{layer['name']}”？系统保存的副本也会删除，原始源文件不会删除。",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        index = self._layers.index(layer)
        self._layers.remove(layer)
        storage_path = layer.get("storage_path")
        if storage_path and os.path.isfile(storage_path):
            try:
                os.remove(storage_path)
            except OSError:
                pass
        if self._selection_layer_id == layer["id"]:
            self._clear_feature_selection()
        self._active_layer_id = self._layers[min(index, len(self._layers) - 1)]["id"] if self._layers else None
        if self._active_layer():
            self._activate_layer(self._active_layer())
        else:
            self._gdf = None
            self._features = self._all_features = []
            self.btn_select_subcomps.setChecked(False)
            self.btn_select_subcomps.setEnabled(False)
            self._clear_feature_selection()
            self.attribute_table.setRowCount(0)
            self.attribute_table.setColumnCount(0)
            self.lbl_table_layer.setText("未选择图层")
            self.lbl_count.setText("等待图层数据")
            self._refresh_details({})
        self._refresh_layer_list()
        self._save_layer_manifest()
        self._refresh_map_features()

    def _refresh_attribute_table(self):
        layer = self._active_layer()
        if not layer:
            return
        gdf = layer["gdf"]
        geometry_name = gdf.geometry.name
        columns = [str(c) for c in gdf.columns if c != geometry_name]
        rows = list(layer.get("filtered_features", layer["features"]))
        self._updating_table = True
        self.attribute_table.setSortingEnabled(False)
        self.attribute_table.clear()
        self.attribute_table.setColumnCount(len(columns))
        self.attribute_table.setHorizontalHeaderLabels(columns)
        self.attribute_table.setRowCount(len(rows))
        self._table_row_ids = []
        for row_number, feature in enumerate(rows):
            row_id = feature["properties"].get("__row_id")
            self._table_row_ids.append(row_id)
            try:
                source_index = next(index for index in gdf.index if str(index) == str(row_id))
            except StopIteration:
                continue
            for column_number, column in enumerate(columns):
                value = _native(gdf.at[source_index, column])
                item = QTableWidgetItem("" if value is None else str(value))
                item.setData(Qt.ItemDataRole.UserRole, str(row_id))
                self.attribute_table.setItem(row_number, column_number, item)
            if layer["id"] == self._selection_layer_id and str(row_id) in self._selection_ids:
                self.attribute_table.selectionModel().select(
                    self.attribute_table.model().index(row_number, 0),
                    QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows,
                )
        self.attribute_table.setSortingEnabled(True)
        self._updating_table = False
        self.lbl_table_layer.setText(f"{layer['name']} · {len(rows)} 条")
        self._filter_attribute_table(self.table_search.text())

    def _filter_attribute_table(self, text):
        needle = text.casefold().strip()
        for row in range(self.attribute_table.rowCount()):
            visible = not needle or any((self.attribute_table.item(row, col).text().casefold().find(needle) >= 0) for col in range(self.attribute_table.columnCount()) if self.attribute_table.item(row, col))
            self.attribute_table.setRowHidden(row, not visible)

    def _table_selection_changed(self):
        if self._updating_table:
            return
        layer = self._active_layer()
        if not layer or self.attribute_table.columnCount() == 0:
            return
        row_ids = []
        for index in self.attribute_table.selectionModel().selectedRows():
            item = self.attribute_table.item(index.row(), 0)
            if item:
                row_ids.append(str(item.data(Qt.ItemDataRole.UserRole)))
        if not row_ids:
            self._clear_feature_selection()
            return
        self._apply_selected_row_ids(layer, row_ids)
        if self._web_ready:
            layer_json = json.dumps(layer["id"])
            ids_json = json.dumps(row_ids, ensure_ascii=False)
            self.web.page().runJavaScript(f"window.focusSelection({layer_json},{ids_json});")

    def _toggle_rectangle_selection(self, enabled):
        self.btn_select_subcomps.setText("结束框选" if enabled else "框选小班")
        if self._web_ready:
            self.web.page().runJavaScript(f"window.setRectangleSelectMode({str(bool(enabled)).lower()});")

    def _select_features_in_bounds(self, west, south, east, north):
        layer = self._active_layer()
        if not layer:
            self.btn_select_subcomps.setChecked(False)
            return
        bounds = box(min(west, east), min(south, north), max(west, east), max(south, north))
        features = layer.get("filtered_features", layer["features"])
        selected = []
        for feature in features:
            geometry = feature.get("geometry")
            if not geometry:
                continue
            try:
                if shape(geometry).intersects(bounds):
                    selected.append(str(feature["properties"].get("__row_id", "")))
            except Exception:
                continue
        self._apply_selected_row_ids(layer, selected)

    def _apply_selected_row_ids(self, layer, row_ids):
        row_ids = set(row_ids)
        if not layer["visible"] and row_ids:
            layer["visible"] = True
            self._refresh_layer_list(select_id=layer["id"])
        available = {str(feature["properties"].get("__row_id")): feature for feature in layer.get("filtered_features", layer["features"])}
        row_ids.intersection_update(available)
        self._selection_layer_id = layer["id"] if row_ids else None
        self._selection_ids = row_ids
        selected_features = [available[row_id] for row_id in row_ids]
        count = len(selected_features)
        total_area = sum(self._numeric(f["properties"].get("__area_ha")) for f in selected_features)
        total_volume = sum(self._numeric(f["properties"].get("__vol")) for f in selected_features)
        total_trees = sum(int(self._numeric(f["properties"].get("__count"))) for f in selected_features)
        total_out = sum(self._numeric(f["properties"].get("__out")) for f in selected_features)
        summary = (f"已选 {count} 个小班  ·  面积 {total_area:.2f} 公顷  ·  "
                   f"蓄积 {total_volume:.2f} 立方米  ·  株数 {total_trees:,}  ·  出材 {total_out:.2f} 立方米") if count else ""
        self.btn_clear_selection.setEnabled(bool(count))
        self._updating_table = True
        self.attribute_table.clearSelection()
        if self._selection_layer_id == layer["id"]:
            for row in range(self.attribute_table.rowCount()):
                item = self.attribute_table.item(row, 0) if self.attribute_table.columnCount() else None
                if item and str(item.data(Qt.ItemDataRole.UserRole)) in row_ids:
                    self.attribute_table.selectionModel().select(
                        self.attribute_table.model().index(row, 0),
                        QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows,
                    )
        self._updating_table = False
        if self._web_ready:
            ids_json = json.dumps(sorted(row_ids), ensure_ascii=False)
            layer_json = json.dumps(layer["id"])
            summary_json = json.dumps(summary, ensure_ascii=False)
            self.web.page().runJavaScript(f"window.setSelectedFeatures({layer_json},{ids_json},{summary_json});")

    def _clear_feature_selection(self):
        self._selection_ids.clear()
        self._selection_layer_id = None
        self.btn_clear_selection.setEnabled(False)
        self._updating_table = True
        self.attribute_table.clearSelection()
        self._updating_table = False
        if self._web_ready:
            self.web.page().runJavaScript("window.clearFeatureSelection();")

    def _edit_attribute_cell(self, row, column):
        if self._updating_table:
            return
        layer = self._active_layer()
        item = self.attribute_table.item(row, column)
        if not layer or not item:
            return
        field = self.attribute_table.horizontalHeaderItem(column).text()
        row_id = item.data(Qt.ItemDataRole.UserRole)
        gdf = layer["gdf"]
        try:
            index = next(index for index in gdf.index if str(index) == str(row_id))
            old = gdf.at[index, field]
            text = item.text().strip()
            if pd.isna(old) or isinstance(old, str):
                value = text if text else None
            elif pd.api.types.is_integer_dtype(gdf[field].dtype):
                value = int(text) if text else None
            elif pd.api.types.is_numeric_dtype(gdf[field].dtype):
                value = float(text) if text else None
            elif pd.api.types.is_bool_dtype(gdf[field].dtype):
                value = text.lower() in ("1", "true", "yes", "是")
            else:
                value = text
            gdf.at[index, field] = value
            self._sync_feature_row(layer, row_id, field, value)
            if field == layer["fields"].get("species"):
                selected = self.species_filter.currentText()
                self.species_filter.blockSignals(True)
                self.species_filter.clear()
                self.species_filter.addItem("全部树种")
                self.species_filter.addItems(sorted({str(_native(v) or "未填写") for v in gdf[field]}))
                self.species_filter.setCurrentText(selected if selected in [self.species_filter.itemText(i) for i in range(self.species_filter.count())] else "全部树种")
                self.species_filter.blockSignals(False)
            if field in {v for v in layer["fields"].values() if v}:
                self._apply_filters()
            else:
                self._refresh_map_features()
            self._persist_layer(layer, show_error=True)
        except (ValueError, TypeError, StopIteration) as exc:
            QMessageBox.warning(self, "字段值无效", f"无法写入字段“{field}”：{exc}")
            self._refresh_attribute_table()

    def _sync_feature_row(self, layer, row_id, field=None, value=None):
        try:
            index = next(index for index in layer["gdf"].index if str(index) == str(row_id))
        except StopIteration:
            return
        row = layer["gdf"].loc[index]
        for feature in layer["features"]:
            if str(feature["properties"].get("__row_id")) == str(row_id):
                for name in layer["gdf"].columns:
                    if name != layer["gdf"].geometry.name:
                        feature["properties"][str(name)] = _native(row[name])
                props = feature["properties"]
                fields = layer["fields"]
                if fields.get("id"):
                    props["__id"] = str(_native(row.get(fields["id"])) or "")
                if fields.get("species"):
                    props["__species"] = str(_native(row.get(fields["species"])) or layer["default_species"])
                if fields.get("area"):
                    area = self._numeric(row.get(fields["area"]))
                    area_name = fields["area"].lower()
                    if "平方米" in fields["area"] or "m2" in area_name or "sqm" in area_name:
                        area /= 10000
                    elif "亩" in fields["area"] or "mu" in area_name:
                        area /= 15
                    props["__area_ha"] = area
                if fields.get("volume"):
                    props["__vol"] = self._numeric(row.get(fields["volume"]))
                if fields.get("count"):
                    props["__count"] = int(self._numeric(row.get(fields["count"])))
                break

    def _add_field(self):
        layer = self._active_layer()
        if not layer:
            return
        name, ok = QInputDialog.getText(self, "新增字段", "字段名称：")
        if not ok:
            return
        name = name.strip()
        gdf = layer["gdf"]
        if not name or name in gdf.columns:
            QMessageBox.warning(self, "字段名称无效", "字段名称不能为空，且不能与现有字段重复。")
            return
        kind, ok = QInputDialog.getItem(self, "字段类型", "选择字段类型：", ["文本", "整数", "小数"], 0, False)
        if not ok:
            return
        default = 0 if kind == "整数" else 0.0 if kind == "小数" else ""
        gdf[name] = default
        for feature in layer["features"]:
            feature["properties"][name] = default
        self._persist_layer(layer, show_error=True)
        self._refresh_attribute_table()

    def _rename_field(self):
        layer = self._active_layer()
        column = self.attribute_table.currentColumn()
        if not layer or column < 0:
            QMessageBox.information(self, "选择字段", "请先点击属性表中要重命名的字段列。")
            return
        old = self.attribute_table.horizontalHeaderItem(column).text()
        new, ok = QInputDialog.getText(self, "重命名字段", "新字段名称：", text=old)
        new = new.strip()
        if not ok:
            return
        gdf = layer["gdf"]
        if not new or (new in gdf.columns and new != old):
            QMessageBox.warning(self, "字段名称无效", "字段名称不能为空，且不能与现有字段重复。")
            return
        gdf.rename(columns={old: new}, inplace=True)
        for key, value in layer["fields"].items():
            if value == old:
                layer["fields"][key] = new
        for feature in layer["features"]:
            props = feature["properties"]
            if old in props:
                props[new] = props.pop(old)
        self._persist_layer(layer, show_error=True)
        self._refresh_attribute_table()

    def _delete_field(self):
        layer = self._active_layer()
        column = self.attribute_table.currentColumn()
        if not layer or column < 0:
            QMessageBox.information(self, "选择字段", "请先点击属性表中要删除的字段列。")
            return
        field = self.attribute_table.horizontalHeaderItem(column).text()
        required_id_field = layer.get("fields", {}).get("id", "")
        if field == required_id_field:
            QMessageBox.information(self, "字段受保护", "当前识别小班所使用的编号字段不能删除。")
            return
        answer = QMessageBox.question(self, "删除字段", f"确定从当前编辑副本中删除字段“{field}”？")
        if answer != QMessageBox.StandardButton.Yes:
            return
        layer["gdf"].drop(columns=[field], inplace=True)
        for key, value in layer["fields"].items():
            if value == field:
                layer["fields"][key] = ""
        for feature in layer["features"]:
            feature["properties"].pop(field, None)
        self._persist_layer(layer, show_error=True)
        self._refresh_attribute_table()

    def _save_active_layer(self):
        layer = self._active_layer()
        if not layer:
            QMessageBox.information(self, "没有图层", "请先载入或选择一个图层。")
            return
        suggested = f"{layer['name']}.gpkg"
        path, _ = QFileDialog.getSaveFileName(self, "另存为 GeoPackage", suggested, "GeoPackage (*.gpkg)")
        if not path:
            return
        if not path.lower().endswith(".gpkg"):
            path += ".gpkg"
        source = layer.get("source")
        if source and os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(source)):
            QMessageBox.warning(self, "不能覆盖源文件", "请选择新的输出文件名；当前功能不会覆盖导入的源图层。")
            return
        try:
            layer["gdf"].to_file(path, layer="features", driver="GPKG", index=False)
            show_toast(self, f"已另存编辑后的图层 {path}")
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", f"未能保存图层，内存中的编辑仍然保留。\n{exc}")

    def _refresh_map_features(self):
        if self._web_ready:
            self._push_features_if_ready(True)

    @staticmethod
    def _quality_value(values, *names):
        for name in names:
            if not name:
                continue
            value = values.get(name)
            if value is not None and str(value).strip():
                return " ".join(str(value).strip().casefold().split())
        return ""

    def _refresh_quality_status(self, refresh_map=True):
        """按小班标识关联当前录入数据的只读质检结果。"""
        try:
            items = (self._quality_data_provider() if self._quality_data_provider else []) or []
            issues = DataQualityChecker().check(items)
        except Exception:
            items, issues = [], []

        issues_by_id = defaultdict(list)
        for issue in issues:
            issues_by_id[str(issue.subcomp_id)].append(issue)

        by_full_key = defaultdict(list)
        by_stand = defaultdict(list)
        for index, item in enumerate(items, 1):
            basic = item.get("basic_info") or {}
            record_id = str(item.get("id", index))
            county = self._quality_value(basic, "县(林场)", "县（林场）", "县", "林场")
            township = self._quality_value(basic, "乡(分场)", "乡（分场）", "乡", "分场")
            forest = self._quality_value(basic, "林班")
            stand = self._quality_value(basic, "小班号", "小班", "XIAOBAN", "XBH")
            record = {"id": record_id, "issues": issues_by_id.get(record_id, [])}
            if stand:
                by_stand[stand].append(record)
            if county and township and forest and stand:
                by_full_key[(county, township, forest, stand)].append(record)

        for layer in self._layers:
            fields = layer.get("fields", {})
            for feature in layer.get("features", []):
                props = feature["properties"]
                county = self._quality_value(props, fields.get("county", ""))
                township = self._quality_value(props, fields.get("township", ""))
                forest = self._quality_value(props, fields.get("forest", ""))
                stand = self._quality_value(props, fields.get("id", ""), "__id")
                record = None
                if county and township and forest and stand:
                    candidates = by_full_key.get((county, township, forest, stand), [])
                    if len(candidates) == 1:
                        record = candidates[0]
                if record is None and stand:
                    candidates = by_stand.get(stand, [])
                    if len(candidates) == 1:
                        record = candidates[0]

                if record is None:
                    props["__quality_status"] = "未质检"
                    props["__quality_count"] = 0
                    props["__quality_summary"] = "当前图层要素未能与数据录入中的小班唯一匹配。"
                    continue

                record_issues = record["issues"]
                errors = [issue for issue in record_issues if issue.severity == "错误"]
                reminders = [issue for issue in record_issues if issue.severity == "提醒"]
                status = "错误" if errors else "提醒" if reminders else "正常"
                props["__quality_status"] = status
                props["__quality_count"] = len(record_issues)
                props["__quality_summary"] = "；".join(
                    f"{issue.field}：{issue.message}" for issue in record_issues[:3]
                ) or "按当前数据质检规则检查通过。"

        active_layer = self._active_layer()
        if active_layer:
            visible = active_layer.get("filtered_features", active_layer["features"])
            self._update_feature_count_label(active_layer, visible)
        if refresh_map:
            self._refresh_map_features()

    def refresh_quality_status(self):
        """地图页显示时重新读取质检数据，确保状态反映当前录入内容。"""
        self._refresh_quality_status()

    def _build_render_style(self, layers):
        mode = self.color_mode.currentText()
        palette = ["#edf8b1", "#c7e9b4", "#7fcdbb", "#41b6c4", "#2c7fb8", "#253494", "#081d58"]
        if mode == "统一颜色":
            return {"mode": mode, "classes": [], "breaks": [], "categories": {}}
        if mode == "按质检状态":
            quality_colors = {
                "错误": "#d95b59", "提醒": "#e4a83b",
                "正常": "#48a36b", "未质检": "#9aa7a0",
            }
            return {
                "mode": mode,
                "property": "__quality_status",
                "categories": quality_colors,
                "classes": [{"label": label, "color": color} for label, color in quality_colors.items()],
                "breaks": [],
            }
        if mode == "按树种":
            species = sorted({
                str(feature["properties"].get("__species") or "未填写")
                for layer in layers if layer["visible"]
                for feature in layer["features"]
            })
            categories = {name: palette[index % len(palette)] for index, name in enumerate(species)}
            return {
                "mode": mode,
                "categories": categories,
                "classes": [{"label": name, "color": color} for name, color in categories.items()],
                "breaks": [],
            }

        field_by_mode = {"按蓄积量": "__vol", "按面积": "__area_ha", "按出材量": "__out"}
        property_name = field_by_mode.get(mode, "__vol")
        unit = {"按蓄积量": "立方米", "按面积": "公顷", "按出材量": "立方米"}.get(mode, "")
        values = [
            self._numeric(feature["properties"].get(property_name))
            for layer in layers if layer["visible"]
            for feature in layer["features"]
        ]
        if not values:
            return {"mode": mode, "classes": [], "breaks": [], "categories": {}, "unit": unit}
        count = int(self.class_count.currentText().split()[0])
        low, high = min(values), max(values)
        if low == high:
            breaks = [low, high]
        elif self.classification_method.currentText() == "分位数分级":
            raw = [float(pd.Series(values).quantile(i / count)) for i in range(count + 1)]
            breaks = sorted(set(raw))
            if len(breaks) < 2:
                breaks = [low, high]
        else:
            breaks = [low + (high - low) * i / count for i in range(count + 1)]

        def fmt(value):
            return f"{value:,.2f}" if abs(value) < 1000 else f"{value:,.0f}"

        classes = []
        for index, (start, end) in enumerate(zip(breaks, breaks[1:])):
            if low == high:
                label = f"{fmt(low)} {unit}".strip()
            elif index == 0:
                label = f"≤ {fmt(end)} {unit}".strip()
            else:
                label = f"{fmt(start)} – {fmt(end)} {unit}".strip()
            classes.append({"label": label, "color": palette[index % len(palette)]})
        return {"mode": mode, "property": property_name, "unit": unit, "breaks": breaks, "classes": classes, "categories": {}}

    def _load_saved_key_value(self):
        try:
            return _MapCredentialStore().get_secret(_KEY_NAME)
        except CredentialStoreError:
            return ""

    def _get_manifest_path(self):
        cache_dir = self.app_config.resolve_cache_dir() if self.app_config else os.path.join(os.getcwd(), "cache")
        return os.path.join(cache_dir, "map_layers.json")

    def _on_app_config_changed(self, _config):
        new_path = self._get_manifest_path()
        if os.path.normcase(os.path.abspath(new_path)) == os.path.normcase(os.path.abspath(self._manifest_path)):
            return
        old_path = self._manifest_path
        os.makedirs(os.path.dirname(new_path), exist_ok=True)
        if os.path.isfile(old_path) and not os.path.exists(new_path):
            shutil.copy2(old_path, new_path)
        self._manifest_path = new_path
        if self._layers:
            self._save_layer_manifest()

    def _map_layer_directory(self):
        return self.app_config.resolve_map_layer_dir() if self.app_config else os.path.join(os.getcwd(), "data", "map_layers")

    @staticmethod
    def _serializable_results(results):
        serialized = {}
        for key, row in (results or {}).items():
            if hasattr(row, "items"):
                serialized[str(key)] = {str(name): _native(value) for name, value in row.items()}
            elif isinstance(row, dict):
                serialized[str(key)] = {str(name): _native(value) for name, value in row.items()}
        return serialized

    def _persist_layer(self, layer, show_error=False):
        try:
            directory = self._map_layer_directory()
            os.makedirs(directory, exist_ok=True)
            storage_path = layer.get("storage_path") or os.path.join(directory, f"{layer['id']}.gpkg")
            temporary_path = storage_path[:-5] + f".{uuid.uuid4().hex}.tmp.gpkg"
            layer["gdf"].to_file(temporary_path, layer="features", driver="GPKG", index=False)
            os.replace(temporary_path, storage_path)
            layer["storage_path"] = storage_path
            if not self._save_layer_manifest():
                raise OSError("无法写入图层清单，请检查系统缓存目录是否可写。")
            return True
        except Exception as exc:
            try:
                if "temporary_path" in locals() and os.path.exists(temporary_path):
                    os.remove(temporary_path)
            except OSError:
                pass
            if show_error:
                QMessageBox.warning(self, "图层保存失败", f"图层暂时只保留在当前会话中：\n{exc}")
            return False

    def _save_layer_manifest(self):
        layers = []
        for layer in self._layers:
            storage_path = layer.get("storage_path")
            if not storage_path or not os.path.isfile(storage_path):
                continue
            layers.append({
                "name": layer["name"],
                "source": layer.get("source", ""),
                "file": storage_path,
                "color": layer["color"],
                "visible": bool(layer["visible"]),
                "default_species": layer.get("default_species", "未填写"),
                "fields": layer.get("fields", {}),
                "results_by_id": layer.get("results_by_id", {}),
            })
        temporary = self._manifest_path + ".tmp"
        try:
            os.makedirs(os.path.dirname(self._manifest_path), exist_ok=True)
            with open(temporary, "w", encoding="utf-8") as stream:
                json.dump({"version": 1, "layers": layers}, stream, ensure_ascii=False, indent=2)
            os.replace(temporary, self._manifest_path)
            return True
        except (OSError, TypeError, ValueError):
            try:
                if os.path.exists(temporary):
                    os.remove(temporary)
            except OSError:
                pass
            return False

    def _restore_persisted_layers(self):
        if not os.path.isfile(self._manifest_path):
            return
        try:
            with open(self._manifest_path, "r", encoding="utf-8") as stream:
                manifest = json.load(stream)
        except (OSError, ValueError, TypeError):
            self.lbl_layer.setText("图层清单无法读取，请检查系统缓存目录。")
            return

        missing = 0
        for saved in manifest.get("layers", []):
            storage_path = saved.get("file", "")
            if not storage_path or not os.path.isfile(storage_path):
                missing += 1
                continue
            try:
                self._gdf = gpd.read_file(storage_path, layer="features")
                self._source_name = saved.get("name") or os.path.splitext(os.path.basename(storage_path))[0]
                self._source_path = saved.get("source", "")
                self._default_species = saved.get("default_species", "未填写")
                self._result_id_field = (saved.get("fields") or {}).get("id", "")
                self._results_by_id = saved.get("results_by_id", {})
                before = len(self._layers)
                self._prepare_layer(persist=False)
                if len(self._layers) == before:
                    missing += 1
                    continue
                layer = self._layers[-1]
                layer["name"] = self._source_name
                layer["source"] = self._source_path
                layer["storage_path"] = storage_path
                layer["color"] = saved.get("color", "#23834a")
                layer["visible"] = bool(saved.get("visible", True))
                layer["default_species"] = self._default_species
                layer["results_by_id"] = self._serializable_results(self._results_by_id)
                if saved.get("fields"):
                    layer["fields"] = saved["fields"]
                self._active_layer_id = layer["id"]
            except Exception:
                missing += 1

        if self._layers:
            self._activate_layer(self._active_layer())
            self._refresh_layer_list(select_id=self._active_layer_id)
            self._apply_filters()
        if missing:
            self.lbl_layer.setText(f"已恢复 {len(self._layers)} 个图层；另有 {missing} 个图层文件无法读取。")

    def _render_map(self):
        key = self._load_saved_key_value()
        if not key:
            self._show_map_placeholder("请在右侧筛选页签安全保存天地图 tk 后加载在线地图。")
            return
        sdk_url = json.dumps(
            f"https://api.tianditu.gov.cn/api?v=4.0&tk={quote(key, safe='')}",
            ensure_ascii=True,
        )
        self._web_ready = False
        html_doc = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>html,body,#map{{width:100%;height:100%;margin:0;overflow:hidden;font-family:"Microsoft YaHei",sans-serif}}#hint{{position:absolute;z-index:9;left:12px;bottom:12px;background:#ffffffed;padding:7px 10px;border-radius:7px;color:#63756b;font-size:11px;box-shadow:0 1px 6px #243b2b22}}#legend{{display:none;position:absolute;z-index:9;left:12px;top:12px;width:220px;max-height:38%;overflow:auto;background:#ffffffed;padding:10px 12px;border:1px solid #dbe5dc;border-radius:10px;color:#405548;font-size:11px;box-shadow:0 2px 10px #173b2928}}.legend-title{{font-weight:700;color:#244936;margin-bottom:6px}}.legend-row{{display:flex;align-items:center;gap:7px;min-height:19px}}.legend-swatch{{width:13px;height:13px;flex:none;border:1px solid #45634d66;border-radius:3px}}#selectionSummary{{display:none;position:absolute;z-index:9;left:12px;bottom:45px;max-width:calc(100% - 130px);background:#173b25ed;color:#fff;padding:8px 11px;border-radius:9px;font-size:11px;box-shadow:0 2px 10px #102b1c55}}#selectionBox{{display:none;position:absolute;z-index:999999;pointer-events:none;border:1px dashed #f07824;background:#f8b36a42;border-radius:2px}}body.selecting #map{{cursor:crosshair!important}}#fail{{display:none;position:absolute;z-index:10;inset:0;background:#f3f7f3;color:#496153;align-items:center;justify-content:center;text-align:center;padding:30px}}#locate{{position:fixed!important;z-index:2147483647!important;right:16px!important;top:16px!important;width:46px!important;height:46px!important;min-width:46px!important;min-height:46px!important;padding:0!important;appearance:none!important;display:flex!important;align-items:center!important;justify-content:center!important;visibility:visible!important;opacity:1!important;border:2px solid #fff!important;border-radius:14px!important;background:#fff!important;color:#174b2b!important;box-shadow:0 2px 12px #102b1c66,0 0 0 1px #174b2b55!important;cursor:pointer!important}}#locate:hover{{background:#f0f7f1!important;border-color:#fff!important;transform:translateY(-1px)}}#locate svg{{width:23px!important;height:23px!important;flex:none}}#locate.busy{{opacity:.78!important;cursor:wait!important}}#toast{{position:fixed;z-index:2147483646;right:72px;top:20px;max-width:290px;background:#183b28;color:#fff;padding:8px 12px;border-radius:9px;font-size:12px;box-shadow:0 2px 10px #173b2933;display:none}}#coords{{position:absolute;z-index:2147483000;left:12px;bottom:82px;min-width:212px;background:#fffffff2;border:1px solid #dbe5dc;border-radius:10px;padding:9px 11px;color:#405548;font-size:11px;box-shadow:0 2px 10px #173b2928}}#coords .coord-head{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:4px}}#coords .coord-title{{font-weight:700;color:#244936;font-size:12px}}#coordCopy{{border:none;background:none;color:#1877d2;font-size:11px;cursor:pointer;padding:0;font-family:inherit}}#coordCopy:hover{{text-decoration:underline}}#coords .coord-row{{line-height:1.75;white-space:nowrap;font-variant-numeric:tabular-nums}}#coords .coord-sub{{margin-top:2px;color:#8ba296;font-size:10px;white-space:nowrap}}</style><script src="qrc:///qtwebchannel/qwebchannel.js"></script></head><body><div id="map"></div><div id="legend"></div><div id="selectionSummary"></div><div id="selectionBox"></div><div id="coords"><div class="coord-head"><span class="coord-title">坐标信息</span><button id="coordCopy" type="button" onclick="copyCoords()">复制</button></div><div class="coord-row" id="coordWgs">WGS84: —</div><div class="coord-row" id="coordProj">投影: —</div><div class="coord-sub">CGCS2000 · 3°带 35带（中央经线 105°）</div></div><button id="locate" title="定位到我的当前位置" aria-label="定位到我的当前位置" onclick="locateMe()"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="2.4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg></button><div id="toast"></div><div id="hint">天地图卫星影像 + 道路地名</div><div id="fail"></div><script>
var map=null,overlays=[],queuedFeatures=null,sdkReady=false,channelReady=false;
var sdkScript=document.createElement('script');sdkScript.src={sdk_url};sdkScript.onload=function(){{sdkReady=true;initMap();}};sdkScript.onerror=function(){{showError('无法连接天地图 HTTPS 接口 api.tianditu.gov.cn，请检查当前网络或代理线路。');}};document.head.appendChild(sdkScript);
new QWebChannel(qt.webChannelTransport,function(channel){{window.mapBridge=channel.objects.mapBridge;channelReady=true;initMap();}});
function initMap(){{if(!sdkReady||!channelReady)return;if(!window.T){{showError('天地图接口已响应，但地图对象未初始化；请检查 tk 是否有效以及应用类型是否支持浏览器端。');return;}}try{{map=new T.Map('map',{{minZoom:1,maxZoom:22}});map.centerAndZoom(new T.LngLat({ _CENTER[0] },{ _CENTER[1] }),6);window.setBasemap({json.dumps(self.basemap_type.currentIndex())});if(queuedFeatures)window.updateFeatures(queuedFeatures,window.currentColorMode||'统一颜色');}}catch(e){{showError('地图初始化失败：'+e.message);}}}}
window.setBasemap=function(index){{if(!map)return;try{{var types=[window.TMAP_NORMAL_MAP,window.TMAP_SATELLITE_MAP,window.TMAP_HYBRID_MAP];var names=['天地图矢量底图 + 中文注记','天地图卫星影像','天地图卫星影像 + 道路地名'];var type=types[index]||types[2];if(type)map.setMapType(type);document.getElementById('hint').textContent=names[index]||names[2];}}catch(e){{showError('切换天地图底图失败：'+e.message);}}}};
var coordTimer=setInterval(function(){{var el=document.getElementById('map');if(!map||!window.T||!el)return;clearInterval(coordTimer);try{{el.addEventListener('mousemove',function(e){{var rect=el.getBoundingClientRect();var p=screenToLngLat(e.clientX-rect.left,e.clientY-rect.top);updateCoordPanel(p[0],p[1]);}});var c=map.getCenter();updateCoordPanel(c.lng,c.lat);}}catch(err){{}}}},300);
function gaussProject(lng,lat){{var a=6378137.0,f=1/298.257222101,e2=2*f-f*f,ep2=e2/(1-e2);var L0=105*Math.PI/180,B=lat*Math.PI/180,L=lng*Math.PI/180,l=L-L0;var sinB=Math.sin(B),cosB=Math.cos(B),tanB=Math.tan(B);var N=a/Math.sqrt(1-e2*sinB*sinB),t2=tanB*tanB,eta2=ep2*cosB*cosB;var e4=e2*e2,e6=e4*e2,e8=e6*e2;var A0=1+3/4*e2+45/64*e4+175/256*e6+11025/16384*e8;var A2=3/4*e2+15/16*e4+525/512*e6+2205/2048*e8;var A4=15/64*e4+105/256*e6+2205/4096*e8;var A6=35/512*e6+315/2048*e8;var A8=315/16384*e8;var merid=a*(1-e2)*(A0*B-A2/2*Math.sin(2*B)+A4/4*Math.sin(4*B)-A6/6*Math.sin(6*B)+A8/8*Math.sin(8*B));var l2=l*l,c3=Math.pow(cosB,3),c5=Math.pow(cosB,5);var northing=merid+N/2*sinB*cosB*l2+N/24*sinB*c3*(5-t2+9*eta2+4*eta2*eta2)*l2*l2+N/720*sinB*c5*(61-58*t2+t2*t2+270*eta2-330*eta2*t2)*l2*l2*l2;var easting=500000+N*cosB*l+N/6*c3*(1-t2+eta2)*l2*l+N/120*c5*(5-18*t2+t2*t2+14*eta2-58*eta2*t2)*l2*l2*l;return [northing,easting];}}
function updateCoordPanel(lng,lat){{try{{var p=gaussProject(lng,lat);var wgs='WGS84: '+lng.toFixed(6)+', '+lat.toFixed(6);var proj='投影: X: '+p[0].toFixed(3)+', Y: '+p[1].toFixed(3);document.getElementById('coordWgs').textContent=wgs;document.getElementById('coordProj').textContent=proj;window.__coordText=wgs+'\\n'+proj;}}catch(err){{}}}}
function copyCoords(){{var text=window.__coordText||'';if(!text){{showToast('请先把鼠标移到地图上再复制坐标');return;}}try{{if(navigator.clipboard&&navigator.clipboard.writeText){{navigator.clipboard.writeText(text).then(function(){{showToast('坐标已复制');}},function(){{copyCoordsFallback(text);}});return;}}}}catch(err){{}}copyCoordsFallback(text);}}
function copyCoordsFallback(text){{var area=document.createElement('textarea');area.value=text;area.style.position='fixed';area.style.opacity='0';document.body.appendChild(area);area.select();try{{document.execCommand('copy');showToast('坐标已复制');}}catch(err){{showToast('复制失败，请手动选择坐标文本');}}document.body.removeChild(area);}}
var locationMarker=null,locationCircle=null,toastTimer=null;
function showToast(message){{var el=document.getElementById('toast');el.textContent=message;el.style.display='block';clearTimeout(toastTimer);toastTimer=setTimeout(function(){{el.style.display='none';}},4200);}}
window.locateMe=function(){{if(!navigator.geolocation){{showToast('当前环境不支持设备定位，请检查系统定位服务。');return;}}var button=document.getElementById('locate');button.classList.add('busy');showToast('正在获取当前位置…');navigator.geolocation.getCurrentPosition(function(pos){{button.classList.remove('busy');var lat=pos.coords.latitude,lng=pos.coords.longitude;var point=new T.LngLat(lng,lat);map.centerAndZoom(point,15);if(locationMarker)map.removeOverLay(locationMarker);if(locationCircle)map.removeOverLay(locationCircle);locationMarker=new T.Marker(point);locationCircle=new T.Circle(point,Math.max(20,pos.coords.accuracy||30),{{color:'#1877d2',weight:2,opacity:.9,fillColor:'#4a9bea',fillOpacity:.16}});map.addOverLay(locationCircle);map.addOverLay(locationMarker);showToast('已定位到当前位置（精度约 '+Math.round(pos.coords.accuracy||0)+' 米）');}},function(err){{button.classList.remove('busy');var message=err.code===1?'定位权限未允许，请在弹出的系统提示中允许访问位置。':err.code===2?'暂时无法获取位置，请检查设备定位服务。':'获取位置超时，请稍后重试。';showToast(message);}},{{enableHighAccuracy:true,timeout:18000,maximumAge:30000}});}};
function showError(msg){{var box=document.getElementById('fail');box.style.display='flex';box.textContent=msg;if(window.mapBridge)mapBridge.reportError(msg);}}
function clearLayers(){{overlays.forEach(function(item){{try{{map.removeOverLay(item);}}catch(e){{}}}});overlays=[];}}
function colorFor(feature,layer,style){{var p=feature.properties||{{}};if(style.mode==='统一颜色')return layer.color||'#23834a';if(style.mode==='按树种')return style.categories[p.__species||'未填写']||'#23834a';if(style.mode==='按质检状态')return style.categories[p.__quality_status||'未质检']||'#9aa7a0';var value=Number(p[style.property]||0),index=0,breaks=style.breaks||[];while(index<breaks.length-2&&value>breaks[index+1])index++;return style.classes&&style.classes[index]?style.classes[index].color:(layer.color||'#23834a');}}
function renderLegend(style){{var panel=document.getElementById('legend');panel.replaceChildren();if(!style||!style.classes||!style.classes.length||style.mode==='统一颜色'){{panel.style.display='none';return;}}var title=document.createElement('div');title.className='legend-title';title.textContent='专题图例 · '+style.mode;panel.appendChild(title);style.classes.forEach(function(item){{var row=document.createElement('div');row.className='legend-row';var swatch=document.createElement('span');swatch.className='legend-swatch';swatch.style.backgroundColor=item.color;var label=document.createElement('span');label.textContent=item.label;row.appendChild(swatch);row.appendChild(label);panel.appendChild(row);}});panel.style.display='block';}}
function selectMapFeature(feature){{var p=feature.properties||{{}};window.mapBridge.selectFeature(String(p.__layer_id||''),String(p.__row_id||''));}}
function drawGeometry(geometry,feature,color,selected){{if(!geometry)return;var kind=geometry.type,coords=geometry.coordinates;var stroke=selected?'#f07622':color;var opts={{color:stroke,weight:selected?4:2,opacity:0.98,fillColor:selected?'#ffb35c':color,fillOpacity:selected?0.62:0.36}};function points(ring){{return ring.map(function(p){{return new T.LngLat(p[0],p[1]);}});}}var list=[];if(kind==='Polygon')list=[coords];else if(kind==='MultiPolygon')list=coords;else if(kind==='LineString'||kind==='MultiLineString'){{var lines=kind==='LineString'?[coords]:coords;lines.forEach(function(c){{var line=new T.Polyline(points(c),{{color:stroke,weight:selected?5:3,opacity:0.95}});map.addOverLay(line);line.addEventListener('click',function(){{selectMapFeature(feature);}});overlays.push(line);}});return;}}else if(kind==='Point'||kind==='MultiPoint'){{var pts=kind==='Point'?[coords]:coords;pts.forEach(function(p){{var marker=new T.Marker(new T.LngLat(p[0],p[1]));map.addOverLay(marker);marker.addEventListener('click',function(){{selectMapFeature(feature);}});overlays.push(marker);}});return;}}list.forEach(function(poly){{if(!poly||!poly.length)return;var rings=poly.map(points);var overlay=new T.Polygon(rings[0],opts);map.addOverLay(overlay);overlay.addEventListener('click',function(){{selectMapFeature(feature);}});overlays.push(overlay);}});}}
function collect(g,out){{if(!g)return;function walk(v){{if(typeof v[0]==='number'&&typeof v[1]==='number')out.push(v);else if(Array.isArray(v))v.forEach(walk);}}walk(g.coordinates);}}
window.zoomToBounds=function(bounds){{if(!map||!bounds||bounds.length!==4)return;var sw=new T.LngLat(bounds[0],bounds[1]),ne=new T.LngLat(bounds[2],bounds[3]);if(typeof map.setViewport==='function')map.setViewport([sw,ne]);else map.centerAndZoom(new T.LngLat((bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2),12);}};
window.currentLayers=[];window.selectedMapFeature=null;
window.selectedRows={{}};window.currentRenderStyle={{mode:'统一颜色',classes:[],breaks:[],categories:{{}}}};
window.updateFeatures=function(collection,mode,style){{if(!map)return;window.currentLayers=(collection&&collection.layers)||[];window.currentColorMode=mode||'统一颜色';window.currentRenderStyle=style||window.currentRenderStyle;renderLegend(window.currentRenderStyle);clearLayers();window.currentLayers.slice().reverse().forEach(function(layer){{if(!layer.visible)return;(layer.features||[]).forEach(function(feature){{var color=colorFor(feature,layer,window.currentRenderStyle);var p=feature.properties||{{}};var rowId=String(p.__row_id);var selected=(window.selectedMapFeature&&window.selectedMapFeature.layerId===layer.id&&window.selectedMapFeature.rowId===rowId)||(window.selectedRows[layer.id]&&window.selectedRows[layer.id].indexOf(rowId)>=0);drawGeometry(feature.geometry,feature,color,selected);}});}});}};
window.focusFeature=function(layerId,rowId){{var found=null;window.currentLayers.some(function(layer){{if(layer.id!==layerId)return false;found=(layer.features||[]).find(function(feature){{return String(feature.properties.__row_id)===String(rowId);}});return !!found;}});if(!found)return;window.selectedMapFeature={{layerId:layerId,rowId:String(rowId)}};window.updateFeatures({{layers:window.currentLayers}},window.currentColorMode,window.currentRenderStyle);var coords=[];collect(found.geometry,coords);if(coords.length){{var xs=coords.map(function(p){{return p[0];}}),ys=coords.map(function(p){{return p[1];}});window.zoomToBounds([Math.min.apply(null,xs),Math.min.apply(null,ys),Math.max.apply(null,xs),Math.max.apply(null,ys)]);}}}};
window.focusSelection=function(layerId,ids){{var wanted=new Set((ids||[]).map(String)),coords=[];window.currentLayers.forEach(function(layer){{if(layer.id!==layerId)return;(layer.features||[]).forEach(function(feature){{if(wanted.has(String((feature.properties||{{}}).__row_id)))collect(feature.geometry,coords);}});}});if(!coords.length)return;var xs=coords.map(function(p){{return p[0];}}),ys=coords.map(function(p){{return p[1];}});window.zoomToBounds([Math.min.apply(null,xs),Math.min.apply(null,ys),Math.max.apply(null,xs),Math.max.apply(null,ys)]);}};
window.setSelectedFeatures=function(layerId,ids,summary){{window.selectedMapFeature=null;window.selectedRows[layerId]=ids||[];var status=document.getElementById('selectionSummary');status.textContent=summary||'';status.style.display=summary?'block':'none';window.updateFeatures({{layers:window.currentLayers}},window.currentColorMode,window.currentRenderStyle);}};
window.clearFeatureSelection=function(){{window.selectedMapFeature=null;window.selectedRows={{}};var status=document.getElementById('selectionSummary');status.textContent='';status.style.display='none';window.updateFeatures({{layers:window.currentLayers}},window.currentColorMode,window.currentRenderStyle);}};
window.setMapColorMode=function(mode,style){{window.currentColorMode=mode;window.updateFeatures({{layers:window.currentLayers}},mode,style||window.currentRenderStyle);}};
window.setRectangleSelectMode=function(enabled){{selectionMode=!!enabled;document.body.classList.toggle('selecting',selectionMode);}};
var selectionMode=false,selectionStart=null,selectionDragging=false,selectionBox=document.getElementById('selectionBox'),mapElement=document.getElementById('map');
function screenToLngLat(x,y){{var center=map.getCenter(),zoom=map.getZoom(),size=256*Math.pow(2,zoom);var cx=(center.lng+180)/360*size,rad=center.lat*Math.PI/180,cy=(1-Math.log(Math.tan(rad)+1/Math.cos(rad))/Math.PI)/2*size;var px=cx+x-mapElement.clientWidth/2,py=cy+y-mapElement.clientHeight/2;var lng=px/size*360-180,n=Math.PI-2*Math.PI*py/size,lat=180/Math.PI*Math.atan((Math.exp(n)-Math.exp(-n))/2);return [lng,lat];}}
function updateSelectionBox(x,y){{var left=Math.min(selectionStart.x,x),top=Math.min(selectionStart.y,y),width=Math.abs(x-selectionStart.x),height=Math.abs(y-selectionStart.y),rect=mapElement.getBoundingClientRect();selectionBox.style.display='block';selectionBox.style.left=(rect.left+left)+'px';selectionBox.style.top=(rect.top+top)+'px';selectionBox.style.width=width+'px';selectionBox.style.height=height+'px';}}
document.addEventListener('pointerdown',function(e){{if(!selectionMode||e.button!==0||!mapElement.contains(e.target))return;e.preventDefault();e.stopPropagation();if(e.stopImmediatePropagation)e.stopImmediatePropagation();var rect=mapElement.getBoundingClientRect();selectionStart={{x:e.clientX-rect.left,y:e.clientY-rect.top}};selectionDragging=true;mapElement.setPointerCapture&&mapElement.setPointerCapture(e.pointerId);updateSelectionBox(selectionStart.x,selectionStart.y);}},true);
document.addEventListener('pointermove',function(e){{if(!selectionDragging)return;e.preventDefault();e.stopPropagation();var rect=mapElement.getBoundingClientRect();updateSelectionBox(e.clientX-rect.left,e.clientY-rect.top);}},true);
document.addEventListener('pointerup',function(e){{if(!selectionDragging)return;e.preventDefault();e.stopPropagation();selectionDragging=false;var rect=mapElement.getBoundingClientRect(),end={{x:e.clientX-rect.left,y:e.clientY-rect.top}},start=selectionStart;selectionBox.style.display='none';if(Math.abs(end.x-start.x)<5||Math.abs(end.y-start.y)<5)return;var a=screenToLngLat(start.x,start.y),b=screenToLngLat(end.x,end.y);window.mapBridge.selectBounds(Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[0],b[0]),Math.max(a[1],b[1]));}},true);
document.addEventListener('pointercancel',function(){{selectionDragging=false;selectionBox.style.display='none';}},true);
</script></body></html>'''
        self.web.setHtml(html_doc, QUrl("https://localhost/"))

    def _on_map_loaded(self, ok):
        if not ok:
            self._show_map_error("地图页面加载失败，请检查网络连接。")
            return
        self.web.page().runJavaScript("typeof window.updateFeatures === 'function'", self._push_features_if_ready)

    def _on_feature_permission_requested(self, origin, feature):
        """只在用户点击地图定位并触发请求时询问位置权限。"""
        if feature != QWebEnginePage.Feature.Geolocation:
            self.web.page().setFeaturePermission(
                origin, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser
            )
            return
        answer = QMessageBox.question(
            self,
            "允许当前位置定位",
            "允许本系统读取设备当前位置吗？位置仅用于将地图移动到当前位置，不会保存。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        policy = (
            QWebEnginePage.PermissionPolicy.PermissionGrantedByUser
            if answer == QMessageBox.StandardButton.Yes
            else QWebEnginePage.PermissionPolicy.PermissionDeniedByUser
        )
        self._location_permission_granted = answer == QMessageBox.StandardButton.Yes
        self.web.page().setFeaturePermission(origin, feature, policy)

    def _push_features_if_ready(self, ready):
        if not ready:
            return
        self._web_ready = True
        layers = []
        for layer in self._layers:
            features = layer.get("filtered_features", layer["features"]) if layer["id"] == self._active_layer_id else layer["features"]
            layers.append({"id": layer["id"], "name": layer["name"], "color": layer["color"], "visible": layer["visible"], "features": features})
        collection = {"layers": layers}
        style = self._build_render_style(layers)
        payload = json.dumps(collection, ensure_ascii=False, allow_nan=False).replace("\u2028", " ").replace("\u2029", " ")
        mode = json.dumps(self.color_mode.currentText(), ensure_ascii=False)
        style_payload = json.dumps(style, ensure_ascii=False, allow_nan=False)
        self.web.page().runJavaScript(f"window.currentColorMode={mode};window.currentRenderStyle={style_payload};window.updateFeatures({payload},{mode},{style_payload});")
        self.web.page().runJavaScript(f"window.setRectangleSelectMode({str(self.btn_select_subcomps.isChecked()).lower()});")

    def _set_basemap(self, index):
        if self._web_ready:
            self.web.page().runJavaScript(f"window.setBasemap({int(index)});")

    def _show_map_placeholder(self, message="地图正在准备"):
        self._web_ready = False
        self.web.setHtml(f'''<!DOCTYPE html><html><meta charset="utf-8"><body style="margin:0;height:100vh;display:grid;place-items:center;background:#eef3ef;font-family:'Microsoft YaHei',sans-serif;color:#53685a"><div style="text-align:center;padding:32px"><div style="font-size:36px;color:#75977e">⌖</div><div style="font-weight:600;margin-top:10px">伐区空间分布图</div><div style="font-size:13px;margin-top:8px">{html.escape(message)}</div></div></body></html>''')

    def _show_feature(self, layer_id, row_id):
        layer = next((entry for entry in self._layers if entry["id"] == layer_id), None)
        if not layer:
            return
        if self._selection_layer_id and self._selection_layer_id != layer_id:
            self._clear_feature_selection()
        self._active_layer_id = layer_id
        self._activate_layer(layer)
        feature = next((item for item in layer["features"] if str(item["properties"].get("__row_id")) == str(row_id)), None)
        if not feature:
            return
        self._refresh_details(feature["properties"])
        self._refresh_layer_list(select_id=layer_id)
        for row in range(self.attribute_table.rowCount()):
            item = self.attribute_table.item(row, 0) if self.attribute_table.columnCount() else None
            if item and str(item.data(Qt.ItemDataRole.UserRole)) == str(row_id):
                self.attribute_table.selectRow(row)
                self.right_tabs.setCurrentIndex(2)
                break
        self.web.page().runJavaScript(f"window.focusFeature({json.dumps(layer_id)},{json.dumps(str(row_id))});")

    def _refresh_details(self, props):
        while self.detail_grid.count():
            item = self.detail_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not props:
            self.detail_name.setText("选择地图中的小班")
            return
        self.detail_name.setText(f"小班 {html.escape(str(props.get('__id', '')))}")
        quality_status = props.get("__quality_status", "未质检")
        quality_count = int(self._numeric(props.get("__quality_count")))
        quality_value = f"{quality_status}（{quality_count} 项）" if quality_status in ("错误", "提醒") else quality_status
        values = [
            ("树种", props.get("__species", "未填写")),
            ("面积", f"{self._numeric(props.get('__area_ha')):.3f} 公顷"),
            ("蓄积量", f"{self._numeric(props.get('__vol')):.2f} 立方米"),
            ("株数", f"{int(self._numeric(props.get('__count'))):,} 株"),
            ("出材量", f"{self._numeric(props.get('__out')):.2f} 立方米"),
            ("质检状态", quality_value),
        ]
        for row, (label, value) in enumerate(values):
            key_label = QLabel(label)
            key_label.setStyleSheet("font-size:10px;color:#87938b")
            value_label = QLabel(str(value))
            value_label.setWordWrap(True)
            value_label.setStyleSheet("font-size:12px;color:#294d36;font-weight:600")
            self.detail_grid.addWidget(key_label, row, 0)
            self.detail_grid.addWidget(value_label, row, 1)
        quality_summary = str(props.get("__quality_summary", ""))
        self.detail_note.setText(
            f"数据来自当前矢量属性及已匹配的桉树专项结果。质检说明：{quality_summary}"
        )

    def _show_map_error(self, message):
        if self._load_error_shown:
            return
        self._load_error_shown = True
        self.lbl_key.setText(message)

