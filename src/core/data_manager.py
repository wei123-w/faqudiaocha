# -*- coding: utf-8 -*-
import pandas as pd
import os
import json
import hashlib
from datetime import datetime

class DataManager:
    def __init__(self, data_dir="data", templates_dir="src/templates", app_config=None):
        self.app_config = app_config
        if app_config is not None:
            data_dir = app_config.resolve_data_dir()
            templates_dir = app_config.package_templates_dir()
        self.data_dir = data_dir
        self.templates_dir = templates_dir
        self.ensure_dirs()

    def set_data_dir(self, data_dir):
        self.data_dir = data_dir
        self.ensure_dirs()

    def set_templates_dir(self, templates_dir):
        self.templates_dir = templates_dir
        self.ensure_dirs()

    def ensure_dirs(self):
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.templates_dir, exist_ok=True)

    def create_default_templates(self):
        template_fields = {
            "小班基础信息": ["县/林场", "乡/分场", "林班", "小班号", "小班面积(公顷)", "林权证号", "优势树种", "林种", "起源", "林龄", "郁闭度", "平均冠幅", "散生木株数", "散生木蓄积", "采伐类型", "采伐次数"],
            "标准地检尺数据": ["标准地号", "标准地面积(平方米)", "检尺树种", "径阶(cm)", "检尺类型(用材/半用材/薪材)", "株数", "树高(m)"],
            "迹地更新信息": ["更新等级", "更新方式", "更新树种", "更新时间"]
        }
        species_list = ["杉木", "松木", "桉树", "软阔"]
        for species in species_list:
            file_path = os.path.join(self.templates_dir, f"{species}调查模板.xlsx")
            if not os.path.exists(file_path):
                with pd.ExcelWriter(file_path, engine='xlsxwriter') as writer:
                    for sheet_name, columns in template_fields.items():
                        df = pd.DataFrame(columns=columns)
                        if sheet_name == "小班基础信息":
                            df.loc[0] = ["田林县", "八渡乡", "15", "138", 0.2, "1110020060", species, "一般用材林", "人工", 7, 0.7, "", "", "", "皆伐", 1]
                        elif sheet_name == "标准地检尺数据":
                            df.loc[0] = [1, 600, species, 10, "用材", 10, 9.5]
                        elif sheet_name == "迹地更新信息":
                            df.loc[0] = ["良", "人工", species, "2026.12.31"]
                        df.to_excel(writer, sheet_name=sheet_name, index=False)
                print(f"Created template: {file_path}")

    def load_data_from_excel(self, file_path):
        try:
            excel_file = pd.ExcelFile(file_path)
            basic_info = pd.read_excel(excel_file, "小班基础信息").to_dict("records")[0]
            survey_data = pd.read_excel(excel_file, "标准地检尺数据").to_dict("records")
            update_info = pd.read_excel(excel_file, "迹地更新信息").to_dict("records")[0]
            return {"basic_info": basic_info, "survey_data": survey_data, "update_info": update_info}
        except Exception as e:
            print(f"Error loading Excel data: {e}")
            return None

    def validate_data(self, data):
        errors = []
        basic = data.get("basic_info", {})
        survey = data.get("survey_data", [])
        try:
            area = float(basic.get("小班面积(公顷)", 0))
            if area <= 0 or area > 1000:
                errors.append(f"小班面积 ({area}) 超出合理范围 (0-1000)")
        except:
            errors.append("小班面积格式错误，请输入数字")
        for i, row in enumerate(survey):
            try:
                d_class = float(row.get("径阶(cm)", row.get("diameter_class", 0)))
                if not (0 < d_class < 100):
                    errors.append(f"第{i+1} 行径阶({d_class}) 超出合理范围 (0-100)")
                u = int(row.get("count_used", 0))
                h_count = int(row.get("count_half", 0))
                f = int(row.get("count_fuel", 0))
                if u < 0 or h_count < 0 or f < 0:
                    errors.append(f"第{i+1} 行株数不能为负数")
                samples = row.get("samples", [])
                if samples:
                    for idx, (s_d, s_h) in enumerate(samples):
                        if not (0 < s_h < 50):
                            errors.append(f"第{i+1} 行第 {idx+1} 组实测树高({s_h}) 超出合理范围 (0-50)")
                else:
                    h_val = float(row.get("height", row.get("树高(m)", 0)))
                    if h_val <= 0 or h_val >= 50:
                        errors.append(f"第{i+1} 行未填写有效树高或实测数据(范围 0-50)")
            except Exception as e:
                errors.append(f"第{i+1} 行数据格式错误: {e}")
        return errors

    def save_history(self, data, results, summary):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        basic = data["basic_info"]
        species = basic.get("优势树种", "未知")
        compartment = basic.get("林班", "0")
        sub_comp = basic.get("小班号", "0")
        filename = f"{species}_{compartment}_{sub_comp}_{timestamp}.json"
        file_path = os.path.join(self.data_dir, filename)
        history_item = {"filename": filename, "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "input_data": data, "results": results, "summary": summary}
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(history_item, f, indent=4, ensure_ascii=False)
        return file_path

    def _extract_basic_info(self, item):
        """从历史记录项中提取基础信息（兼容单小班 input_data 和多小班 all_subcomps_data）"""
        if "input_data" in item:
            return item["input_data"].get("basic_info", {})
        if "all_subcomps_data" in item and item["all_subcomps_data"]:
            return item["all_subcomps_data"][0].get("basic_info", {})
        return {}

    def get_history_list(self, search_query=""):
        files = [f for f in os.listdir(self.data_dir) if f.endswith(".json")]
        files.sort(key=lambda x: os.path.getmtime(os.path.join(self.data_dir, x)), reverse=True)
        history = []
        for f in files:
            try:
                file_path = os.path.join(self.data_dir, f)
                with open(file_path, "r", encoding="utf-8") as f_in:
                    item = json.load(f_in)
                    basic = self._extract_basic_info(item)
                    if search_query:
                        query = search_query.lower()
                        if query not in str(basic.get("优势树种", "")).lower() and query not in str(basic.get("小班号", "")).lower() and query not in str(basic.get("林班", "")).lower():
                            continue
                    history.append(item)
            except:
                continue
        return history

    def get_formula_config(self):
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "config", "formulas.json")
        os.makedirs(os.path.dirname(config_path), exist_ok=True)
        default_formulas = {
            "杉木": {"type": "binary", "a": 0.0000656219, "b": 1.76870926, "c": 1.07079311},
            "松木": {"type": "binary", "a": 0.0000714030, "b": 1.86701114, "c": 0.90159158},
            "桉树": {"type": "binary", "a": 0.0000771048, "b": 1.76419231, "c": 0.96106529}
        }
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                return default_formulas
        return default_formulas

    def save_formula_config(self, config):
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "config", "formulas.json")
        os.makedirs(os.path.dirname(config_path), exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)

    def load_data_from_dbf(self, fqxbsj_path, fqydsj_path):
        """从传统的 DBF 文件（伐区小班数据、伐区样地数据）中读取调查记录 - 支持多小班"""
        from dbfread import DBF
        try:
            # 1. 读取小班基础信息 (fqxbsj.dbf)
            xb_table = DBF(fqxbsj_path, encoding="gbk")
            xb_records = list(xb_table)
            print(f"[DEBUG] load_data_from_dbf: fqxbsj 共 {len(xb_records)} 条记录")
            if not xb_records:
                return []

            # 使用复合键 (NO, DCXB) 分组，避免同一 NO 下多个小班被合并
            subcomps = {}
            for xb in xb_records:
                no = str(xb.get("NO", "")).strip()
                dcxb = str(xb.get("DCXB", "")).strip()
                if not no and not dcxb:
                    continue
                key = (no, dcxb) if (no and dcxb) else (no or dcxb)
                if key in subcomps:
                    continue  # 完全重复的键才跳过

                # 处理树种名，去掉空格
                species_raw = str(xb.get("SZ", "杉木")).replace(" ", "")
                if "杉" in species_raw:
                    species = "杉木"
                elif "松" in species_raw:
                    species = "松木"
                elif "桉" in species_raw:
                    species = "桉树"
                else:
                    species = "杉木"

                basic_info = {
                    "县/林场": "田林县",
                    "乡/分场": str(xb.get("XM", "")).strip(),
                    "村/站": str(xb.get("CM", "")).strip(),
                    "林班": str(xb.get("LBH", "")).strip(),
                    "小班号": dcxb,
                    "小班面积(公顷)": float(xb.get("MJ", 0) or 0),
                    "林权证号": str(xb.get("LQZH", "")).strip(),
                    "优势树种": species,
                    "林种": str(xb.get("LZ", "一般用材林")).strip() or "一般用材林",
                    "起源": str(xb.get("QY", "人工")).strip() or "人工",
                    "林龄": int(xb.get("NL", 0) or 0),
                    "郁闭度": float(xb.get("YBD", 0) or 0),
                    "平均冠幅": float(xb.get("PJGF", 0) or 0),
                    "散生木株数": int(xb.get("SSMZS") or xb.get("SSZS") or 0),
                    "散生木蓄积": float(xb.get("SSMXJ") or xb.get("SSXJ") or 0),
                    "采伐类型": xb.get("CFFS") or "皆伐",
                    "采伐次数": int(xb.get("CFCS") or xb.get("JFCS") or 1),
                    "plot_area": 600.0
                }

                update_info = {
                    "更新等级": xb.get("GXDJ", "良"),
                    "更新方式": xb.get("GXFS", "人工"),
                    "更新树种": xb.get("GXSZ", species),
                    "更新时间": str(xb.get("GXSJ", ""))
                }

                subcomps[key] = {
                    "basic_info": basic_info,
                    "survey_data": [],
                    "update_info": update_info
                }

            print(f"[DEBUG] load_data_from_dbf: 解析出 {len(subcomps)} 个小班")
            if not subcomps:
                return []

            # 2. 读取检尺数据 (fqydsj.dbf) - 按复合键关联到对应小班
            yd_table = DBF(fqydsj_path, encoding="gbk")

            def clean_val(v):
                if v is None or v == "" or float(v or 0) == 0:
                    return ""
                return v

            # 构建查找索引，支持 NO / DCXB / 复合键 多种匹配方式
            no_to_keys = {}
            dcxb_to_keys = {}
            for key in subcomps.keys():
                if isinstance(key, tuple):
                    no_to_keys.setdefault(key[0], []).append(key)
                    dcxb_to_keys.setdefault(key[1], []).append(key)
                else:
                    no_to_keys.setdefault(key, []).append(key)
                    dcxb_to_keys.setdefault(key, []).append(key)

            def find_subcomp_key(no, dcxb):
                """根据检尺数据中的 NO/DCXB 找到对应的小班键"""
                if no and dcxb:
                    key = (no, dcxb)
                    if key in subcomps:
                        return key
                # 尝试用 NO 唯一匹配
                if no and no in no_to_keys:
                    candidates = no_to_keys[no]
                    if len(candidates) == 1:
                        return candidates[0]
                    # NO 重复时，再用 DCXB 精确匹配
                    if dcxb and dcxb in dcxb_to_keys:
                        for cand in candidates:
                            if cand in dcxb_to_keys[dcxb]:
                                return cand
                # 尝试用 DCXB 唯一匹配
                if dcxb and dcxb in dcxb_to_keys:
                    candidates = dcxb_to_keys[dcxb]
                    if len(candidates) == 1:
                        return candidates[0]
                return None

            survey_by_key = {}
            plot_areas = {}  # 小班 -> {标准地号: 标准地面积}
            for row in yd_table:
                no = str(row.get("NO", "")).strip()
                dcxb = str(row.get("DCXB", "")).strip()
                if not no and not dcxb:
                    continue

                key = find_subcomp_key(no, dcxb)
                if key is None:
                    continue

                if key not in survey_by_key:
                    survey_by_key[key] = {}

                # 同一小班可能有多个标准地（BZDH），同一径阶按标准地分别加载，避免检尺数据被合并丢失
                jj = float(row.get("JJ", 0))
                try:
                    plot_no = int(float(row.get("BZDH", 1) or 1))
                except (TypeError, ValueError):
                    plot_no = 1
                plot_area = float(row.get("BZDMJ", 600) or 600)
                plot_areas.setdefault(key, {})[plot_no] = plot_area
                row_key = (plot_no, jj,
                           str(row.get("JCSZ", "") or row.get("CLSZ", "") or "").strip(),
                           str(row.get("JCLX", "") or row.get("CLLX", "") or "").strip())
                if row_key not in survey_by_key[key]:
                    survey_by_key[key][row_key] = {
                        "标准地号": plot_no,
                        "径阶(cm)": jj,
                        "检尺树种": row_key[2],
                        "检尺类型": row_key[3],
                        "用材株数": 0,
                        "半用材株数": 0,
                        "薪材株数": 0,
                        "胸径1": clean_val(row.get("D1")),
                        "树高1": clean_val(row.get("H1")),
                        "胸径2": clean_val(row.get("D2")),
                        "树高2": clean_val(row.get("H2")),
                        "胸径3": clean_val(row.get("D3")),
                        "树高3": clean_val(row.get("H3")),
                        "diameter_class": jj,
                        "plot_area": plot_area
                    }

                survey_by_key[key][row_key]["用材株数"] += int(row.get("YCZS", 0) or 0)
                survey_by_key[key][row_key]["半用材株数"] += int(row.get("BYCZS", 0) or 0)
                survey_by_key[key][row_key]["薪材株数"] += int(row.get("XCZS", 0) or 0)
                survey_by_key[key][row_key]["count_used"] = survey_by_key[key][row_key]["用材株数"]
                survey_by_key[key][row_key]["count_half"] = survey_by_key[key][row_key]["半用材株数"]
                survey_by_key[key][row_key]["count_fuel"] = survey_by_key[key][row_key]["薪材株数"]

                for i in range(1, 4):
                    d_key, h_key = f"D{i}", f"H{i}"
                    ui_d_key, ui_h_key = f"胸径{i}", f"树高{i}"
                    val_d = clean_val(row.get(d_key))
                    val_h = clean_val(row.get(h_key))
                    if val_d and not survey_by_key[key][row_key][ui_d_key]:
                        survey_by_key[key][row_key][ui_d_key] = val_d
                        survey_by_key[key][row_key][ui_h_key] = val_h

            # 3. 合并小班数据和检尺数据
            result = []
            for key, subcomp in subcomps.items():
                basic_info = subcomp["basic_info"]
                update_info = subcomp["update_info"]

                survey_data = []
                if key in survey_by_key:
                    survey_data = sorted(
                        survey_by_key[key].values(),
                        key=lambda x: (x["标准地号"], x["径阶(cm)"])
                    )
                    # 样地总面积 = 各标准地面积之和（多标准地时按累计面积缩放）
                    if plot_areas.get(key):
                        basic_info["plot_area"] = round(sum(plot_areas[key].values()), 2)
                    # 为每条检尺数据补充默认值
                    species = basic_info.get("优势树种", "杉木")
                    for s in survey_data:
                        if not s.get("检尺树种"):
                            s["检尺树种"] = species
                            s["species"] = species
                        if not s.get("检尺类型"):
                            s["检尺类型"] = "采伐"

                result.append({
                    "basic_info": basic_info,
                    "survey_data": survey_data,
                    "update_info": update_info
                })

            print(f"[DEBUG] load_data_from_dbf: 返回 {len(result)} 个小班")
            return result
        except Exception as e:
            print(f"Error loading DBF data: {e}")
            import traceback
            traceback.print_exc()
            return []

    # ─────────── 模板同步：数据录入 → 模板文件夹 DBF ───────────

    # 小班字段 -> DBF 字段名（同一应用字段允许对应多个 DBF 命名）
    _XB_FIELD_MAP = (
        ("XM", "乡/分场"),
        ("CM", "村/站"),
        ("LBH", "林班"),
        ("DCXB", "小班号"),
        ("MJ", "小班面积(公顷)"),
        ("LQZH", "林权证号"),
        ("SZ", "优势树种"),
        ("LZ", "林种"),
        ("QY", "起源"),
        ("NL", "林龄"),
        ("YBD", "郁闭度"),
        ("PJGF", "平均冠幅"),
        ("SSMZS", "散生木株数"),
        ("SSZS", "散生木株数"),
        ("SSMXJ", "散生木蓄积"),
        ("SSXJ", "散生木蓄积"),
        ("CFFS", "采伐类型"),
        ("CFCS", "采伐次数"),
        ("JFCS", "采伐次数"),
    )
    _UPDATE_FIELD_MAP = (
        ("GXDJ", "更新等级"),
        ("GXFS", "更新方式"),
        ("GXSZ", "更新树种"),
        ("GXSJ", "更新时间"),
    )

    @staticmethod
    def _dbf_field_specs(table):
        """解析 DBF 表结构：{字段名: (类型, 长度, 小数位)}"""
        specs = {}
        for item in table.structure():
            parts = str(item).split()
            if len(parts) < 2:
                continue
            name, spec = parts[0], parts[1].upper()
            length = decimals = 0
            if "(" in spec:
                inner = spec[spec.index("(") + 1: spec.rindex(")")]
                if "," in inner:
                    head, tail = inner.split(",", 1)
                    length, decimals = int(head), int(tail)
                else:
                    length = int(inner)
            specs[name] = (spec[0], length, decimals)
        return specs

    @staticmethod
    def _dbf_value(record, names, name):
        """安全读取 DBF 记录字段（字段不存在时返回 None）"""
        if name not in names:
            return None
        return record[name]

    @staticmethod
    def _to_float(value):
        try:
            if value is None or value == "":
                return None
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _coerce_dbf_value(field_type, length, decimals, value):
        """按 DBF 字段类型/长度裁剪数值，避免写入越界"""
        if field_type == "N":
            number = DataManager._to_float(value)
            if number is None:
                return None
            if decimals:
                number = round(number, decimals)
                limit = 10 ** max(1, length - decimals - 1) - 1
            else:
                number = int(round(number))
                limit = 10 ** max(1, length) - 1
            return max(-limit, min(number, limit))
        if field_type == "C":
            text = "" if value is None else str(value).strip()
            return text[:length] if length else text
        if field_type == "L":
            return bool(value)
        if field_type == "D":
            return value or None
        return value

    def _coerce_values(self, values, specs):
        """把 values 中属于该表的字段按类型裁剪，返回可写入的结果"""
        result = {}
        for name, value in values.items():
            spec = specs.get(name)
            if not spec:
                continue
            result[name] = self._coerce_dbf_value(spec[0], spec[1], spec[2], value)
        return result

    def _write_dbf_record(self, record, values, specs):
        """把 values 中属于该表的字段写回记录"""
        import dbf
        changes = self._coerce_values(values, specs)
        if changes:
            dbf.write(record, **changes)

    @staticmethod
    def _template_key(township, village, forest_class, plot_no):
        """模板记录匹配键：乡/分场 + 村/站 + 林班 + 小班号（去掉 DBF 补位空格）"""
        def norm(value):
            text = str(value if value is not None else "").strip()
            if text.endswith(".0") and text[:-2].isdigit():
                text = text[:-2]
            return text
        return (norm(township), norm(village), norm(forest_class), norm(plot_no))

    @staticmethod
    def _template_base_record(groups, key):
        """为新增小班找一条参照记录（同乡/村/林班优先）"""
        township, village, forest_class, _ = key
        for other_key, records in groups.items():
            if records and other_key[:3] == (township, village, forest_class):
                return records[0]
        for records in groups.values():
            if records:
                return records[0]
        return None

    @staticmethod
    def _template_make_no(base_no, base_plot_no, new_plot_no):
        """按原 NO 的小班号片段生成新小班的 NO（保持原有补零宽度）"""
        base_no = str(base_no or "")
        new_plot_no = str(new_plot_no if new_plot_no is not None else "").strip()
        base_plot_no = str(base_plot_no or "").strip()
        if not base_no or not new_plot_no:
            return base_no
        index = base_no.rfind(base_plot_no) if base_plot_no else -1
        if index < 0:
            return base_no
        start, end = index, index
        while start > 0 and base_no[start - 1].isdigit():
            start -= 1
        while end < len(base_no) and base_no[end].isdigit():
            end += 1
        segment = base_no[start:end]
        return base_no[:start] + new_plot_no.rjust(len(segment), "0") + base_no[end:]

    @staticmethod
    def _species_equivalent(old_value, new_value):
        """判断模板树种（如"尾叶桉"）与新值（如"桉树"）是否为同一类"""
        old = str(old_value or "").replace(" ", "")
        new = str(new_value or "").replace(" ", "")
        if not old or not new:
            return False
        if old == new:
            return True
        if "杉" in old:
            generic = "杉木"
        elif "松" in old:
            generic = "松木"
        elif "桉" in old:
            generic = "桉树"
        elif "阔" in old:
            generic = "软阔"
        else:
            generic = old
        return generic == new

    def _template_filter_changes(self, values, original):
        """未真正改动的字段不写回：通用树种名、模板中原为空的数值"""
        result = dict(values)
        original = original or {}
        for field in ("SZ", "GXSZ"):
            if field in result and self._species_equivalent(original.get(field), result[field]):
                result.pop(field)
        for field, value in list(result.items()):
            if field in ("SZ", "GXSZ"):
                continue
            if original.get(field) in (None, "") and value in (None, "", 0, 0.0, "0"):
                result.pop(field)
        return result

    @staticmethod
    def _basic_value(basic_info, key):
        """读取小班基础信息，兼容「乡/分场」与「乡(分场)」两种字段写法"""
        basic_info = basic_info or {}
        candidates = [key]
        if "/" in key:
            head, tail = key.split("/", 1)
            candidates.append(f"{head}({tail})")
        for name in candidates:
            value = basic_info.get(name)
            if value not in (None, ""):
                return value
        return basic_info.get(key, "")

    def _template_xb_values(self, basic_info, update_info):
        """应用字段值 -> fqxbsj.dbf 字段值"""
        values = {}
        for dbf_name, app_key in self._XB_FIELD_MAP:
            values[dbf_name] = self._basic_value(basic_info, app_key)
        for dbf_name, app_key in self._UPDATE_FIELD_MAP:
            values[dbf_name] = (update_info or {}).get(app_key, "")
        return values

    def _template_yd_values(self, basic_info, survey_row, context):
        """应用字段值 -> fqydsj.dbf 字段值"""
        basic_info = basic_info or {}
        survey_row = survey_row or {}
        samples = [tuple(s) for s in (survey_row.get("samples") or []) if s]
        if not samples:
            for i in range(1, 4):
                diameter = survey_row.get(f"胸径{i}")
                height = survey_row.get(f"树高{i}")
                if diameter in (None, "") and height in (None, ""):
                    continue
                samples.append((diameter or 0, height or 0))

        values = {
            "XM": self._basic_value(basic_info, "乡/分场"),
            "CM": self._basic_value(basic_info, "村/站"),
            "LBH": self._basic_value(basic_info, "林班"),
            "DCXB": self._basic_value(basic_info, "小班号"),
            "BZDH": survey_row.get("标准地号", 1),
            "BZDMJ": basic_info.get("plot_area", 600),
            "JCSZ": survey_row.get("检尺树种") or self._basic_value(basic_info, "优势树种"),
            "JJ": survey_row.get("径阶(cm)", survey_row.get("diameter_class", 0)),
            "JCLX": survey_row.get("检尺类型") or "采伐",
            "YCZS": survey_row.get("用材株数", survey_row.get("count_used", 0)),
            "BYCZS": survey_row.get("半用材株数", survey_row.get("count_half", 0)),
            "XCZS": survey_row.get("薪材株数", survey_row.get("count_fuel", 0)),
        }
        if (context or {}).get("NO"):
            values["NO"] = context["NO"]
        values["ZSHJ"] = int(self._to_float(values["YCZS"]) or 0) + \
            int(self._to_float(values["BYCZS"]) or 0) + \
            int(self._to_float(values["XCZS"]) or 0)
        for i in range(1, 4):
            if i - 1 < len(samples):
                diameter, height = samples[i - 1]
            else:
                diameter, height = 0, 0
            values[f"D{i}"] = diameter
            values[f"H{i}"] = height
        return values

    def save_to_template(self, template_dir, all_subcomps_data):
        """把「数据录入」中的增删改同步写回模板文件夹的 DBF 文件。

        按「乡/分场 + 村/站 + 林班 + 小班号」匹配模板中小班：
        已存在则更新，新增则追加，被删除则移除；检尺数据按径阶同步。
        写入前会把原文件备份为 *.dbf.bak。返回 (是否成功, 说明文本)。
        """
        import shutil
        try:
            import dbf
        except ImportError:
            return False, "缺少 dbf 组件，无法写入模板"

        if not template_dir or not os.path.isdir(template_dir):
            return False, "模板文件夹不存在"
        xb_path = os.path.join(template_dir, "fqxbsj.dbf")
        yd_path = os.path.join(template_dir, "fqydsj.dbf")
        if not os.path.exists(xb_path):
            return False, "模板文件夹中未找到 fqxbsj.dbf"
        if not all_subcomps_data:
            return False, "当前没有可同步的小班数据"

        try:
            shutil.copyfile(xb_path, xb_path + ".bak")
            if os.path.exists(yd_path):
                shutil.copyfile(yd_path, yd_path + ".bak")
        except OSError as e:
            return False, f"备份模板失败：{e}"

        try:
            xb_table = dbf.Table(xb_path, codepage="cp936")
            xb_table.open(dbf.READ_WRITE)
        except Exception as e:
            return False, f"无法打开 fqxbsj.dbf：{e}"

        current_keys = set()
        context_by_key = {}
        try:
            specs = self._dbf_field_specs(xb_table)
            names = list(xb_table.field_names)
            groups = {}
            for record in xb_table:
                key = self._template_key(
                    self._dbf_value(record, names, "XM"),
                    self._dbf_value(record, names, "CM"),
                    self._dbf_value(record, names, "LBH"),
                    self._dbf_value(record, names, "DCXB"),
                )
                if not any(key):
                    continue
                groups.setdefault(key, []).append(record)

            for item in all_subcomps_data:
                basic_info = item.get("basic_info", {}) or {}
                update_info = item.get("update_info", {}) or {}
                key = self._template_key(
                    self._basic_value(basic_info, "乡/分场"),
                    self._basic_value(basic_info, "村/站"),
                    self._basic_value(basic_info, "林班"),
                    self._basic_value(basic_info, "小班号"),
                )
                if not any(key):
                    continue
                current_keys.add(key)
                values = self._template_xb_values(basic_info, update_info)

                existing = groups.get(key)
                if existing:
                    target = existing[0]
                    original = {name: self._dbf_value(target, names, name) for name in names}
                    self._write_dbf_record(
                        target, self._template_filter_changes(values, original), specs)
                    context = {name: self._dbf_value(target, names, name)
                               for name in ("NO", "XH", "CH", "JYB", "ZYXB")}
                else:
                    base = self._template_base_record(groups, key)
                    data = {}
                    original = {}
                    if base is not None:
                        for name in names:
                            data[name] = self._dbf_value(base, names, name)
                        original = dict(data)
                        base_no = str(data.get("NO", "") or "")
                        base_plot_no = self._dbf_value(base, names, "DCXB")
                        if base_no:
                            data["NO"] = self._template_make_no(
                                base_no, base_plot_no, self._basic_value(basic_info, "小班号"))
                    data.update({name: value for name, value in values.items() if name in specs})
                    # 树种只被映射成通用名时，保留参照记录里的具体树种
                    for field in ("SZ", "GXSZ"):
                        if self._species_equivalent(original.get(field), data.get(field)):
                            data[field] = original.get(field)
                    xb_table.append(self._coerce_values(data, specs))
                    context = {name: data.get(name) for name in ("NO", "XH", "CH", "JYB", "ZYXB")}
                context_by_key[key] = context

            # 数据录入里已删除的小班：同步删除模板中的对应记录
            for key, records in groups.items():
                if key in current_keys:
                    continue
                for record in records:
                    dbf.delete(record)
            xb_table.pack()
        except Exception as e:
            import traceback
            traceback.print_exc()
            return False, f"写入 fqxbsj.dbf 失败：{e}"
        finally:
            try:
                xb_table.close()
            except Exception:
                pass

        if os.path.exists(yd_path):
            try:
                yd_table = dbf.Table(yd_path, codepage="cp936")
                yd_table.open(dbf.READ_WRITE)
            except Exception as e:
                return True, f"小班数据已同步，但 fqydsj.dbf 打开失败：{e}"
            try:
                yd_specs = self._dbf_field_specs(yd_table)
                yd_names = list(yd_table.field_names)

                def yd_key(plot_no, diameter_class, species, jclx):
                    """检尺记录键：标准地号 + 径阶 + 树种 + 检尺类型"""
                    return (plot_no, diameter_class, (species or "").strip(), (jclx or "").strip())

                yd_groups = {}
                for record in yd_table:
                    key = self._template_key(
                        self._dbf_value(record, yd_names, "XM"),
                        self._dbf_value(record, yd_names, "CM"),
                        self._dbf_value(record, yd_names, "LBH"),
                        self._dbf_value(record, yd_names, "DCXB"),
                    )
                    if not any(key):
                        continue
                    diameter_class = self._to_float(self._dbf_value(record, yd_names, "JJ"))
                    plot_no = int(self._to_float(self._dbf_value(record, yd_names, "BZDH")) or 1)
                    species = str(self._dbf_value(record, yd_names, "JCSZ") or "")
                    jclx = str(self._dbf_value(record, yd_names, "JCLX") or "")
                    yd_groups.setdefault(key, {}).setdefault(
                        yd_key(plot_no, diameter_class, species, jclx), []).append(record)

                for item in all_subcomps_data:
                    basic_info = item.get("basic_info", {}) or {}
                    key = self._template_key(
                        self._basic_value(basic_info, "乡/分场"),
                        self._basic_value(basic_info, "村/站"),
                        self._basic_value(basic_info, "林班"),
                        self._basic_value(basic_info, "小班号"),
                    )
                    if not any(key):
                        continue
                    wanted = {}
                    for row in item.get("survey_data", []) or []:
                        diameter_class = self._to_float(row.get("径阶(cm)", row.get("diameter_class")))
                        if diameter_class is None:
                            continue
                        try:
                            plot_no = int(float(row.get("标准地号", 1) or 1))
                        except (TypeError, ValueError):
                            plot_no = 1
                        species = row.get("检尺树种") or self._basic_value(basic_info, "优势树种")
                        jclx = row.get("检尺类型") or "采伐"
                        wanted[yd_key(plot_no, diameter_class, species, jclx)] = row
                    # 标准地面积按各标准地自己的面积写回（未单独填写时按标准地数量均分）
                    plot_count = len({k[0] for k in wanted}) or 1
                    per_plot_area = round(float(basic_info.get("plot_area", 600) or 600) / plot_count, 2)
                    existing = yd_groups.get(key, {})
                    context = context_by_key.get(key, {})
                    for row_key, row in wanted.items():
                        values = self._template_yd_values(basic_info, row, context)
                        row_area = self._to_float(row.get("标准地面积", row.get("plot_area")))
                        values["BZDMJ"] = row_area if row_area and row_area > 0 else per_plot_area
                        records = existing.get(row_key)
                        if records:
                            self._write_dbf_record(records[0], values, yd_specs)
                            for extra in records[1:]:
                                dbf.delete(extra)
                        else:
                            data = dict(values)
                            for name, value in context.items():
                                if name not in data and value not in (None, ""):
                                    data[name] = value
                            yd_table.append(self._coerce_values(data, yd_specs))
                    # 该小班已删掉的检尺记录
                    for row_key, records in existing.items():
                        if row_key in wanted:
                            continue
                        for record in records:
                            dbf.delete(record)
                # 已删除小班的全部检尺记录
                for key, by_class in yd_groups.items():
                    if key in current_keys:
                        continue
                    for records in by_class.values():
                        for record in records:
                            dbf.delete(record)
                yd_table.pack()
            except Exception as e:
                import traceback
                traceback.print_exc()
                return True, f"小班数据已同步，但 fqydsj.dbf 写入失败：{e}"
            finally:
                try:
                    yd_table.close()
                except Exception:
                    pass

        return True, f"模板已同步（{len(current_keys)} 个小班）"

    def backup_to_zip(self, target_path):
        import shutil
        from zipfile import ZipFile
        try:
            with ZipFile(target_path, "w") as zipf:
                for root, dirs, files in os.walk(self.data_dir):
                    for file in files:
                        zipf.write(os.path.join(root, file), os.path.relpath(os.path.join(root, file), self.data_dir))
            return True
        except:
            return False

    def _task_fingerprint(self, all_subcomps_data):
        """同一任务指纹：小班基础信息 + 检尺数据（不含卡片 id，重算不变化）"""
        payload = []
        for item in all_subcomps_data or []:
            payload.append({
                "basic_info": item.get("basic_info", {}),
                "survey_data": item.get("survey_data", []),
            })
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), default=str)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def find_history_by_fingerprint(self, fingerprint):
        """查找同一任务已保存的历史记录文件路径"""
        if not fingerprint:
            return ""
        for name in os.listdir(self.data_dir):
            if not name.endswith(".json"):
                continue
            path = os.path.join(self.data_dir, name)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    item = json.load(f)
            except (OSError, ValueError):
                continue
            data = item.get("all_subcomps_data")
            if not data:
                continue
            if (item.get("fingerprint") or self._task_fingerprint(data)) == fingerprint:
                return path
        return ""

    def save_multi_subcomps(self, all_subcomps_data, results=None, summaries=None,
                            calculation=None, current_path=""):
        """保存多小班历史记录：同一任务（或从历史加载后再保存）覆盖原记录，不重复新增"""
        fingerprint = self._task_fingerprint(all_subcomps_data)
        target_path = ""
        if current_path and os.path.isfile(current_path):
            target_path = current_path
        else:
            target_path = self.find_history_by_fingerprint(fingerprint)

        history_item = {}
        if target_path:
            try:
                with open(target_path, "r", encoding="utf-8") as f:
                    history_item = json.load(f)
            except (OSError, ValueError):
                history_item = {}
        if not isinstance(history_item, dict):
            history_item = {}

        now = datetime.now()
        if target_path:
            filename = os.path.basename(target_path)
            file_path = target_path
        else:
            filename = f"多小班_{now.strftime('%Y%m%d_%H%M%S')}.json"
            file_path = os.path.join(self.data_dir, filename)

        history_item.update({
            "filename": filename,
            "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
            "all_subcomps_data": all_subcomps_data,
            "subcomp_count": len(all_subcomps_data),
            "results": results if results else {},
            "summaries": summaries if summaries else {},
            "calculation": calculation or {},
            "fingerprint": fingerprint,
        })
        history_item.setdefault("exports", [])
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(history_item, f, indent=4, ensure_ascii=False)
        return file_path

    def update_history_exports(self, history_path, exported_files):
        """将导出文件清单追加到对应的多小班历史记录。"""
        if not history_path or not os.path.isfile(history_path):
            return False
        try:
            with open(history_path, "r", encoding="utf-8") as f:
                item = json.load(f)
            exports_by_path = {
                entry.get("path"): entry for entry in item.get("exports", [])
                if entry.get("path")
            }
            for path in exported_files:
                absolute = os.path.abspath(path)
                exports_by_path[absolute] = {
                    "name": os.path.basename(absolute),
                    "path": absolute,
                    "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
            item["exports"] = list(exports_by_path.values())
            with open(history_path, "w", encoding="utf-8") as f:
                json.dump(item, f, indent=4, ensure_ascii=False)
            return True
        except (OSError, ValueError, TypeError):
            return False
