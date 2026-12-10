# -*- coding: utf-8 -*-
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cc_switch import core  # noqa: E402


class TempPaths:
    """在临时目录中创建一套 Paths。"""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.paths = core.Paths(
            claude_dir=self.root / "claude",
            settings=self.root / "claude" / "settings.json",
            config_dir=self.root / "config",
            profiles=self.root / "config" / "profiles.json",
            backup_dir=self.root / "claude" / "backups" / "cc-switch",
        )

    def cleanup(self):
        self._tmp.cleanup()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class PathsTest(unittest.TestCase):
    def test_env_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "CC_SWITCH_CONFIG_DIR": os.path.join(tmp, "ccs"),
                "CLAUDE_CONFIG_DIR": os.path.join(tmp, "claude"),
            }
            with mock.patch.dict(os.environ, env, clear=False):
                paths = core.default_paths()
            self.assertEqual(paths.config_dir, Path(tmp) / "ccs")
            self.assertEqual(paths.settings, Path(tmp) / "claude" / "settings.json")
            self.assertEqual(paths.profiles, Path(tmp) / "ccs" / "profiles.json")
            self.assertEqual(paths.backup_dir,
                             Path(tmp) / "claude" / "backups" / "cc-switch")

    def test_windows_appdata(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"APPDATA": tmp}
            with mock.patch.dict(os.environ, env, clear=False):
                os.environ.pop("CC_SWITCH_CONFIG_DIR", None)
                with mock.patch.object(core.sys, "platform", "win32"):
                    paths = core.default_paths()
            self.assertEqual(paths.config_dir, Path(tmp) / "cc-switch")


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.t = TempPaths()

    def tearDown(self):
        self.t.cleanup()

    def test_apply_replaces_only_managed_keys(self):
        write_json(self.t.paths.settings, {
            "env": {
                "ANTHROPIC_BASE_URL": "https://old.example",
                "ANTHROPIC_AUTH_TOKEN": "old-token",
                "ANTHROPIC_OLD_KEY": "stale",
                "PATH": "/usr/bin",
                "NODE_PATH": "/opt/node",
            },
            "model": "sonnet",
            "other": {"keep": True},
        })
        profile = core.new_profile(name="new", env={
            "ANTHROPIC_BASE_URL": "https://new.example",
            "ANTHROPIC_AUTH_TOKEN": "new-token",
            "CLAUDE_CODE_SUBAGENT_MODEL": "m1",
            "NOT_MANAGED": "ignored",
        }, model="haiku")

        backup = core.apply_profile(profile, self.t.paths)
        self.assertIsNotNone(backup)
        self.assertTrue(Path(backup).exists())

        data = core.read_json(self.t.paths.settings)
        self.assertEqual(data["env"]["ANTHROPIC_BASE_URL"], "https://new.example")
        self.assertEqual(data["env"]["ANTHROPIC_AUTH_TOKEN"], "new-token")
        self.assertEqual(data["env"]["CLAUDE_CODE_SUBAGENT_MODEL"], "m1")
        self.assertNotIn("ANTHROPIC_OLD_KEY", data["env"])
        self.assertNotIn("NOT_MANAGED", data["env"])
        self.assertEqual(data["env"]["PATH"], "/usr/bin")
        self.assertEqual(data["env"]["NODE_PATH"], "/opt/node")
        self.assertEqual(data["model"], "haiku")
        self.assertEqual(data["other"], {"keep": True})

        # 已有文件的权限位会被保留（这里写入时是 644）
        if os.name == "posix":
            mode = stat.S_IMODE(os.stat(self.t.paths.settings).st_mode)
            self.assertEqual(mode, 0o644)

    def test_new_settings_file_is_private(self):
        profile = core.new_profile(name="p", env={"ANTHROPIC_BASE_URL": "u"})
        core.apply_profile(profile, self.t.paths)
        if os.name == "posix":
            mode = stat.S_IMODE(os.stat(self.t.paths.settings).st_mode)
            self.assertEqual(mode, 0o600)

    def test_empty_model_keeps_original(self):
        write_json(self.t.paths.settings, {"env": {}, "model": "sonnet"})
        profile = core.new_profile(name="p", env={"ANTHROPIC_BASE_URL": "u"})
        core.apply_profile(profile, self.t.paths)
        self.assertEqual(core.read_json(self.t.paths.settings)["model"], "sonnet")

    def test_empty_managed_values_are_dropped(self):
        write_json(self.t.paths.settings, {
            "env": {"ANTHROPIC_BASE_URL": "u", "PATH": "p"},
        })
        profile = core.new_profile(name="p", env={"ANTHROPIC_BASE_URL": ""})
        core.apply_profile(profile, self.t.paths)
        data = core.read_json(self.t.paths.settings)
        self.assertEqual(data["env"], {"PATH": "p"})

    def test_backup_pruning(self):
        write_json(self.t.paths.settings, {"env": {}})
        self.t.paths.backup_dir.mkdir(parents=True)
        for i in range(60):
            (self.t.paths.backup_dir /
             ("settings-20200101-000000-%03d.json" % i)).write_text("{}")
        core.backup_settings(self.t.paths)
        files = [f for f in os.listdir(self.t.paths.backup_dir)
                 if f.endswith(".json")]
        self.assertEqual(len(files), core.BACKUP_KEEP)

    def test_atomic_write_leaves_no_temp_files(self):
        target = self.t.root / "x" / "data.json"
        core.atomic_write_json(target, {"a": 1})
        self.assertEqual(core.read_json(target), {"a": 1})
        leftovers = [f for f in os.listdir(target.parent)
                     if f.startswith(".cc-switch-")]
        self.assertEqual(leftovers, [])


