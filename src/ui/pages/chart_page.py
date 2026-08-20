# -*- coding: utf-8 -*-
"""图表分析页面 — 高级暗色森林主题，平滑配色，可滚动布局"""

# 全局配置 matplotlib 使用中文字体（必须在任何 matplotlib 导入之前）
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Source Han Serif SC']
matplotlib.rcParams['axes.unicode_minus'] = False

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QSizePolicy
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
import matplotlib.pyplot as plt
import numpy as np
from collections import defaultdict

from src.ui.styles import C, RADIUS


# ─── 颜色常量（图表专用）───
_CHART_BG = "#0A0F0A"
_CHART_SURFACE = "#0D1A0D"
_CHART_BORDER = "rgba(129,199,132,0.2)"
_CHART_TEXT = "#E8F5E9"
_CHART_MUTED = "rgba(255,255,255,0.5)"

# 柔和配色（去掉了白色边框）
COLORS = {
    "green":   "#4CAF50",
    "green_d": "#2E7D32",
    "gold":    "#C8A951",
    "blue":    "#42A5F5",
    "teal":    "#26C6DA",
    "red":     "#EF5350",
    "purple":  "#AB47BC",
    "orange":  "#FFA726",
}


class ChartKpiCard(QFrame):
    """顶部 KPI 指标卡片 — 带渐变背景"""

    def __init__(self, title, initial_value, unit, accent_color, parent=None):
        super().__init__(parent)
        self._accent = accent_color
        self.setMinimumHeight(96)
        self.setFixedHeight(96)
        self.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 {_lighten_hex(accent_color, 0.25)},
                    stop:1 {accent_color});
                border: 1px solid {_darken_hex(accent_color, 30)};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 8)
        layout.setSpacing(2)

        lbl_title = QLabel(title)
        lbl_title.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Light))
        lbl_title.setStyleSheet(f"color: rgba(255,255,255,0.85);")
        layout.addWidget(lbl_title)

        lbl_value = QLabel(initial_value)
        lbl_value.setFont(QFont("Microsoft YaHei", 22, QFont.Weight.Bold))
        lbl_value.setStyleSheet(f"color: white;")
        layout.addWidget(lbl_value)

        lbl_unit = QLabel(unit)
        lbl_unit.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Light))
        lbl_unit.setStyleSheet("color: rgba(255,255,255,0.75);")
        layout.addWidget(lbl_unit)

        self.value_label = lbl_value

    @staticmethod
    def green(title, value, unit):
        return ChartKpiCard(title, value, unit, COLORS["green_d"])

    @staticmethod
    def gold(title, value, unit):
        return ChartKpiCard(title, value, unit, "#8B6914")

    @staticmethod
    def blue(title, value, unit):
        return ChartKpiCard(title, value, unit, "#1565C0")

    @staticmethod
    def teal(title, value, unit):
        return ChartKpiCard(title, value, unit, "#00695C")

    @staticmethod
    def purple(title, value, unit):
        return ChartKpiCard(title, value, unit, "#4A148C")


