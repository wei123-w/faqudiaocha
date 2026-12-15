# -*- coding: utf-8 -*-
"""系统内置知识库检索；内容来自当前程序实现与随包说明。"""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class KnowledgeDocument:
    title: str
    source: str
    content: str
    keywords: tuple = ()

    @property
    def citation(self):
        return f"{self.source} — {self.title}"


_DOCUMENTS = (
    KnowledgeDocument(
        "调查工作流程", "src/ui/pages/operation_steps.py — STEPS",
        "系统建议流程：选择调查模板；录入小班基础信息、标准地检尺数据和迹地更新信息；执行计算；查看图表分析；导出标准报表。数据录入页可以先进行数据质检，再计算。",
        ("操作流程", "工作流程", "调查步骤", "怎么开始", "数据录入", "计算", "报表"),
    ),
    KnowledgeDocument(
        "小班基础信息字段", "src/ui/pages/subcomp_card.py — inputs_basic",
        "小班基础信息字段包括县（林场）、乡（分场）、村（站）、林班、小班号、小班面积（公顷）、林权证号、优势树种、林种、起源、林龄、郁闭度、平均冠幅、散生木株数、散生木蓄积、采伐类型和采伐次数。标准地面积（平方米）单独录入。",
        ("基础信息", "小班字段", "林班", "小班号", "小班面积", "郁闭度", "优势树种", "标准地面积"),
    ),
    KnowledgeDocument(
        "检尺数据字段", "src/ui/pages/subcomp_card.py — _build_survey_tab",
        "检尺表包含标准地号、检尺树种、径阶（厘米）、检尺类型、用材株数、半用材株数、薪材株数，以及最多三组实测胸径和树高。更新信息包含更新等级、更新方式、更新树种和更新时间。",
        ("检尺", "标准地", "径阶", "株数", "胸径", "树高", "更新信息", "更新等级"),
    ),
    KnowledgeDocument(
        "批量导入与字段映射", "src/core/batch_importer.py — BatchImporter",
        "批量导入首版支持 .xlsx 和 .csv。工作簿可分别映射基础信息、检尺数据和更新信息工作表；CSV 按平面表处理。字段可自动建议匹配，也可手动选择。基础信息按林班和小班号关联检尺行；错误行不会静默导入。确认后追加新小班；重复小班需选择跳过或取消。旧的单文件 Excel 和 DBF 导入入口仍保留。",
        ("批量导入", "字段映射", "Excel", "CSV", "工作表", "重复小班", "追加", "DBF"),
    ),
    KnowledgeDocument(
        "数据质量检查规则", "src/core/data_quality.py — DataQualityChecker",
        "数据质检是只读检查，不会改写录入内容，也不会阻止原有计算流程。当前检查项包括小班号缺失或重复、面积数值范围、径阶范围、株数非负整数、实测胸径和树高合理性；没有检尺记录、株数为零、定位字段为空或树种不在常用列表时会给出提醒。",
        ("数据质检", "数据质量", "错误", "提醒", "面积", "重复", "株数", "合理性"),
    ),
    KnowledgeDocument(
        "单株材积公式", "src/core/calculator.py — calculate_single_volume",
        "通用材积公式按程序配置计算：V = a × D^b × H^c，其中 D 使用实测平均胸径，H 使用实测平均树高，a、b、c 来自当前树种公式配置。桉树专项中的尾叶桉和巨桉有单独公式分支。公式参数可在系统设置中维护；具体当前参数应读取程序当前配置，不能仅凭说明推断。",
        ("材积", "单株", "公式", "a", "b", "c", "胸径", "树高", "尾叶桉", "巨桉"),
    ),
    KnowledgeDocument(
        "径阶出材率和规格材率", "src/core/calculator.py — get_output_rate / get_spec_rate",
        "总出材率和规格材率从树种公式参数中按径阶查表；查询径阶会先四舍五入到最近的偶数，未配置时使用该树种 default 参数。两项比例都以径阶蓄积量为基数，小材率等于总出材率减规格材率。当前值以系统设置和公式配置文件为准。",
        ("出材率", "规格材率", "径阶", "四舍五入", "默认参数", "公式参数"),
    ),
    KnowledgeDocument(
        "检尺数量与出材计算口径", "src/core/calculator.py — calculate_batch",
        "检尺行蓄积按单株材积乘以用材、半用材和薪材株数之和。出材计算基数为用材树与半用材树蓄积之和，半用材不再折半，薪材只计入蓄积；总出材量、规格材量分别按该基数乘对应的径阶比例计算，小材量为总出材量减规格材量。",
        ("用材株数", "半用材", "薪材", "蓄积", "出材量", "规格材", "小材", "计算口径"),
    ),
    KnowledgeDocument(
        "汇总指标含义", "src/core/calculator.py — calculate_batch summary",
        "vol_per_ha 为每公顷蓄积量；total_accumulation 为每公顷蓄积量乘小班面积；total_output 为按样地面积和小班面积换算后的总出材量；total_output_rate 为 total_output 除以 total_accumulation，程序内部保存为比例，结果界面显示百分数。数值以系统最近一次计算结果为准。",
        ("每公顷蓄积", "总蓄积", "总出材", "出材率", "汇总指标", "单位", "比例"),
    ),
    KnowledgeDocument(
        "模板工作表", "src/templates/*调查模板.xlsx — 工作表结构",
        "随包调查模板包含小班基础信息、标准地检尺数据和迹地更新信息等工作表。不同树种模板的字段可能略有差异；批量导入时应以预览中的实际表头和字段映射为准。系统还支持用户自行选择调查模板文件夹。",
        ("模板", "工作表", "杉木", "松木", "桉树", "软阔", "调查模板"),
    ),
    KnowledgeDocument(
        "报表导出", "src/ui/pages/operation_steps.py — 第 5 步",
        "完成计算后可进入报表导出模块选择报表类型并生成成果文件。系统操作指引中列出的报表包括伐区调查及林木检尺登记簿、伐区调查设计汇总表、按树种统计汇总表和每公顷蓄积量统计表。具体格式和可选类型以报表导出页当前选项为准。",
        ("报表", "导出", "登记簿", "设计汇总", "树种统计", "每公顷蓄积量"),
    ),
    KnowledgeDocument(
        "AI 助手数据边界", "src/ui/components/ai_assistant_widget.py — _send_text",
        "本地知识检索和数据质检不需要联网。云端 AI 仅在启用服务后用于本地无法回答的问题；解释计算结果需用户确认后才发送汇总指标。AI 回答只作说明，不能替代系统计算，也不会自动修改表单、公式或业务文件。",
        ("AI", "隐私", "发送", "联网", "计算结果", "数据安全", "密钥"),
    ),
)


