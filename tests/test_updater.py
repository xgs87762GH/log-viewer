"""updater 单元与集成测试：全部在临时目录与本地 mock HTTP 上运行。"""
import hashlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import zipfile
from contextlib import redirect_stdout
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import updater  # noqa: E402


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    h.update(Path(path).read_bytes())
    return h.hexdigest()


def overwrite(dest: Path, src: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(src.read_bytes())


def make_package(base: Path, version="1.5.0", extra=None):
    """生成最小合法更新包 zip；extra 可注入恶意/受保护路径。"""
    base.mkdir(parents=True, exist_ok=True)
    files = {
        "server.py": "# new server {}\n".format(version),
        "updater.py": "# new updater {}\n".format(version),
        "manage.py": "# new manage {}\n".format(version),
        "config_store.py": "# config store {}\n".format(version),
        "access_store.py": "# access store {}\n".format(version),
        "logcache.py": "# logcache {}\n".format(version),
        "procutil.py": "# procutil {}\n".format(version),
        "envfile.py": "# envfile {}\n".format(version),
        "VERSION": version + "\n",
        "frontend/dist/index.html": "<html>{}</html>\n".format(version),
        "config/logs.json.example": '{"baseUrl":"new"}\n',
        "README.md": "readme " + version + "\n",
        "new_module.py": "# added in {}\n".format(version),
        "release.json": json.dumps({
            "version": version,
            "asset": "log-viewer-v{}.zip".format(version),
        }),
    }
    if extra:
        files.update(extra)
    zip_path = base / "log-viewer-v{}.zip".format(version)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, content in files.items():
            zf.writestr(rel, content)
    return zip_path, sha256_of(zip_path)


def make_old_root(root: Path):
    (root / "frontend" / "dist").mkdir(parents=True, exist_ok=True)
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "data").mkdir(parents=True, exist_ok=True)
    (root / "backup").mkdir(parents=True, exist_ok=True)
    (root / ".runtime").mkdir(parents=True, exist_ok=True)
    (root / "frontend" / "node_modules" / "pkg").mkdir(parents=True, exist_ok=True)
    (root / "VERSION").write_text("1.4.0\n", encoding="utf-8")
    (root / "server.py").write_text("# old server\n", encoding="utf-8")
    (root / "updater.py").write_text("# old updater\n", encoding="utf-8")
    (root / "manage.py").write_text("# old manage\n", encoding="utf-8")
    (root / "README.md").write_text("readme 1.4.0\n", encoding="utf-8")
    (root / "frontend" / "dist" / "index.html").write_text("<html>1.4.0</html>\n", encoding="utf-8")
    (root / "frontend" / "node_modules" / "pkg" / "index.js").write_text("dep\n", encoding="utf-8")
    (root / "config" / "logs.json").write_text('{"baseUrl":"internal"}\n', encoding="utf-8")
    (root / "config" / "logs.json.example").write_text('{"baseUrl":"old"}\n', encoding="utf-8")
    (root / ".env").write_text("LOG_VIEWER_USER=secret\n", encoding="utf-8")
    (root / "data" / "access.db").write_bytes(b"db-content")
    (root / "backup" / "keep.txt").write_text("keep\n", encoding="utf-8")


