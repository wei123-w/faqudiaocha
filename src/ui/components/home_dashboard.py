# -*- coding: utf-8 -*-
"""首页数据看板 — 只读统计指标、树种分布环形图与近 6 次调查趋势

数据全部来自 data/ 目录下已有历史 JSON，不触发任何计算或写入。
"""

import math
import re
from datetime import datetime

from PyQt6.QtCore import (
    Qt, QRectF, QPointF, QSize, QTimer, QVariantAnimation, QPropertyAnimation,
    QEasingCurve, pyqtSignal
)
from PyQt6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
)
from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QVBoxLayout, QHBoxLayout, QComboBox, QSizePolicy,
    QGraphicsOpacityEffect
)

from src.ui.styles import C, RADIUS
from src.ui.components.line_icons import line_icon


def _qc(value, alpha=255):
    """把主题令牌（十六进制 / rgba(...) / 元组）转成 QColor"""
    if isinstance(value, tuple):
        color = QColor(*value)
        if alpha != 255:
            color.setAlpha(alpha)
        return color
    text = str(value).strip()
    match = re.match(r"rgba?\(([^)]+)\)", text)
    if match:
        parts = [p.strip() for p in match.group(1).split(",")]
        try:
            r, g, b = (int(float(parts[0])), int(float(parts[1])), int(float(parts[2])))
            a = int(float(parts[3]) * 255) if len(parts) > 3 else alpha
            return QColor(r, g, b, a)
        except (ValueError, IndexError):
            return QColor(text)
    color = QColor(text)
    if alpha != 255:
        color.setAlpha(alpha)
    return color


def _safe_float(value, default=0.0):
    try:
        number = float(value)
        if math.isnan(number) or math.isinf(number):
            return default
        return number
    except (TypeError, ValueError):
        return default


def _fmt(value, decimals=1):
    try:
        return f"{float(value):,.{decimals}f}"
    except (TypeError, ValueError):
        return "0"


def _iter_summaries(item):
    """兼容多小班 summaries 与旧版单小班 summary 两种历史结构"""
    summaries = item.get("summaries")
    if isinstance(summaries, dict):
        return [s for s in summaries.values() if isinstance(s, dict)]
    if isinstance(summaries, list):
        return [s for s in summaries if isinstance(s, dict)]
    summary = item.get("summary")
    if isinstance(summary, dict):
        return [summary]
    return []


def _basic_info(item):
    if isinstance(item.get("all_subcomps_data"), list) and item["all_subcomps_data"]:
        first = item["all_subcomps_data"][0]
        if isinstance(first, dict):
            return first.get("basic_info") or {}
    if isinstance(item.get("input_data"), dict):
        return item["input_data"].get("basic_info") or {}
    return {}


def _parse_record(item):
    """从一条历史记录中只读提取看板所需指标"""
    timestamp = str(item.get("timestamp") or "")
    try:
        moment = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        moment = None

    basic = _basic_info(item)
    subcomps = item.get("all_subcomps_data")
    if isinstance(subcomps, list):
        subcomp_count = int(_safe_float(item.get("subcomp_count"), len(subcomps)))
    elif item.get("input_data"):
        subcomp_count = int(_safe_float(item.get("subcomp_count"), 1))
    else:
        subcomp_count = int(_safe_float(item.get("subcomp_count"), 0))

    summaries = _iter_summaries(item)
    accumulation = sum(_safe_float(s.get("total_accumulation")) for s in summaries)
    output = sum(_safe_float(s.get("total_output")) for s in summaries)

    if accumulation > 0:
        rate = output / accumulation * 100
    else:
        rates = [_safe_float(s.get("total_output_rate")) * 100 for s in summaries
                 if _safe_float(s.get("total_output_rate")) > 0]
        rate = sum(rates) / len(rates) if rates else 0.0

    species = {}
    for summary in summaries:
        groups = summary.get("species_groups")
        if not isinstance(groups, dict):
            continue
        for group in groups.values():
            if not isinstance(group, dict):
                continue
            name = str(group.get("species") or "").replace(" ", "").strip() or "其他树种"
            volume = _safe_float(group.get("total_accumulation"))
            if volume <= 0:
                volume = _safe_float(group.get("total_volume"))
            if volume > 0:
                species[name] = species.get(name, 0.0) + volume

    if not species and accumulation > 0:
        name = str(basic.get("优势树种") or "").replace(" ", "").strip() or "未知树种"
        species[name] = accumulation

    return {
        "timestamp": moment or datetime.min,
        "date_text": timestamp[:10] if timestamp else "",
        "year": moment.year if moment else None,
        "subcomps": max(0, subcomp_count),
        "accumulation": accumulation,
        "output": output,
        "rate": rate,
        "species": species,
    }


def _delta(series):
    """最近一次相对上一次的变化百分比"""
    values = [v for v in series if v is not None]
    if len(values) < 2:
        return None
    previous, latest = values[-2], values[-1]
    if abs(previous) < 1e-9:
        return None
    return (latest - previous) / abs(previous) * 100


