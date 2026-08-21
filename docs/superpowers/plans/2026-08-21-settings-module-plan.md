# 设置模块实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把散落的公式、路径、报表默认值、备份维护统一收进系统配置中心，并保持现有录入、计算、导出功能兼容。

**Architecture:** 新增 `AppConfig` 配置服务统一管理默认值、路径、公式、备份恢复；设置页重构为左侧分组导航加右侧面板；`DataManager`、`Calculator`、`Exporter`、录入页、导出页从配置服务读取和同步设置。

**Tech Stack:** Python 3.12、PyQt6、标准库 `unittest`、`json`、`zipfile`、`os`。

## Global Constraints

- 运行环境为 Windows，使用 PowerShell；所有命令在项目根目录 `D:\Visual\项目\小鱼伐区调查计算系统` 执行。
- 不新增第三方运行依赖；测试使用 Python 标准库 `unittest`。
- 测试命令固定为：`python -m unittest discover -s tests -p "test_*.py" -v`。
- 代码注释、界面文案使用中文；代码标识符、关键字使用英文。
- 不迁移、不删除 `config/formulas.json` 和 `config/template_dirs.json`，继续兼容旧文件。
- 不修改 `src/ui/components/modern_widgets.py`，该文件存在用户未提交改动。
- 提交时只 `git add` 本任务涉及的文件，禁止使用 `git add -A` 或 `git add .`。
- 每个任务都必须完成验证和提交后才能进入下一任务。
- `AppConfig` 接口是后续任务的公共契约，方法名和参数不能擅自改名。

---

### Task 1: AppConfig 核心读写与校验

**Files:**
- Create: `src/core/app_config.py`
- Test: `tests/test_app_config.py`

**Interfaces:**
- Produces:
  - `AppConfig(base_dir=None, config_dir=None)`
  - `AppConfig.default_settings() -> dict`
  - `AppConfig.get_general() -> dict`
  - `AppConfig.get_paths() -> dict`
  - `AppConfig.resolve_path(value: str) -> str`
  - `AppConfig.resolve_data_dir() -> str`
  - `AppConfig.resolve_report_dir() -> str`
  - `AppConfig.validate_general(values: dict) -> list[str]`
  - `AppConfig.validate_paths(values: dict) -> list[str]`
  - `AppConfig.set_general(values: dict) -> tuple[bool, list[str]]`
  - `AppConfig.set_paths(values: dict) -> tuple[bool, list[str]]`
  - `AppConfig.save() -> bool`
  - `AppConfig.restore_default_settings() -> None`
  - `AppConfig.add_listener(callback) -> None`

- [ ] **Step 1: 写失败测试**

创建 `tests/test_app_config.py`：

```python
# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from src.core.app_config import AppConfig


class TestAppConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = AppConfig(base_dir=self.tmp.name)

    def test_defaults_when_file_missing(self):
        self.assertEqual(self.config.get_general()["county"], "田林县")
        self.assertEqual(self.config.resolve_data_dir(), os.path.join(self.tmp.name, "data"))
        self.assertEqual(self.config.resolve_report_dir(), os.path.join(self.tmp.name, "dist", "reports"))

    def test_validate_general_rejects_empty_county(self):
        ok, errors = self.config.set_general({"county": "  "})
        self.assertFalse(ok)
        self.assertTrue(any("县/林场" in error for error in errors))

    def test_validate_general_rejects_bad_plot_area(self):
        ok, errors = self.config.set_general({"default_plot_area": 0})
        self.assertFalse(ok)
        self.assertTrue(any("样地面积" in error for error in errors))

    def test_save_and_reload(self):
        ok, errors = self.config.set_general({"surveyor": "张三", "statistician": "李四"})
        self.assertTrue(ok, errors)
        self.assertTrue(self.config.save())
        reloaded = AppConfig(base_dir=self.tmp.name)
        self.assertEqual(reloaded.get_general()["surveyor"], "张三")
        self.assertEqual(reloaded.get_general()["statistician"], "李四")

    def test_broken_json_falls_back_to_defaults(self):
        os.makedirs(os.path.join(self.tmp.name, "config"), exist_ok=True)
        with open(self.config.settings_path, "w", encoding="utf-8") as f:
            f.write("{bad json")
        config = AppConfig(base_dir=self.tmp.name)
        self.assertEqual(config.get_general()["county"], "田林县")

    def test_resolve_absolute_and_relative_path(self):
        absolute = os.path.join(self.tmp.name, "custom")
        self.assertEqual(self.config.resolve_path(absolute), absolute)
        self.assertEqual(self.config.resolve_path("data"), os.path.join(self.tmp.name, "data"))

    def test_validate_paths_creates_and_writes_directory(self):
        target = os.path.join(self.tmp.name, "writable")
        ok, errors = self.config.set_paths({"data_dir": target, "report_dir": "reports"})
        self.assertTrue(ok, errors)
        self.assertTrue(os.path.isdir(target))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: FAIL，报 `ModuleNotFoundError: No module named 'src.core.app_config'`。

- [ ] **Step 3: 实现 AppConfig 核心**

创建 `src/core/app_config.py`：

```python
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
        errors = self.validate_general(values)
        if errors:
            return False, errors
        self.settings["general"].update(values)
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: 全部 PASS。

- [ ] **Step 5: 提交**

```powershell
git add src/core/app_config.py tests/test_app_config.py
git commit -m "feat: 新增应用配置服务核心读写与校验"
```

---

### Task 2: 公式参数管理与 Calculator 接入

**Files:**
- Modify: `src/core/app_config.py`
- Modify: `src/core/calculator.py`
- Test: `tests/test_app_config.py`

**Interfaces:**
- Produces:
  - `AppConfig.default_formulas() -> dict`
  - `AppConfig.get_formulas() -> dict`
  - `AppConfig.validate_formulas(config: dict) -> list[str]`
  - `AppConfig.save_formulas(config: dict) -> bool`
  - `AppConfig.restore_default_formulas() -> dict`
  - `Calculator(config_path=None, app_config=None)`
  - `Calculator.reload_formulas() -> None`

- [ ] **Step 1: 写失败测试**

在 `tests/test_app_config.py` 末尾追加：

