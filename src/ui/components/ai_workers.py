# -*- coding: utf-8 -*-
"""AI 网络请求工作线程。"""

from PyQt6.QtCore import QThread, pyqtSignal

from src.core.ai_assistant import AIAssistantClient

_ACTIVE_WORKERS = set()


def keep_worker_alive(worker):
    """窗口关闭时仍让网络线程安全完成，避免销毁运行中的 QThread。"""
    _ACTIVE_WORKERS.add(worker)
    worker.finished.connect(lambda current=worker: _ACTIVE_WORKERS.discard(current))
    worker.finished.connect(worker.deleteLater)


class AssistantWorker(QThread):
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, settings, api_key, messages, parent=None):
        super().__init__(parent)
        self.settings = dict(settings)
        self.api_key = api_key
        self.messages = list(messages)

    def run(self):
        try:
            client = AIAssistantClient(
                self.settings.get("base_url"), self.settings.get("model"), self.api_key,
                self.settings.get("timeout_seconds", 45),
                self.settings.get("provider", "custom"),
            )
            self.succeeded.emit(client.ask(self.messages))
        except Exception as exc:
            self.failed.emit(str(exc))