def build_dashboard_data(data_manager=None, history=None):
    """汇总看板数据（纯读取）"""
    items = history
    if items is None and data_manager is not None:
        try:
            items = data_manager.get_history_list()
        except Exception:
            items = []

    records = []
    for item in list(items or []):
        try:
            records.append(_parse_record(item))
        except Exception:
            continue
    records.sort(key=lambda r: r["timestamp"])

    if not records:
        return {"has_data": False}

    current_year = datetime.now().year
    year_subcomps = sum(r["subcomps"] for r in records if r["year"] == current_year)
    total_subcomps = sum(r["subcomps"] for r in records)
    total_accumulation = sum(r["accumulation"] for r in records)
    total_output = sum(r["output"] for r in records)
    avg_rate = (total_output / total_accumulation * 100) if total_accumulation > 0 else 0.0

    subcomp_series = [r["subcomps"] for r in records]
    accumulation_series = [r["accumulation"] for r in records]
    rate_series = [r["rate"] for r in records]
    output_series = [r["output"] for r in records]

    kpis = [
        {
            "key": "subcomps",
            "icon": "tree",
            "title": "本年度小班数",
            "value": year_subcomps,
            "decimals": 0,
            "unit": "个",
            "delta": _delta(subcomp_series),
            "series": subcomp_series[-8:],
            "tip": [
                f"年份：{current_year} 年",
                f"本年度小班：{year_subcomps} 个",
                f"历史累计：{total_subcomps} 个（{len(records)} 次调查）",
            ],
        },
        {
            "key": "accumulation",
            "icon": "measure",
            "title": "累计蓄积量",
            "value": total_accumulation,
            "decimals": 1,
            "unit": "m³",
            "delta": _delta(accumulation_series),
            "series": accumulation_series[-8:],
            "tip": [
                f"调查批次：{len(records)} 次",
                f"累计蓄积量：{_fmt(total_accumulation)} m³",
                f"平均每批次：{_fmt(total_accumulation / len(records))} m³",
            ],
        },
        {
            "key": "rate",
            "icon": "chart",
            "title": "平均出材率",
            "value": avg_rate,
            "decimals": 1,
            "unit": "%",
            "delta": _delta(rate_series),
            "series": rate_series[-8:],
            "tip": [
                f"累计出材量：{_fmt(total_output)} m³",
                f"累计蓄积量：{_fmt(total_accumulation)} m³",
                "计算方式：总出材量 ÷ 总蓄积量",
            ],
        },
        {
            "key": "output",
            "icon": "export",
            "title": "累计出材量",
            "value": total_output,
            "decimals": 1,
            "unit": "m³",
            "delta": _delta(output_series),
            "series": output_series[-8:],
            "tip": [
                f"调查批次：{len(records)} 次",
                f"累计出材量：{_fmt(total_output)} m³",
                f"平均每批次：{_fmt(total_output / len(records))} m³",
            ],
        },
    ]

    # 树种分布：按蓄积量占比，超过 4 种时合并为「其他树种」
    species_totals = {}
    for record in records:
        for name, volume in record["species"].items():
            species_totals[name] = species_totals.get(name, 0.0) + volume
    ranked = sorted(species_totals.items(), key=lambda kv: kv[1], reverse=True)
    merged = []
    if len(ranked) > 4:
        merged = ranked[:3]
        others = sum(v for _, v in ranked[3:])
        if others > 0:
            merged.append(("其他树种", others))
    else:
        merged = ranked
    species_total = sum(v for _, v in merged)
    palette = [C["primary"], C["home_green"], C["home_green_soft"], C["text_muted"]]
    species = []
    for index, (name, volume) in enumerate(merged):
        species.append({
            "name": name,
            "value": volume,
            "percent": (volume / species_total * 100) if species_total > 0 else 0.0,
            "color": palette[index % len(palette)],
        })

    trend_records = records[-6:]
    trend = {
        "labels": [f"第{i + 1}次" for i in range(len(trend_records))],
        "points": [
            {
                "date": r["date_text"],
                "accumulation": r["accumulation"],
                "output": r["output"],
                "rate": r["rate"],
                "subcomps": r["subcomps"],
            }
            for r in trend_records
        ],
    }

    return {
        "has_data": True,
        "kpis": kpis,
        "species": species,
        "species_total": species_total,
        "trend": trend,
        "records": len(records),
    }


# ═══════════════════════════════════════════════════════════
#  悬浮提示
# ═══════════════════════════════════════════════════════════