```python
class TestFormulaConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = AppConfig(base_dir=self.tmp.name)

    def test_default_formulas_contain_three_species(self):
        formulas = self.config.default_formulas()
        self.assertEqual(set(formulas.keys()), {"杉木", "松木", "桉树"})

    def test_save_and_reload_formulas(self):
        formulas = self.config.default_formulas()
        formulas["杉木"]["a"] = 0.0001
        self.assertTrue(self.config.save_formulas(formulas))
        reloaded = AppConfig(base_dir=self.tmp.name)
        self.assertEqual(reloaded.get_formulas()["杉木"]["a"], 0.0001)

    def test_validate_formulas_rejects_negative_rate(self):
        formulas = self.config.default_formulas()
        formulas["杉木"]["output_rates"]["10"] = -1
        errors = self.config.validate_formulas(formulas)
        self.assertTrue(any("出材率" in error for error in errors))

    def test_restore_default_formulas(self):
        formulas = self.config.default_formulas()
        formulas["杉木"]["a"] = 9
        self.config.save_formulas(formulas)
        restored = self.config.restore_default_formulas()
        self.assertNotEqual(restored["杉木"]["a"], 9)


class TestCalculatorUsesAppConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = AppConfig(base_dir=self.tmp.name)

    def test_calculator_reads_custom_formula(self):
        formulas = self.config.default_formulas()
        formulas["杉木"]["a"] = 0.0001
        self.config.save_formulas(formulas)
        from src.core.calculator import Calculator
        calculator = Calculator(app_config=self.config)
        volume = calculator.calculate_single_volume("杉木", 10, 10)
        self.assertAlmostEqual(volume, 0.0001 * (10 ** 1.770779) * (10 ** 1.067907), places=4)

    def test_reload_formulas_updates_memory(self):
        from src.core.calculator import Calculator
        calculator = Calculator(app_config=self.config)
        before = calculator.calculate_single_volume("杉木", 10, 10)
        formulas = self.config.default_formulas()
        formulas["杉木"]["a"] = 0.0001
        self.config.save_formulas(formulas)
        calculator.reload_formulas()
        after = calculator.calculate_single_volume("杉木", 10, 10)
        self.assertNotAlmostEqual(before, after, places=4)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: FAIL，报 `AttributeError: 'AppConfig' object has no attribute 'default_formulas'` 或 `TypeError`。

- [ ] **Step 3: 在 AppConfig 中实现公式管理**

在 `src/core/app_config.py` 的 `AppConfig` 类内追加：

```python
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
```

注意：`default_formulas` 中只写 `default` 出材率是为了让新配置目录第一次启动时文件更小；设置页保存后会写入完整径阶表。已有 `config/formulas.json` 内容不会被替换。

- [ ] **Step 4: 修改 Calculator**

在 `src/core/calculator.py` 中修改 `__init__`：

```python
    def __init__(self, config_path=None, app_config=None):
        self.app_config = app_config
        if app_config is not None:
            config_path = app_config.formulas_path
        if config_path is None:
            config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "config", "formulas.json")
        self.config_path = config_path
        self.formulas = self.load_formulas()

    def reload_formulas(self):
        self.formulas = self.load_formulas()
```

- [ ] **Step 5: 运行测试确认通过**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: 全部 PASS。

- [ ] **Step 6: 提交**

```powershell
git add src/core/app_config.py src/core/calculator.py tests/test_app_config.py
git commit -m "feat: 公式配置统一入口并接入计算器"
```

---

### Task 3: 路径与打包模式接入 DataManager/Exporter

**Files:**
- Modify: `src/core/data_manager.py`
- Modify: `src/core/exporter.py`
- Test: `tests/test_app_config.py`

**Interfaces:**
- Produces:
  - `DataManager(data_dir="data", templates_dir="src/templates", app_config=None)`
  - `DataManager.app_config`
  - `DataManager.set_data_dir(data_dir: str) -> None`
  - `DataManager.set_templates_dir(templates_dir: str) -> None`
  - `Exporter(output_dir="dist/reports", app_config=None)`
  - `Exporter.set_output_dir(output_dir: str) -> None`
  - `Exporter.reload_personnel() -> None`
  - `Exporter.surveyor: str`
  - `Exporter.statistician: str`

- [ ] **Step 1: 写失败测试**

在 `tests/test_app_config.py` 末尾追加：

```python
class TestPathIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = AppConfig(base_dir=self.tmp.name)
        self.config.set_paths({
            "data_dir": "custom_data",
            "report_dir": "custom_reports",
        })
        self.config.save()

    def test_data_manager_uses_app_config_paths(self):
        from src.core.data_manager import DataManager
        manager = DataManager(app_config=self.config)
        self.assertEqual(manager.data_dir, os.path.join(self.tmp.name, "custom_data"))
        self.assertEqual(manager.templates_dir, os.path.join(self.tmp.name, "src", "templates"))

    def test_data_manager_set_data_dir(self):
        from src.core.data_manager import DataManager
        manager = DataManager(app_config=self.config)
        new_dir = os.path.join(self.tmp.name, "new_data")
        manager.set_data_dir(new_dir)
        self.assertEqual(manager.data_dir, new_dir)
        self.assertTrue(os.path.isdir(new_dir))

    def test_exporter_uses_app_config_paths_and_personnel(self):
        from src.core.exporter import Exporter
        self.config.set_general({"surveyor": "王调查", "statistician": "赵统计"})
        self.config.save()
        exporter = Exporter(app_config=self.config)
        self.assertEqual(exporter.output_dir, os.path.join(self.tmp.name, "custom_reports"))
        self.assertEqual(exporter.surveyor, "王调查")
        self.assertEqual(exporter.statistician, "赵统计")

    def test_exporter_set_output_dir(self):
        from src.core.exporter import Exporter
        exporter = Exporter(app_config=self.config)
        new_dir = os.path.join(self.tmp.name, "new_reports")
        exporter.set_output_dir(new_dir)
        self.assertEqual(exporter.output_dir, new_dir)
        self.assertTrue(os.path.isdir(new_dir))
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: FAIL，报 `TypeError` 或路径断言不匹配。

- [ ] **Step 3: 修改 DataManager**

在 `src/core/data_manager.py` 中修改：

```python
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
```

- [ ] **Step 4: 修改 Exporter**

在 `src/core/exporter.py` 中修改：

```python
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
```

在 `Exporter` 类内追加：

```python
    def set_output_dir(self, output_dir):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def reload_personnel(self):
        if self.app_config is None:
            return
        general = self.app_config.get_general()
        self.surveyor = str(general.get("surveyor", "") or "")
        self.statistician = str(general.get("statistician", "") or "")
```

- [ ] **Step 5: 运行测试确认通过**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: 全部 PASS。

- [ ] **Step 6: 提交**

```powershell
git add src/core/data_manager.py src/core/exporter.py tests/test_app_config.py
git commit -m "feat: 数据与报表路径接入统一配置服务"
```

---

### Task 4: 备份、恢复与历史清理

