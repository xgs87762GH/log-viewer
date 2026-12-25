"""manage.py 多端口 PID 记录与隔离测试（临时目录，不触碰真实 .runtime/pids.json）。"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manage  # noqa: E402


class MultiPortPidsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig_pid_file = manage.PID_FILE
        manage.PID_FILE = Path(self.tmp.name) / "pids.json"

    def tearDown(self):
        manage.PID_FILE = self.orig_pid_file
        self.tmp.cleanup()

    def test_default_and_custom_port_coexist_and_stop_independently(self):
        pids = {}
        manage.set_server_pid(pids, 8090, 111)
        manage.set_server_pid(pids, 8091, 222)
        self.assertEqual(pids["server"], 111)
        self.assertEqual(pids["port"], 8090)
        self.assertEqual(pids["servers"], {"8090": 111, "8091": 222})
        self.assertEqual(manage.server_pid_for(pids, 8090), 111)
        self.assertEqual(manage.server_pid_for(pids, 8091), 222)

        # 移除默认端口后，8091 记录与其顶层兼容字段均不受影响
        manage.remove_server_pid(pids, 8090)
        self.assertNotIn("server", pids)
        self.assertNotIn("port", pids)
        self.assertNotIn("cwd", pids)
        self.assertEqual(manage.server_pid_for(pids, 8091), 222)
        self.assertIsNone(manage.server_pid_for(pids, 8090))

        # 移除自定义端口不影响默认端口记录
        manage.set_server_pid(pids, 8090, 333)
        manage.remove_server_pid(pids, 8091)
        self.assertEqual(pids["servers"], {"8090": 333})
        self.assertEqual(pids["server"], 333)

    def test_legacy_top_level_pids_still_resolve_for_default_port(self):
        legacy = {"server": 444, "port": 8090, "cwd": "D:\\app"}
        self.assertEqual(manage.server_pid_for(legacy, 8090), 444)
        self.assertIsNone(manage.server_pid_for(legacy, 8092))
        manage.remove_server_pid(legacy, 8090)
        self.assertEqual(legacy, {})

    def test_cleanup_stale_pids_prunes_dead_ports_and_keeps_live_default(self):
        manage.save_pids({
            "servers": {"8090": manage.os.getpid(), "8091": 99999999},
            "frontend": 99999998,
        })
        stale = manage.cleanup_stale_pids()
        pids = manage.load_pids()
        self.assertIn("servers[8091]=99999999", stale)
        self.assertIn("frontend=99999998", stale)
        self.assertEqual(pids["servers"], {"8090": manage.os.getpid()})
        self.assertEqual(pids["server"], manage.os.getpid())
        self.assertEqual(pids["port"], manage.DEFAULT_PORT)

    def test_server_log_isolated_by_port(self):
        self.assertEqual(manage.server_log_for(8090), manage.SERVER_LOG)
        self.assertNotEqual(manage.server_log_for(8091), manage.SERVER_LOG)
        self.assertIn("8091", manage.server_log_for(8091).name)


if __name__ == "__main__":
    unittest.main()
