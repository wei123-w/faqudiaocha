# -*- coding: utf-8 -*-
"""选择并预览发送给 AI 的最小化上下文。"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QPlainTextEdit,
    QDialogButtonBox,
)
from src.ui.styles import C, RADIUS


class AIContextDialog(QDialog):
    def __init__(self, context_builder, selected=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("选择 AI 上下文")
        self.resize(590, 560)
        self.setStyleSheet(f"""
            QDialog {{ background: {C['bg']}; }}
            QLabel {{ color: {C['text_primary']}; }}
            QCheckBox {{ color: {C['text_primary']}; spacing: 8px; padding: 7px 2px; }}
            QCheckBox::indicator {{ width: 18px; height: 18px; }}
            QPlainTextEdit {{ background: {C['surface']}; color: {C['text_primary']}; border: 1px solid {C['border']};
                border-radius: {RADIUS['panel']}px; padding: 12px; selection-background-color: {C['primary']}; }}
            QPushButton {{ min-height: 34px; padding: 4px 14px; border-radius: {RADIUS['button']}px;
                border: 1px solid {C['border']}; background: {C['surface']}; color: {C['text_secondary']}; }}
            QPushButton:hover {{ border-color: {C['primary_light']}; background: {C['primary_bg']}; }}
        """)
        self.context_builder = context_builder
        selected = selected or set()
        layout = QVBoxLayout(self)
        title = QLabel("选择要随下一条问题发送的内容")
        title.setStyleSheet("font-size: 16px; font-weight: 700;")
        layout.addWidget(title)
        note = QLabel("默认不发送任何业务数据。只会发送下方预览中的汇总字段；不包含地理标识、林权证号、调查人员、完整历史或逐株样木。")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.summary = QCheckBox("附加最近一次计算汇总")
        self.summary.setChecked("summary" in selected)
        self.survey = QCheckBox("附加当前调查摘要（小班按序号匿名化）")
        self.survey.setChecked("survey" in selected)
        layout.addWidget(self.summary)
        layout.addWidget(self.survey)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("勾选上下文后，这里会显示准确的发送内容。")
        layout.addWidget(self.preview, 1)
        buttons = QDialogButtonBox()
        self.attach_button = buttons.addButton("附加到下一条问题", QDialogButtonBox.ButtonRole.AcceptRole)
        self.attach_button.setStyleSheet(f"background: {C['button_bg']}; color: white; border: none; font-weight: 600;")
        buttons.addButton("取消", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.summary.toggled.connect(self._refresh_preview)
        self.survey.toggled.connect(self._refresh_preview)
        self._refresh_preview()

    def _refresh_preview(self):
        selected = set()
        if self.summary.isChecked():
            selected.add("summary")
        if self.survey.isChecked():
            selected.add("survey")
        payload = self.context_builder(selected)
        if payload:
            import json
            self.preview.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            self.preview.setPlainText("未选择上下文。本次问题不会附带当前业务数据。")
        self.attach_button.setEnabled(bool(payload))

    def selected_categories(self):
        selected = set()
        if self.summary.isChecked():
            selected.add("summary")
        if self.survey.isChecked():
            selected.add("survey")
        return selected

    def selected_payload(self):
        return self.context_builder(self.selected_categories())
