# -*- coding: utf-8 -*-
"""只读的数据质量检查。"""

from dataclasses import dataclass
import math


@dataclass
class QualityIssue:
    severity: str
    subcomp_id: str
    subcomp_label: str
    field: str
    row_number: str
    message: str
    suggestion: str


class DataQualityChecker:
    """检查录入数据并返回问题，不修改输入。"""

    COMMON_SPECIES = {"杉木", "松木", "桉树", "软阔", "马尾松", "桉树类"}

    @staticmethod
    def _number(value):
        try:
            number = float(value)
            return number if math.isfinite(number) else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _first(mapping, *keys):
        return next((mapping.get(key) for key in keys if mapping.get(key) not in (None, "")), None)

    def check(self, items):
        issues = []
        seen = set()
        for index, item in enumerate(items or [], 1):
            basic = item.get("basic_info") or {}
            sub_id = str(item.get("id", index))
            stand = str(self._first(basic, "小班号", "小班", "XIAOBAN", "XBH") or "").strip()
            label = f"林班{self._first(basic, '林班') or '—'} / 小班{stand or '—'}"

            def add(severity, field, message, suggestion, row="—"):
                issues.append(QualityIssue(severity, sub_id, label, field, str(row), message, suggestion))

            if not stand:
                add("错误", "小班号", "小班号为空，无法准确识别该小班。", "补全小班号后再导入或计算。")
            else:
                key = tuple(str(basic.get(k, "")).strip() for k in ("县(林场)", "乡(分场)", "林班")) + (stand,)
                if key in seen:
                    add("错误", "小班标识", "发现重复的小班标识。", "核对林班和小班号，合并或修正重复记录。")
                seen.add(key)

            area = self._number(self._first(basic, "小班面积(公顷)", "小班面积", "面积"))
            if area is None or not 0 < area <= 1000:
                add("错误", "小班面积", "面积必须是大于 0 且不超过 1000 公顷的数字。", "检查面积数值及单位。")

            for field in ("县(林场)", "乡(分场)", "村(站)"):
                if not str(basic.get(field, "")).strip():
                    add("提醒", field, "该定位信息为空。", "如有对应信息，建议补充。")

            survey = item.get("survey_data") or []
            if not survey:
                add("提醒", "检尺数据", "当前小班没有检尺记录。", "确认该小班是否需要检尺数据。")
            for row, record in enumerate(survey, 1):
                diameter = self._number(self._first(record, "径阶(cm)", "径阶", "diameter_class", "JJ"))
                if diameter is None or not 0 < diameter < 100:
                    add("错误", "径阶", "径阶必须是大于 0 且小于 100 的数字。", "检查径阶值和单位。", row)
                counts = [self._first(record, keys) for keys in (("用材株数", "count_used"), ("半用材株数", "count_half"), ("薪材株数", "count_fuel"))]
                parsed_counts = []
                for field, value in zip(("用材株数", "半用材株数", "薪材株数"), counts):
                    if value in (None, ""):
                        parsed_counts.append(0)
                        continue
                    number = self._number(value)
                    if number is None or number < 0 or not number.is_integer():
                        add("错误", field, "株数必须是非负整数。", "修正该行株数后重新检查。", row)
                    else:
                        parsed_counts.append(int(number))
                if parsed_counts and sum(parsed_counts) == 0:
                    add("提醒", "株数", "该径阶的株数为零。", "确认该行是否应保留。", row)
                species = str(self._first(record, "检尺树种", "species") or basic.get("优势树种", "")).strip()
                if species and species not in self.COMMON_SPECIES:
                    add("提醒", "检尺树种", f"树种“{species}”不在常用树种列表中。", "确认树种名称是否正确。", row)
                for sample_index, sample in enumerate(record.get("samples") or [], 1):
                    if not isinstance(sample, (list, tuple)) or len(sample) < 2:
                        add("错误", "实测样木", "实测样木数据格式不完整。", "补齐胸径和树高。", f"{row}.{sample_index}")
                        continue
                    dbh, height = self._number(sample[0]), self._number(sample[1])
                    if dbh is None or not 0 < dbh < 200:
                        add("错误", "实测胸径", "实测胸径必须是大于 0 且小于 200 的数字。", "检查胸径值及单位。", f"{row}.{sample_index}")
                    if height is None or not 0 < height <= 100:
                        add("错误", "实测树高", "实测树高必须是大于 0 且不超过 100 米的数字。", "检查树高值及单位。", f"{row}.{sample_index}")
        return issues
