"""日志尾部磁盘缓存 —— 按文件缓存（一个文件只存一份）+ 按字节 LRU 淘汰。

职责单一：给定 key（host|app|file）查询本地缓存、写入落盘、超限淘汰。
不依赖 server.py，配置从 config/cache.json 读取，可独立测试。

设计约束：
- 一个归档文件只存一份（键不含尾部大小），读取时按本次请求的 tail 从末尾截取；
- 缓存大小只升不降：更大的尾部覆盖旧文件，更小的请求只截取不删减；
- 只缓存用户实际请求过的归档文件，不做预取；活跃文件由调用方排除，不进缓存；
- 写入先落 .part 再原子替换，失败只返回 False，绝不影响转发；
- 淘汰按字节总量而非文件个数，删到上限的 90% 水位，避免频繁触发；
- 单文件上限跟随「尾部下载」只升不降：峰值记在 maxFileMB，由 note_tail 抬升；
- 布局升级（v1 按 tail 分多份 → v2 单份）时旧缓存一次性清空，不迁移。
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE / "data" / "logcache"
DEFAULT_DB = HERE / "data" / "cache.db"
CONFIG_FILE = HERE / "config" / "cache.json"

# 布局版本：v1 键含 tail、落盘 .tail<N>；v2 按文件单份、落盘 .cache
LAYOUT_VERSION = 2

DEFAULTS = {
    "enabled": True,
    "maxGB": 8,
    "maxFileMB": 300,
    "ttlDays": 30,
}

CONFIG_LIMITS = {
    "maxGB": (0.1, 200),
    "maxFileMB": (10, 4096),
    "ttlDays": (0, 3650),
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
  key          TEXT PRIMARY KEY,
  path         TEXT NOT NULL,
  size         INTEGER NOT NULL,
  total_size   INTEGER DEFAULT 0,
  content_type TEXT DEFAULT '',
  truncated    INTEGER DEFAULT 0,
  fetched_at   INTEGER NOT NULL,
  last_access  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_entries_access ON entries(last_access);
CREATE TABLE IF NOT EXISTS meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""

# 表结构升级：旧库缺列时补上，避免必须清缓存
_MIGRATIONS = (
    ("total_size", "ALTER TABLE entries ADD COLUMN total_size INTEGER DEFAULT 0"),
    ("content_type", "ALTER TABLE entries ADD COLUMN content_type TEXT DEFAULT ''"),
    ("truncated", "ALTER TABLE entries ADD COLUMN truncated INTEGER DEFAULT 0"),
)


def _now_ms() -> int:
    # 毫秒精度：同一秒内写入多个条目也能正确排序 LRU
    return int(time.time() * 1000)


def _clamp(value, low, high, fallback):
    try:
        num = float(value)
    except (TypeError, ValueError):
        return fallback
    if num != num:  # NaN
        return fallback
    return min(high, max(low, num))


def _normalize(raw: dict) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    return {
        "enabled": raw.get("enabled", DEFAULTS["enabled"]) is not False,
        "maxGB": _clamp(raw.get("maxGB"), *CONFIG_LIMITS["maxGB"], DEFAULTS["maxGB"]),
        "maxFileMB": _clamp(raw.get("maxFileMB"), *CONFIG_LIMITS["maxFileMB"], DEFAULTS["maxFileMB"]),
        "ttlDays": _clamp(raw.get("ttlDays"), *CONFIG_LIMITS["ttlDays"], DEFAULTS["ttlDays"]),
    }


def load_config(path: Path = CONFIG_FILE) -> dict:
    """读取缓存配置；文件缺失或损坏时回落到默认值，数值一律夹紧。"""
    raw = {}
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
        if isinstance(data, dict):
            raw = data
    except Exception:
        raw = {}
    return _normalize(raw)


def save_config(cfg: dict, path: Path = CONFIG_FILE) -> dict:
    """原子写回配置（临时文件 + os.replace），返回夹紧后的配置。"""
    data = _normalize(cfg)
    path = Path(path)
    tmp = path.with_name(
        "{}.tmp.{}.{}".format(path.name, os.getpid(), threading.get_ident())
    )
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    return data


_WIN_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def _safe_segment(text: str) -> str:
    """把 host / app / 文件名压成安全的单层路径片段（含 Windows 保留名兜底）。"""
    name = str(text or "").strip().replace("\\", "_").replace("/", "_")
    name = name.replace("..", "_").replace(":", "_").rstrip(" .")
    name = name[:120]
    if not name or name.upper() in _WIN_RESERVED:
        name = "_" + name
    return name or "_"


def _escape_like(text: str) -> str:
    """转义 SQLite LIKE 通配符（配合 ESCAPE '\\' 使用），避免 host/app 中的 _ 越界匹配。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def slice_plan(size: int, total_size: int, tail_bytes: int | None) -> dict:
    """单份缓存如何响应本次尾部请求：从末尾截取 tail_bytes，返回读取计划。

    - size：本地缓存字节数；total_size：上游文件总大小（0 表示未知）；
    - tail_bytes：本次请求的尾部大小，None/0 表示整份；
    - 缓存比请求更小时调用方应先判断（C < T 需回源），这里只做截取。
    """
    size = int(size or 0)
    total = int(total_size or 0) or size
    offset = 0
    if tail_bytes and tail_bytes > 0 and size > tail_bytes:
        offset = size - tail_bytes
    length = max(0, size - offset)
    return {
        "offset": offset,
        "length": length,
        "total": total,
        "truncated": length < total,
    }


