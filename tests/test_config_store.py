"""ConfigStore 单元测试：临时目录内的校验、备份、原子写与导入。"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config_store  # noqa: E402


def valid_logs():
    return {
        "baseUrl": "https://logindex.example.com",
        "logFile": {"preset": "app-level-date-idx"},
        "environments": {
            "DEV": {
                "label": "开发环境",
                "icon": "🔧",
                "services": [
                    {
                        "module": "示例服务",
                        "host": "10.0.0.1",
                        "app": "demo-app",
                        "levels": ["INFO", "WARN", "ERROR"],
                    },
                    {
                        "module": "多实例",
                        "host": "10.0.0.1",
                        "hosts": ["10.0.0.1", "10.0.0.2"],
                        "app": "multi",
                        "baseUrl": "http://10.0.0.2:5900",
                        "urlStyle": "app",
                        "logFile": {"active": "{level}.log", "archive": "{level}.{date}.log"},
                        "levels": ["INFO", "ERROR"],
                    },
                ],
                "mro": [{"label": "MRS", "url": "https://mro.example.com/logs/"}],
            },
            "TEST": {"label": "测试环境", "services": []},
        },
    }


class LogsValidationTest(unittest.TestCase):
    def test_valid_configurations_pass(self):
        obj = valid_logs()
        self.assertIs(config_store.validate_logs_config(obj), obj)
        # 真实仓库配置（若存在）必须通过校验
        real = Path(__file__).resolve().parents[1] / "config" / "logs.json"
        if real.is_file():
            data = json.loads(real.read_text(encoding="utf-8-sig"))
            self.assertIs(config_store.validate_logs_config(data), data)
        example = Path(__file__).resolve().parents[1] / "config" / "logs.json.example"
        if example.is_file():
            data = json.loads(example.read_text(encoding="utf-8-sig"))
            self.assertIs(config_store.validate_logs_config(data), data)

    def test_rejects_invalid_structure_with_clear_message(self):
        cases = [
            ([], "顶层"),
            ({}, "environments"),
            ({"environments": []}, "environments"),
            ({"environments": {"": {"services": []}}}, "环境标识"),
            ({"environments": {"DEV": []}}, "JSON 对象"),
            ({"environments": {"DEV": {"services": "x"}}}, "services"),
            ({"environments": {"DEV": {"label": 1, "services": []}}}, "label"),
            ({"environments": {"DEV": {"services": [{"host": "1.2.3.4"}]}}}, "app"),
            ({"environments": {"DEV": {"services": [{"host": "", "app": "x"}]}}}, "host"),
            ({"environments": {"DEV": {"services": [{"host": "1", "app": "x", "hosts": "bad"}]}}}, "hosts"),
            ({"environments": {"DEV": {"services": [{"host": "1", "app": "x", "levels": [1]}]}}}, "levels"),
            ({"environments": {"DEV": {"services": [{"host": "1", "app": "x", "urlStyle": "x"}]}}}, "urlStyle"),
            ({"environments": {"DEV": {"services": [{"host": "1", "app": "x"}], "mro": "bad"}}}, "mro"),
            ({"environments": {"DEV": {"services": []}}, "logFile": 1}, "logFile"),
        ]
        for obj, keyword in cases:
            with self.subTest(keyword=keyword):
                with self.assertRaises(config_store.ConfigError) as ctx:
                    config_store.validate_logs_config(obj)
                self.assertIn(keyword, str(ctx.exception))

    def test_access_config_whitelist_and_clamp(self):
        current = {"enabled": True, "heartbeatSec": 25, "onlineTimeoutSec": 90,
                   "retainDays": 30, "statsAllowIps": ["127.0.0.1"], "extra": "drop"}
        out = config_store.validate_access_config({
            "enabled": False, "heartbeatSec": 1, "onlineTimeoutSec": 999999,
            "retainDays": 7, "statsAllowIps": ["10.0.0.1", "::1"], "injected": 1,
        }, current)
        self.assertEqual(out, {
            "enabled": False, "heartbeatSec": 25, "onlineTimeoutSec": 90,
            "retainDays": 7, "statsAllowIps": ["10.0.0.1", "::1"],
        })
        with self.assertRaises(config_store.ConfigError):
            config_store.validate_access_config([], current)


class ConfigStoreIoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = config_store.ConfigStore(self.root)
        (self.root / "config").mkdir()
        (self.root / "backup").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_missing_or_corrupt_returns_none(self):
        self.assertIsNone(self.store.read_json("logs.json"))
        (self.root / "config" / "logs.json").write_text("{broken", encoding="utf-8")
        self.assertIsNone(self.store.read_json("logs.json"))
        with self.assertRaises(ValueError):
            self.store.read_json("../secret.json")

    def test_write_backs_up_previous_and_is_atomic(self):
        target = self.root / "config" / "logs.json"
        target.write_text('{"old":1}', encoding="utf-8")
        backup = self.store.write_json("logs.json", {"new": 1})
        self.assertTrue(backup.startswith("logs-") and backup.endswith(".json"))
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"new": 1})
        self.assertEqual((self.root / "backup" / backup).read_text(encoding="utf-8"), '{"old":1}')
        self.assertEqual(list((self.root / "backup").glob("*.tmp")), [])
        # 连续写同一秒也不覆盖备份
        backup2 = self.store.write_json("logs.json", {"new": 2})
        self.assertNotEqual(backup, backup2)
        self.assertEqual(json.loads((self.root / "backup" / backup).read_text(encoding="utf-8")), {"old": 1})

    def test_write_without_existing_returns_empty_backup(self):
        self.assertEqual(self.store.write_json("logs.json", {"a": 1}), "")
        self.assertIsNone(self.store.read_json("access.json"))

    def test_export_and_import_payload(self):
        logs = valid_logs()
        access = {"enabled": True, "statsAllowIps": ["127.0.0.1"]}
        res = self.store.import_payload({"logs": logs, "access": access})
        self.assertEqual(res["written"], ["logs.json", "access.json"])
        self.assertEqual(res["backups"], [])
        exported = self.store.export_config()
        self.assertEqual(exported["logs"], logs)
        self.assertEqual(exported["access"]["statsAllowIps"], ["127.0.0.1"])
        self.assertEqual(exported["access"]["heartbeatSec"], 25)

        res2 = self.store.import_payload({"logs": logs}, exported["access"])
        self.assertEqual(res2["written"], ["logs.json"])
        self.assertEqual(len(res2["backups"]), 1)

    def test_import_payload_validation_does_not_write(self):
        target = self.root / "config" / "logs.json"
        target.write_text(json.dumps(valid_logs()), encoding="utf-8")
        with self.assertRaises(config_store.ConfigError):
            self.store.import_payload({"logs": {"environments": []}})
        with self.assertRaises(config_store.ConfigError):
            self.store.import_payload({})
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), valid_logs())


if __name__ == "__main__":
    unittest.main()