class ProfilesTest(unittest.TestCase):
    def setUp(self):
        self.t = TempPaths()

    def tearDown(self):
        self.t.cleanup()

    def test_first_run_imports_current_settings(self):
        write_json(self.t.paths.settings, {
            "env": {"ANTHROPIC_BASE_URL": "u", "PATH": "p"},
            "model": "sonnet",
        })
        profiles = core.load_profiles(self.t.paths)
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0]["env"],
                         {"ANTHROPIC_BASE_URL": "u"})
        self.assertEqual(profiles[0]["model"], "sonnet")
        self.assertTrue(self.t.paths.profiles.exists())

    def test_roundtrip_preserves_last_test(self):
        profiles = [core.new_profile("a", {"ANTHROPIC_MODEL": "m"}, "haiku")]
        profiles[0]["last_test"] = {"ok": True, "ms": 12, "model": "m"}
        core.save_profiles(profiles, self.t.paths)
        loaded = core.load_profiles(self.t.paths)
        self.assertEqual(loaded[0]["last_test"], profiles[0]["last_test"])
        self.assertEqual(loaded[0]["env"], {"ANTHROPIC_MODEL": "m"})

    def test_find_profile_by_name_and_id(self):
        p = core.new_profile("DeepSeek")
        profiles = [p]
        self.assertIs(core.find_profile(profiles, p["id"]), p)
        self.assertIs(core.find_profile(profiles, "deepseek"), p)
        self.assertIsNone(core.find_profile(profiles, "nope"))

    def test_active_profile_ignores_non_managed_env_and_model(self):
        write_json(self.t.paths.settings, {
            "env": {"ANTHROPIC_BASE_URL": "u", "PATH": "p"},
            "model": "haiku",
        })
        match = core.new_profile("match", {
            "ANTHROPIC_BASE_URL": "u",
            "SOME_THING": "ignored",
        }, "haiku")
        other_model = core.new_profile("other", {
            "ANTHROPIC_BASE_URL": "u",
        }, "sonnet")
        profiles = [other_model, match]
        self.assertEqual(core.active_profile_id(profiles, self.t.paths),
                         match["id"])


