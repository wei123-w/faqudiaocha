from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, HRFlowable
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import cm
import os
from itertools import groupby
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

# ── 注册字体 ──
# 新宋体 (NSimSun) — 用于中文文本
# 注册常规 NSimSun（正文样式——保持原 SimSun 字形，格式与之前一致）
_nsimsun_normal_path = None
_nsimsun_normal_idx = 0
if os.path.exists("C:/Windows/Fonts/nsimsun.ttc"):
    _nsimsun_normal_path = "C:/Windows/Fonts/nsimsun.ttc"
elif os.path.exists("C:/Windows/Fonts/simsun.ttc"):
    _nsimsun_normal_path = "C:/Windows/Fonts/simsun.ttc"
    _nsimsun_normal_idx = 0  # 0=SimSun(宋体), 1=NSimSun(新宋体)。正文沿用 SimSun 保持字形不变。
else:
    # 最后的退路：微软雅黑
    _nsimsun_normal_path = "C:/Windows/Fonts/msyh.ttc"

if _nsimsun_normal_path:
    pdfmetrics.registerFont(TTFont('NSimSun', _nsimsun_normal_path, subfontIndex=_nsimsun_normal_idx))

# Arial — 用于数字
arial_path = "C:/Windows/Fonts/arial.ttf"
if os.path.exists(arial_path):
    pdfmetrics.registerFont(TTFont('Arial', arial_path))
else:
    # 退回到 Helvetica（ReportLab 内置）
    pass