**Files:**
- Modify: `src/core/app_config.py`
- Test: `tests/test_app_config.py`

**Interfaces:**
- Produces:
  - `AppConfig.backup_history_to_zip(target_path: str) -> bool`
  - `AppConfig.restore_history_from_zip(source_path: str) -> bool`
  - `AppConfig.clear_history() -> int`

- [ ] **Step 1: 写失败测试**

在 `tests/test_app_config.py` 末尾追加：

```python
class TestBackupMaintenance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = AppConfig(base_dir=self.tmp.name)
        self.data_dir = self.config.resolve_data_dir()
        os.makedirs(self.data_dir, exist_ok=True)
        with open(os.path.join(self.data_dir, "a.json"), "w", encoding="utf-8") as f:
            f.write("{}")

    def test_backup_and_restore(self):
        zip_path = os.path.join(self.tmp.name, "backup.zip")
        self.assertTrue(self.config.backup_history_to_zip(zip_path))
        os.remove(os.path.join(self.data_dir, "a.json"))
        self.assertTrue(self.config.restore_history_from_zip(zip_path))
        self.assertTrue(os.path.exists(os.path.join(self.data_dir, "a.json")))

    def test_restore_rejects_path_traversal(self):
        zip_path = os.path.join(self.tmp.name, "bad.zip")
        import zipfile
        with zipfile.ZipFile(zip_path, "w") as zipf:
            zipf.writestr("../outside.txt", "bad")
        self.assertFalse(self.config.restore_history_from_zip(zip_path))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "outside.txt")))

    def test_clear_history_removes_only_json(self):
        with open(os.path.join(self.data_dir, "keep.txt"), "w", encoding="utf-8") as f:
            f.write("keep")
        count = self.config.clear_history()
        self.assertEqual(count, 1)
        self.assertTrue(os.path.exists(os.path.join(self.data_dir, "keep.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.data_dir, "a.json")))
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: FAIL，报 `AttributeError`。

- [ ] **Step 3: 在 AppConfig 中实现维护方法**

在 `src/core/app_config.py` 的 `AppConfig` 类内追加：

```python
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
```

注意：`import zipfile` 放在方法内，避免模块顶层额外依赖；如实现时放在顶层也没有问题。

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: 全部 PASS。

- [ ] **Step 5: 提交**

```powershell
git add src/core/app_config.py tests/test_app_config.py
git commit -m "feat: 配置服务支持备份恢复与历史清理"
```

---

### Task 5: 设置页容器与常规设置面板

**Files:**
- Create: `src/ui/pages/settings_panels.py`
- Modify: `src/ui/pages/settings_page.py`
- Modify: `src/ui/widgets.py`

**Interfaces:**
- Consumes: `AppConfig` 的方法、`Calculator.reload_formulas()`。
- Produces:
  - `GeneralSettingsPanel(app_config, parent=None)`
  - `SettingsWidget(app_config, calculator, data_manager, parent=None)`
  - `SettingsWidget.open_template_page = pyqtSignal()`
  - `MainWindow._on_settings_changed(config) -> None`

- [ ] **Step 1: 创建设置面板基础文件**

创建 `src/ui/pages/settings_panels.py`，先实现 `GeneralSettingsPanel`：

```python
# -*- coding: utf-8 -*-
"""设置模块分组面板"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFormLayout,
    QFrame, QMessageBox, QGridLayout
)
from PyQt6.QtGui import QFont

from src.ui.components.modern_widgets import (
    ModernButton, ModernLineEdit, ModernComboBox, ModernDoubleSpinBox
)
from src.ui.styles import C, RADIUS


def _panel_card(parent=None):
    card = QFrame(parent)
    card.setStyleSheet(f"""
        QFrame {{
            background: {C['surface']};
            border: 1px solid {C['border_light']};
            border-radius: {RADIUS['card']}px;
        }}
    """)
    return card


def _panel_title(text):
    label = QLabel(text)
    label.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
    label.setStyleSheet(f"color: {C['primary']};")
    return label


class GeneralSettingsPanel(QWidget):
    def __init__(self, app_config, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self._build_ui()
        self.load_values()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        card = _panel_card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(14)
        card_layout.addWidget(_panel_title("报表签名信息"))

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.inputs = {
            "county": ModernLineEdit(),
            "township": ModernLineEdit(),
            "village": ModernLineEdit(),
            "surveyor": ModernLineEdit(),
            "statistician": ModernLineEdit(),
        }
        labels = {
            "county": "县/林场",
            "township": "乡/分场",
            "village": "村/站",
            "surveyor": "默认调查员",
            "statistician": "默认统计员",
        }
        for key, label in labels.items():
            form.addRow(f"<b>{label}</b>", self.inputs[key])
        card_layout.addLayout(form)
        layout.addWidget(card)

        defaults_card = _panel_card()
        defaults_layout = QVBoxLayout(defaults_card)
        defaults_layout.setContentsMargins(24, 20, 24, 20)
        defaults_layout.setSpacing(14)
        defaults_layout.addWidget(_panel_title("录入默认值"))

        grid = QGridLayout()
        grid.setSpacing(12)
        self.default_inputs = {
            "default_species": ModernComboBox(),
            "default_forest_type": ModernComboBox(),
            "default_origin": ModernComboBox(),
            "default_cut_type": ModernComboBox(),
            "default_plot_area": ModernDoubleSpinBox(),
            "default_subcomp_area": ModernDoubleSpinBox(),
            "default_update_level": ModernComboBox(),
            "default_update_method": ModernComboBox(),
        }
        self.default_inputs["default_species"].addItems(["杉木", "松木", "桉树"])
        self.default_inputs["default_forest_type"].addItems(["一般用材林", "生态公益林", "经济林", "薪炭林", "特用林"])
        self.default_inputs["default_origin"].addItems(["人工", "天然", "飞播"])
        self.default_inputs["default_cut_type"].addItems(["皆伐", "主伐", "抚育"])
        self.default_inputs["default_update_level"].addItems(["良", "合格", "不合格"])
        self.default_inputs["default_update_method"].addItems(["人工", "天然", "人工促进天然"])
        self.default_inputs["default_plot_area"].setRange(1, 10000)
        self.default_inputs["default_plot_area"].setSuffix(" m²")
        self.default_inputs["default_subcomp_area"].setRange(0.1, 1000)
        self.default_inputs["default_subcomp_area"].setSuffix(" 公顷")

        default_labels = {
            "default_species": "默认优势树种",
            "default_forest_type": "默认林种",
            "default_origin": "默认起源",
            "default_cut_type": "默认采伐类型",
            "default_plot_area": "默认样地面积",
            "default_subcomp_area": "默认小班面积",
            "default_update_level": "默认更新等级",
            "default_update_method": "默认更新方式",
        }
        for idx, (key, label) in enumerate(default_labels.items()):
            grid.addWidget(QLabel(label), idx // 2, (idx % 2) * 2)
            grid.addWidget(self.default_inputs[key], idx // 2, (idx % 2) * 2 + 1)
        defaults_layout.addLayout(grid)

        btn_row = QHBoxLayout()
        self.btn_save = ModernButton("保存常规设置", color=C["primary"])
        self.btn_restore = ModernButton("恢复默认", color=C["blue"])
        self.btn_save.clicked.connect(self.save_values)
        self.btn_restore.clicked.connect(self.restore_defaults)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_restore)
        btn_row.addStretch()
        defaults_layout.addLayout(btn_row)

        layout.addWidget(defaults_card)
        layout.addStretch()

    def load_values(self):
        general = self.app_config.get_general()
        for key, widget in self.inputs.items():
            widget.setText(str(general.get(key, "")))
        for key, widget in self.default_inputs.items():
            value = general.get(key, "")
            if isinstance(widget, ModernComboBox):
                index = widget.findText(str(value))
                if index >= 0:
                    widget.setCurrentIndex(index)
                else:
                    widget.setCurrentText(str(value))
            else:
                widget.setValue(float(value))

    def collect_values(self):
        values = {}
        for key, widget in self.inputs.items():
            values[key] = widget.text().strip()
        for key, widget in self.default_inputs.items():
            if isinstance(widget, ModernComboBox):
                values[key] = widget.currentText().strip()
            else:
                values[key] = widget.value()
        return values

    def save_values(self):
        ok, errors = self.app_config.set_general(self.collect_values())
        if not ok:
            QMessageBox.warning(self, "校验失败", "\n".join(errors))
            return
        if not self.app_config.save():
            QMessageBox.critical(self, "保存失败", "无法写入配置文件")
            return
        QMessageBox.information(self, "保存成功", "常规设置已保存")

    def restore_defaults(self):
        defaults = self.app_config.default_settings()["general"]
        ok, errors = self.app_config.set_general(defaults)
        if not ok:
            QMessageBox.warning(self, "校验失败", "\n".join(errors))
            return
        self.app_config.save()
        self.load_values()
        QMessageBox.information(self, "恢复成功", "常规设置已恢复默认")
```

注意：文件顶部缺少 `from PyQt6.QtCore import Qt`，实现时必须补上，否则 `Qt.AlignmentFlag` 不可用。后续面板继续往该文件追加。

- [ ] **Step 2: 重构 SettingsWidget**

替换 `src/ui/pages/settings_page.py` 为：

```python
# -*- coding: utf-8 -*-
"""系统设置页 — 分组导航配置中心"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QStackedWidget, QLabel, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from src.ui.styles import C, RADIUS
from src.ui.pages.settings_panels import GeneralSettingsPanel


