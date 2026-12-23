# -*- coding: utf-8 -*-
"""全局样式常量与样式表生成器 — 主题系统（浅色薄荷绿 / 深色森林）"""

from PyQt6.QtCore import QSettings, QEvent, QObject, Qt
from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import QApplication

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

# ─── 浅色主题（默认，保持原有薄荷绿观感） ──────────────────
LIGHT_THEME = {
    # 主色 — 深森林绿 (高级暗色调)
    "primary":          "#0D3B0E",
    "primary_light":    "#4CAF50",
    "primary_mid":      "#1B5E20",
    "primary_dark":     "#051A06",
    "primary_bg":       "#E8F5E9",
    "primary_fg":       "#FFFFFF",
    "button_bg":        "#0D3B0E",
    "thead_top":        "#0D3B0E",
    "thead_bottom":     "#051A06",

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

    # 表格
    "table_alt":          "#F2F7F4",
    "table_header_bg":    "#EDF3EF",
    "table_grid":         "#E8EDEA",
    "table_hover":        "rgba(46,125,50,0.07)",
    "table_sel":          "#E8F5E9",
    "selection_fg":       "#0A2E0B",

    # 状态色
    "success":          "#2E7D32",
    "warning":          "#F57C00",
    "error":            "#C62828",
    "info":             "#1565C0",

    # 导航渐变
    "nav_gradient_top":   "#0D3B0E",
    "nav_gradient_bot":   "#051A06",

    # 应用外壳
    "app_mask":           "#F0FCF6",
    "status_bg":          "rgba(235,250,244,225)",
    "status_border":      "rgba(68,160,119,0.18)",
    "status_text":        "#55766B",

    # 侧边导航
    "nav_text":           "#21624A",
    "nav_text_hover":     "#0F5138",
    "nav_hover_bg":       "rgba(200,240,220,200)",
    "nav_sel_start":      "#45C98D",
    "nav_sel_end":        "#1C9460",
    "nav_icon":           "#397D62",
    "nav_icon_active":    "#FFFFFF",
    "sidebar_top":        "#F2FDF7",
    "sidebar_mid":        "#E5F9EF",
    "sidebar_bottom":     "#D2F0E2",
    "sidebar_mtn1":       (178, 224, 202, 110),
    "sidebar_mtn2":       (148, 208, 181, 105),
    "sidebar_mtn3":       (118, 192, 160, 95),
    "sidebar_divider":    (120, 190, 160, 90),
    "brand_title":        "#0F5138",
    "brand_subtitle":     "#7A9890",
    "brand_icon_bg":      "rgba(255,255,255,190)",
    "brand_icon_border":  "rgba(120,200,165,0.55)",
    "brand_icon_color":   "#2E9E68",
    "motto_text":         "#1F6B4C",
    "motto_line":         "rgba(120,190,160,110)",

    # 首页
    "home_ink":             "#164B36",
    "home_ink_sub":         "#7E9C90",
    "home_green":           "#159B67",
    "home_green_soft":      "#3FC183",
    "home_green_deep":      "#1C9460",
    "home_card_bg":         "rgba(230,246,238,235)",
    "home_card_hover":      "rgba(241,251,245,245)",
    "home_card_pressed":    "#DCEEE4",
    "home_card_border":     "rgba(150,205,175,0.55)",
    "home_card_border_hover": "rgba(63,193,131,0.75)",
    "home_icon_bg1":        "#FFFFFF",
    "home_icon_bg2":        "#E9F8F1",
    "home_icon_border":     "rgba(120,200,165,0.45)",
    "home_arrow":           "#8FCDB0",
    "home_section_bg":      "rgba(230,246,238,232)",
    "home_list_bg":         "rgba(232,248,240,190)",
    "home_list_sel":        "rgba(199,240,220,220)",
    "home_list_hover":      "rgba(199,240,220,190)",
    "home_list_border":     "rgba(63,193,131,0.55)",
    "home_empty_bg1":       "rgba(240,252,246,140)",
    "home_empty_bg2":       "rgba(226,246,236,150)",
    "home_empty_icon":      "#A9CFBE",
    "home_divider":         "rgba(120,160,140,110)",
    "scroll_track":         "rgba(214,236,225,180)",
    "scroll_handle":        "#9FC5B4",
}