class ChartCard(QFrame):
    """图表容器卡片"""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setFixedHeight(280)
        self.setStyleSheet(f"""
            QFrame {{
                background: {_CHART_SURFACE};
                border: 1px solid {_CHART_BORDER};
                border-radius: {RADIUS['card']}px;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 12)
        layout.setSpacing(8)

        lbl_title = QLabel(title)
        lbl_title.setFont(QFont("Microsoft YaHei", 13, QFont.Weight.Bold))
        lbl_title.setStyleSheet(f"color: {_CHART_TEXT};")
        layout.addWidget(lbl_title)


def _setup_ax_style(ax):
    """统一设置坐标轴样式"""
    ax.set_facecolor(_CHART_SURFACE)
    for spine in ax.spines.values():
        spine.set_color("#FFFFFF26")
        spine.set_linewidth(0.8)
    ax.tick_params(colors="#999999", labelsize=10)
    ax.xaxis.label.set_color("#B2B2B2")
    ax.yaxis.label.set_color("#B2B2B2")
    ax.grid(True, linestyle="--", linewidth=0.5, color="#FFFFFF14", alpha=0.9)
    ax.set_axisbelow(True)


def _darken_hex(hex_color, amount=30):
    c = QColor(hex_color)
    c.setRed(max(0, c.red() - amount))
    c.setGreen(max(0, c.green() - amount))
    c.setBlue(max(0, c.blue() - amount))
    return c.name()


def _lighten_hex(hex_color, ratio=0.9):
    from PyQt6.QtGui import QColor
    c = QColor(hex_color)
    r = min(255, int(c.red() + (255 - c.red()) * (1 - ratio)))
    g = min(255, int(c.green() + (255 - c.green()) * (1 - ratio)))
    b = min(255, int(c.blue() + (255 - c.blue()) * (1 - ratio)))
    return f"#{r:02X}{g:02X}{b:02X}"


class ChartAnalysisWidget(QWidget):
    """图表分析页 — 高级暗色主题，5 张滚动图表 + KPI 卡片"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.figures = []
        self.axes = []
        self.canvases = []
        self.kpi_cards = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(24)
        self.setStyleSheet(f"background: {_CHART_BG};")

        # ── 标题 ──
        title = QLabel("图表分析")
        title.setFont(QFont("Microsoft YaHei", 22, QFont.Weight.Bold))
        title.setStyleSheet("color: #FFFFFF;")
        layout.addWidget(title)

        sub = QLabel("计算结果可视化分析（需要先进行计算）")
        sub.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Light))
        sub.setStyleSheet("color: rgba(255,255,255,0.45);")
        layout.addWidget(sub)

        # ── KPI 卡片区 ──
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)

        self.kpi_cards = [
            ChartKpiCard.green("总蓄积量",   "0.00",  "m³"),
            ChartKpiCard.gold( "总出材量",   "0.00",  "m³"),
            ChartKpiCard.blue( "总株数",     "0",     "株"),
            ChartKpiCard.teal("平均出材率", "0.0",   "%"),
            ChartKpiCard.purple("涉及小班",  "0",     "个"),
        ]
        for card in self.kpi_cards:
            kpi_row.addWidget(card)
        kpi_row.addStretch()
        layout.addLayout(kpi_row)

        # ── 图表滚动区 ──
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background: transparent;
            }}
            QScrollBar:vertical {{
                border: none;
                background: rgba(255,255,255,0.06);
                width: 6px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(255,255,255,0.2);
                border-radius: 3px;
                min-height: 40px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: rgba(255,255,255,0.35);
            }}
            QScrollBar::add-line, QScrollBar::sub-line {{
                border: none;
                height: 0px;
            }}
        """)

        scroll_content = QWidget()
        scroll_content.setStyleSheet(f"background: {_CHART_BG};")
        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(0, 8, 0, 0)
        content_layout.setSpacing(18)

        # 5 张图表
        chart_titles = [
            "各径阶蓄积量分布",
            "各径阶株数构成",
            "树种蓄积量占比",
            "用材 / 半用材 / 薪材株数对比",
            "蓄积量与出材量径阶对比",
        ]

        for title_text in chart_titles:
            card = ChartCard(title_text)
            fig, ax = plt.subplots(figsize=(9, 3.2), dpi=110)
            fig.patch.set_facecolor(_CHART_SURFACE)
            fig.patch.set_alpha(0.0)
            canvas = FigureCanvas(fig)
            canvas.setStyleSheet("background: transparent; border: none;")
            card_layout = card.layout()
            card_layout.addWidget(canvas)
            content_layout.addWidget(card)

            self.figures.append(fig)
            self.axes.append(ax)
            self.canvases.append(canvas)

        content_layout.addStretch()
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

    def update_charts(self, results, summary, all_summaries=None):
        """根据计算结果更新所有图表和 KPI 卡片"""
        if not self.axes:
            return

        summary = summary or {}
        all_summaries = all_summaries or {}

        # ── 更新 KPI ──
        if all_summaries:
            total_acc = sum(s.get("total_accumulation", 0) for s in all_summaries.values())
            total_out = sum(s.get("total_output", 0) for s in all_summaries.values())
            avg_rate = (total_out / total_acc * 100) if total_acc > 0 else 0
            total_trees = sum(
                sum(g.get("total_trees", 0) for g in s.get("species_groups", {}).values())
                for s in all_summaries.values()
            )
            subcomp_count = len(all_summaries)
        else:
            total_acc = summary.get("total_accumulation", 0)
            total_out = summary.get("total_output", 0)
            avg_rate = (total_out / total_acc * 100) if total_acc > 0 else 0
            total_trees = sum(
                g.get("total_trees", 0) for g in summary.get("species_groups", {}).values()
            )
            subcomp_count = 1 if summary else 0

        kpi_vals = [
            f"{total_acc:,.2f}",
            f"{total_out:,.2f}",
            f"{int(total_trees):,}",
            f"{avg_rate:.1f}",
            str(subcomp_count),
        ]
        for card, val in zip(self.kpi_cards, kpi_vals):
            card.value_label.setText(val)

        # 无数据时清空图表
        if not results:
            for ax in self.axes:
                ax.clear()
                _setup_ax_style(ax)
            for canvas in self.canvases:
                canvas.draw()
            return

        d_classes    = [r.get("径阶(cm)", r.get("diameter_class", 0)) for r in results]
        volumes      = [r.get("v_total", 0)                        for r in results]
        counts_u     = [r.get("count_used", 0)                     for r in results]
        counts_h     = [r.get("count_half", 0)                     for r in results]
        counts_f     = [r.get("count_fuel", 0)                     for r in results]
        outputs      = [r.get("output_total", 0)                   for r in results]

        species_vol = defaultdict(float)
        for r in results:
            sp = r.get("species", "") or r.get("检尺树种", "") or "未知"
            species_vol[sp] += r.get("v_total", 0)

        axes   = self.axes
        canvases = self.canvases

        # ── 图 1：各径阶蓄积量分布（圆角柱状图）───
        ax = axes[0]
        ax.clear()
        _setup_ax_style(ax)
        x = np.arange(len(d_classes))
        bars = ax.bar(x, volumes, color=COLORS["green_d"], width=0.65, edgecolor="none", alpha=0.92)
        for bar, h in zip(bars, volumes):
            if h > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, h, f"{h:.2f}",
                        ha="center", va="bottom", fontsize=9, color="#A5D6A7", fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels([str(int(dc)) for dc in d_classes])
        ax.set_xlabel("径阶 (cm)", fontsize=11)
        ax.set_ylabel("蓄积量 (m³)", fontsize=11)
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontname("Microsoft YaHei")

        # ── 图 2：各径阶株数构成（堆叠柱状）───
        ax = axes[1]
        ax.clear()
        _setup_ax_style(ax)
        x = np.arange(len(d_classes))
        w = 0.65
        b1 = ax.bar(x, counts_u, w, label="用材树",  color=COLORS["blue"],   edgecolor="none", alpha=0.9)
        b2 = ax.bar(x, counts_h, w, bottom=counts_u, label="半用材树", color=COLORS["gold"], edgecolor="none", alpha=0.9)
        b3 = ax.bar(x, counts_f, w, bottom=[u+h for u,h in zip(counts_u,counts_h)], label="薪材树", color=COLORS["red"], edgecolor="none", alpha=0.9)
        ax.set_xticks(x)
        ax.set_xticklabels([str(int(dc)) for dc in d_classes])
        ax.set_xlabel("径阶 (cm)", fontsize=11)
        ax.set_ylabel("株数", fontsize=11)
        ax.legend(loc="upper right", facecolor=_CHART_SURFACE, edgecolor="#FFFFFF26",
                  labelcolor="#CCCCCC", fontsize=9)
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontname("Microsoft YaHei")

        # ── 图 3：树种蓄积量占比（环形图）───
        ax = axes[2]
        ax.clear()
        _setup_ax_style(ax)
        if species_vol:
            labels = list(species_vol.keys())
            sizes  = list(species_vol.values())
            palette = [COLORS["green"], COLORS["gold"], COLORS["blue"],
                       COLORS["teal"], COLORS["orange"], COLORS["purple"]]
            colors = [palette[i % len(palette)] for i in range(len(labels))]
            wedges, texts, autotexts = ax.pie(
                sizes, labels=labels, autopct="%1.1f%%", startangle=90,
                colors=colors,
                textprops={"fontsize": 10, "color": "#E8F5E9"},
                wedgeprops=dict(width=0.52, edgecolor=_CHART_SURFACE, linewidth=2.5),
                pctdistance=0.74,
            )
            for at in autotexts:
                at.set_fontsize(9)
                at.set_fontweight("bold")
                at.set_color("white")
            for t in texts:
                t.set_color("#FFFFFFD9")
        else:
            ax.text(0.5, 0.5, "暂无树种数据", transform=ax.transAxes,
                    ha="center", va="center", color="#FFFFFF59", fontsize=12)
        ax.set_title("", fontsize=0)

        # ── 图 4：用材/半用材/薪材株数横向对比 ──
        ax = axes[3]
        ax.clear()
        _setup_ax_style(ax)
        categories = ["用材树", "半用材树", "薪材树"]
        totals     = [sum(counts_u), sum(counts_h), sum(counts_f)]
        bar_colors = [COLORS["blue"], COLORS["gold"], COLORS["red"]]
        bars = ax.barh(categories, totals, color=bar_colors, height=0.52, edgecolor="none", alpha=0.92)
        for bar, val in zip(bars, totals):
            if val > 0:
                ax.text(val, bar.get_y() + bar.get_height() / 2, f"{int(val):,}",
                        ha="left", va="center", fontsize=11, color="#E8F5E9", fontweight="bold")
        ax.set_xlabel("株数", fontsize=11)
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontname("Microsoft YaHei")

        # ── 图 5：蓄积量 vs 出材量 双柱对比 ──
        ax = axes[4]
        ax.clear()
        _setup_ax_style(ax)
        x = np.arange(len(d_classes))
        w = 0.35
        b1 = ax.bar(x - w / 2, volumes, w, label="蓄积量", color=COLORS["green_d"], edgecolor="none", alpha=0.92)
        b2 = ax.bar(x + w / 2, outputs, w, label="出材量", color=COLORS["teal"],   edgecolor="none", alpha=0.92)
        ax.set_xticks(x)
        ax.set_xticklabels([str(int(dc)) for dc in d_classes])
        ax.set_xlabel("径阶 (cm)", fontsize=11)
        ax.set_ylabel("体积 (m³)", fontsize=11)
        ax.legend(loc="upper right", facecolor=_CHART_SURFACE, edgecolor="#FFFFFF26",
                  labelcolor="#CCCCCC", fontsize=9)
        for bars in [b1, b2]:
            for bar in bars:
                h = bar.get_height()
                if h > 0:
                    ax.text(bar.get_x() + bar.get_width() / 2, h, f"{h:.2f}",
                            ha="center", va="bottom", fontsize=8, color="#A5D6A7")
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontname("Microsoft YaHei")

        # ── 统一刷新 ──
        for fig in self.figures:
            fig.tight_layout()
        for canvas in canvases:
            canvas.draw()


# 导入 QColor 用于颜色辅助函数
from PyQt6.QtGui import QColor
