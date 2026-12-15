# -*- coding: utf-8 -*-
"""多表格批量导入解析服务。"""

from dataclasses import dataclass, field
from pathlib import Path
import re

import pandas as pd


@dataclass
class SourceTable:
    path: str
    sheet_name: str
    headers: list
    rows: list


@dataclass
class ImportIssue:
    path: str
    sheet_name: str
    row_number: str
    severity: str
    field: str
    message: str


@dataclass
class ImportPreview:
    items: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    sources: list = field(default_factory=list)


FIELDS = {
    "basic": ["县(林场)", "乡(分场)", "村(站)", "林班", "小班号", "小班面积(公顷)", "林权证号", "优势树种", "林种", "起源", "林龄", "郁闭度", "平均冠幅", "采伐类型", "采伐次数", "散生木株数", "散生木蓄积", "plot_area"],
    "survey": ["林班", "小班号", "标准地号", "plot_area", "检尺树种", "径阶(cm)", "检尺类型", "用材株数", "半用材株数", "薪材株数", "株数", "胸径1", "树高1", "胸径2", "树高2", "胸径3", "树高3"],
    "update": ["林班", "小班号", "更新等级", "更新方式", "更新树种", "更新时间"],
}
ALIASES = {
    "县(林场)": ["县", "林场", "县林场"], "乡(分场)": ["乡", "分场", "乡分场"], "村(站)": ["村", "站", "村站"],
    "林班": ["林班号", "LB"], "小班号": ["小班", "小班编号", "小班号", "XBH"],
    "小班面积(公顷)": ["小班面积", "面积", "面积公顷", "小班面积公顷"], "林权证号": ["林权证", "产权证号"], "优势树种": ["树种", "主要树种"],
    "plot_area": ["标准地面积", "标准地面积平方米", "样地面积"], "树高1": ["树高", "树高m"],
    "标准地号": ["样地号", "标准地", "BZDH"], "检尺树种": ["树种", "树种名称"], "径阶(cm)": ["径阶", "胸径阶", "径阶cm", "JJ"],
    "检尺类型": ["材种", "类型", "检尺类型用材半用材薪材"], "用材株数": ["用材", "用材株数"], "半用材株数": ["半用材", "半用材株数"], "薪材株数": ["薪材", "薪材株数"], "株数": ["数量", "株数"],
    "采伐方式": ["采伐类型"], "更新时间": ["更新日期", "日期"],
}


def _norm(value):
    return re.sub(r"[\s（）()\[\]【】_\-./㎡平方米公顷cmCM亩]", "", str(value)).lower()


