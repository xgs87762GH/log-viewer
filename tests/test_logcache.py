"""logcache 单元测试：全部在临时目录，不触碰真实缓存。"""
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import logcache  # noqa: E402


class LogCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.cache = logcache.LogCache(
            root=base / "cache",
            db_path=base / "cache.db",
            config={"enabled": True, "maxGB": 0.000001, "maxFileMB": 10, "ttlDays": 0},
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_key_and_path(self):
        key = self.cache.key("10.0.0.1", "app", "a_info.log")
        self.assertEqual(key, "10.0.0.1|app|a_info.log")
        path = self.cache.path_for(key)
        self.assertRegex(path.name, r"^a_info\.log\.[0-9a-f]{12}\.cache$")
        self.assertEqual(path.parent.name, "app")
        self.assertEqual(path.parent.parent.name, "10.0.0.1")
        # 截断/替换后可能同名的两个 key 必须落到不同文件
        k1 = self.cache.key("h", "a", "x" * 130 + "1.log")
        k2 = self.cache.key("h", "a", "x" * 130 + "2.log")
        self.assertNotEqual(self.cache.path_for(k1), self.cache.path_for(k2))
        # Windows 保留名兜底
        reserved = self.cache.path_for(self.cache.key("h", "CON", "nul.log"))
        self.assertNotEqual(reserved.parent.name.upper(), "CON")
        # LIKE 前缀中的 _ 不能当通配符
        self.assertTrue(self.cache.store(self.cache.key("h_1", "app", "x.log"), b"abc"))
        self.assertTrue(self.cache.store(self.cache.key("hX1", "app", "y.log"), b"abc"))
        self.assertEqual([e["file"] for e in self.cache.list_entries("h_1", "")], ["x.log"])
        self.cache.clear()

    def test_store_and_lookup(self):
        key = self.cache.key("h", "a", "x.log")
        self.assertTrue(self.cache.store(key, b"payload-1"))
        hit = self.cache.lookup(key)
        self.assertIsNotNone(hit)
        self.assertEqual(Path(hit["path"]).read_bytes(), b"payload-1")
        self.assertFalse(hit["full"])  # total_size 未知时不判定为整份
        stats = self.cache.stats()
        self.assertEqual(stats["files"], 1)
        self.assertEqual(stats["bytes"], 9)
        self.assertEqual(stats["hits"], 1)

    def test_full_flag_from_total_size(self):
        key = self.cache.key("h", "a", "x.log")
        self.assertTrue(self.cache.store(key, b"abc", {"total_size": 3}))
        self.assertTrue(self.cache.lookup(key)["full"])
        self.assertTrue(self.cache.list_entries("h", "a")[0]["full"])

        key2 = self.cache.key("h", "a", "y.log")
        self.assertTrue(self.cache.store(key2, b"abc", {"total_size": 300}))
        hit = self.cache.lookup(key2)
        self.assertFalse(hit["full"])
        entry = [e for e in self.cache.list_entries("h", "a") if e["file"] == "y.log"][0]
        self.assertEqual(entry["size"], 3)
        self.assertEqual(entry["totalSize"], 300)
        self.assertFalse(entry["full"])

    def test_store_only_grows(self):
        """只升不降：同一文件已有更大缓存时，小请求不覆盖；更大的请求覆盖。"""
        c = logcache.LogCache(
            root=Path(self.tmp.name) / "grow",
            db_path=Path(self.tmp.name) / "grow.db",
            config={"enabled": True, "maxGB": 1, "maxFileMB": 10, "ttlDays": 0},
        )
        key = c.key("h", "a", "x.log")
        big = b"b" * 1000
        small = b"s" * 10
        self.assertTrue(c.store(key, big, {"total_size": 5000}))
        self.assertFalse(c.store(key, small, {"total_size": 5000}))
        self.assertEqual(Path(c.lookup(key)["path"]).stat().st_size, 1000)
        self.assertEqual(c.stats()["bytes"], 1000)
        # 更大的尾部覆盖
        bigger = b"B" * 2000
        self.assertTrue(c.store(key, bigger, {"total_size": 5000}))
        self.assertEqual(Path(c.lookup(key)["path"]).stat().st_size, 2000)
        # 同大小允许刷新内容（上游文件变大后同长度覆盖）
        same = b"C" * 2000
        self.assertTrue(c.store(key, same, {"total_size": 6000}))
        self.assertEqual(Path(c.lookup(key)["path"]).read_bytes()[:1], b"C")
        self.assertEqual(c.stats()["files"], 1)

    def test_lookup_rejects_missing_file(self):
        key = self.cache.key("h", "a", "gone.log")
        self.assertTrue(self.cache.store(key, b"abc"))
        Path(self.cache.lookup(key)["path"]).unlink()
        self.assertIsNone(self.cache.lookup(key))
        # 失效记录应被清掉，不再占用容量
        self.assertEqual(self.cache.stats()["files"], 0)

    def test_max_file_bytes_rejects_large_payload(self):
        small = logcache.LogCache(
            root=Path(self.tmp.name) / "c2",
            db_path=Path(self.tmp.name) / "c2.db",
            config={"enabled": True, "maxGB": 1, "maxFileMB": 0.00001, "ttlDays": 0},
        )
        self.assertFalse(small.store(small.key("h", "a", "big.log"), b"x" * 5000))
        self.assertEqual(small.stats()["files"], 0)

    def test_note_tail_raises_peak_only(self):
        """单文件上限跟随尾部下载只升不降，并写回配置文件。"""
        cfg_file = Path(self.tmp.name) / "cache.json"
        c = logcache.LogCache(
            root=Path(self.tmp.name) / "c5",
            db_path=Path(self.tmp.name) / "c5.db",
            config={"enabled": True, "maxGB": 8, "maxFileMB": 300, "ttlDays": 30},
            config_path=cfg_file,
        )
        self.assertEqual(c.max_file_bytes, 300 * 1024 * 1024)
        # 调小：不降级
        self.assertEqual(c.note_tail(50 * 1024 * 1024), 300 * 1024 * 1024)
        self.assertEqual(c.config["maxFileMB"], 300)
        # 调大：抬高峰值并落盘
        self.assertEqual(c.note_tail(500 * 1024 * 1024), 500 * 1024 * 1024)
        self.assertEqual(c.config["maxFileMB"], 500)
        self.assertEqual(logcache.load_config(cfg_file)["maxFileMB"], 500)
        # 再调小：仍不降级
        self.assertEqual(c.note_tail(10 * 1024 * 1024), 500 * 1024 * 1024)
        self.assertEqual(logcache.load_config(cfg_file)["maxFileMB"], 500)

    def test_apply_config_clamps_and_evicts(self):
        cfg_file = Path(self.tmp.name) / "cache2.json"
        c = logcache.LogCache(
            root=Path(self.tmp.name) / "c6",
            db_path=Path(self.tmp.name) / "c6.db",
            config={"enabled": True, "maxGB": 1, "maxFileMB": 300, "ttlDays": 30},
            config_path=cfg_file,
        )
        self.assertTrue(c.store(c.key("h", "a", "x.log"), b"x" * 1000))
        # 临时放宽下限，用小阈值验证「调小总上限立即淘汰」
        with unittest.mock.patch.dict(
            logcache.CONFIG_LIMITS, {"maxGB": (0.0000001, 200)}
        ):
            cfg = c.apply_config({"maxGB": 0.0000005, "ttlDays": 5})
        self.assertLess(cfg["maxGB"], 0.001)
        self.assertEqual(cfg["ttlDays"], 5)
        self.assertEqual(logcache.load_config(cfg_file)["ttlDays"], 5)
        self.assertEqual(c.stats()["files"], 0)
        # 越界值被夹紧到允许范围
        cfg2 = c.apply_config({"maxGB": -1, "ttlDays": 99999})
        self.assertEqual(cfg2["maxGB"], logcache.CONFIG_LIMITS["maxGB"][0])
        self.assertEqual(cfg2["ttlDays"], logcache.CONFIG_LIMITS["ttlDays"][1])

    def test_ensure_layout_wipes_legacy_once(self):
        root = Path(self.tmp.name) / "c7"
        db = Path(self.tmp.name) / "c7.db"
        # 旧版残留：一个 .tail50 文件 + 一条旧键记录
        legacy = root / "h" / "a" / "old.log.deadbeef0000.tail50"
        legacy.parent.mkdir(parents=True, exist_ok=True)
        legacy.write_bytes(b"legacy")
        c = logcache.LogCache(
            root=root, db_path=db,
            config={"enabled": True, "maxGB": 8, "maxFileMB": 300, "ttlDays": 30},
        )
        with c._lock, c._open() as conn:
            conn.execute(
                "INSERT INTO entries (key, path, size, total_size, content_type, truncated, fetched_at, last_access) "
                "VALUES (?, ?, ?, 0, '', 0, 1, 1)",
                ("h|a|old.log|50", str(legacy), 6),
            )
        self.assertTrue(c.ensure_layout())
        self.assertFalse(legacy.exists())
        self.assertEqual(c.stats()["files"], 0)
        # 第二次启动不再清空
        self.assertTrue(c.store(c.key("h", "a", "new.log"), b"abc"))
        self.assertFalse(c.ensure_layout())
        self.assertEqual(c.stats()["files"], 1)

    def test_disabled_does_not_cache(self):
        off = logcache.LogCache(
            root=Path(self.tmp.name) / "c3",
            db_path=Path(self.tmp.name) / "c3.db",
            config={"enabled": False},
        )
        self.assertFalse(off.store(off.key("h", "a", "x.log"), b"abc"))
        self.assertIsNone(off.lookup(off.key("h", "a", "x.log")))

    def test_lru_evicts_oldest_until_watermark(self):
        # maxGB=1e-6 => 1073 字节上限，90% 水位 965
        keys = []
        for i in range(3):
            key = self.cache.key("h", "a", "f{}.log".format(i))
            keys.append(key)
            self.assertTrue(self.cache.store(key, b"y" * 500))
            time.sleep(0.02)

        stats = self.cache.stats()
        self.assertLessEqual(stats["bytes"], 965)
        self.assertEqual(stats["files"], 1)
        # 最新的那条必须还在，最旧的被淘汰
        self.assertIsNotNone(self.cache.lookup(keys[-1]))
        self.assertIsNone(self.cache.lookup(keys[0]))

    def test_clear_removes_files_and_index(self):
        key = self.cache.key("h", "a", "x.log")
        self.assertTrue(self.cache.store(key, b"abc"))
        # 孤儿文件也应被清掉并计入释放字节
        orphan = Path(self.tmp.name) / "cache" / "h" / "a" / "orphan.tail10"
        orphan.write_bytes(b"zz")
        result = self.cache.clear()
        self.assertEqual(result["removed"], 1)
        self.assertEqual(result["bytes"], 5)
        stats = self.cache.stats()
        self.assertEqual(stats["files"], 0)
        self.assertEqual(stats["bytes"], 0)
        self.assertFalse(self.cache.path_for(key).exists())
        self.assertFalse(orphan.exists())

    def test_purge_expired_by_ttl(self):
        ttl = logcache.LogCache(
            root=Path(self.tmp.name) / "c4",
            db_path=Path(self.tmp.name) / "c4.db",
            config={"enabled": True, "maxGB": 1, "ttlDays": 1},
        )
        key = ttl.key("h", "a", "old.log")
        self.assertTrue(ttl.store(key, b"abc"))
        # 手动把访问时间改成两天前
        with ttl._lock, ttl._open() as conn:
            conn.execute(
                "UPDATE entries SET last_access = ? WHERE key = ?",
                (int((time.time() - 2 * 86400) * 1000), key),
            )
        self.assertEqual(ttl.purge_expired(), 1)
        self.assertIsNone(ttl.lookup(key))

    def test_list_entries_filters_by_host_and_app(self):
        a = self.cache.key("h1", "app1", "x.log")
        b = self.cache.key("h1", "app2", "y.log")
        c = self.cache.key("h2", "app1", "z.log")
        for key in (a, b, c):
            self.assertTrue(self.cache.store(key, b"abc"))

        names = [e["file"] for e in self.cache.list_entries("h1", "app1")]
        self.assertEqual(names, ["x.log"])
        self.assertEqual(len(self.cache.list_entries("h1", "")), 2)
        self.assertEqual(len(self.cache.list_entries("", "")), 3)
        entry = self.cache.list_entries("h1", "app1")[0]
        self.assertEqual(entry["size"], 3)
        self.assertIn("full", entry)
        self.assertNotIn("tail", entry)

    def test_slice_plan_truncates_from_tail(self):
        # 缓存 300M、请求尾部 50M：从末尾截取 50M，相对总大小 300M 标记为截断
        plan = logcache.slice_plan(300, 300, 50)
        self.assertEqual((plan["offset"], plan["length"], plan["total"]), (250, 50, 300))
        self.assertTrue(plan["truncated"])
        # 缓存只有 50M、请求 300M（调用方应回源；纯函数本身只做截取）
        plan = logcache.slice_plan(50, 300, 300)
        self.assertEqual((plan["offset"], plan["length"]), (0, 50))
        self.assertTrue(plan["truncated"])
        # 整份缓存、请求尾部大于文件：返回整份且不标记截断
        plan = logcache.slice_plan(80, 80, 300)
        self.assertEqual((plan["offset"], plan["length"], plan["total"]), (0, 80, 80))
        self.assertFalse(plan["truncated"])
        # 不传 tail：整份返回
        plan = logcache.slice_plan(80, 80, None)
        self.assertEqual(plan["length"], 80)

    def test_config_clamps_and_defaults(self):
        cfg = logcache.load_config(Path(self.tmp.name) / "missing.json")
        self.assertEqual(cfg["maxGB"], logcache.DEFAULTS["maxGB"])
        self.assertTrue(cfg["enabled"])

        bad = Path(self.tmp.name) / "bad.json"
        bad.write_text('{"enabled": false, "maxGB": -5, "maxFileMB": 999999, "ttlDays": "x"}', encoding="utf-8")
        cfg2 = logcache.load_config(bad)
        self.assertFalse(cfg2["enabled"])
        self.assertEqual(cfg2["maxGB"], logcache.CONFIG_LIMITS["maxGB"][0])
        self.assertEqual(cfg2["maxFileMB"], logcache.CONFIG_LIMITS["maxFileMB"][1])
        self.assertEqual(cfg2["ttlDays"], logcache.DEFAULTS["ttlDays"])


if __name__ == "__main__":
    unittest.main()
