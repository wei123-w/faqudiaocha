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

    def add_listener(self, callback):
        self._listeners.append(callback)

    def _notify(self):
        for callback in list(self._listeners):
            callback(self)