# ─── 深色主题（深林夜色） ───────────────────────────────────
DARK_THEME = {
    "primary":          "#4CC492",
    "primary_light":    "#6FD3A2",
    "primary_mid":      "#3FAE7C",
    "primary_dark":     "#1E6B4B",
    "primary_bg":       "#1D3A2C",
    "primary_fg":       "#FFFFFF",
    "button_bg":        "#2A7F5A",
    "thead_top":        "#1E5B41",
    "thead_bottom":     "#123A29",

    "forest_deep":      "#0A1B12",
    "forest_mid":       "#1C5C3F",
    "forest_glow":      "#2E8B62",
    "forest_soft":      "#6FB795",

    "gold":             "#D9BC6B",
    "gold_light":       "#E8D5A3",
    "gold_dark":        "#8B6914",
    "gold_bg":          "#2A2416",

    "accent":           "#D4A574",
    "accent_light":     "#3A2E22",
    "blue":             "#3778C2",
    "blue_light":       "#1B2E45",
    "teal":             "#4FB8C4",
    "teal_light":       "#153033",

    "bg":               "#0C1712",
    "surface":          "#14231B",
    "card":             "#1A2B22",
    "card_border":      "rgba(90,150,120,0.45)",
    "surface_glass":    "rgba(20,35,27,0.86)",
    "text_primary":     "#E6F2EC",
    "text_secondary":   "#A9C0B4",
    "text_muted":       "#87A093",
    "border":           "#2B3F34",
    "border_light":     "#223229",

    "table_alt":          "#19291F",
    "table_header_bg":    "#1E3128",
    "table_grid":         "#22362B",
    "table_hover":        "rgba(111,211,162,0.10)",
    "table_sel":          "#1D3A2C",
    "selection_fg":       "#E6F2EC",

    "success":          "#4CC38A",
    "warning":          "#F0A24A",
    "error":            "#EF6B6B",
    "info":             "#5B9BE8",

    "nav_gradient_top":   "#0D1F16",
    "nav_gradient_bot":   "#08120C",

    "app_mask":           "#0B1510",
    "status_bg":          "rgba(18,32,25,235)",
    "status_border":      "rgba(90,160,125,0.22)",
    "status_text":        "#9DB9AA",

    "nav_text":           "#B9D6C7",
    "nav_text_hover":     "#E6F4EC",
    "nav_hover_bg":       "rgba(74,140,110,110)",
    "nav_sel_start":      "#2E9E68",
    "nav_sel_end":        "#1B6B4A",
    "nav_icon":           "#9CC3B1",
    "nav_icon_active":    "#FFFFFF",
    "sidebar_top":        "#101E17",
    "sidebar_mid":        "#0D1A13",
    "sidebar_bottom":     "#0A150F",
    "sidebar_mtn1":       (46, 110, 84, 120),
    "sidebar_mtn2":       (36, 92, 70, 120),
    "sidebar_mtn3":       (28, 74, 56, 120),
    "sidebar_divider":    (90, 160, 125, 90),
    "brand_title":        "#DCEEE4",
    "brand_subtitle":     "#87A697",
    "brand_icon_bg":      "rgba(255,255,255,32)",
    "brand_icon_border":  "rgba(90,170,135,0.45)",
    "brand_icon_color":   "#6FD3A2",
    "motto_text":         "#9AC9B2",
    "motto_line":         "rgba(90,160,125,110)",

    "home_ink":             "#E4F2EA",
    "home_ink_sub":         "#94B2A4",
    "home_green":           "#4ED39C",
    "home_green_soft":      "#3FC183",
    "home_green_deep":      "#1F7A55",
    "home_card_bg":         "rgba(24,40,32,232)",
    "home_card_hover":      "rgba(33,54,44,240)",
    "home_card_pressed":    "rgba(30,58,45,242)",
    "home_card_border":     "rgba(90,150,120,0.45)",
    "home_card_border_hover": "rgba(78,211,156,0.70)",
    "home_icon_bg1":        "#1F3A2D",
    "home_icon_bg2":        "#183026",
    "home_icon_border":     "rgba(90,170,135,0.45)",
    "home_arrow":           "#5A9C81",
    "home_section_bg":      "rgba(22,37,29,235)",
    "home_list_bg":         "rgba(28,48,38,220)",
    "home_list_sel":        "rgba(42,84,64,235)",
    "home_list_hover":      "rgba(34,66,51,225)",
    "home_list_border":     "rgba(78,211,156,0.45)",
    "home_empty_bg1":       "rgba(24,42,33,180)",
    "home_empty_bg2":       "rgba(18,34,26,190)",
    "home_empty_icon":      "#5D8C77",
    "home_divider":         "rgba(120,170,150,110)",
    "scroll_track":         "rgba(30,50,40,180)",
    "scroll_handle":        "#3E6B57",
}

