# -*- coding: utf-8 -*-
"""关于系统面板 — 版本信息、运行环境与在线更新"""

import os
import platform
import sys
import webbrowser

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QPixmap
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout,
    QProgressBar, QMessageBox, QTextEdit, QScrollArea
)

from src.core.updater import (
    APP_NAME, APP_VERSION, PROJECT_URL, UpdateError,
    check_for_update, download_update, format_size,
)
from src.ui.components.modern_widgets import ModernButton, GhostButton
from src.ui.styles import C, RADIUS


def _card():
    frame = QFrame()
    frame.setStyleSheet(f"""
        QFrame {{
            background: {C['card']};
            border: 1px solid {C['border_light']};
            border-radius: {RADIUS['card']}px;
        }}
    """)
    return frame


def _title(text):
    label = QLabel(text)
    label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
    label.setStyleSheet(f"color: {C['primary']};")
    return label


def _resource_root():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class _CheckThread(QThread):
    succeeded = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def run(self):
        try:
            self.succeeded.emit(check_for_update())
        except UpdateError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # 兜底，避免线程内异常静默
            self.failed.emit(f"检查更新失败：{exc}")


class _DownloadThread(QThread):
    progressed = pyqtSignal(int, int)
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, url, parent=None):
        super().__init__(parent)
        self._url = url

    def run(self):
        try:
            path = download_update(self._url, progress=self.progressed.emit)
            self.succeeded.emit(path)
        except UpdateError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:
            self.failed.emit(f"下载更新包失败：{exc}")


