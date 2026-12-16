# -*- coding: utf-8 -*-
"""主窗口左下角悬浮式林业助手。"""

from PyQt6.QtCore import Qt, QSize, QSettings
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QListWidget, QListWidgetItem, QDialog, QPlainTextEdit,
    QDialogButtonBox,
)

from src.core.credential_store import CredentialStore, CredentialStoreError
from src.core.local_assistant import LocalAssistant
from src.core.knowledge_base import KnowledgeBase
from src.ui.components.ai_workers import AssistantWorker, keep_worker_alive
from src.ui.components.line_icons import line_icon
from src.ui.dialogs.ai_context_dialog import AIContextDialog
from src.ui.styles import C, RADIUS


class AIAssistantWidget(QWidget):
    """不占页面布局的悬浮入口与助手面板。"""

    def __init__(self, parent, app_config, nav_bar, data_provider, summary_provider, navigate,
                 formula_provider, all_summaries_provider=None):
        super().__init__(parent)
        self.app_config = app_config
        self.nav_bar = nav_bar
        self.data_provider = data_provider
        self.summary_provider = summary_provider
        self.navigate = navigate
        self.formula_provider = formula_provider
        self.all_summaries_provider = all_summaries_provider or summary_provider
        self.local_assistant = LocalAssistant()
        self.knowledge_base = KnowledgeBase()
        self.pending_knowledge_sources = []
        self.pending_knowledge_documents = []
        self.pending_context_payload = {}
        self.pending_context_categories = set()
        self.last_failed_request = None
        self.messages = []
        self.worker = None
        self._build_ui(parent)
        self._apply_collapsed_state()
        self.reposition()
        if not self.is_float_enabled():
            self.setVisible(False)

    def _build_ui(self, host):
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.button = QPushButton(self)
        self.button.setGeometry(20, 0, 56, 56)
        self.button.setIcon(line_icon("tree", "#F4E6BD", 23))
        self.button.setIconSize(QSize(23, 23))
        self.button.setToolTip("林业 AI 助手")
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setStyleSheet(f"""
            QPushButton {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {C['forest_mid']}, stop:1 {C['primary_dark']});
                color: white; border: 2px solid {C['gold']}; border-radius: 28px; }}
            QPushButton:hover {{ border-color: {C['gold_light']}; background: {C['forest_glow']}; }}
            QPushButton:pressed {{ background: {C['primary']}; }}
        """)
        self.button.clicked.connect(self.toggle_panel)

        # 小箭头：收起 / 展开悬浮助手
        self.collapse_btn = QPushButton(self)
        self.collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.collapse_btn.setToolTip("收起 / 展开 AI 助手")
        self.collapse_btn.clicked.connect(self.toggle_collapsed)

        self.panel = QFrame(host)
        self.panel.setObjectName("forestAssistantPanel")
        self.panel.setFixedSize(410, 590)
        self.panel.setStyleSheet(f"""
            QFrame#forestAssistantPanel {{ background: {C['surface']}; border: 1px solid {C['border']};
                border-top: 3px solid {C['gold']}; border-radius: 14px; }}
            QLabel {{ color: {C['text_primary']}; }}
            QListWidget {{ background: #F5F8F6; border: 1px solid {C['border_light']}; border-radius: 12px; padding: 8px; }}
            QListWidget::item {{ border: none; background: transparent; }}
            QScrollBar:vertical {{ width: 7px; margin: 4px 2px; background: transparent; border: none; }}
            QScrollBar::handle:vertical {{ min-height: 28px; background: #C8D4CD; border-radius: 3px; }}
            QScrollBar::handle:vertical:hover {{ background: #9BAFA2; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QLineEdit {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 10px; padding: 10px; }}
            QLineEdit:focus {{ border: 1px solid {C['forest_glow']}; }}
            QPushButton {{ border-radius: 8px; padding: 7px 10px; }}
        """)
        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(14, 12, 14, 14)
        panel_layout.setSpacing(9)
        header = QHBoxLayout()
        emblem = QLabel()
        emblem.setFixedSize(30, 30)
        emblem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        emblem.setPixmap(line_icon("tree", C["primary"], 22).pixmap(QSize(22, 22)))
        header.addWidget(emblem)
        heading = QVBoxLayout()
        title = QLabel("林业助手")
        title.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        heading.addWidget(title)
        self.page_label = QLabel("当前模块：主页")
        self.page_label.setStyleSheet(f"font-size: 10px; color: {C['text_muted']};")
        heading.addWidget(self.page_label)
        header.addLayout(heading)
        header.addStretch()
        self.clear_button = QPushButton("清空")
        close_button = QPushButton("收起")
        for button in (self.clear_button, close_button):
            button.setStyleSheet(f"background: {C['bg']}; color: {C['text_secondary']}; border: none;")
        self.clear_button.clicked.connect(self.clear_chat)
        close_button.clicked.connect(self.panel.hide)
        header.addWidget(self.clear_button)
        header.addWidget(close_button)
        panel_layout.addLayout(header)

        self.chat_list = QListWidget()
        self.chat_list.setWordWrap(True)
        self.chat_list.setSpacing(6)
        self.chat_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chat_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.chat_list.verticalScrollBar().setSingleStep(7)
        panel_layout.addWidget(self.chat_list, 1)

        shortcuts = QHBoxLayout()
        self.quick_buttons = []
        for text in ("检查小班", "解释结果", "导入帮助", "操作指南"):
            button = QPushButton(text)
            button.setStyleSheet(f"background: {C['primary_bg']}; color: {C['primary']}; border: 1px solid #D6E8D8; font-size: 10px;")
            button.clicked.connect(lambda _checked=False, action=text: self.run_quick_action(action))
            shortcuts.addWidget(button)
            self.quick_buttons.append(button)
        panel_layout.addLayout(shortcuts)

        context_row = QHBoxLayout()
        self.context_button = QPushButton("＋ 添加上下文")
        self.context_button.setStyleSheet(
            f"background: {C['surface']}; color: {C['text_secondary']}; border: 1px solid {C['border']};"
            "font-size: 10px; text-align: left;"
        )
        self.context_button.clicked.connect(self.configure_context)
        context_row.addWidget(self.context_button)
        self.context_status = QLabel("默认不分享调查数据")
        self.context_status.setStyleSheet(f"font-size: 10px; color: {C['text_muted']};")
        context_row.addWidget(self.context_status, 1)
        panel_layout.addLayout(context_row)

        input_row = QHBoxLayout()
        self.retry_button = QPushButton("重试上一问")
        self.retry_button.setToolTip("重新发送最近一次失败的问题；附加上下文时会再次请求确认")
        self.retry_button.setStyleSheet(
            f"background: {C['gold_bg']}; color: {C['gold_dark']}; border: 1px solid {C['gold']};"
            "padding: 8px 9px;"
        )
        self.retry_button.clicked.connect(self.retry_last_request)
        self.retry_button.hide()
        self.input = QLineEdit()
        self.input.setPlaceholderText("输入问题，回车发送……")
        self.input.setMaxLength(2000)
        self.input.returnPressed.connect(self.send_message)
        self.send_button = QPushButton("发送")
        self.send_button.setStyleSheet(f"background: {C['button_bg']}; color: white; border: none; padding: 9px 14px;")
        self.send_button.clicked.connect(self.send_message)
        input_row.addWidget(self.retry_button)
        input_row.addWidget(self.input, 1)
        input_row.addWidget(self.send_button)
        panel_layout.addLayout(input_row)
        disclaimer = QLabel("AI 说明仅供参考，数值以系统计算结果为准。")
        disclaimer.setStyleSheet(f"font-size: 10px; color: {C['text_muted']};")
        panel_layout.addWidget(disclaimer)
        self.panel.hide()
        self._add_message("assistant", "你好，我可以帮你检查当前小班、说明计算结果或查找系统操作步骤。")

    def reposition(self):
        host = self.parentWidget()
        if not host:
            return
        # 右下角浮动按钮，避免遮挡左侧导航栏底部标语
        self.move(max(12, host.width() - self.width() - 20),
                  max(12, host.height() - self.height() - 20))
        self.raise_()
        if self.panel.isVisible():
            self._place_panel()

    def _place_panel(self):
        host = self.parentWidget()
        if not host:
            return
        x = max(12, min(host.width() - self.panel.width() - 20,
                        host.width() - self.panel.width() - 20))
        y = max(12, host.height() - self.panel.height() - self.height() - 32)
        self.panel.move(x, y)
        self.panel.raise_()

    # ── 悬浮助手显示 / 隐藏 ──

    @staticmethod
    def _settings():
        return QSettings("Xiaoyu", "FellingSurvey")

    def is_float_enabled(self):
        """悬浮图标是否启用（持久化到本地设置）"""
        return self._settings().value("ai_assistant/float_visible", True, type=bool)

    def set_float_enabled(self, enabled):
        self._settings().setValue("ai_assistant/float_visible", bool(enabled))
        if enabled:
            self.setVisible(True)
            self.reposition()
        else:
            if self.panel.isVisible():
                self.panel.hide()
            self.setVisible(False)

    def hide_assistant(self):
        """隐藏悬浮助手图标"""
        self.set_float_enabled(False)

    # ── 收起 / 展开（小箭头） ──

    def is_collapsed(self):
        return self._settings().value("ai_assistant/collapsed", False, type=bool)

    def toggle_collapsed(self):
        """点击小箭头收起或展开悬浮助手"""
        collapsed = not self.is_collapsed()
        self._settings().setValue("ai_assistant/collapsed", collapsed)
        if collapsed and self.panel.isVisible():
            self.panel.hide()
        self._apply_collapsed_state()
        self.reposition()

    def _apply_collapsed_state(self):
        collapsed = self.is_collapsed()
        if collapsed:
            self.setFixedSize(20, 34)
            self.button.setVisible(False)
            self.collapse_btn.setGeometry(0, 0, 20, 34)
            self.collapse_btn.setText("‹")
            self.collapse_btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(30,154,98,215);
                    color: white; border: none; border-radius: 10px;
                    font-size: 15px; font-weight: 700;
                }}
                QPushButton:hover {{ background: {C['forest_glow']}; }}
            """)
        else:
            self.setFixedSize(78, 56)
            self.button.setVisible(True)
            self.button.setGeometry(22, 0, 56, 56)
            self.collapse_btn.setGeometry(0, 16, 18, 24)
            self.collapse_btn.setText("›")
            self.collapse_btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255,255,255,205);
                    color: {C['primary_mid']}; border: 1px solid rgba(120,200,165,170);
                    border-radius: 9px; font-size: 13px; font-weight: 700;
                }}
                QPushButton:hover {{ background: #EAF8F1; }}
            """)

    def toggle_panel(self):
        if self.panel.isVisible():
            self.panel.hide()
            return
        self._place_panel()
        self.panel.show()
        self.panel.raise_()
        self.input.setFocus()
        self.refresh_context_label()

    def refresh_context_label(self):
        row = self.nav_bar.currentRow()
        item = self.nav_bar.item(row) if row >= 0 else None
        self.page_label.setText(f"当前模块：{item.text() if item else '主页'}")

    def _add_message(self, role, text):
        item = QListWidgetItem()
        prefix = "你" if role == "user" else "林业助手"
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(3, 4, 3, 4)
        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(3)
        sender = QLabel(prefix)
        sender.setFont(QFont("Microsoft YaHei", 9))
        sender.setStyleSheet(f"font-size: 10px; color: {C['text_muted']}; border: none; background: transparent;")
        bubble = QLabel(text)
        bubble.setFont(QFont("Microsoft YaHei", 10))
        bubble.setTextFormat(Qt.TextFormat.MarkdownText)
        bubble.setWordWrap(True)
        bubble.setMaximumWidth(320)
        bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        if role == "user":
            bubble.setStyleSheet("background: #174E2A; color: white; border-radius: 12px; padding: 9px 11px;")
            sender.setAlignment(Qt.AlignmentFlag.AlignRight)
            column.addWidget(sender, 0, Qt.AlignmentFlag.AlignRight)
            column.addWidget(bubble, 0, Qt.AlignmentFlag.AlignRight)
            row_layout.addStretch(1)
            row_layout.addLayout(column)
        else:
            bubble.setStyleSheet(f"background: {C['surface']}; color: {C['text_primary']}; border: 1px solid {C['border_light']}; border-radius: 12px; padding: 9px 11px;")
            column.addWidget(sender, 0, Qt.AlignmentFlag.AlignLeft)
            column.addWidget(bubble, 0, Qt.AlignmentFlag.AlignLeft)
            row_layout.addLayout(column)
            row_layout.addStretch(1)
        row_widget.adjustSize()
        item.setSizeHint(QSize(350, max(58, row_widget.sizeHint().height() + 8)))
        self.chat_list.addItem(item)
        self.chat_list.setItemWidget(item, row_widget)
        self.chat_list.scrollToBottom()

    def clear_chat(self):
        if self.worker and self.worker.isRunning():
            return
        self.messages.clear()
        self.chat_list.clear()
        self.last_failed_request = None
        self.retry_button.hide()
        self._clear_pending_context()
        self._add_message("assistant", "对话已清空。你可以继续问我系统操作或林业调查问题。")

    def configure_context(self):
        selected = set(self.pending_context_categories)
        if not selected and self.app_config.get_ai_assistant().get("share_context_by_default"):
            selected.add("summary")
        dialog = AIContextDialog(self._build_context_payload, selected, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.pending_context_categories = dialog.selected_categories()
        self.pending_context_payload = dialog.selected_payload()
        count = len(self.pending_context_categories)
        self.context_status.setText("已选上下文，将仅附加到下一条问题" if count else "默认不分享调查数据")

    def _build_context_payload(self, categories):
        payload = {}
        if "summary" in categories:
            summaries = self.all_summaries_provider() or {}
            if isinstance(summaries, dict):
                values = list(summaries.values())
            elif isinstance(summaries, (list, tuple)):
                values = list(summaries)
            else:
                values = []
            if not values:
                summary = self.summary_provider() or {}
                values = [summary] if summary else []
            safe_keys = (
                ("total_accumulation", "总蓄积量"),
                ("total_output", "总出材量"),
                ("vol_per_ha", "每公顷蓄积量"),
                ("total_spec", "规格材出材量"),
                ("total_small", "小材出材量"),
                ("total_output_rate", "总出材率"),
                ("stem_count", "株数"),
            )
            rows = []
            for index, summary in enumerate(values, 1):
                if not isinstance(summary, dict):
                    continue
                fields = {}
                for key, label in safe_keys:
                    if key in summary:
                        value = summary[key]
                        if key == "total_output_rate":
                            try:
                                rate = float(value)
                                value = f"{rate * 100:.2f}%" if abs(rate) <= 1 else f"{rate:.2f}%"
                            except (TypeError, ValueError):
                                pass
                        fields[label] = value
                if fields:
                    rows.append({"汇总序号": index, "指标": fields})
            if rows:
                payload["最近计算汇总"] = rows

        if "survey" in categories:
            items = self.data_provider() or []
            rows = []
            allowed_basic = (
                ("优势树种", "优势树种"), ("林种", "林种"), ("起源", "起源"),
                ("小班面积(公顷)", "小班面积（公顷）"), ("plot_area", "样地面积（平方米）"),
                ("郁闭度", "郁闭度"), ("采伐方式", "采伐方式"),
            )
            for index, item in enumerate(items[:80], 1):
                if not isinstance(item, dict):
                    continue
                basic = item.get("basic_info", {})
                survey = item.get("survey_data", [])
                if not isinstance(basic, dict):
                    basic = {}
                safe_basic = {
                    label: basic[key] for key, label in allowed_basic
                    if key in basic and basic[key] not in (None, "")
                }
                classes = []
                if isinstance(survey, list):
                    for sample in survey[:500]:
                        if not isinstance(sample, dict):
                            continue
                        diameter = sample.get("diameter_class", sample.get("径阶(cm)"))
                        used = sample.get("count_used", sample.get("用材株数"))
                        half = sample.get("count_half", sample.get("半用材株数"))
                        fuel = sample.get("count_fuel", sample.get("薪材株数"))
                        if diameter is not None or any(value is not None for value in (used, half, fuel)):
                            classes.append({
                                "径阶（厘米）": diameter,
                                "用材株数": used,
                                "半用材株数": half,
                                "薪材株数": fuel,
                            })
                row = {"小班序号": index, "基础摘要": safe_basic}
                if classes:
                    row["径阶株数"] = classes
                rows.append(row)
            if rows:
                payload["调查摘要"] = rows
        return payload

    def _confirm_context_send(self, question, payload):
        import json
        dialog = QDialog(self)
        dialog.setWindowTitle("确认本次发送内容")
        dialog.resize(590, 540)
        dialog.setStyleSheet(f"""
            QDialog {{ background: {C['bg']}; }}
            QLabel {{ color: {C['text_primary']}; }}
            QPlainTextEdit {{ background: {C['surface']}; color: {C['text_primary']}; border: 1px solid {C['border']};
                border-radius: 8px; padding: 12px; selection-background-color: {C['primary']}; }}
            QPushButton {{ min-height: 34px; padding: 4px 16px; border-radius: 6px;
                border: 1px solid {C['border']}; background: {C['surface']}; color: {C['text_secondary']}; }}
            QPushButton:hover {{ border-color: {C['primary_light']}; background: {C['primary_bg']}; }}
        """)
        layout = QVBoxLayout(dialog)
        title = QLabel("请核对即将发送给已配置 AI 服务的内容")
        title.setStyleSheet("font-size: 15px; font-weight: 700;")
        layout.addWidget(title)
        note = QLabel("下方内容仅随这一条问题发送；不会写入 AI 配置，也不会附加到后续对话。请确认不含不希望分享的信息。")
        note.setWordWrap(True)
        layout.addWidget(note)
        preview = QPlainTextEdit()
        preview.setReadOnly(True)
        preview.setPlainText(json.dumps({"问题": question, "附加上下文": payload}, ensure_ascii=False, indent=2))
        layout.addWidget(preview, 1)
        buttons = QDialogButtonBox()
        confirm = buttons.addButton("确认发送", QDialogButtonBox.ButtonRole.AcceptRole)
        confirm.setStyleSheet(f"background: {C['button_bg']}; color: white; border: none; font-weight: 600;")
        buttons.addButton("取消", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _clear_pending_context(self):
        self.pending_context_payload = {}
        self.pending_context_categories.clear()
        self.context_status.setText("默认不分享调查数据")

    def run_quick_action(self, action):
        if action == "检查小班":
            result = self.local_assistant.answer("检查当前小班", self.data_provider(), self.summary_provider())
            self._add_message("assistant", self._with_references(result["text"], "数据质检"))
            return
        if action == "解释结果":
            result = self.local_assistant.answer("解释当前计算结果", self.data_provider(), self.summary_provider())
            self._add_message("assistant", self._with_references(result["text"], "汇总指标含义"))
            return
        if action == "导入帮助":
            result = self.local_assistant.answer("批量导入帮助")
            self._add_message("assistant", self._with_references(result["text"], "批量导入字段映射"))
            return
        result = self.local_assistant.answer("系统操作步骤")
        self._add_message("assistant", self._with_references(result["text"], "调查工作流程"))

    def send_message(self):
        text = self.input.text().strip()
        if not text:
            return
        if self.worker and self.worker.isRunning():
            return
        self.input.clear()
        self.last_failed_request = None
        self.retry_button.hide()
        if self.pending_context_payload:
            payload = self.pending_context_payload
            if not self._confirm_context_send(text, payload):
                self.input.setText(text)
                return
            self._clear_pending_context()
            self._send_text(text, text, context_payload=payload)
            return
        knowledge = self.knowledge_base.search(text, formulas=self.formula_provider())
        local_result = self.local_assistant.answer(text, self.data_provider(), self.summary_provider())
        if knowledge and self._should_use_knowledge(text):
            self._answer_from_knowledge(text, knowledge)
            return
        if local_result["handled"]:
            self._add_message("user", text)
            if local_result["page"] is not None:
                self.navigate(local_result["page"])
                self.refresh_context_label()
            references = "\n\n依据：" + "；".join(document.citation for document in knowledge[:2]) if knowledge and local_result["page"] is None else ""
            self._add_message("assistant", local_result["text"] + references)
            return
        if knowledge:
            self._answer_from_knowledge(text, knowledge)
            return
        self._send_text(text, text)

    @staticmethod
    def _should_use_knowledge(text):
        query = str(text or "")
        return any(token in query for token in (
            "怎么", "如何", "公式", "材积", "出材率", "规格材率", "含义", "是什么", "为什么",
            "规则", "依据", "字段", "模板", "检尺", "计算口径", "工作流程",
        ))

    def _with_references(self, text, query):
        documents = self.knowledge_base.search(query, formulas=self.formula_provider(), limit=2)
        if not documents:
            return text
        refs = "\n".join(f"• {document.citation}" for document in documents)
        return f"{text}\n\n依据：\n{refs}"

    def _answer_from_knowledge(self, question, documents):
        settings = self.app_config.get_ai_assistant()
        if settings.get("enabled"):
            snippets = "\n\n".join(
                f"资料{index}｜{document.title}\n来源：{document.citation}\n内容：{document.content}"
                for index, document in enumerate(documents, 1)
            )
            request = (
                "请依据下面检索到的系统知识库资料回答用户问题。只陈述资料支持的内容；"
                "如果资料无法回答，要明确说明资料未覆盖。回答末尾列出所用资料标题和来源。"
                f"\n\n用户问题：{question}\n\n检索资料：\n{snippets}"
            )
            self._send_text(question, request, knowledge_documents=documents)
            return
        self._add_message("user", question)
        self._add_message("assistant", self.knowledge_base.format_local_answer(documents))

    def _send_text(self, display_text, prompt_text, knowledge_documents=None, context_payload=None):
        if self.worker and self.worker.isRunning():
            return
        settings = self.app_config.get_ai_assistant()
        if not settings.get("enabled"):
            self._add_message("user", display_text)
            self._add_message("assistant", "这个问题暂时超出本地帮助范围。你可以问数据质检、计算指标、批量导入或系统操作；也可以到“系统设置 → AI 助手”启用云端问答。")
            if context_payload:
                self._add_message("assistant", "当前未启用云端 AI，因此上下文没有发送。")
            return
        try:
            profile_id = settings.get("active_profile_id") or settings.get("id") or "legacy-default"
            credential_name = "api-key:" + profile_id
            api_key = CredentialStore().get_secret(credential_name)
            if not api_key and profile_id == "legacy-default":
                api_key = CredentialStore().get_secret("api-key")
        except CredentialStoreError as exc:
            if knowledge_documents:
                self._add_message("user", display_text)
                self._add_message("assistant", self.knowledge_base.format_local_answer(knowledge_documents) + f"\n\n云端服务未连接：{exc}")
                return
            self._add_message("assistant", str(exc))
            if context_payload:
                self._add_message("assistant", "AI 服务未连接，上下文没有发送。")
            return
        if not api_key and settings.get("provider") != "ollama":
            if knowledge_documents:
                self._add_message("user", display_text)
                self._add_message("assistant", self.knowledge_base.format_local_answer(knowledge_documents) + "\n\n未配置云端密钥，以上为离线知识库内容。")
                return
            self._add_message("assistant", "尚未配置服务密钥，请到“系统设置 → AI 助手”保存密钥。")
            if context_payload:
                self._add_message("assistant", "未配置服务密钥，上下文没有发送。")
            return
        self._add_message("user", display_text)
        self.messages.append({"role": "user", "content": prompt_text})
        self.messages = self.messages[-16:]
        self.last_failed_request = {
            "display_text": display_text,
            "prompt_text": prompt_text,
            "knowledge_documents": list(knowledge_documents or []),
            "context_payload": dict(context_payload or {}),
        }
        self.retry_button.hide()
        self.pending_knowledge_sources = [document.citation for document in (knowledge_documents or [])]
        self.pending_knowledge_documents = list(knowledge_documents or [])
        self._set_request_busy(True)
        self.send_button.setEnabled(False)
        self.send_button.setText("思考中")
        request_messages = [dict(message) for message in self.messages]
        if context_payload:
            import json
            context_text = json.dumps(context_payload, ensure_ascii=False, separators=(",", ":"))
            request_messages[-1]["content"] += "\n\n以下是用户仅对此问题授权附加的一次性上下文，请只用作解释参考，不据此更改计算：\n" + context_text
        self.worker = AssistantWorker(settings, api_key, request_messages)
        self.worker.succeeded.connect(self._request_succeeded)
        self.worker.failed.connect(self._request_failed)
        self.worker.finished.connect(self._request_finished)
        keep_worker_alive(self.worker)
        self.worker.start()

    def _request_succeeded(self, answer):
        self.last_failed_request = None
        self.retry_button.hide()
        self.messages.append({"role": "assistant", "content": answer})
        if self.pending_knowledge_sources:
            answer += "\n\n参考依据：\n" + "\n".join(f"• {source}" for source in self.pending_knowledge_sources)
        self._add_message("assistant", answer)
        self.pending_knowledge_sources = []
        self.pending_knowledge_documents = []

    def _request_failed(self, message):
        self.messages.pop() if self.messages and self.messages[-1]["role"] == "user" else None
        if self.pending_knowledge_documents:
            fallback = self.knowledge_base.format_local_answer(self.pending_knowledge_documents)
            self._add_message("assistant", f"云端回答暂不可用：{message}\n\n{fallback}")
        else:
            self._add_message("assistant", f"暂时无法回答：{message}\n请检查服务设置或稍后重试。")
        self.retry_button.setVisible(bool(self.last_failed_request))
        self.pending_knowledge_sources = []
        self.pending_knowledge_documents = []

    def retry_last_request(self):
        if self.worker and self.worker.isRunning():
            return
        request = self.last_failed_request
        if not request:
            self.retry_button.hide()
            return
        context_payload = request["context_payload"]
        if context_payload and not self._confirm_context_send(request["display_text"], context_payload):
            return
        self.last_failed_request = None
        self.retry_button.hide()
        self._send_text(
            request["display_text"],
            request["prompt_text"],
            knowledge_documents=request["knowledge_documents"],
            context_payload=context_payload,
        )

    def _request_finished(self):
        self._set_request_busy(False)
        self.send_button.setEnabled(True)
        self.send_button.setText("发送")
        self.worker = None

    def _set_request_busy(self, busy):
        self.clear_button.setEnabled(not busy)
        self.context_button.setEnabled(not busy)
        for button in self.quick_buttons:
            button.setEnabled(not busy)
        if busy:
            self.retry_button.hide()