THEMES = {"light": LIGHT_THEME, "dark": DARK_THEME}
THEME_LABELS = {"light": "浅色薄荷", "dark": "深色森林"}

# ─── 运行时主题（就地修改 C，保证各模块持有的引用一直有效） ──
C = dict(LIGHT_THEME)

APPEARANCE_DEFAULTS = {"theme": "light", "font_size": 13, "bg_opacity": 80}
FONT_SIZE_CHOICES = (12, 13, 14)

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


def _rgba(hex_color, alpha=1.0):
    c = QColor(hex_color)
    c.setAlphaF(alpha)
    return c.name()


# ─── 外观设置（QSettings 持久化） ───────────────────────────

def appearance_settings():
    """外观设置统一使用的 QSettings 实例"""
    return QSettings("Xiaoyu", "FellingSurvey")


def _normalize_appearance(values):
    theme = values.get("theme") if values.get("theme") in THEMES else APPEARANCE_DEFAULTS["theme"]
    try:
        font_size = int(values.get("font_size", APPEARANCE_DEFAULTS["font_size"]))
    except (TypeError, ValueError):
        font_size = APPEARANCE_DEFAULTS["font_size"]
    if font_size not in FONT_SIZE_CHOICES:
        font_size = APPEARANCE_DEFAULTS["font_size"]
    try:
        opacity = int(values.get("bg_opacity", APPEARANCE_DEFAULTS["bg_opacity"]))
    except (TypeError, ValueError):
        opacity = APPEARANCE_DEFAULTS["bg_opacity"]
    opacity = max(60, min(100, opacity))
    return {"theme": theme, "font_size": font_size, "bg_opacity": opacity}


def load_appearance():
    """读取已保存的外观设置（含默认值与越界修正）"""
    settings = appearance_settings()
    return _normalize_appearance({
        "theme": settings.value("appearance/theme", APPEARANCE_DEFAULTS["theme"]),
        "font_size": settings.value("appearance/font_size", APPEARANCE_DEFAULTS["font_size"]),
        "bg_opacity": settings.value("appearance/bg_opacity", APPEARANCE_DEFAULTS["bg_opacity"]),
    })


def save_appearance(theme=None, font_size=None, bg_opacity=None):
    """保存外观设置，返回规范化后的设置字典"""
    current = load_appearance()
    merged = _normalize_appearance({
        "theme": theme if theme is not None else current["theme"],
        "font_size": font_size if font_size is not None else current["font_size"],
        "bg_opacity": bg_opacity if bg_opacity is not None else current["bg_opacity"],
    })
    settings = appearance_settings()
    settings.setValue("appearance/theme", merged["theme"])
    settings.setValue("appearance/font_size", merged["font_size"])
    settings.setValue("appearance/bg_opacity", merged["bg_opacity"])
    settings.sync()
    global _appearance
    _appearance = merged
    return dict(merged)


