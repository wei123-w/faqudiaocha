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
    "bg":               "#F3F6F4",
    "surface":          "#FFFFFF",
    "card":             "#E6F6EE",
    "card_border":      "rgba(150,205,175,0.55)",
    "surface_glass":    "rgba(255,255,255,0.85)",
    "text_primary":     "#1A1A2E",
    "text_secondary":   "#546E7A",
    "text_muted":       "#64756F",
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
    "card":      8,
    "panel":     8,
    "button":    6,
    "input":     6,
    "tab":       10,
    "avatar":    24,
    "xl":        20,
    "sm":        6,
}

SPACING = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "xxl": 32}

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
    """生成导航栏样式表 — 选中项为绿色渐变色块（对齐薄荷绿原型）"""
    items_css = ""
    for i in range(13):
        if i != selected_index:
            items_css += f"""
            QListWidget#navBar::item:nth-child({i+1}):hover {{
                background: rgba(200,240,220,200);
                border-radius: 12px;
            }}"""
    return f"""
        QListWidget#navBar {{
            background: transparent;
            color: #21624A;
            border: none;
            font-size: 13px;
            font-weight: 400;
            outline: none;
        }}
        QListWidget#navBar::item {{
            height: 42px;
            padding-left: 14px;
            border: none;
            border-radius: 12px;
            margin: 2px 2px;
        }}
        QListWidget#navBar::item:selected {{
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #45C98D, stop:1 #1C9460);
            color: #FFFFFF;
            font-weight: 600;
            border-radius: 12px;
            padding-left: 14px;
        }}
        QListWidget#navBar::item:hover:!selected {{
            background: rgba(200,240,220,200);
            color: #0F5138;
            border-radius: 12px;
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
        QStackedWidget {{
            background: {C['bg']};
        }}
        QScrollArea {{
            border: none;
            background: transparent;
        }}
        QGroupBox {{
            background: {C['card']};
            border: 1px solid {C['card_border']};
            border-radius: {RADIUS['panel']}px;
            margin-top: 12px;
            padding: 14px 12px 10px 12px;
            font-weight: 600;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 6px;
            color: {C['primary_mid']};
        }}
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
            min-height: 32px;
            background: {C['surface']};
            border: 1px solid {C['border']};
            border-radius: {RADIUS['input']}px;
            padding: 0 9px;
            selection-background-color: {C['primary_mid']};
        }}
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
            border: 1px solid {C['primary_light']};
        }}
        QTableWidget {{
            background: {C['surface']};
            alternate-background-color: #F7F9F8;
            border: 1px solid {C['border']};
            border-radius: {RADIUS['panel']}px;
            gridline-color: #E8EDEA;
            selection-background-color: {C['primary_bg']};
            selection-color: {C['forest_deep']};
        }}
        QHeaderView::section {{
            background: #EDF3EF;
            color: {C['text_secondary']};
            border: none;
            border-bottom: 1px solid {C['border']};
            padding: 8px 6px;
            font-weight: 600;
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
        QScrollBar:horizontal {{
            border: none;
            background: {C['border_light']};
            height: 6px;
            border-radius: 3px;
        }}
        QScrollBar::handle:horizontal {{
            background: {C['text_muted']};
            border-radius: 3px;
            min-width: 30px;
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