class AboutPanel(QWidget):
    def __init__(self, app_config=None, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self._check_thread = None
        self._download_thread = None
        self._exe_info = None
        self._build_ui()

    # ─────────── 界面 ───────────

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        layout.addWidget(self._build_info_card())
        layout.addWidget(self._build_update_card())
        layout.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def _build_info_card(self):
        card = _card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(16)

        icon_label = QLabel()
        icon_label.setFixedSize(64, 64)
        icon_path = os.path.join(_resource_root(), "assets", "app-icon.png")
        pixmap = QPixmap(icon_path)
        if not pixmap.isNull():
            icon_label.setPixmap(pixmap.scaled(
                64, 64, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))
        head.addWidget(icon_label)

        text_box = QVBoxLayout()
        text_box.setSpacing(6)
        name = QLabel(APP_NAME)
        name.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
        name.setStyleSheet(f"color: {C['text_primary']};")
        text_box.addWidget(name)

        badge = QLabel(f"版本 V{APP_VERSION}  ·  本地存储  ·  离线运行  ·  标准报表导出")
        badge.setFont(QFont("Microsoft YaHei", 11))
        badge.setStyleSheet(f"color: {C['text_secondary']};")
        text_box.addWidget(badge)
        head.addLayout(text_box, 1)
        card_layout.addLayout(head)

        intro = QLabel(
            "面向伐区调查作业的桌面计算系统，支持材积计算、多小班管理、数据质量检查、"
            "批量导入、图表分析与标准报表导出，所有数据保存在本机，可离线使用。"
        )
        intro.setFont(QFont("Microsoft YaHei", 11))
        intro.setStyleSheet(f"color: {C['text_secondary']};")
        intro.setWordWrap(True)
        card_layout.addWidget(intro)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(10)

        runtime = f"Python {platform.python_version()} · PyQt6 · {'打包运行' if getattr(sys, 'frozen', False) else '源码运行'}"
        config_dir = self.app_config.config_dir if self.app_config is not None else "-"

        rows = [
            ("程序版本", f"V{APP_VERSION}"),
            ("运行环境", runtime),
            ("配置文件目录", config_dir),
        ]
        for index, (label, value) in enumerate(rows):
            key = QLabel(label)
            key.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.DemiBold))
            key.setStyleSheet(f"color: {C['text_secondary']};")
            val = QLabel(str(value))
            val.setFont(QFont("Microsoft YaHei", 11))
            val.setStyleSheet(f"color: {C['text_primary']};")
            val.setWordWrap(True)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(key, index, 0)
            grid.addWidget(val, index, 1)
        grid.setColumnStretch(1, 1)
        card_layout.addLayout(grid)

        link_row = QHBoxLayout()
        link_row.setSpacing(10)
        link = QLabel(f'<a href="{PROJECT_URL}" style="color:{C["blue"]}; text-decoration:none;">{PROJECT_URL}</a>')
        link.setTextFormat(Qt.TextFormat.RichText)
        link.setOpenExternalLinks(False)
        link.linkActivated.connect(lambda url: webbrowser.open(url))
        link.setFont(QFont("Microsoft YaHei", 11))
        link_row.addWidget(QLabel("项目主页"))
        link_row.addWidget(link)
        link_row.addStretch()
        card_layout.addLayout(link_row)

        return card

    def _build_update_card(self):
        card = _card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(12)
        card_layout.addWidget(_title("系统更新"))

        hint = QLabel("从 GitHub Releases 检查是否发布了新版本，检测到新安装包后可直接下载更新。")
        hint.setFont(QFont("Microsoft YaHei", 11))
        hint.setStyleSheet(f"color: {C['text_muted']};")
        hint.setWordWrap(True)
        card_layout.addWidget(hint)

        version_row = QHBoxLayout()
        version_row.setSpacing(24)
        self.lbl_current = QLabel(f"当前版本：<b>V{APP_VERSION}</b>")
        self.lbl_latest = QLabel("最新版本：<b>—</b>")
        for label in (self.lbl_current, self.lbl_latest):
            label.setTextFormat(Qt.TextFormat.RichText)
            label.setFont(QFont("Microsoft YaHei", 11))
            label.setStyleSheet(f"color: {C['text_primary']};")
            version_row.addWidget(label)
        version_row.addStretch()
        card_layout.addLayout(version_row)

        self.lbl_status = QLabel("尚未检查更新")
        self.lbl_status.setFont(QFont("Microsoft YaHei", 11))
        self.lbl_status.setStyleSheet(f"color: {C['text_muted']};")
        self.lbl_status.setWordWrap(True)
        card_layout.addWidget(self.lbl_status)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFixedHeight(10)
        self.progress.setTextVisible(False)
        self.progress.setVisible(False)
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background: {C['surface']};
                border: 1px solid {C['border']};
                border-radius: 5px;
            }}
            QProgressBar::chunk {{
                background: {C['primary_light']};
                border-radius: 4px;
            }}
        """)
        card_layout.addWidget(self.progress)

        self.txt_notes = QTextEdit()
        self.txt_notes.setReadOnly(True)
        self.txt_notes.setFixedHeight(120)
        self.txt_notes.setVisible(False)
        self.txt_notes.setStyleSheet(f"""
            QTextEdit {{
                background: {C['surface']};
                border: 1px solid {C['border']};
                border-radius: {RADIUS['input']}px;
                color: {C['text_primary']};
                font-size: 12px;
                padding: 8px;
            }}
        """)
        card_layout.addWidget(self.txt_notes)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.btn_check = ModernButton("检查更新", color=C["primary"])
        self.btn_download = ModernButton("下载并安装", color=C["blue"])
        self.btn_release_page = GhostButton("打开发布页")
        self.btn_download.setVisible(False)
        self.btn_check.clicked.connect(self.check_updates)
        self.btn_download.clicked.connect(self.download_and_install)
        self.btn_release_page.clicked.connect(lambda: webbrowser.open(f"{PROJECT_URL}/releases"))
        btn_row.addWidget(self.btn_check)
        btn_row.addWidget(self.btn_download)
        btn_row.addWidget(self.btn_release_page)
        btn_row.addStretch()
        card_layout.addLayout(btn_row)

        return card

    # ─────────── 检查更新 ───────────

    def check_updates(self):
        if self._check_thread is not None and self._check_thread.isRunning():
            return
        self.btn_check.setEnabled(False)
        self.btn_check.setText("检查中…")
        self.lbl_status.setStyleSheet(f"color: {C['text_muted']};")
        self.lbl_status.setText("正在连接 GitHub 检查更新…")

        self._check_thread = _CheckThread(self)
        self._check_thread.succeeded.connect(self._on_check_success)
        self._check_thread.failed.connect(self._on_check_failed)
        self._check_thread.finished.connect(self._reset_check_button)
        self._check_thread.start()

    def _reset_check_button(self):
        self.btn_check.setEnabled(True)
        self.btn_check.setText("检查更新")

    def _on_check_success(self, info):
        latest = info.get("latest") or "—"
        self.lbl_latest.setText(f"最新版本：<b>V{latest}</b>")
        self._exe_info = info.get("exe")

        if info.get("has_update"):
            self.lbl_status.setStyleSheet(f"color: {C['success']};")
            if self._exe_info:
                self.lbl_status.setText(
                    f"发现新版本 V{latest}，安装包：{self._exe_info['name']}"
                    f"（{format_size(self._exe_info.get('size'))}），可点击「下载并安装」。"
                )
                self.btn_download.setVisible(True)
            else:
                self.lbl_status.setText(
                    f"发现新版本 V{latest}，但该版本未上传 .exe 安装包，请到发布页查看。"
                )
                self.btn_download.setVisible(False)

            notes = (info.get("notes") or "").strip()
            if notes:
                self.txt_notes.setPlainText(notes)
                self.txt_notes.setVisible(True)
            else:
                self.txt_notes.setVisible(False)
        else:
            self.lbl_status.setStyleSheet(f"color: {C['text_muted']};")
            self.lbl_status.setText(f"当前已是最新版本（V{APP_VERSION}）。")
            self.btn_download.setVisible(False)
            self.txt_notes.setVisible(False)

    def _on_check_failed(self, message):
        self.lbl_latest.setText("最新版本：<b>—</b>")
        self.lbl_status.setStyleSheet(f"color: {C['warning']};")
        self.lbl_status.setText(message)
        self.btn_download.setVisible(False)
        self.txt_notes.setVisible(False)

    # ─────────── 下载更新 ───────────

    def download_and_install(self):
        if not self._exe_info or not self._exe_info.get("url"):
            QMessageBox.information(self, "暂无更新包", "请先检查更新，并确认新版本已上传安装包。")
            return
        if self._download_thread is not None and self._download_thread.isRunning():
            return

        self.btn_download.setEnabled(False)
        self.btn_download.setText("下载中…")
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self.lbl_status.setStyleSheet(f"color: {C['text_muted']};")
        self.lbl_status.setText("正在下载更新包…")

        self._download_thread = _DownloadThread(self._exe_info["url"], self)
        self._download_thread.progressed.connect(self._on_download_progress)
        self._download_thread.succeeded.connect(self._on_download_finished)
        self._download_thread.failed.connect(self._on_download_failed)
        self._download_thread.start()

    def _on_download_progress(self, downloaded, total):
        if total > 0:
            self.progress.setValue(int(downloaded * 100 / total))
            self.lbl_status.setText(
                f"正在下载更新包… {format_size(downloaded)} / {format_size(total)}"
            )
        else:
            self.lbl_status.setText(f"正在下载更新包… {format_size(downloaded)}")

    def _on_download_finished(self, path):
        self.progress.setValue(100)
        self.btn_download.setEnabled(True)
        self.btn_download.setText("下载并安装")
        self.lbl_status.setStyleSheet(f"color: {C['success']};")
        self.lbl_status.setText(f"更新包已下载：{path}")

        reply = QMessageBox.question(
            self, "下载完成",
            f"更新包已保存到：\n{path}\n\n是否立即运行安装程序？\n"
            "（安装前请保存当前工作并关闭本系统）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                os.startfile(path)
                QMessageBox.information(
                    self, "安装程序已启动",
                    "请按安装向导完成更新，安装完成后重新打开系统即可。"
                )
            except OSError as exc:
                QMessageBox.warning(self, "无法启动安装程序", f"请手动运行：\n{path}\n\n{exc}")

    def _on_download_failed(self, message):
        self.progress.setVisible(False)
        self.btn_download.setEnabled(True)
        self.btn_download.setText("下载并安装")
        self.lbl_status.setStyleSheet(f"color: {C['error']};")
        self.lbl_status.setText(message)