def set_theme(name):
    """切换当前调色板（立即影响之后创建的控件）"""
    key = name if name in THEMES else APPEARANCE_DEFAULTS["theme"]
    C.clear()
    C.update(THEMES[key])
    global _current_theme
    _current_theme = key


def get_theme():
    return _current_theme


def body_font_px():
    """页面正文使用的字号（像素）"""
    return _appearance["font_size"]


def bg_mask_alpha():
    """背景遮罩透明度（0-255）"""
    return int(round(255 * _appearance["bg_opacity"] / 100))


def _apply_palette(app, theme):
    if app is None:
        return
    style = app.style()
    if theme == "light":
        app.setPalette(style.standardPalette())
        return
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(C["bg"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(C["text_primary"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(C["surface"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(C["table_alt"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(C["text_primary"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(C["card"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(C["text_primary"]))
    pal.setColor(QPalette.ColorRole.BrightText, QColor(C["error"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(C["primary_mid"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(C["surface"]))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(C["text_primary"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(C["text_muted"]))
    for group in (QPalette.ColorGroup.Disabled,):
        pal.setColor(group, QPalette.ColorRole.WindowText, QColor(C["text_muted"]))
        pal.setColor(group, QPalette.ColorRole.Text, QColor(C["text_muted"]))
        pal.setColor(group, QPalette.ColorRole.ButtonText, QColor(C["text_muted"]))
    app.setPalette(pal)


def tooltip_stylesheet(selector="QToolTip, QTipLabel"):
    """工具提示样式。

    应用级样式里的 background 在提示框上不生效（Windows 上提示框控件会带着
    黑色调色板绘制），因此提示框样式还需要直接写到提示框控件自身
    （传 selector="*"，见 _TooltipStyleFilter）。
    """
    return f"""
        {selector} {{
            background: {C['surface']};
            color: {C['text_primary']};
            border: 1px solid {C['border']};
            padding: 5px 8px;
            border-radius: 4px;
        }}
    """


class _TooltipStyleFilter(QObject):
    """让所有提示框统一使用系统样式。

    提示框是独立的顶层控件，默认使用黑色调色板，在 Windows 上会渲染成黑底。
    这里在提示框创建/显示时，把统一样式直接写到它自身（用 * 选择器确保命中），
    保证任意位置的提示框外观一致。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._applying = False

    @staticmethod
    def _is_tooltip(obj):
        if not obj.isWidgetType():
            return False
        if obj.metaObject().className() == "QTipLabel":
            return True
        # 兜底：提示框窗口类型就是 Qt::ToolTip（必须用相等判断，
        # ToolTip 的枚举值包含 Window 位，用按位与会把所有窗口都算进来）
        return obj.windowType() == Qt.WindowType.ToolTip

    def eventFilter(self, obj, event):
        if (
            event.type() in (QEvent.Type.Polish, QEvent.Type.Show)
            and not self._applying
            and self._is_tooltip(obj)
        ):
            self._applying = True
            try:
                obj.setStyleSheet(tooltip_stylesheet("*"))
            finally:
                self._applying = False
        return False


_tooltip_style_filter = None


def install_tooltip_style(app=None):
    """全局应用提示框样式（应用级样式 + 提示框控件级兜底）"""
    global _tooltip_style_filter
    app = app or QApplication.instance()
    if app is None:
        return
    app.setStyleSheet(tooltip_stylesheet())
    if _tooltip_style_filter is None:
        _tooltip_style_filter = _TooltipStyleFilter(app)
        app.installEventFilter(_tooltip_style_filter)


def apply_appearance(app=None):
    """启动时应用外观设置：主题调色板 + 全局字体 + 应用调色板"""
    global _appearance
    _appearance = load_appearance()
    set_theme(_appearance["theme"])
    if app is not None:
        try:
            app.setFont(QFont(FONT_FAMILY, _appearance["font_size"]))
        except RuntimeError:
            pass
        _apply_palette(app, _appearance["theme"])
        install_tooltip_style(app)
    return dict(_appearance)


_appearance = load_appearance()
_current_theme = _appearance["theme"]
set_theme(_current_theme)


def nav_stylesheet(selected_index=0):
    """生成导航栏样式表 — 选中项为绿色渐变色块（跟随当前主题）"""
    items_css = ""
    for i in range(13):
        if i != selected_index:
            items_css += f"""
            QListWidget#navBar::item:nth-child({i+1}):hover {{
                background: {C['nav_hover_bg']};
                border-radius: 12px;
            }}"""
    return f"""
        QListWidget#navBar {{
            background: transparent;
            color: {C['nav_text']};
            border: none;
            font-size: {body_font_px()}px;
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
                stop:0 {C['nav_sel_start']}, stop:1 {C['nav_sel_end']});
            color: {C['nav_icon_active']};
            font-weight: 600;
            border-radius: 12px;
            padding-left: 14px;
        }}
        QListWidget#navBar::item:hover:!selected {{
            background: {C['nav_hover_bg']};
            color: {C['nav_text_hover']};
            border-radius: 12px;
        }}
    """ + items_css


def page_stylesheet():
    """页面通用样式"""
    return f"""
        QWidget {{
            font-family: "{FONT_FAMILY}";
            font-size: {body_font_px()}px;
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
            alternate-background-color: {C['table_alt']};
            border: 1px solid {C['border']};
            border-radius: {RADIUS['card']}px;
            gridline-color: {C['table_grid']};
            selection-background-color: {C['table_sel']};
            selection-color: {C['selection_fg']};
        }}
        QTableWidget::item {{
            padding: 4px 8px;
            border: none;
        }}
        QTableWidget::item:hover {{
            background: {C['table_hover']};
        }}
        QTableWidget::item:selected {{
            background: {C['table_sel']};
            color: {C['selection_fg']};
        }}
        QHeaderView::section {{
            background: {C['table_header_bg']};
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


def table_stylesheet(radius=None):
    """统一表格样式：斑马纹、悬停高亮、固定表头、卡片圆角"""
    radius = RADIUS["card"] if radius is None else radius
    return f"""
        QTableWidget {{
            background: {C['surface']};
            alternate-background-color: {C['table_alt']};
            border: 1px solid {C['border']};
            border-radius: {radius}px;
            gridline-color: {C['table_grid']};
            selection-background-color: {C['table_sel']};
            selection-color: {C['selection_fg']};
        }}
        QTableWidget::item {{
            padding: 4px 8px;
            border: none;
        }}
        QTableWidget::item:hover {{
            background: {C['table_hover']};
        }}
        QTableWidget::item:selected {{
            background: {C['table_sel']};
            color: {C['selection_fg']};
        }}
        QHeaderView {{
            background: transparent;
            border: none;
        }}
        QHeaderView::section {{
            background: {C['table_header_bg']};
            color: {C['text_secondary']};
            border: none;
            border-bottom: 1px solid {C['border']};
            padding: 8px 6px;
            font-weight: 600;
        }}
        QHeaderView::section:first {{
            border-top-left-radius: {radius}px;
        }}
        QHeaderView::section:last {{
            border-top-right-radius: {radius}px;
        }}
    """


def apply_card_shadow(widget, blur=14, offset=2, alpha=20):
    """给卡片加上轻柔投影（已有特效的控件跳过）"""
    from PyQt6.QtWidgets import QGraphicsDropShadowEffect
    if widget is None or widget.graphicsEffect() is not None:
        return None
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, offset)
    effect.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(effect)
    return effect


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
            font-size: {body_font_px()}px;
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