class BatchImporter:
    def inspect(self, paths):
        sources, issues = [], []
        for path in paths:
            try:
                suffix = Path(path).suffix.lower()
                if suffix == ".csv":
                    try:
                        frame = pd.read_csv(path, encoding="utf-8-sig", dtype=object)
                    except UnicodeDecodeError:
                        frame = pd.read_csv(path, encoding="gbk", dtype=object)
                    sources.append(SourceTable(path, Path(path).name, list(frame.columns), frame.where(pd.notna(frame), None).to_dict("records")))
                elif suffix == ".xlsx":
                    book = pd.ExcelFile(path)
                    for sheet in book.sheet_names:
                        frame = pd.read_excel(path, sheet_name=sheet, dtype=object)
                        if len(frame.columns):
                            sources.append(SourceTable(path, sheet, list(frame.columns), frame.where(pd.notna(frame), None).to_dict("records")))
                else:
                    issues.append(ImportIssue(path, "", "—", "错误", "文件", "仅支持 .xlsx 和 .csv 文件。"))
            except Exception as exc:
                issues.append(ImportIssue(path, "", "—", "错误", "文件", f"读取失败：{exc}"))
        return sources, issues

    def suggest_mapping(self, headers, target_fields):
        by_norm = {_norm(h): h for h in headers}
        result = {}
        for target in target_fields:
            candidates = [target] + ALIASES.get(target, [])
            match = next((by_norm[_norm(candidate)] for candidate in candidates if _norm(candidate) in by_norm), None)
            result[target] = match
        return result

    def build_preview(self, sources, selections):
        """selections: {source: {role: {target: source_header}}}; csv 可直接作为 flat 源。"""
        preview = ImportPreview(sources=list(sources))
        grouped = {}
        basic_keys = set()
        ordered_sources = sorted(sources, key=lambda source: (
            0 if (selections.get(id(source), {}).get("flat") is not None or source.sheet_name.lower().endswith(".csv"))
            else 1 if "basic" in selections.get(id(source), {})
            else 2 if "survey" in selections.get(id(source), {}) else 3
        ))
        for source in ordered_sources:
            selection = selections.get(id(source), {})
            roles = selection if isinstance(selection, dict) else {}
            if source.sheet_name.lower().endswith(".csv") or "flat" in roles:
                role = "flat"
            else:
                role = next((r for r in ("basic", "survey", "update") if r in roles), None)
            if not role:
                continue
            for row_index, row in enumerate(source.rows, 2):
                mapping = roles.get(role, {})
                values = {target: row.get(column) for target, column in mapping.items() if column and column in row}
                stand = values.get("小班号")
                forest = values.get("林班")
                if role == "basic":
                    key = (str(forest or "").strip(), str(stand or "").strip())
                    if not key[1]:
                        preview.issues.append(ImportIssue(source.path, source.sheet_name, str(row_index), "错误", "小班号", "小班号为空。")); continue
                    if key in basic_keys:
                        preview.issues.append(ImportIssue(source.path, source.sheet_name, str(row_index), "错误", "小班标识", "基础信息表中存在重复的林班和小班号。")); continue
                    basic_keys.add(key)
                    grouped.setdefault(key, {"id": len(grouped) + 1, "basic_info": {}, "survey_data": [], "update_info": {}})
                    grouped[key]["basic_info"].update(values)
                elif role == "flat":
                    key = (str(forest or "").strip(), str(stand or "").strip())
                    if not key[1]:
                        preview.issues.append(ImportIssue(source.path, source.sheet_name, str(row_index), "错误", "小班号", "小班号为空。")); continue
                    record = grouped.setdefault(key, {"id": len(grouped) + 1, "basic_info": {}, "survey_data": [], "update_info": {}})
                    record["basic_info"].update({k:v for k,v in values.items() if k in FIELDS["basic"]})
                    record["update_info"].update({k:v for k,v in values.items() if k in FIELDS["update"]})
                    self._append_survey(record, values, source, row_index, preview.issues)
                elif role == "survey":
                    key = (str(forest or "").strip(), str(stand or "").strip())
                    if not key[1] and len(grouped) == 1:
                        key = next(iter(grouped))
                    if not key[1] or key not in grouped:
                        preview.issues.append(ImportIssue(source.path, source.sheet_name, str(row_index), "错误", "小班关联", "检尺行无法关联到基础信息中的小班；多小班文件需映射林班和小班号。")); continue
                    self._append_survey(grouped[key], values, source, row_index, preview.issues)
                elif role == "update":
                    key = (str(forest or "").strip(), str(stand or "").strip())
                    if not key[1] and len(grouped) == 1:
                        key = next(iter(grouped))
                    if key in grouped:
                        grouped[key]["update_info"].update(values)
        preview.items = list(grouped.values())
        return preview

    @staticmethod
    def _append_survey(item, values, source, row_index, issues):
        diameter = values.get("径阶(cm)")
        if diameter in (None, ""):
            return
        try:
            if values.get("plot_area") not in (None, ""):
                item["basic_info"]["plot_area"] = float(values["plot_area"])
            dtype = str(values.get("检尺类型") or "").strip()
            counts = {"用材株数": values.get("用材株数", 0) or 0, "半用材株数": values.get("半用材株数", 0) or 0, "薪材株数": values.get("薪材株数", 0) or 0}
            count = values.get("株数")
            if count not in (None, ""):
                target = "半用材株数" if "半用" in dtype else "薪材株数" if "薪" in dtype else "用材株数"
                counts[target] = count
            dbh = float(diameter)
            if not 0 < dbh < 100:
                raise ValueError("径阶须大于 0 且小于 100")
            parsed_counts = {}
            for key, value in counts.items():
                number = float(value)
                if number < 0 or not number.is_integer():
                    raise ValueError(f"{key}须为非负整数")
                parsed_counts[key] = int(number)
            counts = parsed_counts
            samples = []
            for n in range(1, 4):
                d, h = values.get(f"胸径{n}"), values.get(f"树高{n}")
                if d not in (None, "") and h not in (None, ""):
                    sample_dbh, height = float(d), float(h)
                    if not 0 < sample_dbh < 200 or not 0 < height <= 100:
                        raise ValueError("实测胸径或树高超出合理范围")
                    samples.append((sample_dbh, height))
            if not samples and values.get("树高1") not in (None, ""):
                height = float(values["树高1"])
                if not 0 < height <= 100:
                    raise ValueError("树高须大于 0 且不超过 100 米")
                samples.append((dbh, height))
            species = str(values.get("检尺树种") or item["basic_info"].get("优势树种") or "")
            item["survey_data"].append({"标准地号": int(float(values.get("标准地号") or 1)), "检尺树种": species, "径阶(cm)": dbh, "检尺类型": dtype or "采伐", **counts, "species": species, "diameter_class": dbh, "count_used": counts["用材株数"], "count_half": counts["半用材株数"], "count_fuel": counts["薪材株数"], "samples": samples})
        except (ValueError, TypeError) as exc:
            issues.append(ImportIssue(source.path, source.sheet_name, str(row_index), "错误", "检尺数据", f"该行数值无法转换：{exc}"))