class TipPopup(QWidget):
    """跟随鼠标的轻量信息浮层"""

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._title = ""
        self._rows = []
        self._accent = QColor(C["primary"])

    def show_tip(self, global_pos, title, rows, accent=None):
        self._title = str(title)
        self._rows = [str(r) for r in rows]
        self._accent = QColor(accent or C["primary"])

        title_font = QFont("Microsoft YaHei", 10, QFont.Weight.Bold)
        row_font = QFont("Microsoft YaHei", 9)
        width = max(
            [_text_width(title, title_font)] +
            [_text_width(row, row_font) for row in self._rows] + [120]
        ) + 30
        height = 30 + 20 * len(self._rows) + 12
        self.setFixedSize(int(width), int(height))
        self.move(global_pos.x() + 16, global_pos.y() + 14)
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        painter.setPen(QPen(_qc(C["border"]), 1))
        painter.setBrush(_qc(C["surface"], 245))
        painter.drawRoundedRect(rect, 10, 10)

        painter.setPen(self._accent)
        painter.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Bold))
        painter.drawText(QRectF(14, 8, self.width() - 24, 18),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._title)

        painter.setFont(QFont("Microsoft YaHei", 9))
        painter.setPen(_qc(C["text_secondary"]))
        y = 28
        for row in self._rows:
            painter.drawText(QRectF(14, y, self.width() - 24, 18),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, row)
            y += 20
        painter.end()


def _text_width(text, font):
    from PyQt6.QtGui import QFontMetricsF
    return QFontMetricsF(font).horizontalAdvance(str(text))


# ═══════════════════════════════════════════════════════════
#  指标卡
# ═══════════════════════════════════════════════════════════