class KnowledgeBase:
    """轻量中文关键词/二元词检索，无需额外依赖。"""

    def __init__(self, documents=None):
        self.documents = tuple(documents or _DOCUMENTS)

    @staticmethod
    def _tokens(text):
        text = str(text or "").lower()
        tokens = set(re.findall(r"[a-z0-9_]+", text))
        chinese = "".join(re.findall(r"[\u4e00-\u9fff]", text))
        tokens.update(chinese[i:i + 2] for i in range(max(0, len(chinese) - 1)))
        tokens.update(chinese[i:i + 3] for i in range(max(0, len(chinese) - 2)))
        return tokens

    def search(self, query, limit=4, formulas=None):
        query_text = str(query or "").strip().lower()
        query_tokens = self._tokens(query_text)
        if not query_tokens:
            return []
        hits = []
        documents = list(self.documents)
        species_aliases = {"尾叶桉": "桉树", "巨桉": "桉树", "其他桉树": "桉树", "其他软阔": "软阔", "杂木": "软阔", "软阔类": "软阔"}
        selected_species = next((base for name, base in species_aliases.items() if name in query_text), None)
        if not selected_species:
            selected_species = next((name for name in formulas or {} if name.lower() in query_text), None)
        if formulas and selected_species:
            for species, formula in formulas.items():
                if species != selected_species:
                    continue
                if not isinstance(formula, dict):
                    continue
                rates = formula.get("output_rates", {})
                spec_rates = formula.get("spec_rates", {})
                details = [f"当前配置：树种={species}，公式类型={formula.get('type', '未标注')}。"]
                if all(key in formula for key in ("a", "b", "c")):
                    details.append(f"材积系数：a={formula['a']}，b={formula['b']}，c={formula['c']}；按 V=a×D^b×H^c 计算。")
                if rates:
                    details.append("出材率配置（百分数）：" + "，".join(f"{key}={value}" for key, value in rates.items()) + "。")
                if spec_rates:
                    details.append("规格材率配置（百分数）：" + "，".join(f"{key}={value}" for key, value in spec_rates.items()) + "。")
                documents.append(KnowledgeDocument(
                    f"当前{species}公式参数", "config/formulas.json — " + species,
                    "".join(details), (species, "公式参数", "出材率", "规格材率", "系数"),
                ))
        for document in documents:
            content_tokens = self._tokens(document.title + " " + document.content + " " + " ".join(document.keywords))
            overlap = query_tokens & content_tokens
            keyword_hits = sum(1 for keyword in document.keywords if keyword.lower() in query_text)
            phrase_hits = int(any(keyword.lower() in query_text for keyword in document.keywords))
            score = len(overlap) + keyword_hits * 5 + phrase_hits * 3
            if document.title.lower() in query_text:
                score += 8
            if score:
                hits.append((score, document))
        hits.sort(key=lambda item: (-item[0], item[1].title))
        if not hits:
            return []
        best = hits[0][0]
        return [document for score, document in hits if score >= max(3, best * 0.42)][:max(1, limit)]

    @staticmethod
    def format_local_answer(documents, limit_chars=2000):
        sections = []
        remaining = limit_chars
        for index, document in enumerate(documents, 1):
            body = document.content.strip()
            block = f"{index}. {document.title}\n{body}\n依据：{document.citation}"
            if len(block) > remaining:
                block = block[:max(0, remaining - 1)].rstrip() + "…"
            if not block:
                break
            sections.append(block)
            remaining -= len(block)
            if remaining <= 0:
                break
        if not sections:
            return "没有检索到匹配的系统资料。"
        return "知识库检索到以下资料：\n\n" + "\n\n".join(sections) + "\n\n以上内容来自当前系统说明和实现；如需解释当前参数，请以系统设置中的实际值为准。"