class SettingsWidget(QWidget):
    open_template_page = pyqtSignal()

    def __init__(self, app_config, calculator, data_manager, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.calculator = calculator
        self.data_manager = data_manager
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 24, 36, 24)
        layout.setSpacing(16)

        title = QLabel("系统设置")
        title.setFont(QFont("Microsoft YaHei", 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C['text_primary']};")
        layout.addWidget(title)

        body = QHBoxLayout()
        body.setSpacing(16)

        self.nav = QListWidget()
        self.nav.setFixedWidth(180)
        self.nav.setStyleSheet(f"""
            QListWidget {{
                background: {C['surface']};
                border: 1px solid {C['border_light']};
                border-radius: {RADIUS['panel']}px;
                font-size: 13px;
                padding: 6px;
            }}
            QListWidget::item {{
                padding: 10px 12px;
                border-radius: 6px;
                margin: 2px 0;
            }}
            QListWidget::item:selected {{
                background: {C['primary_bg']};
                color: {C['primary']};
            }}
        """)
        for text in ["常规设置", "计算参数", "路径与数据", "备份与维护"]:
            item = QListWidgetItem(text)
            item.setSizeHint(Qt.QSize(160, 40))
            self.nav.addItem(item)

        self.stack = QStackedWidget()
        self.stack.addWidget(GeneralSettingsPanel(self.app_config))
        self.stack.addWidget(QLabel("计算参数面板待接入"))
        self.stack.addWidget(QLabel("路径与数据面板待接入"))
        self.stack.addWidget(QLabel("备份与维护面板待接入"))

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        body.addWidget(self.nav)
        body.addWidget(self.stack, 1)
        layout.addLayout(body, 1)
```

- [ ] **Step 3: 修改 MainWindow 构造**

在 `src/ui/widgets.py` 中修改：

```python
from src.core.app_config import AppConfig
```

修改 `__init__` 中核心模块创建：

```python
        self.app_config = AppConfig()
        self.data_manager = DataManager(app_config=self.app_config)
        self.data_manager.create_default_templates()
        self.calculator = Calculator(app_config=self.app_config)
        self.exporter = Exporter(app_config=self.app_config)
```

修改页面创建：

```python
        self.settings_widget = SettingsWidget(
            self.app_config, self.calculator, self.data_manager
        )
```

在 `_connect_signals` 中追加：

```python
        self.app_config.add_listener(self._on_settings_changed)
        self.settings_widget.open_template_page.connect(
            lambda: self.nav_bar.setCurrentRow(1)
        )
```

在 `MainWindow` 类内追加：

```python
    def _on_settings_changed(self, config):
        self.data_manager.set_data_dir(config.resolve_data_dir())
        self.exporter.set_output_dir(config.resolve_report_dir())
        self.exporter.reload_personnel()
        self.calculator.reload_formulas()
        self.home_widget.reports_dir = self.exporter.output_dir
        self.export_widget.lbl_path.setText(self.exporter.output_dir)
        self.home_widget.refresh_stats()
        self.history_widget.refresh_history()
```

注意：`ExportWidget` 当前没有 `app_config`，本任务先不接路径持久化；但 `_on_settings_changed` 中访问 `self.export_widget.lbl_path` 已存在。

- [ ] **Step 4: 手动验证常规设置**

Run: `python -m src.main`
Expected: 左侧“系统设置”可进入；四个分组导航可见；常规设置表单显示默认值；修改“默认调查员”为“张三”并保存，弹出保存成功；检查 `config/app_settings.json` 中存在 `"surveyor": "张三"`。

- [ ] **Step 5: 提交**

```powershell
git add src/ui/pages/settings_panels.py src/ui/pages/settings_page.py src/ui/widgets.py
git commit -m "feat: 设置页重构为分组导航并接入常规设置"
```

---

### Task 6: 计算参数面板

**Files:**
- Modify: `src/ui/pages/settings_panels.py`
- Modify: `src/ui/pages/settings_page.py`

**Interfaces:**
- Consumes: `AppConfig.get_formulas()`、`AppConfig.save_formulas()`、`AppConfig.restore_default_formulas()`。
- Produces: `FormulaSettingsPanel(app_config, calculator, parent=None)`。

- [ ] **Step 1: 实现 FormulaSettingsPanel**

在 `src/ui/pages/settings_panels.py` 末尾追加：

```python
class FormulaSettingsPanel(QWidget):
    def __init__(self, app_config, calculator, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.calculator = calculator
        self._species_cards = {}
        self._build_ui()
        self.load_values()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        for species in ["杉木", "松木", "桉树"]:
            card = _panel_card()
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(20, 16, 20, 16)
            card_layout.setSpacing(10)
            card_layout.addWidget(_panel_title(f"{species}材积参数"))

            params = {}
            row = QHBoxLayout()
            for key in ["a", "b", "c"]:
                from PyQt6.QtWidgets import QDoubleSpinBox
                spin = QDoubleSpinBox()
                spin.setDecimals(10)
                spin.setRange(0.0000000001, 1000)
                spin.setMinimumWidth(150)
                row.addWidget(QLabel(f"{key} ="))
                row.addWidget(spin)
                params[key] = spin
            row.addStretch()
            card_layout.addLayout(row)

            card_layout.addWidget(QLabel("出材率 (%)"))
            output_table = QTableWidget()
            output_table.setColumnCount(2)
            output_table.setHorizontalHeaderLabels(["径阶", "比例"])
            output_table.horizontalHeader().setStretchLastSection(True)
            card_layout.addWidget(output_table)

            card_layout.addWidget(QLabel("规格材率 (%)"))
            spec_table = QTableWidget()
            spec_table.setColumnCount(2)
            spec_table.setHorizontalHeaderLabels(["径阶", "比例"])
            spec_table.horizontalHeader().setStretchLastSection(True)
            card_layout.addWidget(spec_table)

            self._species_cards[species] = {
                "params": params,
                "output_table": output_table,
                "spec_table": spec_table,
                "card": card,
            }
            layout.addWidget(card)

        btn_row = QHBoxLayout()
        self.btn_save = ModernButton("保存计算参数", color=C["primary"])
        self.btn_restore = ModernButton("恢复全部默认", color=C["blue"])
        self.btn_save.clicked.connect(self.save_values)
        self.btn_restore.clicked.connect(self.restore_defaults)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_restore)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        layout.addStretch()

    def load_values(self):
        formulas = self.app_config.get_formulas()
        for species, data in formulas.items():
            card = self._species_cards.get(species)
            if not card:
                continue
            for key, spin in card["params"].items():
                spin.setValue(float(data.get(key, 0)))
            self._fill_rate_table(card["output_table"], data.get("output_rates", {}))
            self._fill_rate_table(card["spec_table"], data.get("spec_rates", {}))

    def _fill_rate_table(self, table, rates):
        table.setRowCount(0)
        for diameter in sorted(rates.keys(), key=_rate_sort_key):
            row = table.rowCount()
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(str(diameter)))
            table.setItem(row, 1, QTableWidgetItem(str(rates[diameter])))

    def collect_values(self):
        config = self.app_config.get_formulas()
        for species, card in self._species_cards.items():
            item = config.setdefault(species, {})
            item["type"] = "binary"
            for key, spin in card["params"].items():
                item[key] = spin.value()
            item["output_rates"] = self._collect_rate_table(card["output_table"])
            item["spec_rates"] = self._collect_rate_table(card["spec_table"])

    def _collect_rate_table(self, table):
        rates = {}
        for row in range(table.rowCount()):
            diameter_item = table.item(row, 0)
            rate_item = table.item(row, 1)
            if diameter_item and diameter_item.text().strip():
                rates[diameter_item.text().strip()] = float(rate_item.text() or 0)
        return rates
        return config

    def save_values(self):
        try:
            config = self.collect_values()
        except (ValueError, AttributeError):
            QMessageBox.warning(self, "校验失败", "比例必须为数字")
            return
        if not self.app_config.save_formulas(config):
            QMessageBox.warning(self, "校验失败", "计算参数格式不正确")
            return
        self.calculator.reload_formulas()
        QMessageBox.information(self, "保存成功", "计算参数已保存并立即生效")

    def restore_defaults(self):
        self.app_config.restore_default_formulas()
        self.calculator.reload_formulas()
        self.load_values()
        QMessageBox.information(self, "恢复成功", "计算参数已恢复默认")
