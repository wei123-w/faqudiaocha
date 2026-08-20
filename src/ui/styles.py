# -*- coding: utf-8 -*-
"""全局样式常量与样式表生成器 — 高级森林绿配色体系"""

from PyQt6.QtGui import QColor

# ─── 颜色常量 ───────────────────────────────────────────────
C = {
    # 主色 — 深森林绿 (高级暗色调)
    "primary":          "#0D3B0E",
    "primary_light":    "#4CAF50",
    "primary_mid":      "#1B5E20",
    "primary_dark":     "#051A06",
    "primary_bg":       "#E8F5E9",
    "primary_fg":       "#FFFFFF",

    # 高级渐变用色
    "forest_deep":      "#0A2E0B",
    "forest_mid":       "#1A5C1A",
    "forest_glow":      "#2E7D32",
    "forest_soft":      "#81C784",

    # 金色点缀 — 高级感
    "gold":             "#C8A951",
    "gold_light":       "#E8D5A3",
    "gold_dark":        "#8B6914",
    "gold_bg":          "#FFF8E1",

    # 辅色
    "accent":           "#D4A574",
    "accent_light":     "#F0DCC8",
    "blue":             "#1565C0",
    "blue_light":       "#E3F2FD",
    "teal":             "#00838F",
    "teal_light":       "#E0F2F1",

    # 中性色
    "bg":               "#F5F7FA",
    "surface":          "#FFFFFF",
    "surface_glass":    "rgba(255,255,255,0.85)",
    "text_primary":     "#1A1A2E",
    "text_secondary":   "#546E7A",
    "text_muted":       "#90A4AE",
    "border":           "#E0E4E7",
    "border_light":     "#ECEFF1",

    # 状态色
    "success":          "#2E7D32",
    "warning":          "#F57C00",
    "error":            "#C62828",
    "info":             "#1565C0",

    # 导航渐变
    "nav_gradient_top":   "#0D3B0E",
    "nav_gradient_bot":   "#051A06",
}

# ─── 圆角 / 阴影 ────────────────────────────────────────────
RADIUS = {
    "card":      16,
    "panel":     12,
    "button":    8,
    "input":     8,
    "tab":       10,
    "avatar":    24,
    "xl":        20,
    "sm":        6,
}

SHADOW = {
    "card":      "0 2px 8px rgba(0,0,0,0.08)",
    "card_hover": "0 8px 24px rgba(0,0,0,0.15)",
    "nav":       "2px 0 8px rgba(0,0,0,0.06)",
    "button":    "0 2px 4px rgba(0,0,0,0.10)",
    "input":     "0 0 0 2px rgba(27,94,32,0.15)",
}

# ─── 字体规范 ───────────────────────────────────────────────
FONT_FAMILY = "Microsoft YaHei"
FONTS = {
    "h1":   ("", 24, 700),
    "h2":   ("", 18, 600),
    "h3":   ("", 14, 600),
    "body": ("", 13, 400),
    "muted": ("", 11, 300),
    "num":  ("", 28, 700),
    "num_small": ("", 18, 700),
}


def _rgba(hex_color, alpha=1.0):
    c = QColor(hex_color)
    c.setAlphaF(alpha)
    return c.name()


def nav_stylesheet(selected_index=0):
    """生成导航栏样式表"""
    items_css = ""
    for i in range(8):
        if i == selected_index:
            items_css += f"""
            QListWidget::item:nth-child({i+1}):selected {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 rgba(255,255,255,0.15),
                    stop:1 rgba(255,255,255,0.05));
                border-left: 3px solid {C['gold']};
                border-radius: 0 8px 8px 0;
                padding-left: 14px;
            }}"""
        else:
            items_css += f"""
            QListWidget::item:nth-child({i+1}):hover {{
                background: rgba(255,255,255,0.06);
                border-radius: 0 8px 8px 0;
            }}"""
    return f"""
        QListWidget#navBar {{
            background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                stop:0 {C['nav_gradient_top']},
                stop:1 {C['nav_gradient_bot']});
            color: rgba(255,255,255,0.85);
            border: none;
            font-size: 13px;
            font-weight: 400;
            outline: none;
        }}
        QListWidget#navBar::item {{
            height: 48px;
            padding-left: 20px;
            border-bottom: 1px solid rgba(255,255,255,0.07);
            border-left: 3px solid transparent;
            border-radius: 0 8px 8px 0;
            margin: 2px 6px;
        }}
        QListWidget#navBar::item:selected {{
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 rgba(255,255,255,0.15),
                stop:1 rgba(255,255,255,0.05));
            border-left: 3px solid {C['gold']};
            color: #FFFFFF;
            font-weight: 600;
            padding-left: 14px;
        }}
        QListWidget#navBar::item:hover {{
            background: rgba(255,255,255,0.06);
            color: #FFFFFF;
            border-radius: 0 8px 8px 0;
        }}
    """ + items_css


def page_stylesheet():
    """页面通用样式"""
    return f"""
        QWidget {{
            font-family: "{FONT_FAMILY}";
            font-size: 13px;
            color: {C['text_primary']};
        }}
        QFrame {{
            background: {C['surface']};
            border-radius: {RADIUS['card']}px;
            border: 1px solid {C['border_light']};
        }}
        QScrollArea {{
            border: none;
            background: transparent;
        }}
        QScrollBar:vertical {{
            border: none;
            background: {C['border_light']};
            width: 6px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical {{
            background: {C['text_muted']};
            border-radius: 3px;
            min-height: 30px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {C['text_secondary']};
        }}
        QScrollBar::add-line, QScrollBar::sub-line {{
            border: none;
            height: 0px;
        }}
    """


def tab_stylesheet():
    """标签页样式"""
    return f"""
        QTabWidget::pane {{
            border: none;
            top: -1px;
            background: transparent;
        }}
        QTabBar::tab {{
            background: {C['bg']};
            color: {C['text_secondary']};
            border: 1px solid {C['border']};
            border-bottom: none;
            padding: 10px 22px;
            margin-right: 2px;
            border-top-left-radius: {RADIUS['tab']}px;
            border-top-right-radius: {RADIUS['tab']}px;
            font-size: 13px;
            font-weight: 500;
        }}
        QTabBar::tab:selected {{
            background: {C['surface']};
            color: {C['primary_mid']};
            border-bottom: 2px solid {C['gold']};
            font-weight: 600;
        }}
        QTabBar::tab:hover:!selected {{
            background: {C['primary_bg']};
            color: {C['primary_mid']};
        }}
    """