class Exporter:
    def __init__(self, output_dir="dist/reports", app_config=None):
        self.app_config = app_config
        if app_config is not None:
            output_dir = app_config.resolve_report_dir()
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.surveyor = ""
        self.statistician = ""
        self.reload_personnel()
        self.styles = getSampleStyleSheet()
        self.title_style = ParagraphStyle(
            'TitleStyle',
            parent=self.styles['Title'],
            fontName='NSimSun',
            fontSize=14,
            alignment=1,
            spaceAfter=12
        )
        self.normal_style = ParagraphStyle(
            'NormalStyle',
            fontName='NSimSun',
            fontSize=9,
            leading=10,
            alignment=0,
        )
        self.center_style = ParagraphStyle(
            'CenterStyle',
            parent=self.normal_style,
            alignment=1
        )
        self.right_style = ParagraphStyle(
            'RightStyle',
            parent=self.normal_style,
            alignment=2
        )
        # Arial 数字样式
        self.num_style = ParagraphStyle(
            'NumStyle',
            fontName='Arial',
            fontSize=9,
            alignment=1,
        )
        self.num_style_s = ParagraphStyle(
            'NumStyleS',
            fontName='Arial',
            fontSize=8,
            alignment=1,
        )
        self.num_style_right = ParagraphStyle(
            'NumStyleRight',
            parent=self.num_style,
            alignment=2,
        )

    def set_output_dir(self, output_dir):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def reload_personnel(self):
        if self.app_config is None:
            return
        general = self.app_config.get_general()
        self.surveyor = str(general.get("surveyor", "") or "")
        self.statistician = str(general.get("statistician", "") or "")

    def _draw_footer(self, canvas, doc):
        """在页面最底部绘制统计员、日期和页码"""
        canvas.saveState()
        # 统计员 / 日期：使用新宋体（NSimSun）
        canvas.setFont('NSimSun', 10)

        # 动态获取页面宽度
        w = doc.pagesize[0]

        # 统计员 (向里缩小一些)
        canvas.drawString(2.5 * cm, 1.5 * cm, f"统计员：{self.statistician}")

        # 日期 (向里缩小一些)
        canvas.drawRightString(w - 3.5 * cm, 1.5 * cm, "日期：")

        # 页码 (中间) — 数字列保持 Arial 普通字重
        canvas.setFont('Arial', 10)
        canvas.drawCentredString(w / 2.0, 0.8 * cm, str(doc.page))

        canvas.restoreState()

    def _draw_registration_footer(self, canvas, doc):
        """登记表专用的页脚：调查员、调查日期和页码"""
        canvas.saveState()
        # 调查员 / 调查日期：使用新宋体（NSimSun）
        canvas.setFont('NSimSun', 10)

        # A4 纵向 21.0cm x 29.7cm
        w = 21.0 * cm

        # 调查员 (向里缩小一些)
        canvas.drawString(2.5 * cm, 1.2 * cm, f"调查员：{self.surveyor}")

        # 调查日期 (向里缩小一些)
        canvas.drawRightString(w - 2.5 * cm, 1.2 * cm, "调查日期：")

        # 页码 (中间) — 数字列保持 Arial 普通字重
        canvas.setFont('Arial', 10)
        canvas.drawCentredString(w / 2.0, 0.8 * cm, str(doc.page))

        canvas.restoreState()

    def _get_timber_split(self, output_total, species="杉木"):
        """规格材与小材拆分"""
        if output_total <= 0: return 0.0, 0.0
        
        # 统一处理桉树子类型
        is_eucalyptus = any(e in species for e in ["桉树", "尾叶桉", "巨桉"])
        
        if is_eucalyptus:
            # 针对田林县桉树：规格材比例通常为 100% 或 0%，取决于采伐性质。
            # 但在田林县的通用统计中，桉树往往不区分规格和小材，全部计入规格材或按 90:10 拆分。
            # 根据用户之前的反馈，如果 156 是总出材，而报表需要拆分：
            # 这里将桉树的小材比例调低至 5%，更符合快生林特征。
            ratio = 0.95
        else:
            # 杉木：92.8% (基于用户提供的数据 Photo 3: 142/153 ≈ 0.928)
            ratio = 0.928
            
        spec = round(output_total * ratio, 2)
        small = round(output_total - spec, 2)
        return spec, small

    def _fmt(self, val, decimals=1, hide_zero=False):
        """格式化数值"""
        if val is None or val == "":
            return ""
        try:
            f_val = float(val)
            # 考虑浮点精度：按指定小数位四舍五入后为 0 也视为 0
            if hide_zero and round(f_val, decimals) == 0:
                return ""
            if decimals == 0:
                return str(int(round(f_val)))
            return f"{f_val:.{decimals}f}"
        except:
            return str(val)

    def _p_num(self, val, decimals=1, hide_zero=False, style=None):
        """格式化数字并用 Arial 字体 Paragraph 包裹"""
        s = self._fmt(val, decimals, hide_zero)
        if s == "":
            return ""
        return Paragraph(s, style or self.num_style)

    def generate_pdf_registration(self, subcomp_list):
        """生成《伐区调查及林木检尺登记表》 PDF，完美匹配图片样式"""
        filename = f"登记表.pdf"
        file_path = os.path.join(self.output_dir, filename)
        
        # 纵向 A4
        doc = SimpleDocTemplate(file_path, pagesize=A4, 
                                topMargin=1.2*cm, bottomMargin=1.5*cm, 
                                leftMargin=1.5*cm, rightMargin=1.5*cm)
        elements = []

        # 定义带下划线的文本样式
        u_style = ParagraphStyle('UnderlineStyle', parent=self.normal_style, fontName='NSimSun', fontSize=9, leading=15)

        for i, item in enumerate(subcomp_list):
            data = item['data']
            results = item['results']
            basic = data['basic_info']
            update = data.get('update_info', {})

            # 1. 标题
            elements.append(Paragraph("<b>伐区调查及林木检尺登记表</b>", self.title_style))
            
            # 2. 县/林场和单位 (第一行)
            # 兼容 UI 的括号格式 key 和 DBF 导入的斜杠格式 key
            _county = basic.get('县/林场', basic.get('县(林场)', '田林县'))
            header_top = Table([
                [Paragraph(f"县（林场）：<u width=\"0.5\"> {_county} </u>", u_style),
                 Paragraph("单位：公顷、立方米、株、厘米", self.right_style),],
                ["", ""],  # 第二行：实现双横线
            ], colWidths=[9*cm, 9*cm], rowHeights=[None, 1])
            header_top.setStyle(TableStyle([
                ('VALIGN', (0,0), (-1,0), 'BOTTOM'), 
                ('LEFTPADDING', (0,0), (-1,-1), 0),
                ('RIGHTPADDING', (0,0), (-1,-1), 0),
                ('TOPPADDING', (0,1), (-1,1), 0),
                ('BOTTOMPADDING', (0,0), (-1,0), 2),
                ('BOTTOMPADDING', (0,1), (-1,1), 0),
                # 双横线：第一行和第两行各一条
                ('LINEBELOW', (0,0), (-1,0), 0.5, colors.black),
                ('LINEBELOW', (0,1), (-1,1), 0.5, colors.black),
            ]))
            elements.append(header_top)
            elements.append(Spacer(1, 6))

            # 3. 详细信息行：采用 36 列微网格 (每列 0.5cm)，提供极致的排版精度
            def u(label, value):
                if value is None or value == "" or value == 0 or value == 0.0:
                    val_str = "      "
                else:
                    val_str = str(value)
                return Paragraph(f"{label}：<u width=\"0.5\"> {val_str} </u>", u_style)

            # 兼容 UI 括号格式和 DBF 斜杠格式的 key
            _township = basic.get('乡/分场', basic.get('乡(分场)', ''))
            _village = basic.get('村/站', basic.get('村(站)', ''))
            _forest_type = basic.get('林种', basic.get('linzhong', '一般用材林'))
            _origin = basic.get('起源', basic.get('origin', '人工'))
            _avg_crown = basic.get('平均冠幅', '')
            _scattered_trees = basic.get('散生木株数', '')
            _scattered_volume = basic.get('散生木蓄积', '')

            # 准备 36 列的数据行 (总宽 18cm)
            info_data = [
                [u("乡（分场）", _township)] + [""]*7 + [u("村（林站）", _village)] + [""]*7 + [u("林班", basic.get('林班', ''))] + [""]*3 + [u("经营班", "")] + [""]*3 + [u("调查小班", basic.get('小班号', ''))] + [""]*5 + [u("作业小班", "1")] + [""]*5,
                [u("林权证号", basic.get('林权证号', ''))] + [""]*7 + [u("小班面积", basic.get('小班面积(公顷)', ''))] + [""]*4 + [u("林种", _forest_type)] + [""]*5 + [u("优势树种", basic.get('优势树种', ''))] + [""]*5 + [u("起源", _origin)] + [""]*4 + [u("林龄", basic.get('林龄', ''))] + [""]*5,
                [u("郁闭度", basic.get('郁闭度', ''))] + [""]*5 + [u("采伐方式", basic.get('采伐类型', ''))] + [""]*5 + [u("采伐次数", str(basic.get('采伐次数', 1)))] + [""]*5 + [u("平均冠幅", _avg_crown)] + [""]*5 + [u("散生木株数", _scattered_trees)] + [""]*5 + [u("散生木蓄积", _scattered_volume)] + [""]*5,
                [u("更新等级", update.get('更新等级', '良'))] + [""]*8 + [u("更新方式", update.get('更新方式', '植苗'))] + [""]*8 + [u("更新树种", update.get('更新树种', ''))] + [""]*8 + [u("更新时间", update.get('更新时间', ''))] + [""]*8,
                [""]*36,
            ]
            
            t_info = Table(info_data, colWidths=[0.5*cm]*36, rowHeights=[None, None, None, None, 1]) # 36列，每列0.5cm，总宽22cm，第5行1px
            t_info.setStyle(TableStyle([
                ('FONTNAME', (0,0), (-1,-1), 'NSimSun'),
                ('FONTSIZE', (0,0), (-1,-1), 9),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('LEFTPADDING', (0,0), (-1,-1), 0),
                ('TOPPADDING', (0,0), (-1,3), 4),
                ('BOTTOMPADDING', (0,0), (-1,3), 4),
                ('TOPPADDING', (0,4), (-1,4), 0),
                ('BOTTOMPADDING', (0,4), (-1,4), 0),
                # 双横线：更新等级行下方
                ('LINEBELOW', (0, 3), (-1, 3), 0.5, colors.black),
                ('LINEBELOW', (0, 4), (-1, 4), 0.5, colors.black),
                # Row 1 SPANs (总36)
                ('SPAN', (0, 0), (7, 0)),    # 乡 (4cm)
                ('SPAN', (8, 0), (15, 0)),   # 村 (4cm)
                ('SPAN', (16, 0), (19, 0)),  # 林班 (2cm)
                ('SPAN', (20, 0), (23, 0)),  # 经营班 (2cm)
                ('SPAN', (24, 0), (29, 0)),  # 调查小班 (3cm)
                ('SPAN', (30, 0), (35, 0)),  # 作业小班 (3cm)
                # Row 2 SPANs (总36)
                ('SPAN', (0, 1), (7, 1)),    # 证号 (4cm)
                ('SPAN', (8, 1), (12, 1)),   # 面积 (2.5cm)
                ('SPAN', (13, 1), (18, 1)),  # 林种 (3cm)
                ('SPAN', (19, 1), (24, 1)),  # 树种 (3cm)
                ('SPAN', (25, 1), (29, 1)),  # 起源 (2.5cm)
                ('SPAN', (30, 1), (35, 1)),  # 林龄 (3cm)
                # Row 3 SPANs (总36)
                ('SPAN', (0, 2), (5, 2)),    # 郁闭 (3cm)
                ('SPAN', (6, 2), (11, 2)),   # 采伐 (3cm)
                ('SPAN', (12, 2), (17, 2)),  # 次数 (3cm)
                ('SPAN', (18, 2), (23, 2)),  # 冠幅 (3cm)
                ('SPAN', (24, 2), (29, 2)),  # 株数 (3cm)
                ('SPAN', (30, 2), (35, 2)),  # 蓄积 (3cm)
                # Row 4 SPANs (总36)
                ('SPAN', (0, 3), (8, 3)),    # 等级 (4.5cm)
                ('SPAN', (9, 3), (17, 3)),   # 方式 (4.5cm)
                ('SPAN', (18, 3), (26, 3)),  # 树种 (4.5cm)
                ('SPAN', (27, 3), (35, 3)),  # 时间 (4.5cm)
            ]))
            elements.append(t_info)
            elements.append(Spacer(1, 8))

            # 4. 标准地标题
            elements.append(Paragraph("标准地林木检尺登记：", self.normal_style))
            elements.append(Spacer(1, 4))

            # 5. 表格数据 (合并表头)
            h_style_s = ParagraphStyle('HStyleS', parent=self.center_style, fontName='NSimSun', fontSize=8, leading=10)
            def ph(text): return Paragraph(text, h_style_s)
            header = [

                [ph("标准地号"), ph("标准地面积"), ph("检尺<br/>树种"), ph("径<br/>阶"), ph("检尺类型"),

                 ph("株    数"), "", "", "", ph("实        测"), "", "", "", "", "", ph("平  均"), ""],

                ["", "", "", "", "",

                 ph("用材"), ph("半用材"), ph("薪材"), ph("合计"),

                 ph("胸径"), ph("树高"), ph("胸径"), ph("树高"), ph("胸径"), ph("树高"),

                 ph("胸径"), ph("树高")],

            ]

            table_data = header.copy()
            
            for r in results:
                samples = r.get('samples', [])
                # 兼容从 DBF 导入的 D1-D3, H1-H3
                if not samples:
                    for s_idx in range(1, 4):
                        d_v = r.get(f'胸径{s_idx}', r.get(f'D{s_idx}', ''))
                        h_v = r.get(f'树高{s_idx}', r.get(f'H{s_idx}', ''))
                        if d_v and h_v:
                            samples.append((d_v, h_v))

                # 样本格式化
                def f_s(idx, type):
                    if idx < len(samples):
                        val = samples[idx][0] if type == 'd' else samples[idx][1]
                        return self._fmt(val, 1, True)
                    return ""

                u_c = int(r.get('count_used', 0))
                h_c = int(r.get('count_half', 0))
                f_c = int(r.get('count_fuel', 0))
                row_total = u_c + h_c + f_c

                table_data.append([
                    self._p_num(r.get('标准地号', 1), 0, style=self.num_style_s),
                    self._p_num(r.get('plot_area', basic.get('plot_area', 600)), 0, style=self.num_style_s),
                    Paragraph(r.get('检尺树种', '') or r.get('species', '') or basic.get('优势树种', ''), h_style_s),
                    self._p_num(float(r.get('diameter_class', 0)), 0, style=self.num_style_s),
                    Paragraph(r.get('检尺类型', '') or "采伐", h_style_s),
                    self._p_num(u_c, 0, hide_zero=True, style=self.num_style_s),
                    self._p_num(h_c, 0, hide_zero=True, style=self.num_style_s),
                    self._p_num(f_c, 0, hide_zero=True, style=self.num_style_s),
                    self._p_num(row_total, 0, style=self.num_style_s),
                    self._p_num(f_s(0, 'd'), 1, hide_zero=True, style=self.num_style_s),
                    self._p_num(f_s(0, 'h'), 1, hide_zero=True, style=self.num_style_s),
                    self._p_num(f_s(1, 'd'), 1, hide_zero=True, style=self.num_style_s),
                    self._p_num(f_s(1, 'h'), 1, hide_zero=True, style=self.num_style_s),
                    self._p_num(f_s(2, 'd'), 1, hide_zero=True, style=self.num_style_s),
                    self._p_num(f_s(2, 'h'), 1, hide_zero=True, style=self.num_style_s),
                    self._p_num(r.get('avg_d', 0), 1, style=self.num_style_s),
                    self._p_num(r.get('avg_h', 0), 1, style=self.num_style_s)
                ]
               )

            # 重新设定表格列宽，总宽度 18.0cm，确保与上方文字完美对齐
            col_widths = [1.0*cm, 1.3*cm, 1.6*cm, 0.8*cm, 1.0*cm, 1.0*cm, 1.3*cm, 1.0*cm, 1.0*cm, 1.0*cm, 1.0*cm, 1.0*cm, 1.0*cm, 1.0*cm, 1.0*cm, 1.0*cm, 1.0*cm]
            t = Table(table_data, colWidths=col_widths, repeatRows=3)
            t.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), 'NSimSun'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
                ('ALIGN', (0, 0), (4, 1), 'CENTER'),
                ('ALIGN', (5, 0), (8, 1), 'CENTER'),
                ('ALIGN', (9, 0), (14, 1), 'CENTER'),
                ('ALIGN', (15, 0), (16, 1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                # 表头合并：单列表头跨2行，分组表头横向合并
                ('SPAN', (0, 0), (0, 1)), ('SPAN', (1, 0), (1, 1)), ('SPAN', (2, 0), (2, 1)),
                ('SPAN', (3, 0), (3, 1)), ('SPAN', (4, 0), (4, 1)),
                ('SPAN', (5, 0), (8, 0)),  # 株数跨4列
                ('SPAN', (9, 0), (14, 0)),  # 实测跨6列
                ('SPAN', (15, 0), (16, 0)),  # 平均跨2列
                ('ROWHEIGHT', (0, 0), (-1, 0), 22),  # 表头第一行高度
                ('ROWHEIGHT', (0, 1), (-1, 1), 16),  # 表头第二行高度
            ]))
            elements.append(t)
            
            if i < len(subcomp_list) - 1:
                elements.append(PageBreak())

        # 7. 生成并应用页码
        doc.build(elements, onFirstPage=self._draw_registration_footer, onLaterPages=self._draw_registration_footer)
        return file_path

    def generate_pdf_summary_general(self, subcomp_list):
        """生成《伐区调查设计汇总表（皆伐）》 PDF，完美匹配图片样式"""
        print(f"[DEBUG] generate_pdf_summary_general: subcomp_list 有 {len(subcomp_list)} 项")
        for i, item in enumerate(subcomp_list):
            b = item['data']['basic_info']
            print(f"[DEBUG]   小班#{i+1}: 小班号={b.get('小班号', '?')}, 乡={b.get('乡(分场)', b.get('乡/分场', '?'))}, 面积={b.get('小班面积(公顷)', '?')}")
        
        filename = f"汇总表.pdf"
        file_path = os.path.join(self.output_dir, filename)
        
        # 左右边距调至 1.2cm，使内容整体往里靠，对齐更美观
        # 可用宽度 = 29.7 - 1.2*2 = 27.3cm
        doc = SimpleDocTemplate(file_path, pagesize=landscape(A4), 
                                topMargin=1*cm, bottomMargin=2*cm, 
                                leftMargin=1.2*cm, rightMargin=1.2*cm)
        elements = []

        # 1. 标题：缩小字号为 15pt，同步减小下方行距 (spaceAfter=15)
        elements.append(Paragraph("<b>伐 区 调 查 设 计 汇 总 表（皆 伐）</b>", 
                                  ParagraphStyle('Title', parent=self.title_style, fontSize=15, spaceAfter=15)))
        
        # 2. 县/林场和单位：总宽度 27.3cm，移除下划线
        basic0 = subcomp_list[0]['data']['basic_info']
        _county0 = basic0.get('县/林场', basic0.get('县(林场)', '田林县'))
        header_table = Table([
            [Paragraph(f"县（林场）：{_county0}", self.normal_style), 
             Paragraph("单位：公顷、立方米", self.right_style)],
        ],
        colWidths=[13.65*cm, 13.65*cm])
        header_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'BOTTOM'), 
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            # 移除 LINEBELOW 下划线
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
        ]))
        elements.append(header_table)
        elements.append(Spacer(1, 2))

        # 4. 数据准备
        df_list = []
        for item in subcomp_list:
            b = item['data']['basic_info']
            s = item['summary']
            u = item['data'].get('update_info', {})
            results = item['results']
            
            # 按树种分组
            species_groups = s.get('species_groups', {})
            
            if species_groups:
                # 确定主树种：优先匹配优势树种/species字段；若匹配不到，取株数最多的树种
                main_species = (b.get('优势树种', '') or b.get('species', '')).replace(' ', '')
                species_keys = {k.replace(' ', ''): k for k in species_groups.keys()}
                if main_species and main_species in species_keys:
                    main_species_key = species_keys[main_species]
                else:
                    main_species_key = max(
                        species_groups.items(),
                        key=lambda kv: kv[1].get('total_count', 0)
                    )[0]
                # 每个树种一行
                for sp_name, sp_data in species_groups.items():
                    sp_name = sp_data.get('species', sp_name)
                    is_main = (sp_name == main_species_key)
                    sp_vol_ha = sp_data.get('vol_ha', 0)
                    sp_accum = sp_data.get('total_accumulation', 0)
                    sp_trees = sp_data.get('total_trees', 0)
                    sp_out = sp_data.get('total_output', 0)
                    sp_spec = sp_data.get('total_spec', 0)
                    sp_small = sp_data.get('total_small', 0)
                    sp_avg_d = sp_data.get('avg_d', 0)
                    sp_avg_h = sp_data.get('avg_h', 0)
                    
                    # 小班面积：只有主树种才填入，其他树种留空
                    sp_area = float(b.get('小班面积(公顷)', 0)) if is_main else 0
                    
                    if sp_spec == 0 and sp_small == 0 and sp_out > 0:
                        sp_spec, sp_small = self._get_timber_split(sp_out, sp_name)
                    
                    df_list.append({
                        'town': b.get('乡(分场)', '') or b.get('乡/分场', ''), 
                        'village': b.get('村(站)', '') or b.get('村/站', ''), 
                        'linban': str(b.get('林班', '')),
                        'jyb': "", 
                        'subcomp': str(b.get('小班号', '')), 
                        'job_subcomp': "1", 
                        'area': sp_area,
                        'species': sp_name, 
                        'origin': b.get('起源', b.get('origin', '人工')), 
                        'age': str(b.get('林龄', '')),
                        'ybd': float(b.get('郁闭度', 0)), 
                        'avg_d': sp_avg_d, 
                        'avg_h': sp_avg_h, 
                        'gxdj': u.get('更新等级', '良'), 
                        'vol_ha': sp_vol_ha, 
                        'vol_total': sp_accum, 
                        'trees_total': sp_trees,
                        'out_total': sp_out, 
                        'out_spec': sp_spec, 
                        'out_small': sp_small,
                        'up_mode': u.get('更新方式', '植苗') if is_main else '', 
                        'up_species': u.get('更新树种', '') if is_main else '', 
                        'up_time': u.get('更新时间', '') if is_main else '',
                        'lqz': b.get('林权证号', '') if is_main else '', 
                        'linzhong': b.get('林种', b.get('linzhong', '一般用材林')) if is_main else '',
                        'is_main': is_main
                    })
            else:
                # Fallback: 没有 species_groups 时使用旧逻辑
                if results:
                    valid_results = [r for r in results if r.get('avg_d', 0) > 0]
                    if valid_results:
                        avg_d = sum(r.get('avg_d', 0) for r in valid_results) / len(valid_results)
                        avg_h = sum(r.get('avg_h', 0) for r in valid_results) / len(valid_results)
                    else:
                        avg_d = avg_h = 0
                else:
                    avg_d = avg_h = 0
                    
                total_count = sum(int(r.get('count_used', 0)) + int(r.get('count_half', 0)) + int(r.get('count_fuel', 0)) for r in results)
                total_trees_scaled = round(total_count * (10000.0 / float(b.get('plot_area', 600))) * float(b.get('小班面积(公顷)', 1.0)))
                
                vol_ha = s.get('total_accumulation', 0) / float(b.get('小班面积(公顷)', 1.0)) if float(b.get('小班面积(公顷)', 0)) > 0 else 0
                species_name = b.get('优势树种', '杉木')
                spec = s.get('total_spec', 0)
                small = s.get('total_small', 0)
                if spec == 0 and small == 0:
                    spec, small = self._get_timber_split(s.get('total_output', 0), species_name)
                
                df_list.append({
                    'town': b.get('乡(分场)', '') or b.get('乡/分场', ''), 
                    'village': b.get('村(站)', '') or b.get('村/站', ''), 
                    'linban': str(b.get('林班', '')),
                    'jyb': "", 
                    'subcomp': str(b.get('小班号', '')), 
                    'job_subcomp': "1", 
                    'area': float(b.get('小班面积(公顷)', 0)),
                    'species': b.get('优势树种', ''), 
                    'origin': b.get('起源', b.get('origin', '人工')), 
                    'age': str(b.get('林龄', '')),
                    'ybd': float(b.get('郁闭度', 0)), 
                    'avg_d': avg_d, 
                    'avg_h': avg_h, 
                    'gxdj': u.get('更新等级', '良'), 
                    'vol_ha': vol_ha, 
                    'vol_total': s.get('total_accumulation', 0), 
                    'trees_total': total_trees_scaled,
                    'out_total': s.get('total_output', 0), 
                    'out_spec': spec, 
                    'out_small': small,
                    'up_mode': u.get('更新方式', '植苗'), 
                    'up_species': u.get('更新树种', ''), 
                    'up_time': u.get('更新时间', ''),
                    'lqz': b.get('林权证号', ''), 
                    'linzhong': b.get('林种', b.get('linzhong', '一般用材林'))
                })

        df = pd.DataFrame(df_list)
        # 小班号按数值从小到大排列（非数字排在后面，按文本比较）；乡镇/村/林班的分组顺序不变
        def _subcomp_key(value):
            text = str(value).strip()
            try:
                return (0, float(text), text)
            except ValueError:
                return (1, 0.0, text)

        keys = df['subcomp'].map(_subcomp_key)
        df['_sub_num'] = keys.map(lambda k: k[1]).astype(float)
        df['_sub_text'] = keys.map(lambda k: k[2])
        df = df.sort_values(['town', 'village', 'linban', '_sub_num', '_sub_text'])

        # 5. 表头：使用 Paragraph 封装长文本，彻底避空重叠
        h_style = ParagraphStyle('HStyle', parent=self.center_style, fontName='NSimSun', fontSize=6.5, leading=9)
        def p(text): return Paragraph(text, h_style)

        # 2 行表头，25 列，与 col_w 严格对齐
        header = [
            # 第 1 行：大类
            [p("乡（分场）"), p("村（站）"), p("林<br/>班"), p("经<br/>营<br/>班"), p("调 查<br/>小 班"), p("作 业<br/>小 班"), p("林 权<br/>证 号"), p("作 业<br/>面 积"), p("林<br/>种"), p("树<br/>种"), p("起<br/>源"), p("林<br/>龄"), p("郁<br/>闭<br/>度"), p("平   均"), "", p("天 然<br/>更 新<br/>等 级"), p("公 顷<br/>蓄 积"), p("采      伐"), "", p("出      材      量"), "", "", p("更      新"), "", ""],
            # 第 2 行：子类
            [p(""), p(""), p(""), p(""), p(""), p(""), p(""), p(""), p(""), p(""), p(""), p(""), p(""), p("胸 径"), p("树 高"), p(""), p(""), p("蓄 积"), p("株 数"), p("合 计"), p("规 格"), p("小 材"), p("方 式"), p("树 种"), p("时 间")],
        ]
        table_data = header.copy()

        grand_total = {'area': 0, 'vol_total': 0, 'trees_total': 0, 'out_total': 0, 'out_spec': 0, 'out_small': 0}
        merge_rows = []  # 记录需要合并的行: (row_index, merge_type)

        for town, t_df in df.groupby('town', sort=False):
            t_sum = {'area': 0, 'vol_total': 0, 'trees_total': 0, 'out_total': 0, 'out_spec': 0, 'out_small': 0}
            for village, v_df in t_df.groupby('village', sort=False):
                v_sum = {'area': 0, 'vol_total': 0, 'trees_total': 0, 'out_total': 0, 'out_spec': 0, 'out_small': 0}
                for linban, lb_df in v_df.groupby('linban', sort=False):
                    lb_sum = {'area': 0, 'vol_total': 0, 'trees_total': 0, 'out_total': 0, 'out_spec': 0, 'out_small': 0}
                    for _, row in lb_df.iterrows():
                        is_main = row.get('is_main', True)
                        table_data.append([
                            row['town'], row['village'], row['linban'], row['jyb'], row['subcomp'], row['job_subcomp'], row['lqz'],
                            self._fmt(row['area'], 1, hide_zero=True) if is_main else "",
                            row['linzhong'] if is_main else "", row['species'], row['origin'], row['age'],
                            self._fmt(row['ybd'], 1), self._fmt(row['avg_d'], 1), self._fmt(row['avg_h'], 1),
                            row['gxdj'], self._fmt(row['vol_ha'], 1), self._fmt(row['vol_total'], 0), str(int(row['trees_total'])),
                            self._fmt(row['out_total'], 0, hide_zero=True), self._fmt(row['out_spec'], 0, hide_zero=True), self._fmt(row['out_small'], 0, hide_zero=True),
                            row['up_mode'], row['up_species'], row['up_time']
                        ])
                        for key in lb_sum: lb_sum[key] += row[key]
                    
                    # 林班合计 — "林班合计"在经营班列(3)，合并3-5
                    table_data.append([
                        town, village, linban, "林班合计", "", "", "",
                        self._fmt(lb_sum['area'], 1), "", "", "", "", "", "", "", "",
                        "",
                        self._fmt(lb_sum['vol_total'], 0), self._fmt(lb_sum['trees_total'], 0),
                        self._fmt(lb_sum['out_total'], 0, hide_zero=True), self._fmt(lb_sum['out_spec'], 0, hide_zero=True), self._fmt(lb_sum['out_small'], 0, hide_zero=True),
                        "", "", ""
                    ])
                    merge_rows.append((len(table_data) - 1, 'linban'))
                    for key in v_sum: v_sum[key] += lb_sum[key]

                # 村合计 — "合计"在林班列(2)，合并2-5
                table_data.append([
                    town, village, "合计", "", "", "", "",
                    self._fmt(v_sum['area'], 1), "", "", "", "", "", "", "", "",
                    "",
                    self._fmt(v_sum['vol_total'], 0), self._fmt(v_sum['trees_total'], 0),
                    self._fmt(v_sum['out_total'], 0, hide_zero=True), self._fmt(v_sum['out_spec'], 0, hide_zero=True), self._fmt(v_sum['out_small'], 0, hide_zero=True),
                    "", "", ""
                ])
                merge_rows.append((len(table_data) - 1, 'village'))
                for key in t_sum: t_sum[key] += v_sum[key]

            # 乡合计 — "合计"在村(站)列(1)，合并1-5
            table_data.append([
                town, "合计", "", "", "", "", "",
                self._fmt(t_sum['area'], 1), "", "", "", "", "", "", "", "",
                "",
                self._fmt(t_sum['vol_total'], 0), self._fmt(t_sum['trees_total'], 0),
                self._fmt(t_sum['out_total'], 0, hide_zero=True), self._fmt(t_sum['out_spec'], 0, hide_zero=True), self._fmt(t_sum['out_small'], 0, hide_zero=True),
                "", "", ""
            ])
            merge_rows.append((len(table_data) - 1, 'town'))
            for key in grand_total: grand_total[key] += t_sum[key]

        # 总合计 — "总合计"在乡(分场)列(0)，合并0-5
        table_data.append([
            "总合计", "", "", "", "", "", "",
            self._fmt(grand_total['area'], 1), "", "", "", "", "", "", "", "",
            "",
            self._fmt(grand_total['vol_total'], 0), self._fmt(grand_total['trees_total'], 0),
            self._fmt(grand_total['out_total'], 0, hide_zero=True), self._fmt(grand_total['out_spec'], 0, hide_zero=True), self._fmt(grand_total['out_small'], 0, hide_zero=True),
            "", "", ""
        ])
        merge_rows.append((len(table_data) - 1, 'grand'))

        # 6. 列宽：林班(0.7)天然更新等级(1.0)省出→补给经营班/调查小班/作业小班/乡镇/村
        col_w = [
            1.8*cm, 1.8*cm, 0.7*cm, 0.8*cm, 0.9*cm, 0.9*cm, 1.7*cm, 0.9*cm, 1.3*cm, 1.2*cm, 
            0.7*cm, 0.7*cm, 0.7*cm, 0.8*cm, 0.8*cm, 1.0*cm, 1.4*cm, 1.1*cm, 1.1*cm, 1.1*cm, 
            1.0*cm, 1.0*cm, 1.0*cm, 1.0*cm, 1.9*cm
        ]

        t = Table(table_data, colWidths=col_w, repeatRows=2)
        style_cmds = [
            ('FONTNAME', (0, 0), (-1, -1), 'NSimSun'),
            ('FONTSIZE', (0, 0), (-1, -1), 6.5),
            ('GRID', (0, 0), (-1, -1), 0.1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            # 表头字间距加大后收紧表头单元格左右内边距（列宽不变）
            ('LEFTPADDING', (0, 0), (-1, 1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, 1), 1.5),
            # 数字列使用 Arial 字体
            ('FONTNAME', (7, 2), (7, -1), 'Arial'),
            ('FONTNAME', (12, 2), (14, -1), 'Arial'),
            ('FONTNAME', (16, 2), (21, -1), 'Arial'),
            # 林种列居中
            ('ALIGN', (8, 0), (8, -1), 'CENTER'),
            # 表头合并
            ('SPAN', (0, 0), (0, 1)), ('SPAN', (1, 0), (1, 1)), ('SPAN', (2, 0), (2, 1)), ('SPAN', (3, 0), (3, 1)),
            ('SPAN', (4, 0), (4, 1)), ('SPAN', (5, 0), (5, 1)), ('SPAN', (6, 0), (6, 1)), ('SPAN', (7, 0), (7, 1)),
            ('SPAN', (8, 0), (8, 1)), ('SPAN', (9, 0), (9, 1)), ('SPAN', (10, 0), (10, 1)), ('SPAN', (11, 0), (11, 1)),
            ('SPAN', (12, 0), (12, 1)), ('SPAN', (13, 0), (14, 0)), ('SPAN', (15, 0), (15, 1)), ('SPAN', (16, 0), (16, 1)),
            ('SPAN', (17, 0), (18, 0)), ('SPAN', (19, 0), (21, 0)), ('SPAN', (22, 0), (24, 0)),
        ]
        # 动态合并：林班合计(3-5)、村合计(2-5)、乡合计(1-5)、总合计(0-5)
        for row_idx, mtype in merge_rows:
            if mtype == 'linban':
                style_cmds.append(('SPAN', (3, row_idx), (5, row_idx)))
            elif mtype == 'village':
                style_cmds.append(('SPAN', (2, row_idx), (5, row_idx)))
            elif mtype == 'town':
                style_cmds.append(('SPAN', (1, row_idx), (5, row_idx)))
            elif mtype == 'grand':
                style_cmds.append(('SPAN', (0, row_idx), (5, row_idx)))
        t.setStyle(TableStyle(style_cmds))
        elements.append(t)
        
        # 8. 生成 PDF 并应用固定画布页脚
        doc.build(elements, onFirstPage=self._draw_footer, onLaterPages=self._draw_footer)
        return file_path

    def generate_pdf_summary_by_species(self, subcomp_list):
        """生成《伐区调查设计按树种统计汇总表（皆伐）》 PDF，严格匹配最新照片样式"""
        filename = f"汇总表2.pdf"
        file_path = os.path.join(self.output_dir, filename)
        
        # 纵向 A4，根据照片微调边距
        doc = SimpleDocTemplate(file_path, pagesize=A4, 
                                topMargin=1.2*cm, bottomMargin=1.5*cm,
                                leftMargin=1.5*cm, rightMargin=1.5*cm)
        elements = []

        # 1. 标题 (居中，宋体)
        elements.append(Paragraph("<b>伐 区 调 查 设 计 按 树 种 统 计 汇 总 表（皆 伐）</b>", 
                                  ParagraphStyle('Title', parent=self.title_style, fontSize=14, spaceAfter=12)))
        
        # 2. 县/林场和单位
        basic0 = subcomp_list[0]['data']['basic_info']
        _county0 = basic0.get('县/林场', basic0.get('县(林场)', '田林县'))
        header_table = Table([
            [Paragraph(f"县（林场）：{_county0}", self.normal_style), 
             Paragraph("单位：公顷、立方米、株", self.right_style)],
        ],
        colWidths=[9*cm, 9*cm])
        header_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'BOTTOM'), 
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ]))
        elements.append(header_table)

        # 3. 数据准备
        records = []
        for item in subcomp_list:
            b = item['data']['basic_info']
            s = item['summary']
            results = item['results']
            species_groups = s.get('species_groups', {})
            
            if species_groups:
                # 确定主树种：优势树种存在则用它，否则取株数最多的树种
                main_species = (b.get('优势树种', '') or b.get('species', '')).replace(' ', '')
                species_keys = {k.replace(' ', ''): k for k in species_groups.keys()}
                if main_species and main_species in species_keys:
                    main_species_key = species_keys[main_species]
                else:
                    main_species_key = max(
                        species_groups.items(),
                        key=lambda kv: kv[1].get('total_count', 0)
                    )[0]

                for sp_name, sp_data in species_groups.items():
                    raw_name = sp_data.get('species', sp_name)
                    is_main = (raw_name.replace(' ', '') == main_species_key.replace(' ', ''))
                    records.append({
                        'town': b.get('乡(分场)', '') or b.get('乡/分场', ''),
                        'village': b.get('村(站)', '') or b.get('村/站', ''),
                        'species': raw_name,
                        'area': float(b.get('小班面积(公顷)', 0)) if is_main else 0,
                        'v': sp_data.get('total_accumulation', 0),
                        'trees': sp_data.get('total_trees', 0),
                        'out': sp_data.get('total_output', 0),
                        'out_spec': sp_data.get('total_spec', 0),
                        'out_small': sp_data.get('total_small', 0)
                    })
            else:
                total_count = sum(int(r.get('count_used', 0)) + int(r.get('count_half', 0)) + int(r.get('count_fuel', 0)) for r in results)
                total_trees_scaled = round(total_count * (10000.0 / float(b.get('plot_area', 600))) * float(b.get('小班面积(公顷)', 1.0)))
                species_name = b.get('优势树种', '杉木')
                spec = s.get('total_spec', 0)
                small = s.get('total_small', 0)
                if spec == 0 and small == 0:
                    spec, small = self._get_timber_split(s.get('total_output', 0), species_name)
                
                records.append({
                    'town': b.get('乡(分场)', '') or b.get('乡/分场', ''),
                    'village': b.get('村(站)', '') or b.get('村/站', ''),
                    'species': b.get('优势树种', ''),
                    'area': float(b.get('小班面积(公顷)', 0)),
                    'v': s.get('total_accumulation', 0),
                    'trees': total_trees_scaled,
                    'out': s.get('total_output', 0),
                    'out_spec': spec,
                    'out_small': small
                })
        df = pd.DataFrame(records)

        # 4. 表头 (完全按照照片中的结构)
        def p(text):
            return Paragraph(text, h_style)
        h_style = ParagraphStyle('HStyle', parent=self.center_style, fontName='NSimSun', fontSize=10, leading=10)
        header = [
            [p("乡（分场）"), p("村（站）"), p("树  种"), p("作 业<br/>面 积"), p("采  伐"), "", p("出  材  量")],
            ["", "", "", "", p("蓄 积"), p("株 数"), p("合 计"), p("规 格"), p("小 材")],
        ]
        table_data = header.copy()

        # 5. 数据行逻辑 (严格匹配照片中的顺序：总计在前，然后是乡村明细)
        def get_fmt_row(t, v, s, d_slice):
            return [
                t, v, s,
                self._fmt(d_slice["area"].sum(), 1, hide_zero=True),
                self._fmt(d_slice["v"].sum(), 0),
                self._fmt(d_slice["trees"].sum(), 0),
                self._fmt(d_slice["out"].sum(), 0, hide_zero=True),
                self._fmt(d_slice["out_spec"].sum(), 0, hide_zero=True),
                self._fmt(d_slice["out_small"].sum(), 0, hide_zero=True)
            ]
        # A. 总计部分 (总计合计 + 总计杉木等)
        table_data.append(get_fmt_row("总  计", "总  计", "合  计", df))
        for species, s_df in df.groupby('species', sort=False):
            table_data.append(get_fmt_row("总  计", "总  计", species, s_df))
        
        # B. 行政区划明细 (乡合计 + 村合计 + 具体村树种)
        for town, t_df in df.groupby('town', sort=False):
            table_data.append(get_fmt_row(town, town, "合  计", t_df))
            for species, ts_df in t_df.groupby('species', sort=False):
                table_data.append(get_fmt_row(town, town, species, ts_df))
            
            for village, v_df in t_df.groupby('village', sort=False):
                table_data.append(get_fmt_row(town, village, "合  计", v_df))
                for species, vs_df in v_df.groupby('species', sort=False):
                    table_data.append(get_fmt_row(town, village, species, vs_df))

        # 6. 表格样式 (总宽度 18cm)
        col_w = [2.4*cm, 2.4*cm, 1.6*cm, 1.8*cm, 2.0*cm, 2.0*cm, 1.9*cm, 1.9*cm, 1.9*cm]
        t = Table(table_data, colWidths=col_w, repeatRows=3)
        t.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'NSimSun'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('ALIGN', (0, 0), (3, 1), 'LEFT'),
            ('ALIGN', (4, 0), (8, 1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            # 数字列使用 Arial 字体（面积、蓄积、株数、出材量）
            ('FONTNAME', (3, 2), (8, -1), 'Arial'),
            # 表头合并 (只有采伐和出材量跨列)
            ('SPAN', (0, 0), (0, 1)), # 乡
            ('SPAN', (1, 0), (1, 1)), # 村
            ('SPAN', (2, 0), (2, 1)), # 树种
            ('SPAN', (3, 0), (3, 1)), # 面积
            ('SPAN', (4, 0), (5, 0)), # 采伐大项
            ('SPAN', (6, 0), (8, 0)), # 出材量大项
        ]))
        elements.append(t)
        
        # 8. 生成 PDF (仅保留页码)
        def _draw_page_num(canvas, doc):
            canvas.saveState()
            canvas.setFont('NSimSun', 10)
            canvas.drawCentredString(A4[0]/2, 1.0*cm, str(doc.page))
            canvas.restoreState()

        doc.build(elements, onFirstPage=_draw_page_num, onLaterPages=_draw_page_num)
        return file_path

    def generate_pdf_statistics(self, subcomp_list):
        """生成《林木每公顷蓄积量和出材量统计表》 PDF，完美匹配照片 1 样式"""
        filename = f"统计表.pdf"
        file_path = os.path.join(self.output_dir, filename)
        
        # 纵向 A4
        doc = SimpleDocTemplate(file_path, pagesize=A4, 
                                topMargin=1.2*cm, bottomMargin=1.5*cm, 
                                leftMargin=1.5*cm, rightMargin=1.5*cm)
        elements = []

        for i, item in enumerate(subcomp_list):
            data = item['data']
            results = item['results']
            basic = data['basic_info']

            # 1. 标题 (居中)
            elements.append(Paragraph("<b>林木每公顷蓄积量和出材量统计表</b>", self.title_style))
            
            # 2. 信息行
            def p_info(label, value, align='LEFT'):
                try:
                    if value is not None and value != "":
                        f_val = float(value)
                        if f_val == int(f_val):
                            val_str = str(int(f_val))
                        else:
                            val_str = str(f_val)
                    else:
                        val_str = "      "
                except:
                    val_str = str(value) if value is not None and value != "" else "      "
                
                style = self.normal_style if align == 'LEFT' else self.right_style
                return Paragraph(f"{label}：{val_str}", style)

            _county = basic.get('县/林场', basic.get('县(林场)', '田林县'))
            _township = basic.get('乡/分场', basic.get('乡(分场)', ''))
            _village = basic.get('村/站', basic.get('村(站)', ''))
            info_data = [
                [p_info("县（林场）", _county)] + [""]*6 + [p_info("乡（分场）", _township)] + [""]*6 + [p_info("村（站）", _village)] + [""]*6 + [p_info("林班", basic.get('林班', ''))] + [""]*6 + [p_info("经营班", "", 'RIGHT')] + [""]*7,
                [p_info("调查小班", basic.get('小班号', ''))] + [""]*8 + [p_info("作业小班", "1")] + [""]*8 + [p_info("标准地号", "1")] + [""]*8 + [p_info("标准面积（平方米）", basic.get('plot_area', 600), 'RIGHT')] + [""]*8
            ]
            
            t_info = Table(info_data, colWidths=[0.5*cm]*36)
            t_info.setStyle(TableStyle([
                ('FONTNAME', (0,0), (-1,-1), 'NSimSun'),
                ('FONTSIZE', (0,0), (-1,-1), 10),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('LEFTPADDING', (0,0), (-1,-1), 0),
                ('RIGHTPADDING', (0,0), (-1,-1), 0),
                ('TOPPADDING', (0,0), (-1,-1), 2),
                ('BOTTOMPADDING', (0,0), (-1,-1), 2),
                ('SPAN', (0, 0), (6, 0)),
                ('SPAN', (7, 0), (13, 0)),
                ('SPAN', (14, 0), (20, 0)),
                ('SPAN', (21, 0), (27, 0)),
                ('SPAN', (28, 0), (35, 0)),
                ('SPAN', (0, 1), (8, 1)),
                ('SPAN', (9, 1), (17, 1)),
                ('SPAN', (18, 1), (26, 1)),
                ('SPAN', (27, 1), (35, 1)),
            ]))
            elements.append(t_info)
            elements.append(Spacer(1, 4))

            # 3. 表格数据 (15 列结构，宽度对齐信息栏 18cm)
            # 使用 7pt 字体；leading 放大到 10 给两行表头留出行距
            h_style_s = ParagraphStyle('HStyleS', parent=self.center_style, fontName='NSimSun', fontSize=7, leading=10)
            def ph(text): return Paragraph(text, h_style_s)

            # 表头：第1行15列，"径阶"和"检尺类型"竖排以节省空间给检尺株数
            header = [
                [ph("树种"), ph("径<br/>阶"), ph("检尺<br/>类型"), ph("平均"), "", ph("检尺株数"), "", "", ph("蓄积量"), "", "", ph("经济出材率%"), "", ph("经济出材量"), ""],
                [ph(""), ph(""), ph(""), ph("胸径"), ph("树高"), ph("用材树"), ph("半用材树"), ph("薪材树"), ph("用材树"), ph("半用材树"), ph("薪材树"), ph("规格材"), ph("小材"), ph("规格材"), ph("小材")],
            ]
            table_data = header.copy()
            
            total_u_c, total_h_c, total_f_c = 0, 0, 0
            total_u_v, total_h_v, total_f_v = 0, 0, 0
            total_spec_v, total_small_v = 0, 0
            species_name = basic.get('优势树种', '杉木')
            
            for r in results:
                # 使用逐径阶规格材/小材拆分（优先从 calculator 结果获取）
                spec_v = r.get('spec_output', 0)
                small_v = r.get('small_output', 0)
                if spec_v == 0 and small_v == 0:
                    spec_v, small_v = self._get_timber_split(r.get('output_total', 0), species_name)
                
                v_total = r.get('v_total', 0)
                spec_rate = float(r.get('spec_rate', (spec_v / v_total if v_total > 0 else 0)))
                output_rate = float(r.get('output_rate', ((spec_v + small_v) / v_total if v_total > 0 else 0)))
                spec_r = spec_rate * 100
                small_r = max(0.0, output_rate - spec_rate) * 100
                
                u_c = int(r.get('count_used', 0))
                h_c = int(r.get('count_half', 0))
                f_c = int(r.get('count_fuel', 0))
                
                v_single = r.get('v_single', 0)
                v_u = v_single * u_c
                v_h = v_single * h_c
                v_f = v_single * f_c
                
                # 逐行检尺树种
                row_species = r.get('species', '') or r.get('检尺树种', '') or basic.get('优势树种', '杉木')
                
                table_data.append([
                    row_species,
                    str(int(float(r['diameter_class']))),
                    "采伐",
                    self._fmt(r['avg_d'], 1),
                    self._fmt(r['avg_h'], 1),
                    str(u_c) if u_c > 0 else "",
                    str(h_c) if h_c > 0 else "",
                    str(f_c) if f_c > 0 else "",
                    self._fmt(v_u, 4, True),
                    self._fmt(v_h, 4, True),
                    self._fmt(v_f, 4, True),
                    self._fmt(spec_r, 2, True),
                    self._fmt(small_r, 2, True),
                    self._fmt(spec_v, 4, True),
                    self._fmt(small_v, 4, True)
                ])
                
                total_u_c += u_c; total_h_c += h_c; total_f_c += f_c
                total_u_v += v_u; total_h_v += v_h; total_f_v += v_f
                total_spec_v += spec_v; total_small_v += small_v

            # 合计行 - 前3列合并
            table_data.append([
                "合计", "", "",
                "", "",
                str(total_u_c) if total_u_c > 0 else "", str(total_h_c) if total_h_c > 0 else "", str(total_f_c) if total_f_c > 0 else "",
                self._fmt(total_u_v, 4, True), self._fmt(total_h_v, 4, True), self._fmt(total_f_v, 4, True),
                "", "",
                self._fmt(total_spec_v, 4), self._fmt(total_small_v, 4)
            ])
            
            # 每公顷行 - 前3列合并
            plot_area_ha = float(basic.get('plot_area', 600)) / 10000.0
            scale = 1.0 / plot_area_ha
            
            table_data.append([
                "每公顷", "", "",
                "", "",
                str(int(total_u_c * scale)) if int(total_u_c * scale) > 0 else "", str(int(total_h_c * scale)) if int(total_h_c * scale) > 0 else "", str(int(total_f_c * scale)) if int(total_f_c * scale) > 0 else "",
                self._fmt(total_u_v * scale, 4, True), self._fmt(total_h_v * scale, 4, True), self._fmt(total_f_v * scale, 4, True),
                "", "",
                self._fmt(total_spec_v * scale, 4), self._fmt(total_small_v * scale, 4)
            ])

            # 15 列总宽度 = 18cm，与上方信息栏对齐
            # 径阶(0.5竖排)省0.2→补给经济出材子列规格材(11和13各+0.1)
            col_widths = [1.6*cm, 0.5*cm, 1.2*cm, 1.0*cm, 1.0*cm, 1.2*cm, 1.5*cm, 1.2*cm, 1.3*cm, 1.6*cm, 1.3*cm, 1.2*cm, 1.1*cm, 1.2*cm, 1.1*cm]
            
            t = Table(table_data, colWidths=col_widths, repeatRows=3)
            t.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), 'NSimSun'),
                ('FONTSIZE', (0, 0), (-1, -1), 7),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('FONTNAME', (3, 2), (14, -1), 'Arial'),
                ('FONTSIZE', (3, 2), (14, -1), 7),
                # 表头合并
                ('SPAN', (0, 0), (0, 1)),
                ('SPAN', (1, 0), (1, 1)),
                ('SPAN', (2, 0), (2, 1)),
                ('SPAN', (3, 0), (4, 0)),
                ('SPAN', (5, 0), (7, 0)),
                ('SPAN', (8, 0), (10, 0)),
                ('SPAN', (11, 0), (12, 0)),
                ('SPAN', (13, 0), (14, 0)),
                # 合计行和每公顷行前3列合并
                ('SPAN', (0, -2), (2, -2)),
                ('SPAN', (0, -1), (2, -1)),
            ]))
            elements.append(t)
            
            if i < len(subcomp_list) - 1:
                elements.append(PageBreak())

        doc.build(elements, onFirstPage=self._draw_footer, onLaterPages=self._draw_footer)
        return file_path

    # ═════════════════════ 简易伐区调查设计表（一个小班一张表） ═════════════════════
    @staticmethod
    def _trim_num(val, decimals=2):
        """数字转文本：整数不带小数位，其余去掉末尾多余的 0"""
        try:
            f = float(val)
        except (TypeError, ValueError):
            return "" if val in (None, "") else str(val)
        if abs(f - round(f)) < 1e-9:
            return str(int(round(f)))
        s = f"{f:.{decimals}f}"
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return s

    @staticmethod
    def _sv(val):
        """空值/0 视为未填写"""
        if val is None or val == "":
            return ""
        try:
            if float(val) == 0:
                return ""
        except (TypeError, ValueError):
            pass
        return str(val)

    def _simple_design_values(self, item, job_subcomp):
        """从录入数据 + 汇总表整理简易伐区调查设计表所需的数值"""
        data = item.get('data', {}) or {}
        b = data.get('basic_info', {}) or {}
        s = item.get('summary') or {}
        u = data.get('update_info', {}) or {}
        results = item.get('results') or []
        groups = s.get('species_groups') or {}

        try:
            area = float(b.get('小班面积(公顷)', 0) or 0)
        except (TypeError, ValueError):
            area = 0.0

        # 平均胸径 / 平均高 / 伐区株数 / 出材量：优先取汇总表的树种分组
        total_trees = 0.0
        avg_d = 0.0
        avg_h = 0.0
        spec = 0.0
        small = 0.0
        if groups:
            wsum = 0.0
            for g in groups.values():
                w = float(g.get('total_trees') or 0) or float(g.get('total_count') or 0)
                wsum += w
                avg_d += float(g.get('avg_d') or 0) * w
                avg_h += float(g.get('avg_h') or 0) * w
                total_trees += float(g.get('total_trees') or 0)
                spec += float(g.get('total_spec') or 0)
                small += float(g.get('total_small') or 0)
            if wsum:
                avg_d /= wsum
                avg_h /= wsum

        if not total_trees:
            total_count = sum(
                int(float(r.get('count_used', 0) or 0)) + int(float(r.get('count_half', 0) or 0))
                + int(float(r.get('count_fuel', 0) or 0))
                for r in results
            )
            plot_area = float(b.get('plot_area', 600) or 600)
            if plot_area > 0 and area > 0:
                total_trees = round(total_count * (10000.0 / plot_area) * area)

        if not groups:
            valid = [r for r in results if float(r.get('avg_d') or 0) > 0]
            if valid:
                avg_d = sum(float(r.get('avg_d') or 0) for r in valid) / len(valid)
                avg_h = sum(float(r.get('avg_h') or 0) for r in valid) / len(valid)
            spec = float(s.get('total_spec') or 0)
            small = float(s.get('total_small') or 0)

        if spec == 0 and small == 0 and s.get('total_output'):
            spec, small = self._get_timber_split(s['total_output'], b.get('优势树种', '') or '杉木')

        accum = float(s.get('total_accumulation') or 0)
        vol_ha = float(s.get('vol_per_ha') or 0)
        out_total = spec + small
        rate = (out_total / accum * 100.0) if accum > 0 else 0.0
        trees_ha = (total_trees / area) if area > 0 else 0.0

        area_txt = self._trim_num(area) + "hm2" if area > 0 else ""
        update_area = area_txt  # 更新面积 = 采伐面积 = 小班面积

        return {
            'county': self._sv(b.get('县(林场)', b.get('县/林场', ''))),
            'town': self._sv(b.get('乡(分场)', b.get('乡/分场', ''))),
            'village': self._sv(b.get('村(站)', b.get('村/站', ''))),
            'linban': self._sv(b.get('林班', '')),
            'job_subcomp': job_subcomp,
            'origin': self._sv(b.get('起源', '')),
            'species': self._sv(b.get('优势树种', '')),
            'avg_d': self._trim_num(avg_d, 1),
            'avg_h': self._trim_num(avg_h, 1),
            'vol_ha': self._trim_num(vol_ha, 1),
            'trees_ha': self._trim_num(trees_ha, 0),
            'accum': self._trim_num(accum, 0),
            'trees': self._trim_num(total_trees, 0),
            'area': area_txt,
            'cut_accum': self._trim_num(accum, 0),
            'spec': self._trim_num(spec, 0),
            'small': self._trim_num(small, 0),
            'rate': self._trim_num(rate, 0),
            'update_time': self._sv(u.get('更新时间', '')),
            'update_area': update_area,
            'update_species': self._sv(u.get('更新树种', '')),
            'update_mode': self._sv(u.get('更新方式', '')),
        }

    def _simple_design_template_path(self):
        """《简易伐区调查设计表》模板位置（原版 .xls 转存的 .xlsx，保留全部格式）"""
        if self.app_config is not None:
            base = self.app_config.package_templates_dir()
        else:
            base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
        return os.path.join(base, "简易伐区调查设计表.xlsx")

    def _m3_text(self, label, value):
        """立方单位按原表标准显示为 m³（3 为上标）"""
        font = InlineFont(rFont="仿宋_GB2312", charset=134, family=3, sz=10.5)
        font_sup = InlineFont(rFont="仿宋_GB2312", charset=134, family=3, sz=10.5,
                              vertAlign="superscript")
        return CellRichText([f"{label}：{value}m", TextBlock(font_sup, "3")])

    def _fill_simple_design_sheet(self, ws, v):
        """只覆盖需求指定的字段，模板中其余内容（小地名、四至、地类、坡向等）原样保留"""

        def put(addr, label, value):
            ws[addr] = f"{label}：{value}" if value else f"{label}："

        # 伐区调查：县、乡镇、村、林班、作业小班
        ws['A5'] = v['county']
        ws['E5'] = v['town']
        ws['G5'] = v['village']
        ws['I5'] = f"{v['linban']}林班" if v['linban'] else ""
        ws['L5'] = f"{v['job_subcomp']}作业小班"
        # 面积、起源、优势树种、平均胸径、平均高、每公顷蓄积、每公顷株数、伐区蓄积、伐区株数
        put('A8', '面积', v['area'])
        put('A12', '起源', v['origin'])
        put('B12', '树种', v['species'])
        put('E12', '平均胸径', f"{v['avg_d']}cm" if v['avg_d'] else "")
        put('G12', '平均高', f"{v['avg_h']}m" if v['avg_h'] else "")
        ws['I12'] = (self._m3_text('每公顷蓄积量', v['vol_ha']) if v['vol_ha']
                     else "每公顷蓄积量：")
        put('A13', '每公顷株数', f"{v['trees_ha']}株" if v['trees_ha'] else "")
        ws['E13'] = (self._m3_text('伐区蓄积', v['accum']) if v['accum']
                     else "伐区蓄积：")
        put('I13', '伐区株数', f"{v['trees']}株" if v['trees'] else "")
        # 采伐设计：采伐面积、采伐蓄积、规格材出材量、非规格材、出材率
        put('A16', '采伐面积', v['area'])
        ws['C16'] = (self._m3_text('采伐蓄积', v['cut_accum']) if v['cut_accum']
                     else "采伐蓄积：")
        ws['F16'] = (self._m3_text('规格材出材量', v['spec']) if v['spec']
                     else "规格材出材量：")
        ws['H16'] = (self._m3_text('非规格材', v['small']) if v['small']
                     else "非规格材：")
        put('K16', '出材率', f"{v['rate']}%" if v['rate'] else "")
        # 更新设计：更新时间、更新面积、更新树种、更新方式
        put('A21', '更新时间', v['update_time'])
        put('E21', '更新面积', v['update_area'])
        put('J21', '更新树种', v['update_species'])
        put('A22', '更新方式', v['update_mode'])

    def generate_excel_simple_design(self, subcomp_list):
        """生成《简易伐区调查设计表》.xlsx（以原表为模板）—— 每个小班一张表（一个工作表）"""
        filename = "简易伐区调查设计表.xlsx"
        file_path = os.path.join(self.output_dir, filename)

        tpl_path = self._simple_design_template_path()
        wb = load_workbook(tpl_path, rich_text=True)
        base_ws = wb.active

        # 作业小班编号：同一林班同一小班号出现多地块时用 -1、-2 区分
        keys = []
        for item in subcomp_list:
            b = (item.get('data', {}) or {}).get('basic_info', {}) or {}
            keys.append((str(b.get('林班', '')).strip(), str(b.get('小班号', '')).strip()))

        used_names = set()
        seen = {}
        for idx, (item, key) in enumerate(zip(subcomp_list, keys)):
            seen[key] = seen.get(key, 0) + 1
            job_subcomp = f"{key[1]}-{seen[key]}" if key[1] else f"{seen[key]}"

            name = job_subcomp.replace("/", "-").replace("\\", "-").replace("*", "-") \
                              .replace("?", "-").replace(":", "-").replace("[", "-") \
                              .replace("]", "-")[:28] or "小班"
            base_name, n = name, 2
            while name in used_names:
                name = f"{base_name}({n})"
                n += 1
            used_names.add(name)

            ws = base_ws if idx == 0 else wb.copy_worksheet(base_ws)
            ws.title = name
            self._fill_simple_design_sheet(ws, self._simple_design_values(item, job_subcomp))

        wb.save(file_path)
        return file_path

    # ── 《皆伐树种表》（皆伐伐区调查设计汇总表） ──
    # 模板中这些列不自动计算，导出后由使用者手动填写（保留模板默认值）
    _CUTOVER_DEFAULT_COLUMNS = ['主伐', '皆伐', '商品林', '成熟林', '洞班', '黄文明', '水利', '韦金贵', '韦万高']

    def _cutover_species_rows(self, subcomp_list):
        """按《伐区调查设计汇总表（皆伐）》的同一套算法整理行数据"""
        rows = []
        for item in subcomp_list:
            b = item['data']['basic_info']
            s = item['summary']
            u = item['data'].get('update_info', {})
            results = item['results']
            species_groups = s.get('species_groups', {})

            if species_groups:
                main_species = (b.get('优势树种', '') or b.get('species', '')).replace(' ', '')
                species_keys = {k.replace(' ', ''): k for k in species_groups.keys()}
                if main_species and main_species in species_keys:
                    main_species_key = species_keys[main_species]
                else:
                    main_species_key = max(
                        species_groups.items(),
                        key=lambda kv: kv[1].get('total_count', 0)
                    )[0]

                for sp_name, sp_data in species_groups.items():
                    sp_name = sp_data.get('species', sp_name)
                    is_main = (sp_name == main_species_key)
                    sp_out = sp_data.get('total_output', 0)
                    sp_spec = sp_data.get('total_spec', 0)
                    sp_small = sp_data.get('total_small', 0)
                    if sp_spec == 0 and sp_small == 0 and sp_out > 0:
                        sp_spec, sp_small = self._get_timber_split(sp_out, sp_name)
                    rows.append({
                        'town': b.get('乡(分场)', '') or b.get('乡/分场', ''),
                        'village': b.get('村(站)', '') or b.get('村/站', ''),
                        'linban': str(b.get('林班', '')),
                        'subcomp': str(b.get('小班号', '')),
                        'area': float(b.get('小班面积(公顷)', 0)) if is_main else 0,
                        'species': sp_name,
                        'origin': b.get('起源', b.get('origin', '人工')),
                        'age': str(b.get('林龄', '')),
                        'ybd': float(b.get('郁闭度', 0)),
                        'avg_d': sp_data.get('avg_d', 0),
                        'avg_h': sp_data.get('avg_h', 0),
                        'gxdj': u.get('更新等级', '良'),
                        'vol_ha': sp_data.get('vol_ha', 0),
                        'vol_total': sp_data.get('total_accumulation', 0),
                        'trees_total': sp_data.get('total_trees', 0),
                        'out_total': sp_out,
                        'up_mode': u.get('更新方式', '植苗') if is_main else '',
                        'up_species': u.get('更新树种', '') if is_main else '',
                        'up_time': u.get('更新时间', '') if is_main else '',
                        'linzhong': b.get('林种', b.get('linzhong', '一般用材林')) if is_main else '',
                    })
            else:
                # 没有 species_groups 时与汇总表一致：按检尺结果估算平均胸径/树高
                if results:
                    valid = [r for r in results if r.get('avg_d', 0) > 0]
                    if valid:
                        avg_d = sum(r.get('avg_d', 0) for r in valid) / len(valid)
                        avg_h = sum(r.get('avg_h', 0) for r in valid) / len(valid)
                    else:
                        avg_d = avg_h = 0
                else:
                    avg_d = avg_h = 0

                area = float(b.get('小班面积(公顷)', 0))
                total_count = sum(int(r.get('count_used', 0)) + int(r.get('count_half', 0)) + int(r.get('count_fuel', 0)) for r in results)
                total_trees = round(total_count * (10000.0 / float(b.get('plot_area', 600))) * float(b.get('小班面积(公顷)', 1.0)))

                rows.append({
                    'town': b.get('乡(分场)', '') or b.get('乡/分场', ''),
                    'village': b.get('村(站)', '') or b.get('村/站', ''),
                    'linban': str(b.get('林班', '')),
                    'subcomp': str(b.get('小班号', '')),
                    'area': area,
                    'species': b.get('优势树种', ''),
                    'origin': b.get('起源', b.get('origin', '人工')),
                    'age': str(b.get('林龄', '')),
                    'ybd': float(b.get('郁闭度', 0)),
                    'avg_d': avg_d,
                    'avg_h': avg_h,
                    'gxdj': u.get('更新等级', '良'),
                    'vol_ha': (s.get('total_accumulation', 0) / area) if area > 0 else 0,
                    'vol_total': s.get('total_accumulation', 0),
                    'trees_total': total_trees,
                    'out_total': s.get('total_output', 0),
                    'up_mode': u.get('更新方式', '植苗'),
                    'up_species': u.get('更新树种', ''),
                    'up_time': u.get('更新时间', ''),
                    'linzhong': b.get('林种', b.get('linzhong', '一般用材林')),
                })
        return rows

    def generate_excel_cutover_species_table(self, subcomp_list):
        """生成《皆伐树种表》（皆伐伐区调查设计汇总表）.xlsx，版式按用户提供的模板"""
        filename = "皆伐树种表.xlsx"
        file_path = os.path.join(self.output_dir, filename)

        rows = self._cutover_species_rows(subcomp_list)

        def sort_key(row):
            text = str(row['subcomp']).strip()
            try:
                num = (0, float(text), text)
            except ValueError:
                num = (1, 0.0, text)
            return (row['town'], row['village'], row['linban'], num)

        rows.sort(key=sort_key)

        wb = Workbook()
        ws = wb.active
        ws.title = "皆伐伐区调查设计汇总表"

        thin = Side(style='thin', color='FF000000')
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        f_title = Font(name='宋体', size=12)
        f_body = Font(name='宋体', size=11)
        # 采伐类型等由使用者手填的列，模板中表头为红色
        f_red = Font(name='宋体', size=11, color='FFFF0000')
        c_center = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c_nowrap = Alignment(horizontal='center', vertical='center')

        # 列宽与模板一致
        widths = {
            'A': 8.75, 'B': 7.38, 'C': 4.88, 'D': 8.0, 'E': 15.88, 'F': 7.38, 'G': 6.88,
            'H': 4.25, 'I': 4.75, 'J': 4.88, 'K': 4.88, 'L': 5.63, 'M': 6.63, 'N': 6.63,
            'O': 6.13, 'P': 6.63, 'Q': 4.75, 'R': 5.13, 'S': 7.75, 'T': 8.13, 'U': 11.0,
            'V': 5.13, 'W': 5.13, 'X': 8.13, 'Y': 7.75, 'Z': 9.0, 'AA': 9.0, 'AB': 9.0,
            'AC': 9.0, 'AD': 9.0, 'AE': 9.0,
        }
        for col, width in widths.items():
            ws.column_dimensions[col].width = width

        # 标题
        ws.merge_cells('A1:U1')
        ws['A1'] = "皆伐伐区调查设计汇总表"
        ws['A1'].font = f_title
        ws['A1'].alignment = c_nowrap
        ws.row_dimensions[1].height = 18

        # 县（林场）与单位
        ws.merge_cells('A2:B2')
        ws['A2'] = "县（林场）："
        ws['A2'].font = f_body
        ws.merge_cells('C2:D2')
        basic0 = subcomp_list[0]['data']['basic_info'] if subcomp_list else {}
        ws['C2'] = basic0.get('县(林场)', basic0.get('县/林场', ''))
        ws['C2'].font = f_body
        ws['C2'].alignment = c_nowrap
        ws.merge_cells('Q2:U2')
        ws['Q2'] = "单位：公顷、立方米、株"
        ws['Q2'].font = f_body
        ws['Q2'].alignment = c_nowrap
        ws.row_dimensions[2].height = 18

        # 两行表头
        header_top = {
            'A3': '乡\n（分\n场）', 'B3': '村\n（林\n站）', 'C3': '林\n班', 'D3': '小\n班',
            'E3': '林\n种', 'F3': '树\n种', 'G3': '起\n源', 'H3': '林\n龄', 'I3': '郁\n闭\n度',
            'J3': '平均', 'L3': '天\n然\n更\n新\n等\n级', 'M3': '公\n顷\n蓄\n积',
            'N3': '采伐', 'R3': '迹地更新', 'V3': '采伐类型', 'W3': '采伐方式',
            'X3': '森林类别', 'Y3': '龄组', 'Z3': '小地名', 'AA3': '东至', 'AB3': '南至',
            'AC3': '西至', 'AD3': '北至', 'AE3': '备注',
        }
        header_sub = {
            'J4': '直\n径', 'K4': '树\n高', 'N4': '面\n积', 'O4': '蓄\n积', 'P4': '株\n数',
            'Q4': '出\n材', 'R4': '方\n式', 'S4': '树\n种', 'T4': '株数', 'U4': '时\n间',
        }
        header_merges = [
            'A3:A4', 'B3:B4', 'C3:C4', 'D3:D4', 'E3:E4', 'F3:F4', 'G3:G4', 'H3:H4', 'I3:I4',
            'J3:K3', 'L3:L4', 'M3:M4', 'N3:Q3', 'R3:U3', 'V3:V4', 'W3:W4', 'X3:X4', 'Y3:Y4',
            'Z3:Z4', 'AA3:AA4', 'AB3:AB4', 'AC3:AC4', 'AD3:AD4', 'AE3:AE4',
        ]
        for rng in header_merges:
            ws.merge_cells(rng)
        # 模板中「采伐类型…备注」这几列表头为红色
        red_headers = {'V3', 'W3', 'X3', 'Y3', 'Z3', 'AA3', 'AB3', 'AC3', 'AD3', 'AE3'}
        for addr, text in list(header_top.items()) + list(header_sub.items()):
            ws[addr] = text
            ws[addr].font = f_red if addr in red_headers else f_body
            ws[addr].alignment = c_center
        ws.row_dimensions[3].height = 15
        ws.row_dimensions[4].height = 75

        def rnd(value, digits):
            try:
                number = float(value or 0)
            except (TypeError, ValueError):
                return None
            return round(number, digits)

        def write_data_row(row_index, row):
            values = [
                row['town'], row['village'], row['linban'], row['subcomp'],
                row['linzhong'] or None, row['species'], row['origin'], row['age'],
                rnd(row['ybd'], 1), rnd(row['avg_d'], 1), rnd(row['avg_h'], 1),
                row['gxdj'], rnd(row['vol_ha'], 1),
                rnd(row['area'], 1) or None,
                rnd(row['vol_total'], 0), rnd(row['trees_total'], 0),
                rnd(row['out_total'], 0) or None,
                # 迹地更新株数与采伐株数一致
                row['up_mode'] or None, row['up_species'] or None,
                rnd(row['trees_total'], 0), row['up_time'] or None,
            ] + list(self._CUTOVER_DEFAULT_COLUMNS) + [None]
            for col_index, value in enumerate(values, start=1):
                cell = ws.cell(row=row_index, column=col_index, value=value)
                cell.font = f_body
                cell.alignment = c_center
                letter = get_column_letter(col_index)
                if letter in ('I', 'J', 'K', 'M', 'N'):
                    cell.number_format = '0.0'
                elif letter in ('O', 'P', 'Q', 'T'):
                    cell.number_format = '0'
            ws.row_dimensions[row_index].height = 20

        row_index = 5
        grouped = []
        for town, group in groupby(rows, key=lambda r: r['town']):
            grouped.append((town, list(group)))

        for town, group in grouped:
            for row in group:
                write_data_row(row_index, row)
                row_index += 1

            # 乡合计行（模板中的“乡名 + 合计”行）
            totals = {
                'area': sum(float(r['area'] or 0) for r in group),
                'vol_total': sum(float(r['vol_total'] or 0) for r in group),
                'trees_total': sum(float(r['trees_total'] or 0) for r in group),
                'out_total': sum(float(r['out_total'] or 0) for r in group),
            }
            total_values = {1: town, 2: "合计", 14: rnd(totals['area'], 1),
                            15: rnd(totals['vol_total'], 0), 16: rnd(totals['trees_total'], 0),
                            17: rnd(totals['out_total'], 0)}
            for col_index, value in total_values.items():
                cell = ws.cell(row=row_index, column=col_index, value=value)
                cell.font = f_body
                cell.alignment = c_center
                if col_index == 14:
                    cell.number_format = '0.0'
                elif col_index in (15, 16, 17):
                    cell.number_format = '0'
            ws.row_dimensions[row_index].height = 20
            row_index += 1

        last_row = row_index - 1

        # 整表加细边框
        for r in range(3, last_row + 1):
            for c in range(1, 32):
                ws.cell(row=r, column=c).border = border

        # 页面设置：A3 横向、按宽度缩放到一页
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.paperSize = 8  # A3
        ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.print_area = f"A1:AE{last_row}"

        wb.save(file_path)
        return file_path

    def generate_excel_summary(self, data, results, summary):
        """生成 Excel 汇总备份"""
        filename = f"汇总_{data['basic_info'].get('林班', '0')}_{data['basic_info'].get('小班号', '0')}.xlsx"
        file_path = os.path.join(self.output_dir, filename)
        with pd.ExcelWriter(file_path, engine='xlsxwriter') as writer:
            pd.DataFrame([data['basic_info']]).to_excel(writer, sheet_name="基本信息", index=False)
            pd.DataFrame(results).to_excel(writer, sheet_name="检尺明细", index=False)
            pd.DataFrame([summary]).to_excel(writer, sheet_name="汇总", index=False)
        return file_path



