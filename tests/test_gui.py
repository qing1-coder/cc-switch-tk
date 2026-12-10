# -*- coding: utf-8 -*-
"""图形界面冒烟测试（需要可用的显示环境）。"""

import json
import os
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cc_switch import core  # noqa: E402

try:
    import tkinter  # noqa: F401
    HAS_TK = True
except Exception:
    HAS_TK = False

HAS_DISPLAY = (
    sys.platform in ("win32", "darwin")
    or bool(os.environ.get("DISPLAY"))
    or bool(os.environ.get("WAYLAND_DISPLAY"))
)

from test_core import TempPaths, write_json  # noqa: E402


@unittest.skipUnless(HAS_TK and HAS_DISPLAY, "需要 Tkinter 和图形显示环境")
class GuiSmokeTest(unittest.TestCase):
    def setUp(self):
        from cc_switch import gui
        self.gui = gui
        self.t = TempPaths()
        write_json(self.t.paths.settings, {
            "env": {
                "ANTHROPIC_BASE_URL": "https://a.example",
                "ANTHROPIC_AUTH_TOKEN": "token-a",
                "ANTHROPIC_MODEL": "model-a",
                "PATH": "/usr/bin",
            },
            "model": "haiku",
        })
        write_json(self.t.paths.profiles, {
            "version": 2,
            "profiles": [
                {"id": "aaa", "name": "A", "env": {
                    "ANTHROPIC_BASE_URL": "https://a.example",
                    "ANTHROPIC_AUTH_TOKEN": "token-a",
                    "ANTHROPIC_MODEL": "model-a",
                }, "model": "haiku", "updated": "2026-01-01 00:00:00"},
                {"id": "bbb", "name": "B", "env": {
                    "ANTHROPIC_BASE_URL": "https://b.example",
                    "ANTHROPIC_AUTH_TOKEN": "token-b",
                    "ANTHROPIC_MODEL": "model-b",
                }, "model": "sonnet", "updated": "2026-01-01 00:00:00",
                    "last_test": {"ok": True, "status": 200, "ms": 12,
                                  "model": "model-b"}},
            ],
        })
        self.app = gui.App(paths=self.t.paths)
        self.app.withdraw()
        self.app.update()

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass
        self.t.cleanup()

    def test_initial_state(self):
        app = self.app
        self.assertEqual(len(app.tree.get_children()), 2)
        self.assertEqual(app.active_id, "aaa")
        self.assertEqual(app.sel_id, "aaa")
        self.assertEqual(app.var_url.get(), "https://a.example")
        self.assertIn("当前生效", app.lbl_state.cget("text"))
        self.assertIn("未测试", app.lbl_test.cget("text"))
        # 切到有 last_test 的 B，应显示上次测试结果
        app.tree.selection_set("bbb")
        app.on_row_selected()
        self.assertIn("正常", app.lbl_test.cget("text"))

    def test_apply_writes_settings_and_backup(self):
        app = self.app
        app.tree.selection_set("bbb")
        app.on_row_selected()
        self.assertEqual(app.sel_id, "bbb")
        app.var_name.set("B 改名")
        app.on_apply()

        settings = core.read_json(self.t.paths.settings)
        self.assertEqual(settings["env"]["ANTHROPIC_BASE_URL"], "https://b.example")
        self.assertEqual(settings["env"]["ANTHROPIC_AUTH_TOKEN"], "token-b")
        self.assertEqual(settings["env"]["PATH"], "/usr/bin")
        self.assertEqual(settings["model"], "sonnet")
        self.assertEqual(app.active_id, "bbb")

        backups = list(self.t.paths.backup_dir.glob("settings-*.json"))
        self.assertEqual(len(backups), 1)

        profiles = core.load_profiles(self.t.paths)
        names = {p["id"]: p["name"] for p in profiles}
        self.assertEqual(names["bbb"], "B 改名")

    def test_switching_selection_saves_dirty_form(self):
        app = self.app
        app.var_name.set("A 改名")
        app.tree.selection_set("bbb")
        app.on_row_selected()
        profiles = core.load_profiles(self.t.paths)
        names = {p["id"]: p["name"] for p in profiles}
        self.assertEqual(names["aaa"], "A 改名")

    def test_collect_form_reports_bad_env_line(self):
        app = self.app
        app._set_text("NOT A VALID LINE\nGOOD=1")
        name, env, _model, errors = app.collect_form()
        self.assertEqual(name, "A")
        self.assertEqual(env.get("GOOD"), "1")
        self.assertEqual(len(errors), 1)

    def test_connectivity_test_updates_profile(self):
        app = self.app
        app.tree.selection_set("bbb")
        app.on_row_selected()
        result = {"ok": True, "status": 200, "ms": 33,
                  "model": "model-b", "detail": ""}
        with mock.patch.object(self.gui.core, "test_profile_connection",
                               return_value=result):
            app.on_test()
        self.assertTrue(app.testing)
        deadline = time.time() + 5
        while app.testing and time.time() < deadline:
            app.update()
            time.sleep(0.02)
        self.assertFalse(app.testing)
        self.assertIn("33 ms", app.lbl_test.cget("text"))
        profiles = core.load_profiles(self.t.paths)
        saved = {p["id"]: p for p in profiles}["bbb"]
        self.assertEqual(saved["last_test"]["ms"], 33)

    def test_delete_requires_selection(self):
        app = self.app
        # 没有选择时什么都不做，也不应崩溃
        app.sel_id = None
        app.on_delete()
        self.assertEqual(len(app.profiles), 2)


if __name__ == "__main__":
    unittest.main()