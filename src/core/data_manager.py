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
                    "散生木株数": int(xb.get("SSMZS", 0) or 0),
                    "散生木蓄积": float(xb.get("SSMXJ", 0) or 0),
                    "采伐类型": xb.get("CFFS", "皆伐"),
                    "采伐次数": int(xb.get("CFCS", 1) or 1),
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

                jj = float(row.get("JJ", 0))
                if jj not in survey_by_key[key]:
                    survey_by_key[key][jj] = {
                        "标准地号": int(row.get("BZDH", 1)),
                        "径阶(cm)": jj,
                        "检尺树种": str(row.get("JCSZ", "") or row.get("CLSZ", "") or "").strip(),
                        "检尺类型": str(row.get("JCLX", "") or row.get("CLLX", "") or "").strip(),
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
                        "plot_area": float(row.get("BZDMJ", 600) or 600)
                    }

                survey_by_key[key][jj]["用材株数"] += int(row.get("YCZS", 0) or 0)
                survey_by_key[key][jj]["半用材株数"] += int(row.get("BYCZS", 0) or 0)
                survey_by_key[key][jj]["薪材株数"] += int(row.get("XCZS", 0) or 0)
                survey_by_key[key][jj]["count_used"] = survey_by_key[key][jj]["用材株数"]
                survey_by_key[key][jj]["count_half"] = survey_by_key[key][jj]["半用材株数"]
                survey_by_key[key][jj]["count_fuel"] = survey_by_key[key][jj]["薪材株数"]

                for i in range(1, 4):
                    d_key, h_key = f"D{i}", f"H{i}"
                    ui_d_key, ui_h_key = f"胸径{i}", f"树高{i}"
                    val_d = clean_val(row.get(d_key))
                    val_h = clean_val(row.get(h_key))
                    if val_d and not survey_by_key[key][jj][ui_d_key]:
                        survey_by_key[key][jj][ui_d_key] = val_d
                        survey_by_key[key][jj][ui_h_key] = val_h

            # 3. 合并小班数据和检尺数据
            result = []
            for key, subcomp in subcomps.items():
                basic_info = subcomp["basic_info"]
                update_info = subcomp["update_info"]

                survey_data = []
                if key in survey_by_key:
                    survey_data = sorted(survey_by_key[key].values(), key=lambda x: x["径阶(cm)"])
                    if survey_data and "plot_area" in survey_data[0]:
                        basic_info["plot_area"] = survey_data[0]["plot_area"]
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
