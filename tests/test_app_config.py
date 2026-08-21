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

    def test_exporter_footers_include_personnel(self):
        from unittest.mock import Mock
        from src.core.exporter import Exporter
        self.config.set_general({"surveyor": "王调查", "statistician": "赵统计"})
        self.config.save()
        exporter = Exporter(app_config=self.config)

        canvas = Mock()
        exporter._draw_footer(canvas, Mock(pagesize=(841.89, 595.28)))
        strings = [arg for call in canvas.drawString.call_args_list for arg in call.args if isinstance(arg, str)]
        self.assertTrue(any("统计员：赵统计" in s for s in strings))

        canvas.reset_mock()
        exporter._draw_registration_footer(canvas, Mock())
        strings = [arg for call in canvas.drawString.call_args_list for arg in call.args if isinstance(arg, str)]
        self.assertTrue(any("调查员：王调查" in s for s in strings))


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
