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
    "cache_dir": "cache",
    "map_layer_dir": "data/map_layers",
    "template_dir": "",
}

_DEFAULT_AI_ASSISTANT = {
    "enabled": False,
    "base_url": "",
    "model": "",
    "timeout_seconds": 45,
    "share_context_by_default": False,
    "profiles": [],
    "active_profile_id": "",
}

_DEFAULT_SETTINGS = {
    "general": dict(_DEFAULT_GENERAL),
    "paths": dict(_DEFAULT_PATHS),
    "ai_assistant": dict(_DEFAULT_AI_ASSISTANT),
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

    def get_ai_assistant(self):
        settings = self.settings["ai_assistant"]
        profiles = settings.setdefault("profiles", [])
        if not profiles and (settings.get("base_url") or settings.get("model")):
            profiles.append({
                "id": "legacy-default",
                "provider": "custom",
                "name": "旧版 AI 配置",
                "base_url": settings.get("base_url", ""),
                "model": settings.get("model", ""),
                "timeout_seconds": settings.get("timeout_seconds", 45),
            })
            settings["active_profile_id"] = "legacy-default"
        active_id = settings.get("active_profile_id")
        active = next((profile for profile in profiles if profile.get("id") == active_id), None)
        if active:
            settings.update({key: active.get(key, settings.get(key)) for key in ("provider", "name", "base_url", "model", "timeout_seconds")})
        return settings

    def save_ai_profile(self, profile):
        settings = self.settings.setdefault("ai_assistant", dict(_DEFAULT_AI_ASSISTANT))
        profiles = settings.setdefault("profiles", [])
        candidate = dict(profile)
        required = ("id", "name", "provider", "base_url", "model")
        if any(not str(candidate.get(key, "")).strip() for key in required):
            return False, ["配置名称、服务商、接口地址、模型和配置编号均不能为空"]
        if not str(candidate["base_url"]).lower().startswith(("https://", "http://")):
            return False, ["服务地址必须以 https:// 或 http:// 开头"]
        try:
            timeout = int(candidate.get("timeout_seconds", 45))
        except (TypeError, ValueError):
            return False, ["请求超时必须为 5 至 180 秒"]
        if not 5 <= timeout <= 180:
            return False, ["请求超时必须为 5 至 180 秒"]
        candidate["timeout_seconds"] = timeout
        for index, old in enumerate(profiles):
            if old.get("id") == candidate["id"]:
                profiles[index] = candidate
                break
        else:
            profiles.append(candidate)
        if not settings.get("active_profile_id"):
            settings["active_profile_id"] = candidate["id"]
        settings.update({key: candidate[key] for key in ("id", "provider", "name", "base_url", "model", "timeout_seconds")})
        return True, []

    def set_default_ai_profile(self, profile_id):
        settings = self.settings.setdefault("ai_assistant", dict(_DEFAULT_AI_ASSISTANT))
        profile = next((item for item in settings.get("profiles", []) if item.get("id") == profile_id), None)
        if not profile:
            return False
        settings["active_profile_id"] = profile_id
        settings.update({key: profile.get(key) for key in ("id", "provider", "name", "base_url", "model", "timeout_seconds")})
        return True

    def delete_ai_profile(self, profile_id):
        settings = self.settings.setdefault("ai_assistant", dict(_DEFAULT_AI_ASSISTANT))
        profiles = settings.setdefault("profiles", [])
        settings["profiles"] = [item for item in profiles if item.get("id") != profile_id]
        if settings.get("active_profile_id") == profile_id:
            settings["active_profile_id"] = settings["profiles"][0]["id"] if settings["profiles"] else ""
            active = next((item for item in settings["profiles"] if item["id"] == settings["active_profile_id"]), None)
            if active:
                settings.update({key: active.get(key) for key in ("id", "provider", "name", "base_url", "model", "timeout_seconds")})
            else:
                settings.update({"id": "", "provider": "custom", "name": "", "base_url": "", "model": ""})
        return True

    def set_ai_assistant(self, values):
        candidate = dict(self.settings.get("ai_assistant", _DEFAULT_AI_ASSISTANT))
        candidate.update(values)
        errors = []
        base_url = str(candidate.get("base_url", "")).strip()
        if base_url and not base_url.lower().startswith(("https://", "http://")):
            errors.append("AI 服务地址必须以 https:// 或 http:// 开头")
        if candidate.get("enabled") and not str(candidate.get("model", "")).strip():
            errors.append("启用云端 AI 前请填写模型名称")
        if not 5 <= int(candidate.get("timeout_seconds", 45)) <= 180:
            errors.append("请求超时范围为 5 至 180 秒")
        if errors:
            return False, errors
        candidate["base_url"] = base_url.rstrip("/")
        candidate["model"] = str(candidate.get("model", "")).strip()
        candidate["timeout_seconds"] = int(candidate.get("timeout_seconds", 45))
        self.settings["ai_assistant"] = candidate
        return True, []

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

    def resolve_cache_dir(self):
        return self.resolve_path(self.get_paths().get("cache_dir", "cache"))

    def resolve_map_layer_dir(self):
        return self.resolve_path(self.get_paths().get("map_layer_dir", "data/map_layers"))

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
        candidate = dict(self.get_paths())
        candidate.update(values)
        for key, label in (
            ("data_dir", "历史数据目录"),
            ("report_dir", "报表输出目录"),
            ("cache_dir", "系统缓存目录"),
            ("map_layer_dir", "地图图层保存目录"),
        ):
            raw = str(candidate.get(key, "")).strip()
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
                "output_rates": {
                    "6": 36.28, "8": 46.95, "10": 61.49, "12": 65.7,
                    "14": 71.1, "16": 74.3, "18": 76.8, "default": 75.0,
                },
                "spec_rates": {
                    "6": 0.0, "8": 11.45, "10": 41.50, "12": 60.0,
                    "14": 69.50, "16": 73.80, "18": 76.30, "default": 75.0,
                },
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
            output_rates = params.get("output_rates", {})
            spec_rates = params.get("spec_rates", {})
            if isinstance(output_rates, dict) and isinstance(spec_rates, dict):
                for diameter, spec_rate in spec_rates.items():
                    total_rate = output_rates.get(diameter, output_rates.get("default"))
                    if total_rate is None:
                        continue
                    try:
                        if float(spec_rate) > float(total_rate):
                            errors.append(f"{species} 径阶 {diameter} 的规格材率不能大于总出材率")
                    except (TypeError, ValueError):
                        pass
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