class FakeHttp:
    """可增删路由的本地 HTTP 服务，用于 mock GitHub API / 下载。"""

    def __init__(self):
        self.routes = {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                route = outer.routes.get(self.path.split("?")[0])
                if route is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(route[0])
                self.send_header("Content-Type", route[1])
                self.send_header("Content-Length", str(len(route[2])))
                self.end_headers()
                self.wfile.write(route[2])

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def json(self, path, obj, status=200):
        self.routes[path] = (status, "application/json", json.dumps(obj).encode("utf-8"))

    def bytes(self, path, data, status=200, ctype="application/octet-stream"):
        self.routes[path] = (status, ctype, data)

    def url(self, path):
        return "http://127.0.0.1:{}{}".format(self.port, path)

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class VersionTest(unittest.TestCase):
    def test_normalize_and_compare(self):
        self.assertEqual(updater.normalize_version("v1.0.2"), "1.0.2")
        self.assertEqual(updater.normalize_version("v2"), "2.0.0")
        self.assertEqual(updater.normalize_version("1.0.3-rc.1"), "1.0.3-rc.1")
        self.assertEqual(updater.normalize_version("1.0.2+build.7"), "1.0.2")
        for bad in ("", None, "nightly", "v1.x.0", "1.0.2.3"):
            self.assertEqual(updater.normalize_version(bad), "")
        self.assertEqual(updater.compare_versions("1.0.10", "1.0.9"), 1)
        self.assertEqual(updater.compare_versions("v1.0.2", "1.0.2"), 0)
        self.assertEqual(updater.compare_versions("1.0.3", "1.0.3-rc.1"), 1)
        self.assertEqual(updater.compare_versions("1.0.3-rc.1", "1.0.3-rc.2"), -1)
        self.assertEqual(updater.compare_versions("bad", "1.0.0"), -1)
        self.assertTrue(updater.is_update_available("1.4.0", "1.5.0"))
        self.assertFalse(updater.is_update_available("1.5.0", "1.5.0"))
        self.assertFalse(updater.is_update_available("1.5.0", "1.4.9"))

    def test_pick_release_and_tag(self):
        releases = [
            {"tag_name": "v1.5.0", "draft": False, "prerelease": False},
            {"tag_name": "v1.6.0", "draft": True, "prerelease": False},
            {"tag_name": "v1.5.1-rc.1", "draft": False, "prerelease": True},
            {"tag_name": "nightly", "draft": False, "prerelease": False},
            {"tag_name": "v1.4.9", "draft": False, "prerelease": False},
        ]
        best = updater._pick_best_release(releases)
        self.assertEqual(best[0], "1.5.0")
        self.assertIsNone(updater._pick_best_release([]))
        self.assertEqual(updater._pick_latest_tag(["v1.0.9", {"name": "v1.0.10"}, "bad"]), "1.0.10")

    def test_manifest_validation(self):
        manifest = {"version": "v1.5.0", "asset": "log-viewer-v1.5.0.zip", "sha256": "a" * 64}
        self.assertEqual(
            updater._extract_manifest_valid(manifest, "1.5.0", "log-viewer-v1.5.0.zip"),
            "a" * 64,
        )
        for bad in (
            dict(manifest, version="1.4.0"),
            dict(manifest, asset="other.zip"),
            dict(manifest, sha256="xyz"),
            dict(manifest, sha256=""),
            None,
        ):
            with self.assertRaises(updater.UpdateError):
                updater._extract_manifest_valid(bad, "1.5.0", "log-viewer-v1.5.0.zip")


class PathSafetyTest(unittest.TestCase):
    def test_protected_paths(self):
        for rel in (
            ".env", "config/logs.json", "config/access.json", "config/cache.json",
            "data/access.db", "backup/x.zip", ".runtime/update.log",
            "frontend/node_modules/pkg/index.js", ".git/config",
            "__pycache__/x.pyc", "server.pyc", "some/__pycache__/x.py",
        ):
            self.assertTrue(updater.is_protected(rel), rel)
        for rel in (
            "server.py", "updater.py", "config/logs.json.example",
            "frontend/dist/index.html", "docs/README.md", "scripts/build-release.py",
        ):
            self.assertFalse(updater.is_protected(rel), rel)

    def test_safe_member_path(self):
        self.assertEqual(updater._safe_member_path("a/b/c.txt"), "a/b/c.txt")
        self.assertEqual(updater._safe_member_path("a\\b\\c.txt"), "a/b/c.txt")
        self.assertEqual(updater._safe_member_path("./a/b.txt"), "a/b.txt")
        for bad in ("/etc/passwd", "C:/Windows/x", "../x", "a/../../x", "a/../b"):
            with self.assertRaises(updater.UpdateError, msg=bad):
                updater._safe_member_path(bad)

    def test_safe_extract_zip_rejects_unsafe(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            bad_zip = base / "bad.zip"
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("../evil.txt", "x")
            with self.assertRaises(updater.UpdateError):
                updater.safe_extract_zip(bad_zip, base / "out")
            self.assertFalse((base / "evil.txt").exists())

            abs_zip = base / "abs.zip"
            with zipfile.ZipFile(abs_zip, "w") as zf:
                zf.writestr("/abs.txt", "x")
            with self.assertRaises(updater.UpdateError):
                updater.safe_extract_zip(abs_zip, base / "out2")

            sym_zip = base / "sym.zip"
            with zipfile.ZipFile(sym_zip, "w") as zf:
                info = zipfile.ZipInfo("link")
                info.external_attr = 0o120777 << 16
                zf.writestr(info, "target")
            with self.assertRaises(updater.UpdateError):
                updater.safe_extract_zip(sym_zip, base / "out3")

            big_zip = base / "big.zip"
            with zipfile.ZipFile(big_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("a.txt", "a" * 5000)
                zf.writestr("b.txt", "b" * 5000)
            with self.assertRaises(updater.UpdateError):
                updater.safe_extract_zip(big_zip, base / "out4", max_total=1000)
            with self.assertRaises(updater.UpdateError):
                updater.safe_extract_zip(big_zip, base / "out5", max_files=1)

            not_zip = base / "not.zip"
            not_zip.write_text("not a zip", encoding="utf-8")
            with self.assertRaises(updater.UpdateError):
                updater.safe_extract_zip(not_zip, base / "out6")

            ok_zip = base / "ok.zip"
            with zipfile.ZipFile(ok_zip, "w") as zf:
                zf.writestr("dir/file.txt", "hello")
            dest = base / "ok"
            files = updater.safe_extract_zip(ok_zip, dest)
            self.assertEqual(files, ["dir/file.txt"])
            self.assertEqual((dest / "dir" / "file.txt").read_text(), "hello")

    def test_validate_package(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            zip_path, _ = make_package(base / "src", "1.5.0")
            pkg = base / "unzipped"
            updater.safe_extract_zip(zip_path, pkg)
            self.assertEqual(updater.validate_package(pkg, "1.5.0"), "1.5.0")
            with self.assertRaises(updater.UpdateError):
                updater.validate_package(pkg, "1.6.0")
            (pkg / "frontend" / "dist" / "index.html").unlink()
            with self.assertRaises(updater.UpdateError):
                updater.validate_package(pkg)
            (pkg / "frontend" / "dist" / "index.html").write_text("<html></html>", encoding="utf-8")
            (pkg / "logcache.py").unlink()
            with self.assertRaises(updater.UpdateError):
                updater.validate_package(pkg)


class LockAndStateTest(unittest.TestCase):
    def test_lock_lifecycle_and_token_takeover(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            token = updater._acquire_lock(root)
            self.assertTrue(token)
            with self.assertRaises(updater.UpdateError):
                updater._acquire_lock(root)
            updater._release_lock(root)
            token2 = updater._acquire_lock(root)
            self.assertTrue(token2)
            updater._release_lock(root)

            updater._write_json_atomic(updater._lock_file(root), {
                "pid": os.getpid(), "token": "armed-token", "armed": True,
                "createdAt": int(__import__("time").time() * 1000),
            })
            with self.assertRaises(updater.UpdateError):
                updater._acquire_lock(root, "wrong")
            new_token = updater._acquire_lock(root, "armed-token")
            self.assertTrue(new_token)
            updater._release_lock(root)

            # 过期的 armed 锁（子进程未接管）不应永久阻塞后续更新
            updater._write_json_atomic(updater._lock_file(root), {
                "pid": os.getpid(), "token": "stale-armed", "armed": True,
                "createdAt": 1,
            })
            self.assertFalse(updater.update_in_progress(root))
            self.assertTrue(updater._acquire_lock(root))
            updater._release_lock(root)

            updater._write_json_atomic(updater._lock_file(root), {
                "pid": 99999999, "token": "dead", "armed": False,
            })
            self.assertTrue(updater._acquire_lock(root))
            updater._release_lock(root)

    def test_status_stale_detection_and_log_tail(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertEqual(updater.get_status(root)["phase"], "idle")
            updater._log_line(root, "line-1")
            updater._log_line(root, "line-2")
            now_ms = int(__import__("time").time() * 1000)
            state = {
                "phase": "replacing", "updaterPid": 99999999,
                "updatedAt": now_ms, "currentVersion": "1.4.0",
            }
            # 刚更新的状态在宽限期内不误判失败（避免读到旧快照时进程刚好退出）
            updater._write_json_atomic(updater._state_file(root), state)
            self.assertEqual(updater.get_status(root)["phase"], "replacing")
            state["updatedAt"] = now_ms - 10000
            updater._write_json_atomic(updater._state_file(root), state)
            st = updater.get_status(root)
            self.assertEqual(st["phase"], "failed")
            self.assertIn("line-2", st["log"])
            self.assertFalse(updater.update_in_progress(root))

            # 正常活动进程不被判定失败
            state["updaterPid"] = os.getpid()
            updater._write_json_atomic(updater._state_file(root), state)
            self.assertEqual(updater.get_status(root)["phase"], "replacing")
            self.assertTrue(updater.update_in_progress(root))


class BackupRestoreTest(unittest.TestCase):
    def test_backup_and_restore_preserve_protected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_old_root(root)
            files = ["server.py", "VERSION", "new_module.py", "release.json"]
            added = [f for f in files if not (root / f).exists()]
            backup = updater.create_backup(root, "1.4.0", "1.5.0", files, added)
            self.assertTrue(backup["zipPath"].is_file())
            self.assertTrue(backup["metaPath"].is_file())
            meta = json.loads(backup["metaPath"].read_text(encoding="utf-8"))
            self.assertEqual(meta["files"], ["server.py", "VERSION"])
            self.assertEqual(sorted(meta["added"]), ["new_module.py", "release.json"])

            # 模拟替换
            (root / "server.py").write_text("NEW\n", encoding="utf-8")
            (root / "VERSION").write_text("1.5.0\n", encoding="utf-8")
            (root / "new_module.py").write_text("new\n", encoding="utf-8")
            (root / "release.json").write_text("{}\n", encoding="utf-8")
            # 人为把受保护文件加入 added：回滚也不能删除
            meta["added"].append(".env")
            backup["metaPath"].write_text(json.dumps(meta), encoding="utf-8")

            info = updater.restore_backup(root, backup["metaPath"])
            self.assertEqual(info["restored"], 2)
            self.assertEqual((root / "server.py").read_text(), "# old server\n")
            self.assertEqual((root / "VERSION").read_text(), "1.4.0\n")
            self.assertFalse((root / "new_module.py").exists())
            self.assertFalse((root / "release.json").exists())
            self.assertEqual((root / ".env").read_text(), "LOG_VIEWER_USER=secret\n")
            self.assertEqual((root / "config" / "logs.json").read_text(), '{"baseUrl":"internal"}\n')
            self.assertEqual((root / "data" / "access.db").read_bytes(), b"db-content")

    def test_restore_missing_backup_raises(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            meta = root / "backup" / "update-v1.0.0-x.json"
            meta.parent.mkdir(parents=True)
            meta.write_text(json.dumps({"backup": "missing.zip", "added": []}), encoding="utf-8")
            with self.assertRaises(updater.UpdateError):
                updater.restore_backup(root, meta)


class ApplyFlowTest(unittest.TestCase):
    def test_apply_then_rollback_without_restart(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "app"
            root.mkdir()
            make_old_root(root)
            package, digest = make_package(
                Path(td) / "pkg",
                "1.5.0",
                extra={
                    # 恶意包内包含私有配置与数据：必须被跳过
                    ".env": "HACKED=1\n",
                    "config/logs.json": '{"baseUrl":"hacked"}\n',
                    "config/access.json": "{}\n",
                    "data/access.db": b"hacked",
                    "frontend/node_modules/pkg/index.js": "hacked\n",
                },
            )
            final = updater.run_apply(
                root, from_zip=str(package), version="1.5.0", sha256=digest,
                restart=False,
            )
            self.assertEqual(final["phase"], "done", final)
            self.assertTrue(final["canRollback"])
            self.assertEqual((root / "VERSION").read_text().strip(), "1.5.0")
            self.assertEqual((root / "server.py").read_text(), "# new server 1.5.0\n")
            self.assertEqual((root / "config" / "logs.json").read_text(), '{"baseUrl":"internal"}\n')
            self.assertEqual((root / ".env").read_text(), "LOG_VIEWER_USER=secret\n")
            self.assertEqual((root / "data" / "access.db").read_bytes(), b"db-content")
            self.assertEqual(
                (root / "frontend" / "node_modules" / "pkg" / "index.js").read_text(), "dep\n")
            self.assertEqual((root / "new_module.py").read_text(), "# added in 1.5.0\n")
            self.assertTrue((root / "backup" / final["backupMeta"]).is_file())
            self.assertTrue((root / "backup" / final["backup"]).is_file())
            self.assertEqual(updater.get_status(root)["phase"], "done")

            meta_path = root / "backup" / final["backupMeta"]
            rolled = updater.run_rollback(root, meta_path, restart=False)
            self.assertEqual(rolled["phase"], "rolled_back", rolled)
            self.assertEqual((root / "VERSION").read_text().strip(), "1.4.0")
            self.assertEqual((root / "server.py").read_text(), "# old server\n")
            self.assertEqual((root / "README.md").read_text(), "readme 1.4.0\n")
            self.assertFalse((root / "new_module.py").exists())
            self.assertFalse((root / "release.json").exists())
            self.assertEqual((root / ".env").read_text(), "LOG_VIEWER_USER=secret\n")
            self.assertEqual((root / "data" / "access.db").read_bytes(), b"db-content")

    def test_apply_rejects_bad_sha(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "app"
            root.mkdir()
            make_old_root(root)
            package, _ = make_package(Path(td) / "pkg", "1.5.0")
            final = updater.run_apply(
                root, from_zip=str(package), version="1.5.0", sha256="0" * 64,
                restart=False,
            )
            self.assertEqual(final["phase"], "failed")
            self.assertIn("sha256", final["message"])
            self.assertEqual((root / "VERSION").read_text().strip(), "1.4.0")

    def test_apply_rejects_invalid_package(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "app"
            root.mkdir()
            make_old_root(root)
            zip_path = Path(td) / "bad.zip"
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("server.py", "# x\n")
                zf.writestr("VERSION", "1.5.0\n")
            final = updater.run_apply(root, from_zip=str(zip_path), restart=False)
            self.assertEqual(final["phase"], "failed")
            self.assertIn("更新包", final["message"])
            self.assertEqual((root / "server.py").read_text(), "# old server\n")
            self.assertEqual(list((root / "backup").glob("update-*.zip")), [])

    def test_restart_flow_success_and_auto_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "app"
            root.mkdir()
            make_old_root(root)
            package, digest = make_package(Path(td) / "pkg", "1.5.0")

            calls = []
            orig = {
                "_stop_server": updater._stop_server,
                "_wait_port_free": updater._wait_port_free,
                "_start_server": updater._start_server,
                "health_check": updater.health_check,
            }
            try:
                updater._stop_server = lambda r, p, sp=0: calls.append(("stop", p))
                updater._wait_port_free = lambda p, timeout=15.0: True
                updater._start_server = lambda r, p: (calls.append(("start", p)) or True)

                def ok_health(port, expected_version=None, timeout=35.0):
                    calls.append(("health", expected_version))
                    return {"status": "ok", "version": expected_version}

                updater.health_check = ok_health
                final = updater.run_apply(
                    root, from_zip=str(package), version="1.5.0", sha256=digest,
                    restart=True, port=18090,
                )
                self.assertEqual(final["phase"], "done", final)
                self.assertIn(("stop", 18090), calls)
                self.assertIn(("health", "1.5.0"), calls)
            finally:
                for k, v in orig.items():
                    setattr(updater, k, v)

            # 第二次测试：健康检查新版本失败 → 自动回滚
            with tempfile.TemporaryDirectory() as td2:
                root2 = Path(td2) / "app"
                root2.mkdir()
                make_old_root(root2)
                package2, digest2 = make_package(Path(td2) / "pkg", "1.6.0")
                health_calls = []
                calls2 = []
                try:
                    updater._stop_server = lambda r, p, sp=0: calls2.append(("stop", p))
                    updater._wait_port_free = lambda p, timeout=15.0: True
                    updater._start_server = lambda r, p: (calls2.append(("start", p)) or True)

                    def failing_new_health(port, expected_version=None, timeout=35.0):
                        health_calls.append(expected_version)
                        if expected_version == "1.6.0":
                            raise updater.UpdateError("新版本健康检查失败")
                        return {"status": "ok", "version": expected_version}

                    updater.health_check = failing_new_health
                    final2 = updater.run_apply(
                        root2, from_zip=str(package2), version="1.6.0", sha256=digest2,
                        restart=True, port=18091,
                    )
                    self.assertEqual(final2["phase"], "failed", final2)
                    self.assertTrue(final2["rolledBack"])
                    self.assertEqual(health_calls, ["1.6.0", "1.4.0"])
                    self.assertEqual((root2 / "VERSION").read_text().strip(), "1.4.0")
                    self.assertEqual((root2 / "server.py").read_text(), "# old server\n")
                    self.assertFalse((root2 / "new_module.py").exists())
                    self.assertEqual(calls2[0], ("stop", 18091))
                    self.assertIn(("start", 18091), calls2)
                finally:
                    for k, v in orig.items():
                        setattr(updater, k, v)


class DownloadAndCheckTest(unittest.TestCase):
    def setUp(self):
        self.http = FakeHttp()
        self.old_env = dict(os.environ)
        os.environ["LOG_VIEWER_UPDATE_API_BASE"] = self.http.url("")
        os.environ["LOG_VIEWER_UPDATE_REPO"] = "demo/repo"
        updater._update_cache["payload"] = None
        updater._update_cache["ts"] = 0.0

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.old_env)
        self.http.close()

    def _setup_release(self, version="1.5.0", with_manifest=True, with_zip=True,
                       body="更新说明\n- 支持自更新"):
        zip_bytes = b"PK-fake-zip-" + version.encode()
        digest = hashlib.sha256(zip_bytes).hexdigest()
        assets = []
        if with_zip:
            asset_name = "log-viewer-v{}.zip".format(version)
            self.http.bytes("/downloads/" + asset_name, zip_bytes)
            assets.append({
                "name": asset_name,
                "size": len(zip_bytes),
                "browser_download_url": self.http.url("/downloads/" + asset_name),
            })
        if with_manifest:
            manifest = {
                "version": version,
                "asset": "log-viewer-v{}.zip".format(version),
                "sha256": digest,
                "size": len(zip_bytes),
            }
            self.http.json("/downloads/release.json", manifest)
            assets.append({
                "name": "release.json",
                "size": 100,
                "browser_download_url": self.http.url("/downloads/release.json"),
            })
        self.http.json("/repos/demo/repo/releases", [{
            "tag_name": "v" + version,
            "name": "v" + version,
            "draft": False,
            "prerelease": False,
            "body": body,
            "published_at": "2026-12-25T10:00:00Z",
            "html_url": "https://github.com/demo/repo/releases/tag/v" + version,
            "assets": assets,
        }])
        self.http.json("/repos/demo/repo/tags", [{"name": "v" + version}])
        return digest

    def test_check_update_release_available(self):
        digest = self._setup_release()
        p = updater.check_update(force=True, current="1.4.0")
        self.assertTrue(p["ok"])
        self.assertTrue(p["available"])
        self.assertTrue(p["canUpdate"])
        self.assertEqual(p["latest"], "1.5.0")
        self.assertEqual(p["sha256"], digest)
        self.assertEqual(p["assetName"], "log-viewer-v1.5.0.zip")
        self.assertIn("支持自更新", p["notes"])
        self.assertEqual(p["source"], "release")

        # 缓存：修改服务端数据后非 force 仍返回缓存
        self.http.json("/repos/demo/repo/releases", [])
        cached = updater.check_update(force=False, current="1.4.0")
        self.assertTrue(cached["canUpdate"])
        forced = updater.check_update(force=True, current="1.4.0")
        # Release 已撤下但 tag 仍在：仅提示存在新版本，不再允许自助更新
        self.assertTrue(forced["available"])
        self.assertFalse(forced["canUpdate"])
        self.assertEqual(forced["source"], "tag")

    def test_check_no_update_and_asset_missing(self):
        self._setup_release(version="1.4.0")
        p = updater.check_update(force=True, current="1.4.0")
        self.assertFalse(p["available"])
        self.assertFalse(p["canUpdate"])

        self._setup_release(version="1.5.0", with_manifest=False)
        p = updater.check_update(force=True, current="1.4.0")
        self.assertTrue(p["available"])
        self.assertFalse(p["canUpdate"])
        self.assertIn("校验清单", p["reason"])

        self._setup_release(version="1.5.0", with_zip=False)
        p = updater.check_update(force=True, current="1.4.0")
        self.assertTrue(p["available"])
        self.assertFalse(p["canUpdate"])
        self.assertIn("更新包", p["reason"])

    def test_check_fallback_tags_and_failure(self):
        self.http.json("/repos/demo/repo/releases", {"message": "boom"}, status=500)
        self.http.json("/repos/demo/repo/tags", [{"name": "v1.5.0"}])
        p = updater.check_update(force=True, current="1.4.0")
        self.assertTrue(p["ok"])
        self.assertTrue(p["available"])
        self.assertFalse(p["canUpdate"])
        self.assertEqual(p["source"], "tag")
        self.assertIn("尚未发布", p["reason"])

        self.http.routes.pop("/repos/demo/repo/tags")
        p = updater.check_update(force=True, current="1.4.0")
        self.assertFalse(p["ok"])
        self.assertFalse(p["available"])
        self.assertIn("检查更新失败", p["reason"])

    def test_download_package(self):
        data = b"hello-update-package" * 100
        digest = hashlib.sha256(data).hexdigest()
        self.http.bytes("/pkg.zip", data)
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "pkg.zip"
            actual = updater.download_package(self.http.url("/pkg.zip"), dest, digest)
            self.assertEqual(actual, digest)
            self.assertEqual(dest.read_bytes(), data)
            self.assertFalse(dest.with_name(dest.name + ".part").exists())

            bad_dest = Path(td) / "bad.zip"
            with self.assertRaises(updater.UpdateError):
                updater.download_package(self.http.url("/pkg.zip"), bad_dest, "0" * 64)
            self.assertFalse(bad_dest.exists())
            with self.assertRaises(updater.UpdateError):
                updater.download_package(self.http.url("/missing.zip"), Path(td) / "x.zip")
            with self.assertRaises(updater.UpdateError):
                updater.download_package("file:///etc/passwd", Path(td) / "y.zip")

            old_max = updater.MAX_PACKAGE_BYTES
            try:
                updater.MAX_PACKAGE_BYTES = 10
                with self.assertRaises(updater.UpdateError):
                    updater.download_package(self.http.url("/pkg.zip"), Path(td) / "big.zip")
            finally:
                updater.MAX_PACKAGE_BYTES = old_max

    def test_cli_check_output(self):
        self._setup_release()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "VERSION").write_text("1.4.0\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = updater.cli(["--check"], root=root)
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("v1.4.0", out)
            self.assertIn("v1.5.0", out)
            self.assertIn("可自助更新: 是", out)


    def test_download_package_reports_progress(self):
        data = b"hello-progress" * 100
        digest = hashlib.sha256(data).hexdigest()
        self.http.bytes("/pkg.zip", data)
        with tempfile.TemporaryDirectory() as td:
            progress = []
            actual = updater.download_package(
                self.http.url("/pkg.zip"), Path(td) / "pkg.zip", digest,
                on_progress=lambda done, total: progress.append((done, total)),
            )
            self.assertEqual(actual, digest)
            self.assertTrue(progress)
            self.assertEqual(progress[-1], (len(data), len(data)))

    def test_recover_interrupted_update(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_old_root(root)
            backup = updater.create_backup(root, "1.4.0", "1.5.0", ["server.py", "VERSION"], [])
            (root / "server.py").write_text("# new server\n", encoding="utf-8")
            (root / "VERSION").write_text("1.5.0\n", encoding="utf-8")
            updater._write_state(root, {
                "phase": "replacing", "updaterPid": 99999999,
                "backupMeta": backup["metaName"], "canRollback": False,
            })
            msg = updater.recover_interrupted(root, 8090)
            self.assertIn("恢复旧版本备份", msg)
            self.assertEqual((root / "VERSION").read_text().strip(), "1.4.0")
            self.assertEqual(updater.get_status(root)["phase"], "failed")

            # updater 仍存活时不得误判中断
            updater._write_state(root, {"phase": "replacing", "updaterPid": os.getpid()})
            self.assertEqual(updater.recover_interrupted(root, 8090), "")


class GithubProxyFallbackTest(unittest.TestCase):
    def test_candidate_urls_only_for_github(self):
        direct = "https://api.github.com/repos/demo/repo/releases"
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("LOG_VIEWER_GITHUB_PROXIES", None)
            urls = updater._candidate_urls(direct)
            self.assertEqual(urls[0], direct)
            self.assertEqual(len(urls), 1 + len(updater.DEFAULT_GITHUB_PROXIES))
            for cand, prefix in zip(urls[1:], updater.DEFAULT_GITHUB_PROXIES):
                self.assertEqual(cand, prefix + "/" + direct)
        local = "http://127.0.0.1:18080/pkg.zip"
        self.assertEqual(updater._candidate_urls(local), [local])
        with patch.dict(os.environ, {"LOG_VIEWER_GITHUB_PROXIES": ""}):
            self.assertEqual(updater._candidate_urls(direct), [direct])
        with patch.dict(os.environ, {"LOG_VIEWER_GITHUB_PROXIES": "https://my-proxy.example, "}):
            self.assertEqual(
                updater._candidate_urls(direct),
                [direct, "https://my-proxy.example/" + direct],
            )

    def test_fetch_json_falls_back_to_proxy_on_timeout(self):
        direct = "https://api.github.com/repos/demo/repo/releases"
        calls = []

        def fake_open(url, timeout, headers=None):
            calls.append(url)
            if url == direct:
                raise updater.UpdateError("网络不可达：timed out")
            return io.BytesIO(json.dumps({"ok": True, "via": "proxy"}).encode("utf-8"))

        orig = updater._open_url
        try:
            updater._open_url = fake_open
            data = updater._fetch_json(direct)
        finally:
            updater._open_url = orig
        self.assertEqual(data, {"ok": True, "via": "proxy"})
        self.assertEqual(calls[0], direct)
        self.assertEqual(calls[1], updater.DEFAULT_GITHUB_PROXIES[0] + "/" + direct)

    def test_download_package_falls_back_to_proxy(self):
        direct = "https://github.com/demo/repo/releases/download/v1.7.1/log-viewer-v1.7.1.zip"
        payload = b"update-package-bytes"
        digest = hashlib.sha256(payload).hexdigest()
        calls = []

        class FakeResp(io.BytesIO):
            headers = {}

        def fake_open(url, timeout, headers=None):
            calls.append(url)
            if url == direct:
                raise updater.UpdateError("网络不可达：timed out")
            return FakeResp(payload)

        orig = updater._open_url
        try:
            updater._open_url = fake_open
            with tempfile.TemporaryDirectory() as td:
                dest = Path(td) / "pkg.zip"
                self.assertEqual(updater.download_package(direct, dest, digest), digest)
                self.assertEqual(dest.read_bytes(), payload)
                self.assertFalse(dest.with_name(dest.name + ".part").exists())
        finally:
            updater._open_url = orig
        self.assertEqual(calls[0], direct)
        self.assertEqual(calls[1], updater.DEFAULT_GITHUB_PROXIES[0] + "/" + direct)


if __name__ == "__main__":
    unittest.main()