class LogCache:
    def __init__(
        self,
        root: Path | None = None,
        db_path: Path | None = None,
        config: dict | None = None,
        config_path: Path | None = None,
    ):
        self.root = Path(root) if root else DEFAULT_ROOT
        self.db_path = Path(db_path) if db_path else DEFAULT_DB
        # 传了 config_path 才写回文件；测试用内存 config 不会污染真实配置
        self.config_path = Path(config_path) if config_path else None
        # 构造入参不做夹紧：load_config/apply_config 负责校验，测试可注入极小阈值
        self.config = dict(DEFAULTS)
        self.config.update(config or {})
        # 可重入锁：store/apply_config/note_tail 内部会嵌套调用同样持锁的方法
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0

    # ── 基础 ────────────────────────────────────────────────
    @property
    def enabled(self) -> bool:
        return self.config.get("enabled") is not False

    @property
    def max_bytes(self) -> int:
        return int(float(self.config.get("maxGB", DEFAULTS["maxGB"])) * 1024 ** 3)

    @property
    def max_file_bytes(self) -> int:
        """单文件上限（字节）：等于历史峰值 maxFileMB，只升不降。"""
        return int(float(self.config.get("maxFileMB", DEFAULTS["maxFileMB"])) * 1024 ** 2)

    def key(self, host: str, app: str, filename: str) -> str:
        return "{}|{}|{}".format(host, app, filename)

    def path_for(self, key: str) -> Path:
        parts = key.split("|")
        if len(parts) < 3:
            parts = parts + ["_"] * (3 - len(parts))
        host, app, filename = parts[0], parts[1], "|".join(parts[2:])
        # 追加 key 摘要：避免截断/字符替换后不同 key 映射到同一文件互相覆盖
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
        return self.root / _safe_segment(host) / _safe_segment(app) / "{}.{}.cache".format(
            _safe_segment(filename), digest
        )

    def _conn(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=5, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(_SCHEMA)
        cols = {row[1] for row in conn.execute("PRAGMA table_info(entries)")}
        for name, ddl in _MIGRATIONS:
            if name not in cols:
                conn.execute(ddl)
        conn.commit()
        return conn

    @contextmanager
    def _open(self):
        """自动提交并关闭连接：Windows 下不关闭会锁住 db 文件。"""
        conn = self._conn()
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    # ── 配置 ────────────────────────────────────────────────
    def apply_config(self, patch: dict | None = None) -> dict:
        """合并并校验配置；有 config_path 时原子写回文件；调小总上限立即淘汰。"""
        with self._lock:
            merged = dict(self.config)
            if isinstance(patch, dict):
                merged.update(patch)
            normalized = _normalize(merged)
            if self.config_path is not None:
                save_config(normalized, self.config_path)
            self.config = normalized
        self.evict_if_needed()
        return dict(normalized)

    def note_tail(self, tail_bytes: int) -> int:
        """尾部下载设置变化时抬高单文件上限峰值；调小不改（只升不降）。返回上限字节。"""
        try:
            tail_bytes = int(tail_bytes or 0)
        except (TypeError, ValueError):
            return self.max_file_bytes
        with self._lock:
            if tail_bytes <= 0 or tail_bytes <= self.max_file_bytes:
                return self.max_file_bytes
            mb = tail_bytes / float(1024 * 1024)
            self.apply_config({"maxFileMB": mb})
            return self.max_file_bytes

    # ── 布局升级 ────────────────────────────────────────────
    def ensure_layout(self) -> bool:
        """布局版本不符时一次性清空旧缓存（不迁移）；返回是否发生了清理。"""
        try:
            with self._lock, self._open() as conn:
                row = conn.execute("SELECT value FROM meta WHERE key = 'layout'").fetchone()
        except Exception:
            return False
        if row and str(row[0]) == str(LAYOUT_VERSION):
            return False
        self._wipe_all()
        return True

    def _wipe_all(self) -> None:
        """清空索引并删除缓存目录下所有文件（含旧版 .tail* 与孤儿文件）。"""
        try:
            with self._lock, self._open() as conn:
                conn.execute("DELETE FROM entries")
                conn.execute(
                    "INSERT INTO meta (key, value) VALUES ('layout', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (str(LAYOUT_VERSION),),
                )
        except Exception:
            pass
        self._sweep_root()

    def _sweep_root(self) -> int:
        """删除 root 下所有残留文件与空目录；返回删除的字节数。"""
        freed = 0
        root = self.root
        if not root.exists():
            return 0
        for dirpath, _dirnames, filenames in os.walk(root, topdown=False):
            for name in filenames:
                p = Path(dirpath) / name
                try:
                    freed += p.stat().st_size
                    p.unlink(missing_ok=True)
                except OSError:
                    pass
            try:
                Path(dirpath).rmdir()  # 只删空目录
            except OSError:
                pass
        return freed

    # ── 读取 ────────────────────────────────────────────────
    def lookup(self, key: str) -> dict | None:
        """命中返回 {path,size,total_size,content_type,truncated,full} 并刷新访问时间。"""
        if not self.enabled:
            return None
        try:
            with self._lock, self._open() as conn:
                row = conn.execute(
                    "SELECT path, size, total_size, content_type, truncated FROM entries WHERE key = ?",
                    (key,),
                ).fetchone()
                if not row:
                    self._misses += 1
                    return None
                path = Path(row[0])
                try:
                    actual = path.stat().st_size
                except OSError:
                    actual = -1
                if actual != int(row[1]):
                    conn.execute("DELETE FROM entries WHERE key = ?", (key,))
                    self._misses += 1
                    return None
                conn.execute(
                    "UPDATE entries SET last_access = ? WHERE key = ?", (_now_ms(), key)
                )
                self._hits += 1
                size = int(row[1])
                total = int(row[2] or 0)
                return {
                    "path": path,
                    "size": size,
                    "total_size": total,
                    "content_type": row[3] or "",
                    "truncated": bool(row[4]),
                    "full": bool(total and size >= total),
                }
        except Exception:
            self._misses += 1
            return None

    # ── 写入 ────────────────────────────────────────────────
    def store(self, key: str, data: bytes, meta: dict | None = None) -> bool:
        """整段写入；超过单文件上限或比已有缓存更小时放弃（只升不降）。

        meta 可带 total_size/content_type/truncated。
        """
        if not self.enabled or not data:
            return False
        size = len(data)
        if size > self.max_file_bytes:
            return False
        path = self.path_for(key)
        tmp = path.with_name(
            "{}.part.{}.{}".format(path.name, os.getpid(), threading.get_ident())
        )
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            # 比较与替换放在同一把锁内：并发请求不会让小缓存覆盖更大的缓存
            with self._lock:
                existing = self._existing_size(key)
                if existing is not None and size < existing:
                    return False
                os.replace(tmp, path)
                self._index(key, path, size, meta or {})
            self.evict_if_needed()
            return True
        except Exception:
            return False
        finally:
            try:
                if tmp.exists():
                    tmp.unlink()
            except OSError:
                pass

    def _existing_size(self, key: str) -> int | None:
        """已有缓存且文件仍在时返回其大小，否则 None。"""
        try:
            with self._lock, self._open() as conn:
                row = conn.execute("SELECT path, size FROM entries WHERE key = ?", (key,)).fetchone()
        except Exception:
            return None
        if not row:
            return None
        try:
            actual = Path(row[0]).stat().st_size
        except OSError:
            return None
        if actual != int(row[1]):
            return None
        return int(row[1])

    def _index(self, key: str, path: Path, size: int, meta: dict) -> None:
        now = _now_ms()
        with self._lock, self._open() as conn:
            conn.execute(
                "INSERT INTO entries (key, path, size, total_size, content_type, truncated, fetched_at, last_access) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET path = excluded.path, size = excluded.size, "
                "total_size = excluded.total_size, content_type = excluded.content_type, "
                "truncated = excluded.truncated, fetched_at = excluded.fetched_at, last_access = excluded.last_access",
                (
                    key,
                    str(path),
                    size,
                    int(meta.get("total_size") or 0),
                    str(meta.get("content_type") or ""),
                    1 if meta.get("truncated") else 0,
                    now,
                    now,
                ),
            )

    # ── 淘汰与清理 ──────────────────────────────────────────
    def evict_if_needed(self) -> int:
        """超过上限时按最久未访问删除，直到降到 90% 水位；返回删除字节数。"""
        if not self.enabled:
            return 0
        removed = 0
        try:
            with self._lock, self._open() as conn:
                total = conn.execute("SELECT COALESCE(SUM(size), 0) FROM entries").fetchone()[0]
                if total <= self.max_bytes:
                    return 0
                target = int(self.max_bytes * 0.9)
                rows = conn.execute(
                    "SELECT key, path, size FROM entries ORDER BY last_access ASC"
                ).fetchall()
                for key, path, size in rows:
                    if total <= target:
                        break
                    try:
                        Path(path).unlink(missing_ok=True)
                    except OSError:
                        pass
                    conn.execute("DELETE FROM entries WHERE key = ?", (key,))
                    total -= int(size)
                    removed += int(size)
        except Exception:
            return removed
        return removed

    def purge_expired(self) -> int:
        """删除超过 ttlDays 未访问的条目；返回删除条数。"""
        ttl_days = float(self.config.get("ttlDays", DEFAULTS["ttlDays"]))
        if ttl_days <= 0:
            return 0
        cutoff = int((time.time() - ttl_days * 86400) * 1000)
        removed = 0
        try:
            with self._lock, self._open() as conn:
                rows = conn.execute(
                    "SELECT key, path FROM entries WHERE last_access < ?", (cutoff,)
                ).fetchall()
                for key, path in rows:
                    try:
                        Path(path).unlink(missing_ok=True)
                    except OSError:
                        pass
                    conn.execute("DELETE FROM entries WHERE key = ?", (key,))
                    removed += 1
        except Exception:
            return removed
        return removed

    def clear(self) -> dict:
        """清空全部缓存文件与索引（含孤儿文件）；返回 {removed, bytes}。"""
        removed = 0
        freed = 0
        try:
            with self._lock, self._open() as conn:
                rows = conn.execute("SELECT path FROM entries").fetchall()
                for (path,) in rows:
                    try:
                        size = Path(path).stat().st_size
                    except OSError:
                        size = 0
                    try:
                        Path(path).unlink(missing_ok=True)
                        freed += size
                    except OSError:
                        pass
                    removed += 1
                conn.execute("DELETE FROM entries")
        except Exception:
            pass
        # 扫掉目录里没进索引的残留文件（旧版 .tail* / 中断的 .part）
        freed += self._sweep_root()
        return {"removed": removed, "bytes": freed}

    def list_entries(self, host: str = "", app: str = "") -> list[dict]:
        """按 host/app 前缀列出缓存条目（用于前端标记缓存状态）；空参数返回全部。"""
        if not self.enabled:
            return []
        prefix = ""
        if host and app:
            prefix = "{}|{}|".format(host, app)
        elif host:
            prefix = "{}|".format(host)
        try:
            with self._lock, self._open() as conn:
                if prefix:
                    rows = conn.execute(
                        "SELECT key, size, total_size, last_access FROM entries "
                        "WHERE key LIKE ? ESCAPE '\\' ORDER BY last_access DESC",
                        (_escape_like(prefix) + "%",),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT key, size, total_size, last_access FROM entries "
                        "ORDER BY last_access DESC"
                    ).fetchall()
        except Exception:
            return []
        out = []
        for key, size, total, access in rows:
            parts = str(key).split("|")
            if len(parts) < 3:
                continue
            size = int(size)
            total = int(total or 0)
            out.append({
                "file": "|".join(parts[2:]),
                "size": size,
                "totalSize": total,
                "full": bool(total and size >= total),
                "lastAccess": int(access),
            })
        return out

    def stats(self) -> dict:
        files = 0
        total = 0
        try:
            with self._lock, self._open() as conn:
                files, total = conn.execute(
                    "SELECT COUNT(*), COALESCE(SUM(size), 0) FROM entries"
                ).fetchone()
        except Exception:
            pass
        return {
            "enabled": self.enabled,
            "files": int(files or 0),
            "bytes": int(total or 0),
            "maxBytes": self.max_bytes,
            "maxFileBytes": self.max_file_bytes,
            "maxGB": float(self.config.get("maxGB", DEFAULTS["maxGB"])),
            "maxFileMB": float(self.config.get("maxFileMB", DEFAULTS["maxFileMB"])),
            "ttlDays": float(self.config.get("ttlDays", DEFAULTS["ttlDays"])),
            "hits": self._hits,
            "misses": self._misses,
            "root": str(self.root),
        }


# 进程级单例：server.py 直接复用；测试自行构造实例
cache = LogCache(config=load_config(), config_path=CONFIG_FILE)