class EnvTextTest(unittest.TestCase):
    def test_parse(self):
        env, errors = core.parse_env_text(
            "# comment\nA=1\n\n B = two words \nbad line\n1BAD=x\nC=\n")
        self.assertEqual(env, {"A": "1", "B": "two words"})
        self.assertEqual(len(errors), 2)

    def test_format_excludes(self):
        text = core.format_env_text(
            {"B": "2", "A": "1", "ANTHROPIC_BASE_URL": "u"},
            exclude=("ANTHROPIC_BASE_URL",))
        self.assertEqual(text, "A=1\nB=2")


class EndpointTest(unittest.TestCase):
    def test_endpoint(self):
        self.assertEqual(core.messages_endpoint("https://x/anthropic"),
                         "https://x/anthropic/v1/messages")
        self.assertEqual(core.messages_endpoint("https://x/v1/"),
                         "https://x/v1/messages")
        self.assertEqual(core.messages_endpoint("https://x/v1/messages"),
                         "https://x/v1/messages")
        self.assertEqual(core.messages_endpoint(""), "")

    def test_test_model_priority(self):
        self.assertEqual(core.test_model({
            "ANTHROPIC_DEFAULT_SONNET_MODEL": "s",
            "ANTHROPIC_MODEL": "m",
        }), "m")

    def test_missing_base_url(self):
        result = core.test_profile_connection({"ANTHROPIC_MODEL": "m"})
        self.assertFalse(result["ok"])
        self.assertIn("API 地址", result["detail"])


class _Handler(BaseHTTPRequestHandler):
    modes = {}
    seen = []

    def do_POST(self):
        length = int(self.headers.get("content-length", "0"))
        self.rfile.read(length)
        mode = self.modes.get(self.path, "ok")
        headers = {k.lower(): v for k, v in self.headers.items()}
        type(self).seen.append((self.path, headers))
        if mode == "ok":
            self._json(200, {"type": "message"})
        elif mode == "bearer_only":
            if self.headers.get("authorization") == "Bearer tok":
                self._json(200, {"type": "message"})
            else:
                self._json(401, {"error": {"message": "bad key"}})
        else:
            self._json(401, {"error": {"message": "bad key"}})

    def _json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


class ConnectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        _Handler.seen = []
        _Handler.modes = {}

    def test_ok_with_api_key(self):
        env = {
            "ANTHROPIC_BASE_URL": "http://127.0.0.1:%d" % self.port,
            "ANTHROPIC_AUTH_TOKEN": "tok",
            "ANTHROPIC_MODEL": "m",
        }
        result = core.test_profile_connection(env)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["status"], 200)
        self.assertEqual(_Handler.seen[0][1].get("x-api-key"), "tok")

    def test_retry_with_bearer(self):
        _Handler.modes["/v1/messages"] = "bearer_only"
        env = {
            "ANTHROPIC_BASE_URL": "http://127.0.0.1:%d" % self.port,
            "ANTHROPIC_AUTH_TOKEN": "tok",
            "ANTHROPIC_MODEL": "m",
        }
        result = core.test_profile_connection(env)
        self.assertTrue(result["ok"], result)
        self.assertEqual(len(_Handler.seen), 2)
        self.assertEqual(_Handler.seen[1][1].get("authorization"), "Bearer tok")

    def test_failure_reports_error(self):
        _Handler.modes["/v1/messages"] = "always_401"
        env = {
            "ANTHROPIC_BASE_URL": "http://127.0.0.1:%d" % self.port,
            "ANTHROPIC_AUTH_TOKEN": "tok",
            "ANTHROPIC_MODEL": "m",
        }
        result = core.test_profile_connection(env)
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], 401)
        self.assertIn("bad key", result["detail"])


if __name__ == "__main__":
    unittest.main()