class KpiCard(QFrame):
    """紧凑指标卡：图标 + 数值 + 迷你趋势 + 悬浮明细"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(96)
        self.setFixedHeight(96)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._title = ""
        self._unit = ""
        self._value = 0.0
        self._decimals = 1
        self._delta = None
        self._series = []
        self._tip_rows = []
        self._icon = "tree"
        self._icon_pixmap = line_icon("tree", C["home_green"], 22).pixmap(QSize(22, 22))

        self._hover = False
        self._hover_value = 0.0
        self._value_anim = QVariantAnimation(self)
        self._value_anim.setDuration(900)
        self._value_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._value_anim.valueChanged.connect(self._on_value_changed)

        self._spark = 1.0
        self._spark_anim = QVariantAnimation(self)
        self._spark_anim.setDuration(1100)
        self._spark_anim.setStartValue(0.0)
        self._spark_anim.setEndValue(1.0)
        self._spark_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._spark_anim.valueChanged.connect(self._on_spark_changed)

        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(160)
        self._hover_anim.valueChanged.connect(self._on_hover_changed)

        self._tip = TipPopup()

    # ── 数据 ──
    def set_data(self, data):
        self._title = data.get("title", "")
        self._unit = data.get("unit", "")
        self._decimals = int(data.get("decimals", 1))
        self._value = _safe_float(data.get("value"))
        self._delta = data.get("delta")
        self._series = [v for v in data.get("series", []) if v is not None]
        self._tip_rows = data.get("tip", [])
        self._icon = data.get("icon", "tree")
        self._icon_pixmap = line_icon(self._icon, C["home_green"], 22).pixmap(QSize(22, 22))

    def start_animation(self):
        self._value_anim.stop()
        self._value_anim.setStartValue(0.0)
        self._value_anim.setEndValue(self._value)
        self._value_anim.start()
        self._spark = 0.0
        self._spark_anim.stop()
        self._spark_anim.start()
        self.update()

    def _on_value_changed(self, value):
        self._hover_value = float(value)
        self.update()

    def _on_spark_changed(self, value):
        self._spark = float(value)
        self.update()

    def _on_hover_changed(self, value):
        self._hover = float(value) > 0.5
        self.update()

    # ── 交互 ──
    def enterEvent(self, event):
        self._animate_hover(True)
        rows = list(self._tip_rows)
        if self._delta is not None:
            rows.append(f"较上次：{self._delta:+.1f}%")
        self._tip.show_tip(self.cursor().pos(), self._title, rows, C["home_green"])
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_hover(False)
        self._tip.hide()
        super().leaveEvent(event)

    def _animate_hover(self, entered):
        self._hover_anim.stop()
        self._hover_anim.setStartValue(1.0 if entered else 0.0)
        self._hover_anim.setEndValue(0.0 if entered else 1.0)
        self._hover_anim.start()

    # ── 绘制 ──
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)

        painter.setBrush(_qc(C["home_card_hover"] if self._hover else C["home_card_bg"]))
        painter.setPen(QPen(_qc(C["home_card_border_hover"] if self._hover else C["home_card_border"]),
                            2 if self._hover else 1))
        painter.drawRoundedRect(rect, 14, 14)

        # 顶部微光
        sheen = QLinearGradient(0, 0, self.width(), 0)
        sheen.setColorAt(0.0, _qc(C["home_green"], 0))
        sheen.setColorAt(1.0, _qc(C["home_green"], 18 if self._hover else 10))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(sheen)
        painter.drawRoundedRect(rect, 14, 14)

        # 悬浮时叠加柔和绿光
        if self._hover:
            glow = QLinearGradient(rect.topLeft(), rect.bottomRight())
            glow.setColorAt(0.0, _qc(C["home_green"], 30))
            glow.setColorAt(0.55, _qc(C["home_green"], 8))
            glow.setColorAt(1.0, _qc(C["home_green"], 0))
            painter.setBrush(glow)
            painter.drawRoundedRect(rect, 14, 14)

        # 图标底座
        icon_rect = QRectF(14, 28, 40, 40)
        icon_grad = QLinearGradient(icon_rect.topLeft(), icon_rect.bottomRight())
        icon_grad.setColorAt(0.0, _qc(C["home_icon_bg1"]))
        icon_grad.setColorAt(1.0, _qc(C["home_icon_bg2"]))
        painter.setBrush(icon_grad)
        painter.setPen(QPen(_qc(C["home_icon_border"]), 1))
        painter.drawRoundedRect(icon_rect, 11, 11)
        painter.drawPixmap(int(icon_rect.center().x() - 11), int(icon_rect.center().y() - 11),
                           self._icon_pixmap)

        # 数值（空间不足时自动缩小字号）
        value_text = _fmt(self._hover_value, self._decimals)
        value_font = QFont("Microsoft YaHei", 20, QFont.Weight.Bold)
        available = max(48, self.width() - 64 - 100)
        while value_font.pointSize() > 12 and _text_width(value_text, value_font) > available:
            value_font.setPointSize(value_font.pointSize() - 1)
        painter.setFont(value_font)
        painter.setPen(_qc(C["home_ink"]))
        value_rect = QRectF(64, 16, self.width() - 68, 30)
        painter.drawText(value_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, value_text)
        value_width = _text_width(value_text, painter.font())

        painter.setFont(QFont("Microsoft YaHei", 9))
        painter.setPen(_qc(C["home_ink_sub"]))
        painter.drawText(QRectF(64 + value_width + 5, 24, 60, 20),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._unit)

        painter.setFont(QFont("Microsoft YaHei", 10))
        painter.setPen(_qc(C["home_ink_sub"]))
        painter.drawText(QRectF(64, 48, self.width() - 120, 20),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._title)

        # 变化徽标
        if self._delta is not None:
            delta_text = f"{self._delta:+.0f}%"
            up = self._delta >= 0
            badge_color = _qc(C["home_green"], 40)
            text_color = _qc(C["home_green"])
            if not up:
                badge_color = _qc(C["error"], 36)
                text_color = _qc(C["error"])
            font = QFont("Microsoft YaHei", 8, QFont.Weight.Bold)
            badge_w = _text_width(delta_text, font) + 20
            badge_rect = QRectF(self.width() - badge_w - 14, 12, badge_w, 20)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(badge_color)
            painter.drawRoundedRect(badge_rect, 10, 10)
            painter.setFont(font)
            painter.setPen(text_color)
            arrow = "↑" if up else "↓"
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, f"{arrow} {abs(self._delta):.0f}%")

        self._paint_sparkline(painter)
        painter.end()

    def _paint_sparkline(self, painter):
        area = QRectF(self.width() - 96, 52, 82, 30)
        if area.width() <= 10:
            return
        values = self._series[-8:]
        if len(values) < 2:
            values = values * 2 if values else [0, 0]

        low, high = min(values), max(values)
        span = high - low
        if span <= 0:
            span = 1.0
        count = len(values)
        points = []
        for index, value in enumerate(values):
            x = area.left() + area.width() * index / (count - 1)
            normalized = (value - low) / span
            y = area.bottom() - normalized * area.height()
            points.append(QPointF(x, y))

        reveal = max(0.0, min(1.0, self._spark))
        cut = area.left() + area.width() * reveal
        clipped = [p for p in points if p.x() <= cut]
        if len(clipped) < 2:
            return

        line_path = QPainterPath()
        line_path.moveTo(clipped[0])
        for point in clipped[1:]:
            line_path.lineTo(point)

        fill_path = QPainterPath(line_path)
        fill_path.lineTo(clipped[-1].x(), area.bottom())
        fill_path.lineTo(clipped[0].x(), area.bottom())
        fill_path.closeSubpath()

        gradient = QLinearGradient(0, area.top(), 0, area.bottom())
        gradient.setColorAt(0.0, _qc(C["home_green"], 70 if self._hover else 46))
        gradient.setColorAt(1.0, _qc(C["home_green"], 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawPath(fill_path)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(_qc(C["home_green"]), 1.8, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(line_path)

        last = clipped[-1]
        painter.setPen(QPen(_qc(C["surface"]), 1.5))
        painter.setBrush(_qc(C["home_green"]))
        painter.drawEllipse(last, 3.0 if self._hover else 2.4, 3.0 if self._hover else 2.4)


# ═══════════════════════════════════════════════════════════
#  环形图
# ═══════════════════════════════════════════════════════════

class DonutChart(QWidget):
    """带扫入动画与悬浮高亮的环形图"""

    hovered = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(168, 168)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._items = []
        self._progress = 0.0
        self._hover_index = -1
        self._tip = TipPopup()

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1000)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def set_items(self, items):
        self._items = list(items)
        self._hover_index = -1
        self.update()

    def start_animation(self):
        self._progress = 0.0
        self._anim.stop()
        self._anim.start()

    def set_hover(self, index):
        if index == self._hover_index:
            return
        self._hover_index = index
        self.update()

    def _on_anim(self, value):
        self._progress = float(value)
        self.update()

    def _slice_at(self, position):
        center = QPointF(self.width() / 2, self.height() / 2)
        dx = position.x() - center.x()
        dy = position.y() - center.y()
        distance = math.hypot(dx, dy)
        radius = self.width() / 2 - 8
        if distance < radius - 26 or distance > radius + 10:
            return -1
        angle = (math.degrees(math.atan2(dy, dx)) + 90) % 360
        cursor = 0.0
        for index, item in enumerate(self._items):
            span = item["percent"] / 100 * 360
            if cursor <= angle < cursor + span:
                return index
            cursor += span
        return -1

    def mouseMoveEvent(self, event):
        index = self._slice_at(event.position())
        if index != self._hover_index:
            self._hover_index = index
            self.hovered.emit(index)
            self.update()
        if 0 <= index < len(self._items):
            item = self._items[index]
            self._tip.show_tip(
                self.cursor().pos(), item["name"],
                [f"蓄积量：{_fmt(item['value'])} m³", f"占比：{item['percent']:.1f}%"],
                item["color"],
            )
        else:
            self._tip.hide()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover_index = -1
        self.hovered.emit(-1)
        self._tip.hide()
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        thickness = 26
        rect = QRectF((self.width() - side) / 2 + thickness / 2 + 4,
                      (self.height() - side) / 2 + thickness / 2 + 4,
                      side - thickness - 8, side - thickness - 8)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(_qc(C["border_light"]), thickness, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.FlatCap))
        painter.drawEllipse(rect)

        if self._items:
            start = -90.0
            for index, item in enumerate(self._items):
                span = item["percent"] / 100 * 360 * self._progress
                hovered = index == self._hover_index
                pen_width = thickness + (4 if hovered else 0)
                color = QColor(item["color"])
                if not hovered and self._hover_index >= 0:
                    color.setAlpha(120)
                painter.setPen(QPen(color, pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
                arc_rect = rect.adjusted(-2, -2, 2, 2) if hovered else rect
                if span > 0.3:
                    painter.drawArc(arc_rect, int(start * 16), int(-span * 16))
                start -= span + (1.6 if self._progress > 0.95 else 0)

        # 中心文字
        if 0 <= self._hover_index < len(self._items):
            item = self._items[self._hover_index]
            painter.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
            painter.setPen(_qc(C["home_ink"]))
            painter.drawText(QRectF(0, self.height() / 2 - 26, self.width(), 24),
                             Qt.AlignmentFlag.AlignCenter, item["name"])
            painter.setFont(QFont("Microsoft YaHei", 16, QFont.Weight.Bold))
            painter.setPen(QColor(item["color"]))
            painter.drawText(QRectF(0, self.height() / 2 - 2, self.width(), 28),
                             Qt.AlignmentFlag.AlignCenter, f"{item['percent']:.1f}%")
        else:
            painter.setFont(QFont("Microsoft YaHei", 19, QFont.Weight.Bold))
            painter.setPen(_qc(C["home_ink"]))
            painter.drawText(QRectF(0, self.height() / 2 - 26, self.width(), 30),
                             Qt.AlignmentFlag.AlignCenter, "100%")
            painter.setFont(QFont("Microsoft YaHei", 9))
            painter.setPen(_qc(C["home_ink_sub"]))
            painter.drawText(QRectF(0, self.height() / 2 + 4, self.width(), 20),
                             Qt.AlignmentFlag.AlignCenter, "总占比")
        painter.end()


class _LegendRow(QWidget):
    """图例行：悬浮联动环形图"""

    hovered = pyqtSignal(int)

    def __init__(self, index, item, parent=None):
        super().__init__(parent)
        self._index = index
        self._item = item
        self._hover = False
        self.setFixedHeight(28)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_hover(self, hover):
        self._hover = bool(hover)
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.hovered.emit(self._index)
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.hovered.emit(-1)
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_qc(C["home_list_hover"]))
            painter.drawRoundedRect(QRectF(0, 2, self.width(), self.height() - 4), 8, 8)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._item["color"]))
        painter.drawEllipse(QPointF(10, self.height() / 2), 4.5, 4.5)

        painter.setFont(QFont("Microsoft YaHei", 10))
        painter.setPen(_qc(C["home_ink"]))
        painter.drawText(QRectF(22, 0, self.width() - 76, self.height()),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self._item["name"])

        painter.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Bold))
        painter.setPen(_qc(C["home_ink_sub"]))
        painter.drawText(QRectF(self.width() - 62, 0, 56, self.height()),
                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                         f"{self._item['percent']:.1f}%")
        painter.end()


# ═══════════════════════════════════════════════════════════
#  趋势图
# ═══════════════════════════════════════════════════════════

class TrendChart(QWidget):
    """近 6 次调查趋势：柱状 + 折线，带生长动画与悬浮提示"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(196)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._labels = []
        self._points = []
        self._metric = "accumulation"
        self._progress = 0.0
        self._hover_index = -1
        self._tip = TipPopup()

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1100)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def set_data(self, trend):
        self._labels = list(trend.get("labels", []))
        self._points = list(trend.get("points", []))
        self.update()

    def set_metric(self, metric):
        self._metric = metric
        self.start_animation()

    def _values(self):
        key = "accumulation" if self._metric == "accumulation" else "output"
        return [_safe_float(p.get(key)) for p in self._points]

    def start_animation(self):
        self._progress = 0.0
        self._anim.stop()
        self._anim.start()

    def _on_anim(self, value):
        self._progress = float(value)
        self.update()

    def _plot_rect(self):
        return QRectF(46, 26, max(60, self.width() - 60), max(60, self.height() - 64))

    def _bar_rects(self):
        rect = self._plot_rect()
        values = self._values()
        if not values:
            return []
        slot = rect.width() / len(values)
        bar_w = min(42.0, slot * 0.46)
        rects = []
        for index, value in enumerate(values):
            center = rect.left() + slot * (index + 0.5)
            rects.append(QRectF(center - bar_w / 2, rect.top(), bar_w, rect.height()))
        return rects

    def mouseMoveEvent(self, event):
        rects = self._bar_rects()
        index = -1
        for i, r in enumerate(rects):
            if r.left() - 12 <= event.position().x() <= r.right() + 12:
                index = i
                break
        if index != self._hover_index:
            self._hover_index = index
            self.update()
        if 0 <= index < len(self._points):
            point = self._points[index]
            self._tip.show_tip(
                self.cursor().pos(),
                f"{self._labels[index]} · {point.get('date', '')}",
                [
                    f"蓄积量：{_fmt(point.get('accumulation'))} m³",
                    f"出材量：{_fmt(point.get('output'))} m³",
                    f"出材率：{_fmt(point.get('rate'))} %",
                ],
                C["home_green"],
            )
        else:
            self._tip.hide()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._hover_index = -1
        self._tip.hide()
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self._plot_rect()
        values = self._values()
        if not values:
            painter.end()
            return

        max_value = max(values) if values else 0
        nice_steps = (10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000)
        step = next((s for s in nice_steps if s * 4 >= max_value), None)
        if step is None:
            step = math.ceil(max_value / 200.0) * 50 or 50
        scale_max = step * 4

        # 网格与刻度
        painter.setFont(QFont("Microsoft YaHei", 8))
        for index in range(5):
            y = rect.bottom() - rect.height() * index / 4
            painter.setPen(QPen(_qc(C["border_light"]), 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            painter.setPen(_qc(C["home_ink_sub"]))
            label = f"{step * index:.0f}"
            painter.drawText(QRectF(0, y - 9, 38, 18),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, label)

        rects = self._bar_rects()
        tops = []
        for index, bar in enumerate(rects):
            delay = index * 0.05
            local = max(0.0, min(1.0, (self._progress - delay) / 0.72))
            eased = 1 - (1 - local) ** 3
            value = values[index]
            height = (value / scale_max) * rect.height() * eased
            bar_rect = QRectF(bar.left(), rect.bottom() - height, bar.width(), height)

            hovered = index == self._hover_index
            grad = QLinearGradient(bar_rect.topLeft(), bar_rect.bottomLeft())
            if hovered:
                grad.setColorAt(0.0, _qc(C["home_green"]))
                grad.setColorAt(1.0, _qc(C["home_green_deep"], 150))
            else:
                grad.setColorAt(0.0, _qc(C["home_green_soft"], 235))
                grad.setColorAt(1.0, _qc(C["home_green_deep"], 110))

            path = QPainterPath()
            radius = min(7.0, bar_rect.width() / 2)
            if bar_rect.height() > radius * 2:
                path.moveTo(bar_rect.left(), bar_rect.bottom())
                path.lineTo(bar_rect.left(), bar_rect.top() + radius)
                path.quadTo(bar_rect.left(), bar_rect.top(), bar_rect.left() + radius, bar_rect.top())
                path.lineTo(bar_rect.right() - radius, bar_rect.top())
                path.quadTo(bar_rect.right(), bar_rect.top(), bar_rect.right(), bar_rect.top() + radius)
                path.lineTo(bar_rect.right(), bar_rect.bottom())
                path.closeSubpath()
            else:
                path.addRect(bar_rect)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(grad)
            painter.drawPath(path)

            if hovered:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(_qc(C["home_green"]), 1.4))
                painter.drawRoundedRect(bar_rect.adjusted(-1, -1, 1, 1), 7, 7)

            tops.append(QPointF(bar_rect.center().x(), bar_rect.top()))

            # 数值
            if local > 0.55:
                painter.setFont(QFont("Microsoft YaHei", 9, QFont.Weight.DemiBold))
                painter.setPen(_qc(C["home_ink"] if hovered else C["home_ink_sub"]))
                painter.drawText(QRectF(bar_rect.center().x() - 34, bar_rect.top() - 20, 68, 16),
                                 Qt.AlignmentFlag.AlignCenter, f"{value:.1f}")

            # x 轴标签
            painter.setFont(QFont("Microsoft YaHei", 9))
            painter.setPen(_qc(C["home_ink_sub"]))
            painter.drawText(QRectF(bar.center().x() - 34, rect.bottom() + 6, 68, 16),
                             Qt.AlignmentFlag.AlignCenter, self._labels[index])

        # 折线
        if len(tops) >= 2 and self._progress > 0.2:
            line = QPainterPath()
            line.moveTo(tops[0])
            for point in tops[1:]:
                line.lineTo(point)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(_qc(C["home_green"]), 2.0, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(line)
            for index, point in enumerate(tops):
                radius = 3.6 if index == self._hover_index else 2.6
                painter.setPen(QPen(_qc(C["surface"]), 1.6))
                painter.setBrush(_qc(C["home_green"]))
                painter.drawEllipse(point, radius, radius)

        painter.end()


# ═══════════════════════════════════════════════════════════
#  卡片容器
# ═══════════════════════════════════════════════════════════

class DashCard(QFrame):
    """看板卡片：统一标题行 + 内容区"""

    def __init__(self, icon_name, title, subtitle="", parent=None):
        super().__init__(parent)
        self.setObjectName("dashCard")
        self.setStyleSheet(f"""
            QFrame#dashCard {{
                background: {C['home_card_bg']};
                border: 1px solid {C['home_card_border']};
                border-radius: 16px;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 16)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        icon = QLabel()
        icon.setFixedSize(18, 18)
        icon.setPixmap(line_icon(icon_name, C["home_green"], 18).pixmap(QSize(18, 18)))
        head.addWidget(icon)

        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        title_label.setStyleSheet(f"color:{C['home_ink']};background:transparent;")
        head.addWidget(title_label)

        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setStyleSheet(
                f"color:{C['home_ink_sub']};font-size:10px;background:transparent;"
            )
            head.addWidget(subtitle_label)

        head.addStretch()
        self.head = head
        layout.addLayout(head)
        self.body = layout

    def add_head_widget(self, widget):
        self.head.addWidget(widget)


class EmptyDashboard(QFrame):
    """无历史数据时的空状态插画"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("emptyDashboard")
        self.setMinimumHeight(236)
        self.setStyleSheet(f"""
            QFrame#emptyDashboard {{
                background: {C['home_card_bg']};
                border: 1px dashed {C['home_card_border']};
                border-radius: 16px;
            }}
        """)
        self._phase = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(2600)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._anim.valueChanged.connect(self._on_phase)

    def start_animation(self):
        self._anim.start()

    def _on_phase(self, value):
        self._phase = float(value)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pulse = 0.5 + 0.5 * math.sin(self._phase * math.pi * 2)

        # 插画：地面 + 树木 + 柱状草图
        base_y = h * 0.46
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_qc(C["home_green"], 26))
        painter.drawEllipse(QPointF(w / 2, base_y + 30), 118, 18)

        # 柱条
        bars = [(w / 2 - 92, 26, 16), (w / 2 - 62, 46, 20), (w / 2 - 32, 36, 24)]
        for index, (x, height, width) in enumerate(bars):
            alpha = 60 + int(50 * (0.5 + 0.5 * math.sin(self._phase * math.pi * 2 + index)))
            painter.setBrush(_qc(C["home_green_soft"], alpha))
            painter.drawRoundedRect(QRectF(x, base_y - height, width, height), 4, 4)

        # 树干与树冠
        painter.setPen(QPen(_qc(C["home_green"], 200), 3, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(w / 2 + 62, base_y + 16), QPointF(w / 2 + 62, base_y - 26))
        painter.setPen(Qt.PenStyle.NoPen)
        radius = 24 + pulse * 3
        gradient = QRadialGradient(QPointF(w / 2 + 62, base_y - 48), radius)
        gradient.setColorAt(0.0, _qc(C["home_green"], 200))
        gradient.setColorAt(1.0, _qc(C["home_green"], 40))
        painter.setBrush(gradient)
        painter.drawEllipse(QPointF(w / 2 + 62, base_y - 48), radius, radius * 0.92)

        painter.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        painter.setPen(_qc(C["home_ink"]))
        painter.drawText(QRectF(0, base_y + 58, w, 26),
                         Qt.AlignmentFlag.AlignCenter, "暂无历史调查数据")
        painter.setFont(QFont("Microsoft YaHei", 10))
        painter.setPen(_qc(C["home_ink_sub"]))
        painter.drawText(QRectF(0, base_y + 86, w, 22),
                         Qt.AlignmentFlag.AlignCenter,
                         "完成一次伐区调查并保存后，这里会自动生成数据看板")
        painter.end()


# ═══════════════════════════════════════════════════════════
#  看板主体
# ═══════════════════════════════════════════════════════════

class DashboardWidget(QWidget):
    """首页数据看板（只读展示）"""

    open_history = pyqtSignal()

    def __init__(self, data_manager=None, parent=None):
        super().__init__(parent)
        self.data_manager = data_manager
        self._data = {"has_data": False}
        self._cards = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.setStyleSheet("background: transparent;")

        # 指标卡行
        self.kpi_row = QHBoxLayout()
        self.kpi_row.setSpacing(12)
        self.kpi_cards = []
        for _ in range(4):
            card = KpiCard()
            self.kpi_cards.append(card)
            self.kpi_row.addWidget(card, 1)
        layout.addLayout(self.kpi_row)

        # 图表行
        self.chart_row = QHBoxLayout()
        self.chart_row.setSpacing(12)
        self.chart_row.addWidget(self._build_species_card(), 1)
        self.chart_row.addWidget(self._build_trend_card(), 2)
        layout.addLayout(self.chart_row)

        self.empty_card = EmptyDashboard()
        layout.addWidget(self.empty_card)

        self._cards = list(self.kpi_cards) + [self.species_card, self.trend_card]

    def _build_species_card(self):
        self.species_card = DashCard("tree", "树种分布", "按蓄积量占比")
        self.species_card.setMinimumHeight(252)

        more = QLabel("更多 ›")
        more.setCursor(Qt.CursorShape.PointingHandCursor)
        more.setStyleSheet(
            f"color:{C['home_green']};font-size:11px;font-weight:600;background:transparent;"
        )
        more.mouseReleaseEvent = lambda _event: self.open_history.emit()
        self.species_card.add_head_widget(more)

        body = QHBoxLayout()
        body.setContentsMargins(0, 4, 0, 0)
        body.setSpacing(12)

        self.donut = DonutChart()
        body.addWidget(self.donut, 0, Qt.AlignmentFlag.AlignVCenter)

        self.legend_box = QVBoxLayout()
        self.legend_box.setSpacing(2)
        self.legend_box.setContentsMargins(0, 0, 0, 0)
        self.legend_box.addStretch()
        body.addLayout(self.legend_box, 1)
        self.species_card.body.addLayout(body)

        self.donut.hovered.connect(self._on_donut_hovered)
        return self.species_card

    def _build_trend_card(self):
        self.trend_card = DashCard("chart", "近 6 次调查趋势", "蓄积量与出材量走势")
        self.trend_card.setMinimumHeight(252)

        self.metric_combo = QComboBox()
        self.metric_combo.addItems(["蓄积量", "出材量"])
        self.metric_combo.setFixedHeight(26)
        self.metric_combo.setFixedWidth(86)
        self.metric_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.metric_combo.setStyleSheet(f"""
            QComboBox {{
                background: {C['home_icon_bg1']};
                color: {C['home_ink']};
                border: 1px solid {C['home_card_border']};
                border-radius: 13px;
                padding: 0 10px;
                font-size: 11px;
            }}
            QComboBox:hover {{
                border: 1px solid {C['home_card_border_hover']};
            }}
            QComboBox::drop-down {{ border: none; width: 16px; }}
            QComboBox QAbstractItemView {{
                background: {C['surface']};
                color: {C['text_primary']};
                border: 1px solid {C['border']};
                border-radius: 8px;
                padding: 4px;
                selection-background-color: {C['primary_bg']};
            }}
        """)
        self.metric_combo.currentIndexChanged.connect(self._on_metric_changed)
        self.trend_card.add_head_widget(self.metric_combo)

        self.trend = TrendChart()
        self.trend_card.body.addWidget(self.trend, 1)
        return self.trend_card

    def _on_metric_changed(self, index):
        self.trend.set_metric("accumulation" if index == 0 else "output")

    def _on_donut_hovered(self, index):
        for i, row in enumerate(getattr(self, "_legend_rows", [])):
            row.set_hover(i == index)

    def _rebuild_legend(self, species):
        for row in getattr(self, "_legend_rows", []):
            self.legend_box.removeWidget(row)
            row.deleteLater()
        self._legend_rows = []
        for index, item in enumerate(species):
            row = _LegendRow(index, item)
            row.hovered.connect(self.donut.set_hover)
            self.legend_box.insertWidget(self.legend_box.count() - 1, row)
            self._legend_rows.append(row)

    def refresh(self, history=None):
        """重新汇总并播放看板动画（只读）"""
        try:
            data = build_dashboard_data(self.data_manager, history)
        except Exception:
            data = {"has_data": False}
        self._data = data

        has_data = bool(data.get("has_data"))
        for card in self.kpi_cards:
            card.setVisible(has_data)
        self.species_card.setVisible(has_data)
        self.trend_card.setVisible(has_data)
        self.empty_card.setVisible(not has_data)

        if not has_data:
            self.empty_card.start_animation()
            return
        self.empty_card._anim.stop()

        for card, item in zip(self.kpi_cards, data["kpis"]):
            card.set_data(item)

        self._rebuild_legend(data["species"])
        self.donut.set_items(data["species"])
        self.trend.set_data(data["trend"])

        QTimer.singleShot(60, self._play_animations)

    def _play_animations(self):
        for card in self.kpi_cards:
            card.start_animation()
        self.donut.start_animation()
        self.trend.start_animation()
        self._play_card_entrance()

    def _play_card_entrance(self):
        """卡片交错淡入（动画对象挂在看板上，避免被回收导致不显示）"""
        for index, card in enumerate(self._cards):
            effect = card.graphicsEffect()
            if not isinstance(effect, QGraphicsOpacityEffect):
                effect = QGraphicsOpacityEffect(card)
                card.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", self)
            anim.setDuration(380)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            QTimer.singleShot(index * 60, lambda a=anim: a.start())
