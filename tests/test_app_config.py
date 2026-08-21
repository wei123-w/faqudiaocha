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
