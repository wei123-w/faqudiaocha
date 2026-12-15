# -*- coding: utf-8 -*-
"""多服务商 AI 助手配置管理。"""

import uuid

from PyQt6.QtCore import QThread, pyqtSignal, QSettings
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QCheckBox, QSpinBox, QPushButton, QFrame, QMessageBox, QComboBox,
)

from src.core.ai_assistant import AIAssistantClient
from src.core.ai_providers import PROVIDERS, get_provider
from src.core.credential_store import CredentialStore, CredentialStoreError
from src.ui.styles import C, RADIUS
from src.ui.components.ai_workers import keep_worker_alive


class _ServiceWorker(QThread):
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, values, key, action, parent=None):
        super().__init__(parent)
        self.values = dict(values)
        self.key = key
        self.action = action

    def run(self):
        try:
            client = AIAssistantClient(
                self.values.get("base_url"), self.values.get("model") or "model-list",
                self.key, self.values.get("timeout_seconds", 45),
                self.values.get("provider", "custom"),
            )
            if self.action == "models":
                result = client.list_models()
            else:
                result = client.ask([{"role": "user", "content": "请只回复：连接成功。"}])
            self.succeeded.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class AIAssistantSettingsPanel(QWidget):
    def __init__(self, app_config, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.worker = None
        self._loading = False
        self._selected_provider_id = None
        self._build_ui()
        self.load_values()

    @staticmethod
    def _float_settings():
        return QSettings("Xiaoyu", "FellingSurvey")

    def _float_enabled(self):
        return self._float_settings().value("ai_assistant/float_visible", True, type=bool)

    def _toggle_float(self, checked):
        """切换主界面悬浮 AI 助手图标的显示状态"""
        self._float_settings().setValue("ai_assistant/float_visible", bool(checked))
        assistant = getattr(self.window(), "ai_assistant", None)
        if assistant is not None:
            assistant.set_float_enabled(checked)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 24)
        layout.setSpacing(13)
        title = QLabel("林业 AI 助手")
        title.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {C['text_primary']};")
        layout.addWidget(title)
        desc = QLabel("管理不同 AI 服务商的连接配置。密钥保存在本机 Windows 凭据管理器；本地质检与操作帮助不依赖网络。")
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {C['text_secondary']};")
        layout.addWidget(desc)

        float_card = QFrame()
        float_card.setStyleSheet(f"QFrame {{ background: {C['card']}; border: 1px solid {C['border']}; border-radius: {RADIUS['panel']}px; }}")
        float_row = QHBoxLayout(float_card)
        float_row.setContentsMargins(18, 12, 18, 12)
        float_row.setSpacing(12)
        self.chk_float = QCheckBox("显示主界面悬浮 AI 助手图标")
        self.chk_float.setChecked(self._float_enabled())
        self.chk_float.toggled.connect(self._toggle_float)
        float_row.addWidget(self.chk_float)
        float_tip = QLabel("隐藏后可在本页重新开启；临时收起可点击悬浮图标左侧的小箭头。")
        float_tip.setWordWrap(True)
        float_tip.setStyleSheet(f"color: {C['text_secondary']}; font-size: 12px;")
        float_row.addWidget(float_tip, 1)
        layout.addWidget(float_card)

        card = QFrame()
        card.setStyleSheet(f"QFrame {{ background: {C['card']}; border: 1px solid {C['border']}; border-radius: {RADIUS['panel']}px; }}")
        form = QFormLayout(card)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)

        self.profile_selector = QComboBox()
        self.profile_selector.currentIndexChanged.connect(self._profile_selected)
        form.addRow("已保存配置", self.profile_selector)

        self.provider = QComboBox()
        for key, data in PROVIDERS.items():
            self.provider.addItem(data["label"], key)
        self.provider.currentIndexChanged.connect(self._provider_changed)
        form.addRow("供应商", self.provider)

        self.profile_name = QLineEdit()
        self.profile_name.setPlaceholderText("例如：工作用 OpenRouter")
        form.addRow("配置名称", self.profile_name)

        self.base_url = QLineEdit()
        self.base_url.setPlaceholderText("服务商 API 地址")
        form.addRow("接口地址", self.base_url)

        model_row = QHBoxLayout()
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.model.setPlaceholderText("获取目录后选择，或手动填写模型编号")
        self.model.currentIndexChanged.connect(self._model_selected)
        model_row.addWidget(self.model, 1)
        self.btn_models = QPushButton("获取模型")
        self.btn_models.clicked.connect(self.fetch_models)
        model_row.addWidget(self.btn_models)
        model_container = QWidget()
        model_container.setLayout(model_row)
        form.addRow("模型", model_container)

        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText("留空表示保留此配置已保存的密钥")
        form.addRow("API 密钥", self.api_key)

        self.timeout = QSpinBox()
        self.timeout.setRange(5, 180)
        self.timeout.setValue(90)
        self.timeout.setSuffix(" 秒")
        form.addRow("超时（秒）", self.timeout)
        layout.addWidget(card)

        self.model_note = QLabel("模型目录可能仅显示当前密钥有权调用的模型。获取失败时仍可手动输入准确的 API 模型编号。")
        self.model_note.setWordWrap(True)
        self.model_note.setStyleSheet(f"color: {C['text_muted']}; font-size: 11px;")
        layout.addWidget(self.model_note)

        options = QHBoxLayout()
        self.enabled = QCheckBox("启用云端 AI 问答")
        self.share_context = QCheckBox("解释结果时默认同意发送汇总（每次仍确认）")
        options.addWidget(self.enabled)
        options.addWidget(self.share_context)
        options.addStretch()
        layout.addLayout(options)

        actions = QHBoxLayout()
        self.btn_new = QPushButton("新建")
        self.btn_save = QPushButton("保存")
        self.btn_test = QPushButton("测试连接")
        self.btn_default = QPushButton("设为默认")
        self.btn_delete = QPushButton("删除配置")
        self.btn_save.setStyleSheet(f"background: {C['blue']}; color: white; font-weight: bold;")
        for button in (self.btn_new, self.btn_save, self.btn_test, self.btn_default, self.btn_delete):
            actions.addWidget(button)
        layout.addLayout(actions)
        self.key_status = QLabel()
        self.result = QLabel("")
        self.result.setWordWrap(True)
        for label in (self.key_status, self.result):
            label.setStyleSheet(f"color: {C['text_secondary']}; font-size: 11px;")
            layout.addWidget(label)
        safety = QLabel("发送到云端的内容由你主动触发。AI 仅提供解释和建议，不会更改计算结果、公式或录入数据。Ollama 使用本机服务，不需要 API 密钥。")
        safety.setWordWrap(True)
        safety.setStyleSheet(f"color: {C['text_muted']}; font-size: 10px;")
        layout.addWidget(safety)
        layout.addStretch()

        self.btn_new.clicked.connect(self.new_profile)
        self.btn_save.clicked.connect(self.save_profile)
        self.btn_test.clicked.connect(self.test_connection)
        self.btn_default.clicked.connect(self.set_default)
        self.btn_delete.clicked.connect(self.delete_profile)

    def load_values(self):
        self._loading = True
        values = self.app_config.get_ai_assistant()
        profiles = values.get("profiles", [])
        active_id = values.get("active_profile_id", "")
        self.profile_selector.clear()
        self.profile_selector.addItem("（未选择配置）", "")
        for profile in profiles:
            marker = " ★" if profile.get("id") == active_id else ""
            self.profile_selector.addItem(profile.get("name", "未命名配置") + marker, profile.get("id"))
        index = self.profile_selector.findData(active_id)
        self.profile_selector.setCurrentIndex(index if index >= 0 else 0)
        self.enabled.setChecked(bool(values.get("enabled", False)))
        self.share_context.setChecked(bool(values.get("share_context_by_default", False)))
        profile = next((item for item in profiles if item.get("id") == active_id), None)
        if profile:
            self._populate_profile(profile)
        elif values.get("base_url"):
            migrated = {"id": "legacy-default", "provider": "custom", "name": "旧版 AI 配置", **values}
            self._populate_profile(migrated)
        else:
            self._clear_form()
        self._loading = False
        self._provider_changed()
        self._update_key_status()

    def _populate_profile(self, profile):
        provider = profile.get("provider", "custom")
        self.provider.setCurrentIndex(max(0, self.provider.findData(provider)))
        self._selected_provider_id = provider
        self.profile_name.setText(profile.get("name", ""))
        preset_url = get_provider(provider)["base_url"]
        self.base_url.setText(profile.get("base_url") or preset_url)
        self._set_model(profile.get("model", ""))
        self.timeout.setValue(int(profile.get("timeout_seconds", 90)))
        self._current_profile_id = profile.get("id", "")

    def _clear_form(self):
        self._current_profile_id = ""
        self.provider.setCurrentIndex(0)
        self._selected_provider_id = self.provider.currentData()
        self.profile_name.clear()
        self.base_url.setText(get_provider(self.provider.currentData())["base_url"])
        self._set_model(get_provider(self.provider.currentData()).get("default_model", ""))
        self.timeout.setValue(90)
        self.api_key.clear()

    def _set_model(self, model):
        self.model.blockSignals(True)
        self.model.clear()
        preset = get_provider(self.provider.currentData())
        for model_id, display_name in preset.get("featured_models", []):
            self.model.addItem(f"{display_name}  ·  {model_id}", model_id)
        if model:
            index = self.model.findData(model)
            if index < 0:
                self.model.addItem(model, model)
                index = self.model.count() - 1
            self.model.setCurrentIndex(index)
            self.model.setEditText(model)
        else:
            self.model.setCurrentIndex(-1)
            self.model.setEditText("")
        self.model.blockSignals(False)

    def _provider_changed(self):
        if self._loading:
            return
        provider = self.provider.currentData()
        preset = get_provider(provider)
        if provider != self._selected_provider_id:
            self.base_url.setText(preset["base_url"])
            self._selected_provider_id = provider
            self._set_model(preset.get("default_model", ""))
        self.model_note.setText(
            "模型目录可在线获取；常用官方模型也已预置，可直接选择。" if provider == "bigmodel"
            else "该供应商支持在线获取模型目录。" if preset["models"] != "manual"
            else "该供应商不提供通用模型目录接口，请从服务控制台复制模型编号后手动输入。"
        )
        if provider == "ollama":
            self.api_key.setEnabled(False)
            self.api_key.setPlaceholderText("Ollama 本地服务无需密钥")
        else:
            self.api_key.setEnabled(True)
            self.api_key.setPlaceholderText("留空表示保留此配置已保存的密钥")

    def _model_selected(self, index):
        if index < 0 or self._loading:
            return
        model_id = self.model.itemData(index)
        if model_id:
            self.model.setEditText(str(model_id))

    def _profile_selected(self, index):
        if self._loading or index <= 0:
            return
        profile_id = self.profile_selector.itemData(index)
        profile = next((item for item in self.app_config.get_ai_assistant().get("profiles", []) if item.get("id") == profile_id), None)
        if profile:
            self._loading = True
            self._populate_profile(profile)
            self._loading = False
            self._update_key_status()

    def new_profile(self):
        self._loading = True
        self._current_profile_id = "profile-" + uuid.uuid4().hex[:12]
        self.profile_selector.setCurrentIndex(0)
        self.profile_name.setText("新建配置")
        self.provider.setCurrentIndex(0)
        self._selected_provider_id = self.provider.currentData()
        self.base_url.setText(get_provider(self.provider.currentData())["base_url"])
        self._set_model(get_provider(self.provider.currentData()).get("default_model", ""))
        self.api_key.clear()
        self.timeout.setValue(90)
        self._loading = False
        self._update_key_status()

    def _profile_values(self):
        profile_id = self._current_profile_id or "profile-" + uuid.uuid4().hex[:12]
        self._current_profile_id = profile_id
        return {
            "id": profile_id,
            "provider": self.provider.currentData() or "custom",
            "name": self.profile_name.text().strip(),
            "base_url": self.base_url.text().strip(),
            "model": self.model.currentText().strip(),
            "timeout_seconds": self.timeout.value(),
        }

    def _credential_name(self, profile_id=None):
        profile_id = profile_id or self._current_profile_id
        return "api-key:" + (profile_id or "legacy-default")

    def _get_key(self, profile_id=None, provider=None):
        if provider == "ollama":
            return ""
        store = CredentialStore()
        key = store.get_secret(self._credential_name(profile_id))
        if not key and profile_id == "legacy-default":
            key = store.get_secret("api-key")
        return key

    def save_profile(self):
        profile = self._profile_values()
        ok, errors = self.app_config.save_ai_profile(profile)
        if not ok:
            QMessageBox.warning(self, "设置有误", "\n".join(errors))
            return False
        try:
            if self.api_key.text().strip():
                CredentialStore().set_secret(self._credential_name(profile["id"]), self.api_key.text().strip())
                self.api_key.clear()
            values = {"enabled": self.enabled.isChecked(), "share_context_by_default": self.share_context.isChecked()}
            valid, errors = self.app_config.set_ai_assistant(values)
            if not valid:
                QMessageBox.warning(self, "设置有误", "\n".join(errors))
                return False
        except CredentialStoreError as exc:
            QMessageBox.critical(self, "密钥保存失败", str(exc))
            return False
        if not self.app_config.save():
            QMessageBox.critical(self, "保存失败", "无法写入 AI 助手设置。")
            return False
        saved_id = profile["id"]
        self.load_values()
        saved_index = self.profile_selector.findData(saved_id)
        if saved_index >= 0:
            self.profile_selector.setCurrentIndex(saved_index)
        self.result.setText("配置已保存。")
        return True

    def _start_worker(self, action):
        if action == "test" and not self.save_profile():
            return
        profile = self._profile_values()
        if action == "models" and not profile["model"]:
            profile["model"] = "model-list"
        try:
            key = self.api_key.text().strip() or self._get_key(profile["id"], profile["provider"])
        except CredentialStoreError as exc:
            self.result.setText(str(exc))
            return
        if profile["provider"] != "ollama" and not key:
            self.result.setText("请先填写 API 密钥并保存。")
            return
        self.btn_test.setEnabled(False)
        self.btn_models.setEnabled(False)
        self.result.setText("正在获取模型目录……" if action == "models" else "正在测试连接……")
        self.worker = _ServiceWorker(profile, key, action)
        self.worker.succeeded.connect(lambda result, kind=action: self._worker_succeeded(kind, result))
        self.worker.failed.connect(self._worker_failed)
        self.worker.finished.connect(self._worker_finished)
        keep_worker_alive(self.worker)
        self.worker.start()

    def fetch_models(self):
        self._start_worker("models")

    def test_connection(self):
        self._start_worker("test")

    def _worker_succeeded(self, action, result):
        if action == "models":
            current = self.model.currentText().strip()
            self.model.blockSignals(True)
            self.model.clear()
            for model_id, display_name in result:
                self.model.addItem(f"{display_name}  ·  {model_id}", model_id)
            for model_id, display_name in get_provider(self.provider.currentData()).get("featured_models", []):
                if self.model.findData(model_id) < 0:
                    self.model.addItem(f"{display_name}  ·  {model_id}", model_id)
            match = next((i for i in range(self.model.count()) if self.model.itemData(i) == current), -1)
            if match >= 0:
                self.model.setCurrentIndex(match)
                self.model.setCurrentText(current)
            else:
                self.model.setCurrentIndex(-1)
                self.model.setEditText(current)
            self.model.blockSignals(False)
            self.result.setText(f"已获取 {len(result)} 个模型。选择列表项，或继续手动输入模型编号。")
        else:
            self.result.setText(f"连接成功：{result}")

    def _worker_failed(self, message):
        self.result.setText(f"操作失败：{message}")

    def _worker_finished(self):
        self.btn_test.setEnabled(True)
        self.btn_models.setEnabled(True)
        self.worker = None

    def set_default(self):
        if not self.save_profile():
            return
        profile_id = self._current_profile_id
        if not profile_id:
            QMessageBox.information(self, "提示", "请先保存一项配置。")
            return
        if not self.app_config.set_default_ai_profile(profile_id):
            QMessageBox.warning(self, "提示", "当前配置尚未保存。")
            return
        if not self.app_config.save():
            QMessageBox.critical(self, "保存失败", "无法写入 AI 助手设置。")
            return
        self.load_values()
        self.result.setText("已设为默认配置，悬浮助手将使用此服务商。")

    def delete_profile(self):
        profile_id = self._current_profile_id
        if not profile_id:
            QMessageBox.information(self, "提示", "当前没有可删除的已保存配置。")
            return
        reply = QMessageBox.question(self, "删除配置", "删除这项服务配置及其本机保存的密钥吗？")
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            CredentialStore().delete_secret(self._credential_name(profile_id))
            if profile_id == "legacy-default":
                CredentialStore().delete_secret("api-key")
        except CredentialStoreError as exc:
            QMessageBox.critical(self, "删除失败", str(exc))
            return
        self.app_config.delete_ai_profile(profile_id)
        if not self.app_config.save():
            QMessageBox.critical(self, "保存失败", "无法写入 AI 助手设置。")
            return
        self.load_values()

    def _update_key_status(self):
        try:
            provider = self.provider.currentData()
            key = self._get_key(provider=provider)
            self.key_status.setText("本地模型：无需密钥" if provider == "ollama" else "已保存此配置的服务密钥" if key else "尚未保存此配置的服务密钥")
        except CredentialStoreError as exc:
            self.key_status.setText(str(exc))

