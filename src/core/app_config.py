# -*- coding: utf-8 -*-
"""应用配置服务 — 统一管理设置、路径、公式与数据维护"""

import json
import os
import sys

_DEFAULT_GENERAL = {
    "county": "田林县",
    "township": "",
    "village": "",
    "surveyor": "",
    "statistician": "",
    "default_species": "杉木",
    "default_forest_type": "一般用材林",
    "default_origin": "人工",
    "default_cut_type": "皆伐",
    "default_plot_area": 600.0,
    "default_subcomp_area": 0.2,
    "default_update_level": "良",
    "default_update_method": "人工",
}

_DEFAULT_PATHS = {
    "data_dir": "data",
    "report_dir": "dist/reports",
    "template_dir": "",
}

_DEFAULT_SETTINGS = {
    "general": dict(_DEFAULT_GENERAL),
    "paths": dict(_DEFAULT_PATHS),
}


def _default_base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _deep_merge(defaults, current):
    result = dict(defaults)
    if isinstance(current, dict):
        for key, value in current.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = _deep_merge(result[key], value)
            else:
                result[key] = value
    return result


class AppConfig:
    def __init__(self, base_dir=None, config_dir=None):
        self.base_dir = base_dir or _default_base_dir()
        self.config_dir = config_dir or os.path.join(self.base_dir, "config")
        self.settings_path = os.path.join(self.config_dir, "app_settings.json")
        self.formulas_path = os.path.join(self.config_dir, "formulas.json")
        self.template_dirs_path = os.path.join(self.config_dir, "template_dirs.json")
        self.settings = self._load_settings()
        self._listeners = []

    @staticmethod
    def default_settings():
        return json.loads(json.dumps(_DEFAULT_SETTINGS))

    def _load_settings(self):
        try:
            if os.path.exists(self.settings_path):
                with open(self.settings_path, "r", encoding="utf-8") as f:
                    return _deep_merge(self.default_settings(), json.load(f))
        except (OSError, ValueError, TypeError):
            pass
        return self.default_settings()

    def get_general(self):
        return self.settings["general"]

    def get_paths(self):
        return self.settings["paths"]

    def resolve_path(self, value):
        if not value:
            return ""
        if os.path.isabs(value):
            return os.path.normpath(value)
        return os.path.normpath(os.path.join(self.base_dir, value))

    def resolve_data_dir(self):
        return self.resolve_path(self.get_paths().get("data_dir", "data"))

    def resolve_report_dir(self):
        return self.resolve_path(self.get_paths().get("report_dir", "dist/reports"))

    def resolve_template_dir(self):
        return self.resolve_path(self.get_paths().get("template_dir", "")) or ""

    def package_templates_dir(self):
        if getattr(sys, "frozen", False):
            return os.path.join(sys._MEIPASS, "src", "templates")
        return os.path.join(self.base_dir, "src", "templates")

    def validate_general(self, values):
        errors = []
        if not str(values.get("county", "")).strip():
            errors.append("县/林场不能为空")
        try:
            plot_area = float(values.get("default_plot_area", 0))
            if not 1 <= plot_area <= 10000:
                errors.append("默认样地面积必须在 1 到 10000 平方米之间")
        except (TypeError, ValueError):
            errors.append("默认样地面积必须是数字")
        try:
            subcomp_area = float(values.get("default_subcomp_area", 0))
            if not 0.1 <= subcomp_area <= 1000:
                errors.append("默认小班面积必须在 0.1 到 1000 公顷之间")
        except (TypeError, ValueError):
            errors.append("默认小班面积必须是数字")
        return errors

    def validate_paths(self, values):
        errors = []
        for key, label in (("data_dir", "历史数据目录"), ("report_dir", "报表输出目录")):
            raw = str(values.get(key, "")).strip()
            if not raw:
                errors.append(f"{label}不能为空")
                continue
            target = self.resolve_path(raw)
            try:
                os.makedirs(target, exist_ok=True)
                probe = os.path.join(target, ".write_probe")
                with open(probe, "w", encoding="utf-8") as f:
                    f.write("ok")
                os.remove(probe)
            except OSError:
                errors.append(f"{label}不可写或无法创建")
        return errors

    def set_general(self, values):
        candidate = dict(self.settings["general"])
        candidate.update(values)
        errors = self.validate_general(candidate)
        if errors:
            return False, errors
        self.settings["general"] = candidate
        return True, []

    def set_paths(self, values):
        errors = self.validate_paths(values)
        if errors:
            return False, errors
        self.settings["paths"].update(values)
        return True, []

    def save(self):
        try:
            os.makedirs(self.config_dir, exist_ok=True)
            with open(self.settings_path, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4, ensure_ascii=False)
            self._notify()
            return True
        except OSError:
            return False

    def restore_default_settings(self):
        self.settings = self.default_settings()
        self.save()

    @staticmethod
    def default_formulas():
        return {
            "杉木": {
                "type": "binary",
                "a": 0.0000657380,
                "b": 1.770779,
                "c": 1.067907,
                "output_rates": {"default": 75.0},
                "spec_rates": {"default": 75.0},
            },
            "松木": {
                "type": "binary",
                "a": 0.0000714030,
                "b": 1.86701114,
                "c": 0.90159158,
                "output_rates": {"default": 65.0},
                "spec_rates": {"default": 60.0},
            },
            "桉树": {
                "type": "binary",
                "a": 0.0000819804,
                "b": 1.830834,
                "c": 0.871289,
                "output_rates": {"default": 80.0},
                "spec_rates": {"default": 75.0},
            },
        }

    def get_formulas(self):
        if os.path.exists(self.formulas_path):
            try:
                with open(self.formulas_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError, TypeError):
                pass
        return self.default_formulas()

    def validate_formulas(self, config):
        errors = []
        if not isinstance(config, dict) or not config:
            errors.append("公式配置不能为空")
            return errors
        for species, params in config.items():
            try:
                a = float(params["a"])
                b = float(params["b"])
                c = float(params["c"])
                if a <= 0:
                    errors.append(f"{species} 的系数 a 必须大于 0")
                if not isinstance(b, (int, float)) or not isinstance(c, (int, float)):
                    errors.append(f"{species} 的系数 b/c 必须是数字")
            except (KeyError, TypeError, ValueError):
                errors.append(f"{species} 的公式参数格式不正确")
                continue
            for rate_name, label in (("output_rates", "出材率"), ("spec_rates", "规格材率")):
                rates = params.get(rate_name, {})
                if not isinstance(rates, dict):
                    errors.append(f"{species} 的{label}必须是表格")
                    continue
                for diameter, value in rates.items():
                    try:
                        value = float(value)
                        if not 0 <= value <= 100:
                            errors.append(f"{species} 径阶 {diameter} 的{label}必须在 0 到 100 之间")
                    except (TypeError, ValueError):
                        errors.append(f"{species} 径阶 {diameter} 的{label}必须是数字")
        return errors

    def save_formulas(self, config):
        errors = self.validate_formulas(config)
        if errors:
            return False
        try:
            os.makedirs(self.config_dir, exist_ok=True)
            with open(self.formulas_path, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
            self._notify()
            return True
        except OSError:
            return False

    def restore_default_formulas(self):
        formulas = self.default_formulas()
        self.save_formulas(formulas)
        return formulas

    def backup_history_to_zip(self, target_path):
        data_dir = self.resolve_data_dir()
        os.makedirs(data_dir, exist_ok=True)
        try:
            import zipfile
            with zipfile.ZipFile(target_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                for root, _, files in os.walk(data_dir):
                    for file in files:
                        full_path = os.path.join(root, file)
                        zipf.write(full_path, os.path.relpath(full_path, data_dir))
            return True
        except OSError:
            return False

    def restore_history_from_zip(self, source_path):
        data_dir = self.resolve_data_dir()
        os.makedirs(data_dir, exist_ok=True)
        try:
            import zipfile
            data_root = os.path.normpath(data_dir)
            with zipfile.ZipFile(source_path, "r") as zipf:
                for info in zipf.infolist():
                    target = os.path.normpath(os.path.join(data_root, info.filename))
                    if target != data_root and not target.startswith(data_root + os.sep):
                        return False
                zipf.extractall(data_dir)
            return True
        except (OSError, zipfile.BadZipFile):
            return False

    def clear_history(self):
        data_dir = self.resolve_data_dir()
        if not os.path.isdir(data_dir):
            return 0
        count = 0
        for name in os.listdir(data_dir):
            if name.lower().endswith(".json"):
                try:
                    os.remove(os.path.join(data_dir, name))
                    count += 1
                except OSError:
                    pass
        return count

    def add_listener(self, callback):
        self._listeners.append(callback)

    def _notify(self):
        for callback in list(self._listeners):
            callback(self)
