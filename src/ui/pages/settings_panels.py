# -*- coding: utf-8 -*-
"""设置模块分组面板"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFormLayout,
    QFrame, QMessageBox, QGridLayout
)
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import (
    ModernButton, ModernLineEdit, ModernComboBox, ModernDoubleSpinBox
)
from src.ui.styles import C, RADIUS


def _panel_card(parent=None):
    card = QFrame(parent)
    card.setStyleSheet(f"""
        QFrame {{
            background: {C['surface']};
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
        self.default_inputs["default_species"].addItems(["杉木", "松木", "桉树"])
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
