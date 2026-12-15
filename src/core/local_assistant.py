# -*- coding: utf-8 -*-
"""无需网络的林业系统助手能力。"""

from src.core.data_quality import DataQualityChecker


class LocalAssistant:
    """处理可确定的系统帮助、页面导航和计算汇总说明。"""

    PAGE_MAP = {
        "首页": ("首页", 0), "主页": ("首页", 0),
        "地图": ("地图查看", 1), "地图查看": ("地图查看", 1), "小班地图": ("地图查看", 1),
        "模板": ("模板库", 2), "模板库": ("模板库", 2),
        "数据录入": ("数据录入", 3), "录入": ("数据录入", 3),
        "计算结果": ("计算结果", 4), "计算": ("计算结果", 4),
        "图表": ("图表分析", 5), "图表分析": ("图表分析", 5),
        "历史": ("历史记录", 6), "历史记录": ("历史记录", 6),
        "调查项目": ("调查项目", 7), "项目管理": ("调查项目", 7), "项目档案": ("调查项目", 7), "项目": ("调查项目", 7),
        "报表": ("报表导出", 8), "导出": ("报表导出", 8),
        "桉树": ("桉树专项", 9), "桉树专项": ("桉树专项", 9),
        "操作指引": ("操作指引", 10), "指引": ("操作指引", 10),
        "林地树木计算": ("林地树木计算", 11), "树木计算": ("林地树木计算", 11), "木材计算": ("林地树木计算", 11),
        "系统设置": ("系统设置", 12), "设置": ("系统设置", 12),
    }

    def answer(self, text, items=None, summary=None):
        query = str(text or "").strip()
        normalized = query.replace(" ", "").replace("？", "?")

        target = self._navigation_target(normalized)
        if target:
            name, page = target
            return {"handled": True, "text": f"正在为你打开“{name}”。", "page": page}

        if any(word in normalized for word in ("质检", "检查数据", "数据检查", "数据质量", "检查小班", "检查录入", "检查一下", "数据有没有问题")):
            return {"handled": True, "text": self._quality_answer(items or []), "page": None}

        if any(word in normalized for word in ("计算结果", "计算指标", "蓄积", "出材率", "总出材", "结果说明", "解释结果")):
            return {"handled": True, "text": self._summary_answer(summary or {}), "page": None}

        if any(word in normalized for word in ("批量导入", "字段映射", "导入excel", "导入csv", "导入文件")):
            return {"handled": True, "text": self._import_help(), "page": None}

        if any(word in normalized for word in ("怎么开始", "使用步骤", "操作流程", "操作指引", "怎么用", "如何使用")):
            return {"handled": True, "text": self._workflow_help(), "page": None}

        if any(word in normalized for word in ("保存", "历史记录", "调查项目", "项目管理", "项目档案", "林地树木计算", "树木计算", "木材计算", "导出报表", "模板库", "桉树专项", "系统设置")):
            return {"handled": True, "text": self._module_help(normalized), "page": None}

        if any(word in normalized for word in ("你好", "您好", "在吗", "你是谁")):
            return {"handled": True, "text": "你好，我是本地林业助手。可以问我数据质检、计算指标、批量导入和系统操作，也可以说“打开数据录入”等指令。", "page": None}

        return {"handled": False, "text": "", "page": None}

    @classmethod
    def _navigation_target(cls, query):
        if not any(word in query for word in ("打开", "进入", "切换到", "去", "跳转")):
            return None
        for keyword, target in sorted(cls.PAGE_MAP.items(), key=lambda item: len(item[0]), reverse=True):
            if keyword in query:
                return target
        return None

    @staticmethod
    def _quality_answer(items):
        issues = DataQualityChecker().check(items)
        errors = [issue for issue in issues if issue.severity == "错误"]
        reminders = [issue for issue in issues if issue.severity == "提醒"]
        if not issues:
            if not items:
                return "当前没有已录入的小班数据可检查。进入“数据录入”后填写或导入数据，再回来检查。\n本地检查只读，不会修改录入内容。"
            return f"已离线检查 {len(items)} 个小班，没有发现当前规则覆盖的问题。\n这不代表所有业务内容都已核实；请继续核对原始调查记录。"
        lines = [f"已离线检查 {len(items)} 个小班：错误 {len(errors)} 项，提醒 {len(reminders)} 项。"]
        for issue in (errors + reminders)[:10]:
            lines.append(f"• {issue.subcomp_label}｜{issue.field}：{issue.message} 建议：{issue.suggestion}")
        if len(issues) > 10:
            lines.append(f"另有 {len(issues) - 10} 项未展开。打开“数据录入”页面的“数据质检”可查看完整报告。")
        lines.append("本地检查只读，不会改写当前数据，也不会把内容发送到网络。")
        return "\n".join(lines)

    @staticmethod
    def _summary_answer(summary):
        if not summary:
            return "当前还没有计算结果。请先在“数据录入”完成数据录入并执行计算，再回来查看指标说明。"
        if summary.get("forestry_calculation_type"):
            lines = [f"以下是“林地树木计算”最近一次{summary['forestry_calculation_type']}结果；我只解释已保存的数值，不会重新计算："]
            definitions = (
                ("tree_count", "样地株数", "株"), ("trees_per_mu", "每亩株数", "株/亩"),
                ("trees_per_ha", "每公顷株数", "株/公顷"), ("volume", "样地蓄积", "立方米"),
                ("volume_per_mu", "每亩蓄积", "立方米/亩"), ("volume_per_ha", "每公顷蓄积", "立方米/公顷"),
                ("basal_area", "样地断面积", "平方米"), ("basal_area_per_ha", "每公顷断面积", "平方米/公顷"),
                ("estimated_forest_count", "林地推算株数", "株"), ("estimated_forest_volume", "林地推算蓄积", "立方米"),
                ("space_m3", "车厢空间容积", "立方米"), ("solid_m3", "原木实积估算", "立方米"),
                ("net_tons", "过磅净重", "吨"), ("estimated_tons", "密度估算重量", "吨"),
            )
            for key, label, unit in definitions:
                if key in summary:
                    lines.append(f"• {label}：{summary[key]} {unit}。")
            if "estimated_tons" in summary:
                lines.append("重量为根据输入密度推算的估值；有地磅数据时请以过磅净重为准。")
            if "space_m3" in summary and "solid_m3" not in summary:
                lines.append("车厢空间容积是装载空间外廓值，不等于木材实积。")
            return "\n".join(lines)
        parts = ["以下为系统最近一次计算的汇总值，我只解释字段含义，不会重新计算："]
        definitions = (
            ("total_accumulation", "总蓄积量", "当前汇总范围内的蓄积量"),
            ("total_output", "总出材量", "按当前参数计算得到的出材量"),
            ("vol_per_ha", "每公顷蓄积量", "按每公顷口径展示的蓄积指标"),
        )
        for key, label, meaning in definitions:
            if key in summary:
                value = summary[key]
                parts.append(f"• {label}：{value}。{meaning}，单位以结果页标注为准。")
        if "total_output_rate" in summary:
            rate = float(summary["total_output_rate"])
            if abs(rate) <= 1:
                rate *= 100
            parts.append(f"• 出材率：{rate:.2f}%。该值来自现有计算结果。")
        parts.append("如果这之后修改过录入数据或计算参数，请重新计算后再使用这些结果。数值以系统计算结果及所用参数为准。")
        return "\n".join(parts)

    @staticmethod
    def _import_help():
        return (
            "批量导入可在“数据录入 → 批量导入”中使用：\n"
            "1. 选择一个或多个 .xlsx / .csv 文件。\n"
            "2. 为每张工作表选择基础信息、检尺数据、更新信息或平面表格。\n"
            "3. 检查自动匹配的字段；下拉框可手动调整，未识别字段可留空。\n"
            "4. 查看预览和错误。错误未处理前不能确认导入。\n"
            "5. 确认后将追加到现有录入卡片；重复小班可跳过或取消整批。\n"
            "旧的单文件 Excel / DBF 导入入口仍可照常使用。"
        )

    @staticmethod
    def _workflow_help():
        return (
            "建议流程：选择或检查模板 → 在“数据录入”填写或导入小班 → 点击“数据质检”核对问题 → 执行“一键精准计算” → 查看“计算结果”和“图表分析” → 在“报表导出”生成登记表。\n"
            "质检提示由本地规则生成；计算数值由系统计算模块生成。"
        )

    @staticmethod
    def _module_help(query):
        if "保存" in query:
            return "在“数据录入”页点击“保存数据”可保存当前录入；计算后也可从计算结果和历史记录继续查看。"
        if "历史" in query:
            return "“历史记录”可查找已保存的调查记录，并按页面提供的操作加载或管理记录。"
        if "项目" in query:
            return "“调查项目”可按年度、林场和调查任务建立档案，再关联历史批次查看待计算、待质检和已导出的进度。"
        if "树木" in query or "木材" in query:
            return "“林地树木计算”支持样地株数与蓄积、单株或批量材积，以及车辆空间方、原木实积和过磅净重。可导入 TXT、表格或 CSV 并在导入前核对字段。重量估算依赖用户填写的密度参数，过磅值优先。"
        if "导出" in query or "报表" in query:
            return "完成数据计算后进入“报表导出”，选择需要的报表类型和小班，再按页面提示生成文件。"
        if "模板" in query:
            return "进入“模板库”查看系统模板并按页面操作选择、导入或管理调查模板。"
        if "桉树" in query:
            return "进入“桉树专项”使用桉树专用的调查计算功能；具体录入项和计算口径以该页面及系统参数为准。"
        if "设置" in query:
            return "“系统设置”提供常规信息、计算参数、路径与数据、备份维护和 AI 助手设置。修改计算参数后请核对适用的业务口径。"
        return "我可以说明数据录入、模板、计算结果、图表、历史记录、报表导出和系统设置。你也可以直接说“打开图表分析”。"