```

在文件顶部导入 `QTableWidget`、`QTableWidgetItem`、`QHeaderView`：

```python
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFormLayout,
    QFrame, QMessageBox, QGridLayout, QTableWidget,
    QTableWidgetItem, QHeaderView
)
```

在文件末尾追加辅助函数：

```python
def _rate_sort_key(value):
    try:
        return (0, int(value))
    except (TypeError, ValueError):
        return (1, value)
```


- [ ] **Step 2: 接入设置页**

在 `src/ui/pages/settings_page.py` 中修改：

```python
from src.ui.pages.settings_panels import GeneralSettingsPanel, FormulaSettingsPanel
```

替换：

```python
        self.stack.addWidget(QLabel("计算参数面板待接入"))
```

为：

```python
        self.stack.addWidget(FormulaSettingsPanel(self.app_config, self.calculator))
```

- [ ] **Step 3: 手动验证计算参数**

Run: `python -m src.main`
Expected: 计算参数分组显示杉木、松木、桉树卡片；修改杉木 `a` 为 `0.0001` 并保存，提示立即生效；`config/formulas.json` 中杉木 `a` 已更新。

- [ ] **Step 4: 提交**

```powershell
git add src/ui/pages/settings_panels.py src/ui/pages/settings_page.py
git commit -m "feat: 设置页支持计算参数编辑与恢复默认"
```

---

### Task 7: 路径与数据面板

**Files:**
- Modify: `src/ui/pages/settings_panels.py`
- Modify: `src/ui/pages/settings_page.py`

**Interfaces:**
- Consumes: `AppConfig.resolve_data_dir()`、`AppConfig.resolve_report_dir()`、`AppConfig.resolve_template_dir()`。
- Produces: `PathSettingsPanel(app_config, parent=None)`，保存后通过 `AppConfig.save()` 通知主窗口。

- [ ] **Step 1: 实现 PathSettingsPanel**

在 `src/ui/pages/settings_panels.py` 末尾追加：

```python
class PathSettingsPanel(QWidget):
    def __init__(self, app_config, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self._build_ui()

    def _build_ui(self):
        from PyQt6.QtWidgets import QFileDialog
        self._file_dialog = QFileDialog

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        card = _panel_card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(14)
        card_layout.addWidget(_panel_title("数据与报表目录"))

        self.path_inputs = {
            "data_dir": ModernLineEdit(),
            "report_dir": ModernLineEdit(),
        }
        path_labels = {
            "data_dir": "历史数据目录",
            "report_dir": "报表输出目录",
        }
        for key, label in path_labels.items():
            row = QHBoxLayout()
            row.addWidget(QLabel(f"<b>{label}</b>"))
            row.addWidget(self.path_inputs[key], 1)
            choose = ModernButton("选择目录", color=C["blue"])
            choose.setFixedHeight(34)
            choose.clicked.connect(lambda _=False, k=key: self._choose_path(k))
            row.addWidget(choose)
            card_layout.addLayout(row)

        template_row = QHBoxLayout()
        template_row.addWidget(QLabel("<b>模板目录</b>"))
        self.lbl_template = QLabel(self.app_config.resolve_template_dir() or "由模板管理页维护")
        self.lbl_template.setStyleSheet(f"color: {C['text_secondary']};")
        self.lbl_template.setWordWrap(True)
        template_row.addWidget(self.lbl_template, 1)
        btn_template = ModernButton("前往模板管理", color=C["teal"])
        btn_template.setFixedHeight(34)
        btn_template.clicked.connect(self._open_template_page)
        template_row.addWidget(btn_template)
        card_layout.addLayout(template_row)

        btn_row = QHBoxLayout()
        self.btn_save = ModernButton("保存路径设置", color=C["primary"])
        self.btn_save.clicked.connect(self.save_values)
        btn_row.addWidget(self.btn_save)
        btn_row.addStretch()
        card_layout.addLayout(btn_row)

        layout.addWidget(card)
        layout.addStretch()

    def load_values(self):
        paths = self.app_config.get_paths()
        self.path_inputs["data_dir"].setText(str(paths.get("data_dir", "data")))
        self.path_inputs["report_dir"].setText(str(paths.get("report_dir", "dist/reports")))
        self.lbl_template.setText(self.app_config.resolve_template_dir() or "由模板管理页维护")

    def _choose_path(self, key):
        current = self.app_config.resolve_path(self.path_inputs[key].text())
        selected = self._file_dialog.getExistingDirectory(self, "选择目录", current or self.app_config.base_dir)
        if selected:
            self.path_inputs[key].setText(selected)

    def _open_template_page(self):
        from src.ui.pages.settings_page import SettingsWidget
        widget = self.parent()
        while widget is not None and not isinstance(widget, SettingsWidget):
            widget = widget.parent()
        if widget is not None:
            widget.open_template_page.emit()

    def save_values(self):
        values = {
            "data_dir": self.path_inputs["data_dir"].text().strip(),
            "report_dir": self.path_inputs["report_dir"].text().strip(),
            "template_dir": self.app_config.get_paths().get("template_dir", ""),
        }
        ok, errors = self.app_config.set_paths(values)
        if not ok:
            QMessageBox.warning(self, "校验失败", "\n".join(errors))
            return
        if not self.app_config.save():
            QMessageBox.critical(self, "保存失败", "无法写入配置文件")
            return
        self.load_values()
        QMessageBox.information(self, "保存成功", "路径设置已保存并同步到当前程序")
```

注意：`SettingsWidget.open_template_page` 信号已存在；如果 `PathSettingsPanel` 不是 `SettingsWidget` 直接子对象，向上查找父级的方式可用。

- [ ] **Step 2: 接入设置页**

在 `src/ui/pages/settings_page.py` 中修改导入：

```python
from src.ui.pages.settings_panels import (
    GeneralSettingsPanel, FormulaSettingsPanel, PathSettingsPanel
)
```

替换：

```python
        self.stack.addWidget(QLabel("路径与数据面板待接入"))
```

为：

```python
        path_panel = PathSettingsPanel(self.app_config)
        self.stack.addWidget(path_panel)
```

- [ ] **Step 3: 手动验证路径**

Run: `python -m src.main`
Expected: 路径与数据分组显示两个可编辑目录；点击“选择目录”可修改；保存后弹出成功；重启程序后路径仍为新值；设置页保存会同步导出页显示路径。

- [ ] **Step 4: 提交**

```powershell
git add src/ui/pages/settings_panels.py src/ui/pages/settings_page.py
git commit -m "feat: 设置页支持数据与报表目录管理"
```

---

### Task 8: 备份与维护面板

**Files:**
- Modify: `src/ui/pages/settings_panels.py`
- Modify: `src/ui/pages/settings_page.py`

**Interfaces:**
- Consumes: `AppConfig.backup_history_to_zip()`、`AppConfig.restore_history_from_zip()`、`AppConfig.clear_history()`、`DataManager.create_default_templates()`。
- Produces: `MaintenanceSettingsPanel(app_config, data_manager, parent=None)`。

- [ ] **Step 1: 实现 MaintenanceSettingsPanel**

在 `src/ui/pages/settings_panels.py` 末尾追加：

```python
class MaintenanceSettingsPanel(QWidget):
    def __init__(self, app_config, data_manager, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.data_manager = data_manager
        self._build_ui()

    def _build_ui(self):
        from PyQt6.QtWidgets import QFileDialog
        self._file_dialog = QFileDialog

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        card = _panel_card()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(12)
        card_layout.addWidget(_panel_title("数据维护"))

        self.btn_backup = ModernButton("立即备份历史数据", color=C["primary"])
        self.btn_restore = ModernButton("从备份恢复", color=C["blue"])
        self.btn_clear = ModernButton("清理全部历史", color=C["error"])
        self.btn_recreate = ModernButton("重新生成默认模板", color=C["teal"])
        self.btn_restore_settings = ModernButton("恢复全部默认设置", color=C["warning"])

        self.btn_backup.clicked.connect(self._backup)
        self.btn_restore.clicked.connect(self._restore)
        self.btn_clear.clicked.connect(self._clear_history)
        self.btn_recreate.clicked.connect(self._recreate_templates)
        self.btn_restore_settings.clicked.connect(self._restore_settings)

        for button in [self.btn_backup, self.btn_restore, self.btn_clear,
                       self.btn_recreate, self.btn_restore_settings]:
            card_layout.addWidget(button)

        about = QLabel(
            "伐区调查管理系统 V3.0\n"
            "本地存储 · 离线运行 · 标准报表导出"
        )
        about.setStyleSheet(f"color: {C['text_muted']};")
        about.setWordWrap(True)
        card_layout.addWidget(about)

        layout.addWidget(card)
        layout.addStretch()

    def _backup(self):
        path, _ = self._file_dialog.getSaveFileName(
            self, "选择备份保存路径", "Forestry_Backup.zip", "Zip Files (*.zip)"
        )
        if not path:
            return
        if self.app_config.backup_history_to_zip(path):
            QMessageBox.information(self, "备份成功", f"备份已保存至:\n{path}")
        else:
            QMessageBox.critical(self, "备份失败", "无法写入备份文件")

    def _restore(self):
        path, _ = self._file_dialog.getOpenFileName(
            self, "选择备份文件", "", "Zip Files (*.zip)"
        )
        if not path:
            return
        reply = QMessageBox.question(
            self, "确认恢复",
            "恢复备份会覆盖当前历史数据目录中的同名 JSON 文件，是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if self.app_config.restore_history_from_zip(path):
            QMessageBox.information(self, "恢复成功", "历史数据已恢复")
        else:
            QMessageBox.critical(self, "恢复失败", "备份文件无效或包含不安全路径")

    def _clear_history(self):
        reply = QMessageBox.question(
            self, "确认清理",
            "确定要删除历史数据目录中的所有 JSON 记录吗？此操作不可恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        count = self.app_config.clear_history()
        QMessageBox.information(self, "清理完成", f"已删除 {count} 条历史记录")

    def _recreate_templates(self):
        self.data_manager.create_default_templates()
        QMessageBox.information(self, "模板已生成", "缺失的默认 Excel 模板已补全")

    def _restore_settings(self):
        reply = QMessageBox.question(
            self, "确认恢复默认",
            "将恢复常规设置、路径和公式参数，但不会删除历史数据，是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.app_config.restore_default_settings()
        self.app_config.restore_default_formulas()
        QMessageBox.information(self, "恢复完成", "设置已恢复默认")
```

- [ ] **Step 2: 接入设置页**

在 `src/ui/pages/settings_page.py` 中修改导入：

```python
from src.ui.pages.settings_panels import (
    GeneralSettingsPanel, FormulaSettingsPanel, PathSettingsPanel,
    MaintenanceSettingsPanel
)
```

替换：

```python
        self.stack.addWidget(QLabel("备份与维护面板待接入"))
```

为：

```python
        self.stack.addWidget(MaintenanceSettingsPanel(self.app_config, self.data_manager))
```

- [ ] **Step 3: 手动验证备份维护**

Run: `python -m src.main`
Expected: 备份与维护分组可执行备份、恢复、清理、重新生成模板、恢复默认；恢复默认后 `config/app_settings.json` 和 `config/formulas.json` 回到默认值，历史数据仍存在。

- [ ] **Step 4: 提交**

```powershell
git add src/ui/pages/settings_panels.py src/ui/pages/settings_page.py
git commit -m "feat: 设置页支持备份恢复与数据维护"
```

---

### Task 9: 录入默认值接入

**Files:**
- Modify: `src/ui/components/subcomp_manager.py`
- Modify: `src/ui/pages/subcomp_card.py`
- Modify: `src/ui/pages/data_entry_page.py`

**Interfaces:**
- Consumes: `AppConfig.get_general()`。
- Produces: `SubcompManager(app_config=None, parent=None)`、`SubcompCard(subcomp_id=1, data_manager=None, app_config=None, parent=None)`。

- [ ] **Step 1: 修改 SubcompCard 支持默认值**

在 `src/ui/pages/subcomp_card.py` 中修改 `__init__`：

```python
    def __init__(self, subcomp_id=1, data_manager=None, app_config=None, parent=None):
        super().__init__(parent)
        self.subcomp_id = subcomp_id
        self.data_manager = data_manager
        self.app_config = app_config
        self._setup_ui()
        self._apply_default_settings()
```

在 `SubcompCard` 类内追加：

```python
    def _apply_default_settings(self):
        if self.app_config is None:
            return
        general = self.app_config.get_general()
        text_defaults = {
            "县(林场)": general.get("county", ""),
            "乡(分场)": general.get("township", ""),
            "村(站)": general.get("village", ""),
            "优势树种": general.get("default_species", ""),
            "林种": general.get("default_forest_type", ""),
            "起源": general.get("default_origin", ""),
            "采伐类型": general.get("default_cut_type", ""),
        }
        for key, value in text_defaults.items():
            widget = self.inputs_basic.get(key)
            if widget is None or not value:
                continue
            if isinstance(widget, ModernComboBox):
                index = widget.findText(str(value))
                if index >= 0:
                    widget.setCurrentIndex(index)
                else:
                    widget.setCurrentText(str(value))
            elif isinstance(widget, ModernLineEdit):
                widget.setText(str(value))

        try:
            self.inp_plot_area.setValue(float(general.get("default_plot_area", 600)))
        except (TypeError, ValueError):
            pass
        try:
            self.inputs_basic["小班面积(公顷)"].setValue(
                float(general.get("default_subcomp_area", 0.2))
            )
        except (TypeError, ValueError):
            pass

        update_defaults = {
            "更新等级": general.get("default_update_level", ""),
            "更新方式": general.get("default_update_method", ""),
        }
        for key, value in update_defaults.items():
            widget = self.inputs_update.get(key)
            if widget is None or not value:
                continue
            index = widget.findText(str(value))
            if index >= 0:
                widget.setCurrentIndex(index)
            else:
                widget.setCurrentText(str(value))
```

- [ ] **Step 2: 修改 SubcompManager**

在 `src/ui/components/subcomp_manager.py` 中修改：

```python
    def __init__(self, app_config=None, parent=None):
        super().__init__(parent)
        self.app_config = app_config
        self.subcomps = []
        self._setup_ui()
```

修改 `add_subcomp`：

```python
        subcomp_card = SubcompCard(
            subcomp_id=subcomp_id,
            data_manager=None,
            app_config=self.app_config,
        )
```

移除 `add_subcomp` 中覆盖小班面积的逻辑：

```python
        # 设置不同的小班面积（公顷），标准地面积保持600m²不变
        # 根据广西田林县实际，小班面积通常在0.1-5公顷之间
        base_area = 0.1 + (subcomp_id - 1) * 0.1  # 0.1, 0.2, 0.3... 公顷
        if hasattr(subcomp_card, 'inputs_basic') and '小班面积(公顷)' in subcomp_card.inputs_basic:
            subcomp_card.inputs_basic['小班面积(公顷)'].setValue(base_area)
```

- [ ] **Step 3: 修改 DataEntryWidget**

在 `src/ui/pages/data_entry_page.py` 中修改：

```python
        self.subcomp_manager = SubcompManager(
            app_config=self.data_manager.app_config if self.data_manager else None
        )
```

- [ ] **Step 4: 手动验证录入默认值**

Run: `python -m src.main`
Expected: 数据录入页新增小班后，县/林场、优势树种、样地面积、小班面积、更新等级等使用常规设置中的默认值；修改设置保存后，重新打开数据录入页新增小班也使用新默认值。

- [ ] **Step 5: 提交**

```powershell
git add src/ui/components/subcomp_manager.py src/ui/pages/subcomp_card.py src/ui/pages/data_entry_page.py
git commit -m "feat: 录入页使用常规设置默认值"
```

---

### Task 10: 导出路径持久化与报表页脚人员

**Files:**
- Modify: `src/ui/pages/export_page.py`
- Modify: `src/ui/widgets.py`
- Modify: `src/core/exporter.py`
- Test: `tests/test_app_config.py`

**Interfaces:**
- Consumes: `AppConfig.set_paths()`、`AppConfig.save()`、`Exporter.reload_personnel()`。
- Produces: `ExportWidget(exporter, app_config=None, parent=None)`。

- [ ] **Step 1: 写失败测试**

在 `tests/test_app_config.py` 末尾追加：

```python
class TestExporterPersonnelFooter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = AppConfig(base_dir=self.tmp.name)
        self.config.set_general({"surveyor": "调查员甲", "statistician": "统计员乙"})
        self.config.set_paths({"data_dir": "data", "report_dir": "reports"})
        self.config.save()

    def test_reload_personnel_updates_attributes(self):
        from src.core.exporter import Exporter
        exporter = Exporter(app_config=self.config)
        self.assertEqual(exporter.surveyor, "调查员甲")
        self.assertEqual(exporter.statistician, "统计员乙")
        self.config.set_general({"surveyor": "调查员丙", "statistician": "统计员丁"})
        self.config.save()
        exporter.reload_personnel()
        self.assertEqual(exporter.surveyor, "调查员丙")
        self.assertEqual(exporter.statistician, "统计员丁")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: FAIL，报 `TypeError: __init__() got an unexpected keyword argument 'app_config'`。

- [ ] **Step 3: 修改 Exporter 页脚**

在 `src/core/exporter.py` 中修改 `_draw_footer`：

```python
        canvas.drawString(2.5 * cm, 1.5 * cm, f"统计员：{self.statistician}")
```

修改 `_draw_registration_footer`：

```python
        canvas.drawString(2.5 * cm, 1.2 * cm, f"调查员：{self.surveyor}")
```

- [ ] **Step 4: 修改 ExportWidget**

在 `src/ui/pages/export_page.py` 中修改 `__init__`：

```python
    def __init__(self, exporter, app_config=None, parent=None):
        super().__init__(parent)
        self.exporter = exporter
        self.app_config = app_config
        self._setup_ui()
```

修改 `change_export_path`：

```python
    def change_export_path(self):
        dir_path = QFileDialog.getExistingDirectory(self, "选择报表保存文件夹", self.exporter.output_dir)
        if not dir_path:
            return
        if self.app_config is not None:
            ok, errors = self.app_config.set_paths({
                "data_dir": self.app_config.get_paths().get("data_dir", "data"),
                "report_dir": dir_path,
                "template_dir": self.app_config.get_paths().get("template_dir", ""),
            })
            if not ok:
                QMessageBox.warning(self, "校验失败", "\n".join(errors))
                return
            self.app_config.save()
            self.exporter.set_output_dir(self.app_config.resolve_report_dir())
        else:
            self.exporter.set_output_dir(dir_path)
        self.lbl_path.setText(self.exporter.output_dir)
        QMessageBox.information(self, "路径已更改", f"报表导出路径已设置为:\n{self.exporter.output_dir}")
```

- [ ] **Step 5: 修改 MainWindow**

在 `src/ui/widgets.py` 中修改：

```python
        self.export_widget = ExportWidget(self.exporter, app_config=self.app_config)
```

- [ ] **Step 6: 运行测试并手动验证**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: 全部 PASS。

Run: `python -m src.main`
Expected: 导出页“更改路径”后重启仍保持；常规设置中的调查员、统计员出现在导出的登记表/汇总表页脚。

- [ ] **Step 7: 提交**

```powershell
git add src/core/exporter.py src/ui/pages/export_page.py src/ui/widgets.py tests/test_app_config.py
git commit -m "feat: 导出路径持久化并接入报表页脚人员"
```

---

### Task 11: 全量回归验证

**Files:**
- 不新增、不修改业务文件。

**Interfaces:**
- 无。

- [ ] **Step 1: 运行全部单元测试**

Run: `python -m unittest discover -s tests -p "test_*.py" -v`
Expected: 全部 PASS。

- [ ] **Step 2: 启动程序冒烟验证**

Run: `python -m src.main`
Expected: 首页、模板库、数据录入、计算结果、图表分析、历史记录、报表导出、桉树专项、操作指引、系统设置均可切换。

- [ ] **Step 3: 验证设置闭环**

Expected:
1. 常规设置保存后，新小班默认值生效。
2. 计算参数保存后立即影响计算结果。
3. 路径保存后重启仍生效。
4. 备份 ZIP 可恢复。
5. 恢复默认设置不删除历史数据。

- [ ] **Step 4: 验证报表导出回归**

Expected: 使用 `data/` 下已有 JSON 记录加载并计算，选择“登记簿、汇总表、按树种、统计表”至少各导出一次，PDF 文件生成到报表目录且无异常。

- [ ] **Step 5: 检查工作区**

Run: `git status --short`
Expected: 只保留用户原有的 `src/ui/components/modern_widgets.py` 未提交改动；本计划所有任务均已提交。

---

## Self-Review

- 设计文档中的四组设置均已有对应任务：常规设置 Task 5，计算参数 Task 6，路径与数据 Task 7，备份与维护 Task 8。
- 数据流要求已覆盖：Task 3 接入运行时对象，Task 5 主窗口监听配置变化，Task 9 接入录入默认值，Task 10 接入导出页和报表页脚。
- 打包模式路径由 Task 1 `_default_base_dir` 和 Task 3 `package_templates_dir` 覆盖。
- 无占位符；所有测试命令、预期结果、提交命令均已写明。
- 接口名称在任务间一致：`AppConfig`、`Calculator.reload_formulas`、`DataManager.set_data_dir`、`Exporter.set_output_dir`、`ExportWidget(app_config=...)`。
