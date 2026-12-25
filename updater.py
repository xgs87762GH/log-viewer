#!/usr/bin/env python3
"""Log Viewer 自更新核心：检查、下载校验、安全解压、备份、原子替换、重启与回滚。

设计约定：
- 更新源为 GitHub Release（公开只读 API），发布资产为 `log-viewer-v<ver>.zip` 与 `release.json` 校验清单。
- 更新包必须带预构建的 `frontend/dist`；目标机无需 Node。
- 永不覆盖本地私有配置与数据：`config/{logs,access,cache}.json`、`.env`、
  `data/`、`backup/`、`.runtime/`、`frontend/node_modules/`、`.git/` 等。
- 替换前先备份到 `backup/update-<old>-<ts>.zip`（附 `.json` 元数据），
  重启后经 `/api/health` 校验版本；失败自动回滚并重启旧版本。
- 更新/回滚执行在独立进程（本文件 CLI）中完成，避免服务进程替换自身文件。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

GITHUB_REPO = "xgs87762GH/log-viewer"
DEFAULT_API_BASE = "https://api.github.com"
CHECK_TTL_SEC = 30 * 60
CHECK_TIMEOUT_SEC = 10
DOWNLOAD_TIMEOUT_SEC = 90
MAX_PACKAGE_BYTES = 200 * 1024 * 1024
MAX_EXTRACT_BYTES = 400 * 1024 * 1024
MAX_EXTRACT_FILES = 5000
MANIFEST_ASSET = "release.json"
HEALTH_TIMEOUT_SEC = 35
# GitHub 直连不稳定时的代理备选前缀（可用 LOG_VIEWER_GITHUB_PROXIES 覆盖，逗号分隔；设为空字符串关闭）
DEFAULT_GITHUB_PROXIES = (
    "https://ghproxy.net",
    "https://gh-proxy.com",
    "https://ghfast.top",
)
_GITHUB_HOSTS = {
    "api.github.com", "github.com",
    "objects.githubusercontent.com", "release-assets.githubusercontent.com",
}

STATE_FILE_NAME = "update-state.json"
LOG_FILE_NAME = "update.log"
LOCK_FILE_NAME = "update.lock"
STAGING_DIR_NAME = "update"

ACTIVE_PHASES = (
    "queued", "downloading", "verifying", "extracting", "backing_up",
    "stopping", "replacing", "starting", "health_checking", "rolling_back",
)
TERMINAL_PHASES = ("done", "failed", "rolled_back")

# 永不覆盖 / 不写入的目标（小写、POSIX 分隔符比较）
PROTECTED_EXACT = {
    "config/logs.json",
    "config/access.json",
    "config/cache.json",
    ".env",
}
PROTECTED_DIR_PREFIXES = (
    "data/",
    "backup/",
    ".runtime/",
    "frontend/node_modules/",
    ".git/",
    ".codebuddy/",
    ".playwright-cli/",
    ".venv/",
)
# 合并回滚元数据、发布清单等生成物也不应从旧备份错误覆盖
SKIP_INSTALL_SUFFIXES = (".pyc", ".pyo")

_SEMVER = re.compile(
    r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$"
)
_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")

_update_cache: dict = {"payload": None, "ts": 0.0}


class UpdateError(Exception):
    """可直接展示给用户的更新错误。"""


# ── 版本工具 ────────────────────────────────────────────

def normalize_version(raw) -> str:
    m = _SEMVER.match(str(raw if raw is not None else "").strip())
    if not m:
        return ""
    core = ".".join(str(int(x)) for x in (m.group(1), m.group(2) or 0, m.group(3) or 0))
    return "{}-{}".format(core, m.group(4)) if m.group(4) else core


def _split_pre(version: str):
    i = version.find("-")
    return (version, "") if i < 0 else (version[:i], version[i + 1:])


def _compare_prerelease(a: str, b: str) -> int:
    a_segs, b_segs = a.split("."), b.split(".")
    for i in range(max(len(a_segs), len(b_segs))):
        x = a_segs[i] if i < len(a_segs) else None
        y = b_segs[i] if i < len(b_segs) else None
        if x is None:
            return -1
        if y is None:
            return 1
        if x == y:
            continue
        x_num, y_num = x.isdigit(), y.isdigit()
        if x_num and y_num:
            return 1 if int(x) > int(y) else -1
        if x_num != y_num:
            return -1 if x_num else 1
        return 1 if x > y else -1
    return 0


def compare_versions(a, b) -> int:
    x = normalize_version(a)
    y = normalize_version(b)
    if not x and not y:
        return 0
    if not x:
        return -1
    if not y:
        return 1
    xc, xp = _split_pre(x)
    yc, yp = _split_pre(y)
    xn = [int(n) for n in xc.split(".")]
    yn = [int(n) for n in yc.split(".")]
    for i in range(3):
        if xn[i] != yn[i]:
            return 1 if xn[i] > yn[i] else -1
    if not xp and not yp:
        return 0
    if not xp:
        return 1
    if not yp:
        return -1
    return _compare_prerelease(xp, yp)


def is_update_available(current, latest) -> bool:
    return compare_versions(latest, current) > 0


def read_version(root: Path = HERE) -> str:
    try:
        return (Path(root) / "VERSION").read_text(encoding="utf-8-sig").strip() or "0.0.0"
    except Exception:
        return "0.0.0"


def _repo_config() -> tuple[str, str]:
    api_base = (os.environ.get("LOG_VIEWER_UPDATE_API_BASE") or DEFAULT_API_BASE).rstrip("/")
    repo = (os.environ.get("LOG_VIEWER_UPDATE_REPO") or GITHUB_REPO).strip()
    return api_base, repo


def _release_page_url(repo: str) -> str:
    return "https://github.com/{}/releases".format(repo)


# ── 网络（直连，忽略系统代理）────────────────────────────

def _opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _open_url(url: str, timeout: float, headers: dict | None = None, max_bytes: int | None = None):
    req = urllib.request.Request(url, headers={
        "User-Agent": "log-viewer-updater",
        **(headers or {}),
    })
    try:
        return _opener().open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        raise UpdateError("HTTP {}（{}）".format(e.code, url.split("?")[0])) from e
    except urllib.error.URLError as e:
        raise UpdateError("网络不可达：{}".format(e.reason)) from e
    except Exception as e:
        raise UpdateError("请求失败：{}".format(e)) from e


def _github_proxies() -> list[str]:
    raw = os.environ.get("LOG_VIEWER_GITHUB_PROXIES")
    if raw is None:
        return list(DEFAULT_GITHUB_PROXIES)
    return [p.strip().rstrip("/") for p in raw.split(",") if p.strip()]


def _candidate_urls(url: str) -> list[str]:
    """GitHub 直连 URL 后面追加代理备选；其它地址（含本地测试服务）保持单候选。"""
    url = str(url or "").strip()
    out = [url]
    try:
        import urllib.parse
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or parsed.netloc.lower() not in _GITHUB_HOSTS:
            return out
    except Exception:
        return out
    for prefix in _github_proxies():
        cand = prefix + "/" + url
        if cand not in out:
            out.append(cand)
    return out


def _fetch_json(url: str, timeout: float = CHECK_TIMEOUT_SEC):
    """读取 JSON；直连失败时依次尝试 GitHub 代理备选。"""
    limit = 2 * 1024 * 1024
    candidates = _candidate_urls(url)
    last = None
    for i, candidate in enumerate(candidates):
        # 备选代理给更短的超时，避免启动时长时间卡住
        t = timeout if i == 0 else min(timeout, 8)
        try:
            with _open_url(candidate, t, headers={"Accept": "application/vnd.github+json"}) as resp:
                raw = resp.read(limit + 1)
            if len(raw) > limit:
                raise UpdateError("响应过大")
            try:
                return json.loads(raw.decode("utf-8-sig"))
            except Exception as e:
                raise UpdateError("响应不是合法 JSON") from e
        except (UpdateError, OSError, ValueError) as e:
            last = e
    msg = str(last or "网络不可达")
    raise UpdateError("{}（已尝试直连与 {} 个代理备选）".format(msg, max(0, len(candidates) - 1)))


def _is_http_url(url) -> bool:
    try:
        import urllib.parse
        p = urllib.parse.urlparse(str(url or "").strip())
        return p.scheme in ("http", "https") and bool(p.netloc)
    except Exception:
        return False


# ── 检查更新 ────────────────────────────────────────────

def _base_payload(current: str, repo: str) -> dict:
    return {
        "ok": True,
        "current": current,
        "latest": "",
        "available": False,
        "canUpdate": False,
        "reason": "",
        "notes": "",
        "publishedAt": "",
        "releaseUrl": _release_page_url(repo),
        "assetName": "",
        "assetUrl": "",
        "assetSize": 0,
        "sha256": "",
        "checkedAt": int(time.time() * 1000),
        "source": "",
    }


def _pick_best_release(releases):
    best = None
    for rel in releases if isinstance(releases, list) else []:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        if rel.get("prerelease"):
            continue
        version = normalize_version(rel.get("tag_name"))
        if not version or "-" in version:
            continue
        if best is None or compare_versions(version, best[0]) > 0:
            best = (version, rel)
    return best


def _pick_latest_tag(tags):
    best = None
    for item in tags if isinstance(tags, list) else []:
        tag = item if isinstance(item, str) else (item or {}).get("name")
        version = normalize_version(tag)
        if not version:
            continue
        if best is None or compare_versions(version, best) > 0:
            best = version
    return best


def _extract_manifest_valid(manifest, version: str, asset_name: str) -> str:
    if not isinstance(manifest, dict):
        raise UpdateError("校验清单格式不合法")
    if normalize_version(manifest.get("version")) != version:
        raise UpdateError("校验清单版本与发布不一致")
    if str(manifest.get("asset") or "") != asset_name:
        raise UpdateError("校验清单与更新包不匹配")
    digest = str(manifest.get("sha256") or "").strip().lower()
    if not _SHA256.match(digest):
        raise UpdateError("校验清单缺少合法的 sha256")
    return digest


def _check_remote(current: str) -> dict:
    api_base, repo = _repo_config()
    payload = _base_payload(current, repo)
    latest = None
    release_item = None
    releases_api_ok = False
    release_error = ""
    try:
        releases = _fetch_json(
            "{}/repos/{}/releases?per_page=30".format(api_base, repo)
        )
        releases_api_ok = True
        best = _pick_best_release(releases)
        if best:
            latest, release_item = best
    except UpdateError as e:
        release_error = str(e)

    if latest is None:
        # Release 接口不可用或尚未发布 Release：退回 tags 仅保留版本提示能力
        try:
            tags = _fetch_json("{}/repos/{}/tags?per_page=30".format(api_base, repo))
            latest = _pick_latest_tag(tags)
        except UpdateError:
            if not releases_api_ok:
                payload["reason"] = "检查更新失败：{}".format(release_error)
            payload["ok"] = False
            return payload

    if not latest:
        if not payload["reason"]:
            payload["ok"] = True
        return payload

    payload["latest"] = latest
    if not is_update_available(current, latest):
        return payload

    payload["available"] = True
    if not release_item:
        payload["reason"] = "发现新版本，但尚未发布可自助更新的安装包"
        payload["source"] = "tag"
        return payload

    payload["source"] = "release"
    payload["notes"] = str(release_item.get("body") or "").strip()[:8000]
    payload["publishedAt"] = str(release_item.get("published_at") or "")
    html_url = release_item.get("html_url")
    if _is_http_url(html_url):
        payload["releaseUrl"] = html_url

    assets = release_item.get("assets") if isinstance(release_item.get("assets"), list) else []
    by_name = {
        str(a.get("name") or ""): a
        for a in assets
        if isinstance(a, dict) and a.get("name")
    }
    asset_name = "log-viewer-v{}.zip".format(latest)
    zip_asset = by_name.get(asset_name)
    manifest_asset = by_name.get(MANIFEST_ASSET)
    if zip_asset is None:
        payload["reason"] = "新版本尚未上传更新包（{}）".format(asset_name)
        return payload
    zip_url = str(zip_asset.get("browser_download_url") or "")
    if not _is_http_url(zip_url):
        payload["reason"] = "更新包下载地址不合法"
        return payload
    if manifest_asset is None:
        payload["reason"] = "更新包缺少校验清单（{}）".format(MANIFEST_ASSET)
        return payload
    manifest_url = str(manifest_asset.get("browser_download_url") or "")
    if not _is_http_url(manifest_url):
        payload["reason"] = "校验清单下载地址不合法"
        return payload
    try:
        manifest = _fetch_json(manifest_url, timeout=CHECK_TIMEOUT_SEC)
        digest = _extract_manifest_valid(manifest, latest, asset_name)
    except UpdateError as e:
        payload["reason"] = "更新包校验信息不可用：{}".format(e)
        return payload

    payload.update({
        "canUpdate": True,
        "reason": "",
        "assetName": asset_name,
        "assetUrl": zip_url,
        "assetSize": int(zip_asset.get("size") or manifest.get("size") or 0),
        "sha256": digest,
    })
    return payload


def check_update(force: bool = False, current: str | None = None, root: Path = HERE) -> dict:
    """检查新版本。成功结果缓存 30 分钟；失败不缓存。"""
    ver = normalize_version(current) if current is not None else normalize_version(read_version(root))
    now = time.time()
    cached = _update_cache.get("payload")
    if (
        not force
        and cached
        and cached.get("current") == ver
        and now - float(_update_cache.get("ts") or 0) < CHECK_TTL_SEC
    ):
        return dict(cached)
    payload = _check_remote(ver)
    if payload.get("ok"):
        _update_cache["payload"] = dict(payload)
        _update_cache["ts"] = now
    return payload


# ── 状态与日志 ───────────────────────────────────────────

def _runtime(root: Path) -> Path:
    return Path(root) / ".runtime"


def _state_file(root: Path) -> Path:
    return _runtime(root) / STATE_FILE_NAME


def _log_file(root: Path) -> Path:
    return _runtime(root) / LOG_FILE_NAME


def _lock_file(root: Path) -> Path:
    return _runtime(root) / LOCK_FILE_NAME


def _write_json_atomic(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _read_state(root: Path) -> dict:
    path = _state_file(root)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_state(root: Path, state: dict) -> None:
    state["updatedAt"] = int(time.time() * 1000)
    _write_json_atomic(_state_file(root), state)


def _log_line(root: Path, message: str) -> None:
    line = "[{}] {}\n".format(time.strftime("%Y-%m-%d %H:%M:%S"), message)
    path = _log_file(root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > 1024 * 1024:
            os.replace(path, path.with_name(path.name + ".1"))
        with open(path, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass


def _tail_log(root: Path, lines: int = 50) -> str:
    path = _log_file(root)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""
    all_lines = text.splitlines()
    return "\n".join(all_lines[-lines:])


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    try:
        from procutil import pid_alive
        return pid_alive(pid)
    except Exception:
        try:
            if os.name == "nt":
                return False
            os.kill(pid, 0)
            return True
        except Exception:
            return False


def _read_lock(root: Path) -> dict:
    try:
        data = json.loads(_lock_file(root).read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _lock_is_live(lock: dict) -> bool:
    if not lock:
        return False
    if lock.get("armed"):
        # trigger 预占锁：子进程应在数秒内接管；超时视为启动失败残留
        try:
            created = int(lock.get("createdAt") or 0)
        except Exception:
            created = 0
        if created and int(time.time() * 1000) - created < 15000:
            return True
        return False
    return _pid_alive(lock.get("pid"))


def _acquire_lock(root: Path, token: str | None = None) -> str:
    """获取更新互斥锁。带 token 时允许接管 trigger 预占的 armed 锁。"""
    runtime = _runtime(root)
    runtime.mkdir(parents=True, exist_ok=True)
    lock_path = _lock_file(root)
    existing = _read_lock(root)
    new_token = uuid.uuid4().hex
    if existing:
        if token and existing.get("token") == token and existing.get("armed"):
            content = {"pid": os.getpid(), "token": new_token, "armed": False}
            _write_json_atomic(lock_path, content)
            return new_token
        if _lock_is_live(existing):
            raise UpdateError("已有更新任务正在进行中")
        try:
            lock_path.unlink()
        except OSError:
            pass
    content = {"pid": os.getpid(), "token": new_token, "armed": False}
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(content, f)
        return new_token
    except FileExistsError as e:
        raise UpdateError("已有更新任务正在进行中") from e


def _release_lock(root: Path) -> None:
    lock_path = _lock_file(root)
    existing = _read_lock(root)
    if existing and int(existing.get("pid") or 0) == os.getpid():
        try:
            lock_path.unlink()
        except OSError:
            pass


def _is_active(state: dict) -> bool:
    return state.get("phase") in ACTIVE_PHASES


def update_in_progress(root: Path = HERE) -> bool:
    state = _read_state(root)
    if _is_active(state):
        pid = int(state.get("updaterPid") or 0)
        updated = int(state.get("updatedAt") or 0)
        if pid > 0 and _pid_alive(pid):
            return True
        if pid <= 0 and updated and int(time.time() * 1000) - updated < 15000:
            return True
    lock = _read_lock(root)
    if lock and _lock_is_live(lock):
        return True
    return False


def get_status(root: Path = HERE) -> dict:
    state = _read_state(root)
    current = read_version(root)
    if not state:
        return {
            "phase": "idle",
            "currentVersion": current,
            "message": "",
            "error": "",
            "canRollback": False,
            "log": _tail_log(root),
        }
    result = dict(state)
    result["currentVersion"] = current
    phase = result.get("phase")
    if phase in ACTIVE_PHASES:
        pid = int(result.get("updaterPid") or 0)
        updated = int(result.get("updatedAt") or 0)
        now_ms = int(time.time() * 1000)
        # 宽限期：避免「读到旧状态快照 → 更新进程刚写完终态退出」之间误判为失败
        if pid > 0 and not _pid_alive(pid) and now_ms - updated > 4000:
            result["phase"] = "failed"
            result["error"] = result.get("error") or "更新进程已退出（可能被中断）"
        elif pid <= 0 and updated and now_ms - updated > 15000:
            result["phase"] = "failed"
            result["error"] = result.get("error") or "更新进程未能启动"
    result["log"] = _tail_log(root)
    return result


# ── 校验 / 解压 / 路径保护 ───────────────────────────────

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _normalize_rel(name: str) -> str:
    rel = str(name or "").replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def is_protected(rel: str) -> bool:
    rel = _normalize_rel(rel).lower()
    if not rel:
        return True
    if rel in PROTECTED_EXACT:
        return True
    if any(rel.startswith(p) for p in PROTECTED_DIR_PREFIXES):
        return True
    if rel.endswith(SKIP_INSTALL_SUFFIXES):
        return True
    parts = rel.split("/")
    if any(p in ("__pycache__", ".git") for p in parts):
        return True
    return False


def _safe_member_path(name: str) -> str:
    raw = str(name or "").replace("\\", "/")
    if not raw or raw.startswith("/"):
        raise UpdateError("更新包包含非法路径：{}".format(name))
    if re.match(r"^[A-Za-z]:", raw):
        raise UpdateError("更新包包含非法路径：{}".format(name))
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise UpdateError("更新包包含路径穿越：{}".format(name))
    return "/".join(parts)


def safe_extract_zip(
    zip_path: Path,
    dest: Path,
    *,
    max_files: int = MAX_EXTRACT_FILES,
    max_total: int = MAX_EXTRACT_BYTES,
) -> list[str]:
    """安全解压：拒绝绝对路径 / `..` / 符号链接 / 超限压缩炸弹，返回文件相对路径列表。"""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    dest_real = os.path.realpath(str(dest))
    files: list[str] = []
    total = 0
    try:
        zf = zipfile.ZipFile(zip_path, "r")
    except (zipfile.BadZipFile, OSError) as e:
        raise UpdateError("更新包不是合法的 zip 文件：{}".format(e)) from e
    with zf:
        infos = zf.infolist()
        if len(infos) > max_files:
            raise UpdateError("更新包文件数量超过上限（{}）".format(max_files))
        for info in infos:
            name = info.filename
            if not name or name.endswith("/"):
                continue
            rel = _safe_member_path(name)
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise UpdateError("更新包包含符号链接：{}".format(name))
            total += int(info.file_size or 0)
            if total > max_total:
                raise UpdateError("更新包解压后体积超过上限")
            target = Path(dest_real) / rel
            target_real = os.path.realpath(str(target))
            if os.path.commonpath([dest_real, target_real]) != dest_real:
                raise UpdateError("更新包包含路径穿越：{}".format(name))
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out, length=1024 * 64)
            files.append(rel)
    return files


def validate_package(pkg_dir: Path, expected_version: str | None = None) -> str:
    """校验更新包结构与版本，返回包内版本号。"""
    pkg_dir = Path(pkg_dir)
    if not (pkg_dir / "server.py").is_file() or not (pkg_dir / "updater.py").is_file():
        raise UpdateError("更新包结构不完整：缺少 server.py / updater.py")
    if not (pkg_dir / "manage.py").is_file():
        raise UpdateError("更新包结构不完整：缺少 manage.py")
    for mod in ("config_store.py", "access_store.py", "logcache.py", "procutil.py", "envfile.py"):
        if not (pkg_dir / mod).is_file():
            raise UpdateError("更新包结构不完整：缺少 {}".format(mod))
    if not (pkg_dir / "frontend" / "dist" / "index.html").is_file():
        raise UpdateError("更新包缺少预构建的 frontend/dist/index.html")
    version_file = pkg_dir / "VERSION"
    if not version_file.is_file():
        raise UpdateError("更新包缺少 VERSION")
    pkg_version = normalize_version(version_file.read_text(encoding="utf-8-sig"))
    if not pkg_version:
        raise UpdateError("更新包 VERSION 不是合法版本号")
    if expected_version and normalize_version(expected_version) != pkg_version:
        raise UpdateError("更新包版本（{}）与目标版本（{}）不一致".format(
            pkg_version, normalize_version(expected_version)))
    manifest_file = pkg_dir / "release.json"
    if manifest_file.is_file():
        try:
            manifest = json.loads(manifest_file.read_text(encoding="utf-8-sig"))
        except Exception as e:
            raise UpdateError("更新包 release.json 无法解析") from e
        if normalize_version((manifest or {}).get("version")) != pkg_version:
            raise UpdateError("更新包 release.json 版本与 VERSION 不一致")
    return pkg_version


def collect_install_files(staged_dir: Path) -> list[str]:
    """列出可安装文件（跳过受保护路径与缓存文件）。"""
    root = Path(staged_dir)
    out: list[str] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if is_protected(rel):
            continue
        out.append(rel)
    return out


# ── 下载 ────────────────────────────────────────────────

def download_package(url: str, dest: Path, expected_sha256: str | None = None,
                     root: Path | None = None, on_progress=None) -> str:
    """流式下载更新包到 dest，边下边算 sha256；直连失败时尝试 GitHub 代理备选。

    on_progress(done_bytes, total_bytes) 用于向更新状态写入下载进度（total 为 0 表示未知）。
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not _is_http_url(url):
        raise UpdateError("更新包下载地址不合法")
    candidates = _candidate_urls(url)
    last = None
    for index, candidate in enumerate(candidates):
        tmp = dest.with_name(dest.name + ".part")
        h = hashlib.sha256()
        size = 0
        last_report = 0.0
        try:
            with _open_url(candidate, DOWNLOAD_TIMEOUT_SEC) as resp, open(tmp, "wb") as out:
                cl = resp.headers.get("Content-Length")
                total = int(cl) if cl and str(cl).isdigit() else 0
                while True:
                    chunk = resp.read(1024 * 64)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > MAX_PACKAGE_BYTES:
                        raise UpdateError("更新包体积超过上限")
                    h.update(chunk)
                    out.write(chunk)
                    now = time.time()
                    if on_progress and (now - last_report >= 0.5 or (total and size >= total)):
                        last_report = now
                        on_progress(size, total)
                if root is not None and total:
                    _log_line(root, "更新包下载完成：{:.1f} MB".format(size / (1024 * 1024)))
            digest = h.hexdigest()
            if expected_sha256 and digest.lower() != str(expected_sha256).lower():
                raise UpdateError("更新包 sha256 校验失败")
            os.replace(tmp, dest)
            return digest
        except (UpdateError, OSError, ValueError) as e:
            last = e
            try:
                tmp.unlink()
            except OSError:
                pass
    raise last or UpdateError("下载失败")


# ── 备份 / 恢复 ──────────────────────────────────────────

def create_backup(
    root: Path,
    from_version: str,
    to_version: str,
    files: list[str],
    added: list[str],
) -> dict:
    """备份将被覆盖的现有文件；返回元数据（同时落盘 backup/update-*.json）。"""
    root = Path(root)
    backup_dir = root / "backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = "update-v{}-{}".format(normalize_version(from_version) or "unknown", stamp)
    zip_name = base + ".zip"
    meta_name = base + ".json"
    zip_path = backup_dir / zip_name
    meta_path = backup_dir / meta_name
    existing = [rel for rel in files if (root / rel).is_file()]
    tmp_zip = zip_path.with_name(zip_path.name + ".tmp")
    with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in existing:
            zf.write(root / rel, arcname=rel)
    os.replace(tmp_zip, zip_path)
    meta = {
        "fromVersion": normalize_version(from_version),
        "toVersion": normalize_version(to_version),
        "createdAt": int(time.time() * 1000),
        "backup": zip_name,
        "files": existing,
        "added": [rel for rel in added if rel not in existing],
    }
    _write_json_atomic(meta_path, meta)
    return {"meta": meta, "metaPath": meta_path, "zipPath": zip_path, "metaName": meta_name,
            "zipName": zip_name}


def restore_backup(root: Path, meta_path: Path) -> dict:
    """按备份元数据恢复：先删除更新新增的文件，再用备份覆盖原有文件。"""
    root = Path(root)
    meta_path = Path(meta_path)
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
    except Exception as e:
        raise UpdateError("备份元数据无法读取：{}".format(e)) from e
    zip_name = str(meta.get("backup") or "")
    backup_dir = root / "backup"
    zip_path = backup_dir / Path(zip_name).name
    if not zip_name or not zip_path.is_file():
        raise UpdateError("备份文件不存在，无法回滚")
    for rel in meta.get("added") or []:
        try:
            rel_norm = _safe_member_path(rel)
        except UpdateError:
            continue
        if is_protected(rel_norm):
            continue
        target = root / rel_norm
        try:
            if target.is_file():
                target.unlink()
        except OSError:
            pass
    staging = _runtime(root) / STAGING_DIR_NAME / ("restore-" + uuid.uuid4().hex[:8])
    try:
        extracted = safe_extract_zip(zip_path, staging)
        restored = 0
        for rel in extracted:
            if is_protected(rel):
                continue
            src = staging / rel
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".update-tmp")
            shutil.copy2(src, tmp)
            os.replace(tmp, dest)
            restored += 1
        return {"restored": restored, "fromVersion": meta.get("fromVersion"),
                "toVersion": meta.get("toVersion")}
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def latest_backup_meta(root: Path = HERE) -> Path | None:
    state = _read_state(root)
    name = state.get("backupMeta")
    if isinstance(name, str) and name:
        candidate = Path(root) / "backup" / Path(name).name
        if candidate.is_file():
            return candidate
    backup_dir = Path(root) / "backup"
    candidates = sorted(backup_dir.glob("update-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


# ── 进程 / 健康检查 ──────────────────────────────────────

def _wait_port_free(port: int, timeout: float = 15.0) -> bool:
    from manage import port_in_use
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not port_in_use(port):
            return True
        time.sleep(0.25)
    return not port_in_use(port)


def _win_flags(extra: int = 0) -> int:
    """Windows 辅助进程统一不带控制台窗口，避免更新过程反复闪 cmd 弹窗。"""
    if os.name != "nt":
        return 0
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) | extra


def _terminate_pid(pid: int, timeout: float = 10.0) -> bool:
    """只结束单个进程（不结束子进程树）。

    关键：API 触发的更新进程是服务进程的子进程，若用 taskkill /T 会连同
    更新进程自身一起被杀，导致更新中断在 stopping 阶段。因此这里必须单杀。
    """
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0 or pid == os.getpid() or not _pid_alive(pid):
        return False
    try:
        if os.name == "nt":
            r = subprocess.run(
                ["taskkill", "/PID", str(pid), "/F"],
                capture_output=True, timeout=timeout, check=False,
                creationflags=_win_flags(),
            )
            return r.returncode == 0
        os.kill(pid, signal.SIGTERM)
        return True
    except Exception:
        return False


def _stop_server(root: Path, port: int, server_pid: int = 0) -> None:
    """停止本目录服务：只结束 server.py 进程本身，保留更新子进程存活。"""
    try:
        import manage
        from procutil import port_owner_pids, command_line
    except Exception as e:
        _log_line(root, "加载进程工具失败：{}".format(e))
        return
    pids = manage.load_pids()
    cwd_hint = pids.get("cwd", "")
    killed: set[int] = set()
    own_pid_killed = False
    # 优先使用触发方传入的服务 PID（API 触发即当前服务进程），最可靠且不依赖 WMI 查询
    try:
        server_pid = int(server_pid or 0)
    except Exception:
        server_pid = 0
    for pid in [server_pid, pids.get("server"), pids.get("backend")]:
        try:
            pid_int = int(pid or 0)
        except Exception:
            continue
        if pid_int <= 0 or pid_int in killed or pid_int == os.getpid():
            continue
        if not _pid_alive(pid_int):
            continue
        try:
            if _terminate_pid(pid_int):
                killed.add(pid_int)
                own_pid_killed = True
                _log_line(root, "已关闭服务进程 PID={}（目录={}）".format(pid_int, cwd_hint))
        except Exception as e:
            _log_line(root, "关闭服务进程失败：{}".format(e))
    # 已精确关闭本目录服务时不再做端口兜底，避免误杀监听在同端口的其它实例；
    # 仅当没有可用 PID 记录（例如直接 python server.py 启动且由 CLI 触发）才按端口兜底。
    if not own_pid_killed:
        owners = port_owner_pids(port)
        _log_line(root, "端口兜底检测 port={} owners={}".format(port, owners))
        for pid in owners:
            if pid in killed or pid == os.getpid():
                continue
            cmd = (command_line(pid) or "").lower()
            _log_line(root, "端口占用者 PID={} 命令行={!r}".format(pid, cmd[:160]))
            if "server.py" in cmd:
                if _terminate_pid(pid):
                    killed.add(pid)
                    _log_line(root, "已关闭占用端口 {} 的服务进程 PID={}".format(port, pid))
    try:
        import manage
        pids = manage.load_pids()
        manage.remove_server_pid(pids, port)
        manage.save_pids(pids)
    except Exception:
        pass


def _start_server(root: Path, port: int) -> bool:
    import manage
    manage.APP_PORT = port
    manage.APP_URL = "http://localhost:{}".format(port)
    try:
        return manage.start_server(ensure_ui=False, force_build=False, skip_preflight=True)
    except TypeError:
        return manage.start_server(ensure_ui=False, force_build=False)
    except Exception as e:
        _log_line(root, "启动服务异常：{}".format(e))
        return False


def health_check(port: int, expected_version: str | None = None, timeout: float = HEALTH_TIMEOUT_SEC) -> dict:
    """轮询 /api/health；指定版本时必须匹配。返回健康检查响应。"""
    url = "http://127.0.0.1:{}/api/health".format(port)
    deadline = time.time() + timeout
    last_err = ""
    expected = normalize_version(expected_version) if expected_version else ""
    while time.time() < deadline:
        try:
            with _opener().open(urllib.request.Request(url), timeout=2) as resp:
                data = json.loads(resp.read(65536).decode("utf-8"))
            if isinstance(data, dict) and data.get("status") == "ok":
                ver = normalize_version(data.get("version"))
                if not expected or ver == expected:
                    return data
                last_err = "服务版本为 {}，期望 {}".format(ver or "未知", expected)
        except Exception as e:
            last_err = str(e)
        time.sleep(0.4)
    raise UpdateError("健康检查超时：{}".format(last_err or "服务未就绪"))


def _dev_mode_running(root: Path) -> bool:
    try:
        import manage
        pids = manage.load_pids()
        return bool(pids.get("frontend") and _pid_alive(pids.get("frontend")))
    except Exception:
        return False


def _port_owned_by_other(root: Path, port: int) -> bool:
    try:
        import manage
        from procutil import port_owner_pids, command_line
        if not manage.port_in_use(port):
            return False
        pids = manage.load_pids()
        own = pids.get("server") or pids.get("backend")
        owners = port_owner_pids(port)
        if own and own in owners and manage.is_own_server(own, owners):
            return False
        # 未记录在 pids.json（例如直接运行 python server.py）：按命令行识别为本服务
        for owner in owners:
            cmd = (command_line(owner) or "").lower()
            if "server.py" in cmd:
                return False
        return True
    except Exception:
        return False


# ── 状态阶段更新 ─────────────────────────────────────────

def _phase(root: Path, state: dict, phase: str, message: str, **extra) -> dict:
    state = dict(state)
    state.update(extra)
    state["phase"] = phase
    state["message"] = message
    if phase in TERMINAL_PHASES:
        state["finishedAt"] = int(time.time() * 1000)
    _write_state(root, state)
    _log_line(root, "[{}] {}".format(phase, message))
    return state


# ── 应用更新 ────────────────────────────────────────────

def recover_interrupted(root: Path = HERE, port: int = 8090) -> str:
    """服务启动时自愈：上一次更新进程意外退出（如进程树被回收）后恢复可用状态。

    - 仅处理阶段仍是 ACTIVE_PHASES、且 updaterPid 已不存在的残留状态；
    - 若已开始替换文件（replacing / starting / health_checking），用最近备份恢复旧版本；
    - 把状态标记为 failed，随后由 manage.start_server 正常拉起服务，避免「更新后项目直接挂了」。
    """
    root = Path(root)
    state = _read_state(root)
    if not state or state.get("phase") not in ACTIVE_PHASES:
        return ""
    if _pid_alive(state.get("updaterPid")):
        return ""
    phase = state.get("phase")
    meta = str(state.get("backupMeta") or "")
    restored = False
    if phase in ("replacing", "starting", "health_checking") and meta:
        meta_path = root / "backup" / Path(meta).name
        if meta_path.is_file():
            try:
                restore_backup(root, meta_path)
                restored = True
            except Exception as e:
                _log_line(root, "启动自恢复备份失败：{}".format(e))
    message = "更新进程意外中断，已{}".format(
        "恢复旧版本备份并重新启动" if restored else "清理中断状态")
    failed = _phase(
        root, state, "failed", message,
        error="更新进程退出（PID={}），中断阶段={}".format(state.get("updaterPid") or "?", phase),
        canRollback=bool(meta),
    )
    _log_line(root, "启动自恢复：{}".format(failed["message"]))
    return failed["message"]


def _spawn_self(root: Path, args: list[str]) -> int:
    """分离启动 updater 子进程（Windows 无控制台窗口、POSIX 新会话）。"""
    cmd = [sys.executable, str(Path(root) / "updater.py")] + args
    runtime = _runtime(root)
    runtime.mkdir(parents=True, exist_ok=True)
    log_path = runtime / "updater.log"
    kwargs = {
        "cwd": str(root),
        "stderr": subprocess.STDOUT,
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["close_fds"] = True
        base = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
        )
        breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
        # 先尝试脱离父进程所在的 Job Object（Launcher Hub / CI 守护 shell 常见），
        # 若 Job 策略禁止 breakaway 则退回普通分离启动，避免更新进程随服务一起被回收。
        flags = [(base | breakaway) if breakaway else base, base]
    else:
        kwargs["start_new_session"] = True
        kwargs["close_fds"] = True
        flags = []
    with open(log_path, "a", encoding="utf-8", errors="replace") as log_f:
        log_f.write("\n===== {} UPDATE CHILD START =====\n".format(
            time.strftime("%Y-%m-%d %H:%M:%S")))
        log_f.flush()
        last_err = None
        for flag in (flags or [0]):
            kwargs["creationflags"] = flag if os.name == "nt" else 0
            try:
                proc = subprocess.Popen(cmd, stdout=log_f, **kwargs)
                return proc.pid
            except OSError as e:
                last_err = e
        raise last_err


def _resolve_server_pid(port: int, explicit: int | None = None) -> int:
    if explicit:
        try:
            return int(explicit)
        except Exception:
            return 0
    try:
        import manage
        pids = manage.load_pids()
        pid = manage.server_pid_for(pids, port)
        if pid and _pid_alive(pid):
            return int(pid)
    except Exception:
        pass
    try:
        from procutil import port_owner_pids, command_line
        for pid in port_owner_pids(port):
            if pid == os.getpid():
                continue
            if "server.py" in (command_line(pid) or "").lower():
                return int(pid)
    except Exception:
        pass
    return 0


def _arm_and_spawn(root: Path, port: int, args: list[str], initial_state: dict,
                   server_pid: int | None = None) -> dict:
    root = Path(root)
    if update_in_progress(root):
        raise UpdateError("已有更新任务正在进行中")
    if _dev_mode_running(root):
        raise UpdateError("开发模式（Vite）运行中，无法执行自更新")
    if _port_owned_by_other(root, port):
        raise UpdateError("端口 {} 被其他进程占用，无法执行自更新".format(port))
    token = uuid.uuid4().hex
    runtime = _runtime(root)
    runtime.mkdir(parents=True, exist_ok=True)
    lock_path = _lock_file(root)
    # 与 _acquire_lock 一致：残留的失效锁（进程已死 / armed 超时）先清理再独占创建，
    # 否则 update_in_progress 判为非活跃后这里仍会 FileExistsError 永久阻塞。
    existing = _read_lock(root)
    if existing:
        if _lock_is_live(existing):
            raise UpdateError("已有更新任务正在进行中")
        try:
            lock_path.unlink()
        except OSError:
            pass
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({
                "pid": os.getpid(), "token": token, "armed": True,
                "createdAt": int(time.time() * 1000),
            }, f)
    except FileExistsError as e:
        raise UpdateError("已有更新任务正在进行中") from e
    now = int(time.time() * 1000)
    state = {
        "phase": "queued",
        "currentVersion": read_version(root),
        "fromVersion": read_version(root),
        "toVersion": "",
        "message": "更新任务已排队",
        "error": "",
        "updaterPid": 0,
        "serverPid": _resolve_server_pid(port, server_pid),
        "startedAt": now,
        "finishedAt": 0,
        "canRollback": False,
        "rollbackFrom": "",
        "rollbackTo": "",
        "rolledBack": False,
        "backup": "",
        "backupMeta": "",
    }
    state.update(initial_state)
    _write_state(root, state)
    _log_line(root, "触发更新任务：{}".format(state.get("message") or state.get("phase")))
    try:
        pid = _spawn_self(root, list(args) + ["--lock-token", token, "--port", str(port)])
    except Exception as e:
        try:
            lock_path.unlink()
        except OSError:
            pass
        failed = _phase(root, state, "failed", "无法启动更新进程：{}".format(e), error=str(e))
        raise UpdateError(failed["message"]) from e
    # 不落盘 updaterPid：子进程启动后会立即写入自己的 PID，避免父进程覆盖其新状态
    state["updaterPid"] = pid
    return state


def _restart_args(restart: bool) -> list[str]:
    """显式传递重启开关：默认重启，--no-restart 透传给子进程。"""
    return ["--restart"] if restart else ["--no-restart"]


def trigger_latest_update(root: Path = HERE, port: int = 8090, server_pid: int | None = None,
                          restart: bool = True) -> dict:
    """检查并触发更新到最新发布（API / CLI --now）。"""
    root = Path(root)
    payload = check_update(force=True, root=root)
    if not payload.get("ok"):
        raise UpdateError(payload.get("reason") or "检查更新失败")
    if not payload.get("available"):
        raise UpdateError("当前已是最新版本 v{}".format(payload.get("current")))
    if not payload.get("canUpdate"):
        raise UpdateError(payload.get("reason") or "当前版本暂不支持自助更新")
    args = [
        "--apply",
        "--url", payload["assetUrl"],
        "--version", payload["latest"],
        "--sha256", payload["sha256"],
        *_restart_args(restart),
    ]
    return _arm_and_spawn(root, port, args, {
        "toVersion": payload["latest"],
        "message": "准备更新到 v{}".format(payload["latest"]),
    }, server_pid=server_pid)


def trigger_apply_zip(root: Path, zip_path: Path, port: int = 8090,
                      expected_version: str | None = None,
                      server_pid: int | None = None,
                      restart: bool = True) -> dict:
    root = Path(root)
    zip_path = Path(zip_path)
    if not zip_path.is_file():
        raise UpdateError("更新包不存在：{}".format(zip_path))
    args = ["--apply", "--from", str(zip_path.resolve()), *_restart_args(restart)]
    if expected_version:
        args += ["--version", str(expected_version)]
    return _arm_and_spawn(root, port, args, {
        "toVersion": normalize_version(expected_version) if expected_version else "",
        "message": "准备从离线包更新",
    }, server_pid=server_pid)


def trigger_rollback(root: Path = HERE, port: int = 8090,
                     meta_path: Path | None = None,
                     server_pid: int | None = None,
                     restart: bool = True) -> dict:
    root = Path(root)
    meta = Path(meta_path) if meta_path else latest_backup_meta(root)
    if not meta or not meta.is_file():
        raise UpdateError("没有可用的回滚备份")
    try:
        data = json.loads(meta.read_text(encoding="utf-8-sig"))
    except Exception as e:
        raise UpdateError("回滚备份元数据无法读取") from e
    args = ["--rollback", "--meta", str(meta.resolve()), *_restart_args(restart)]
    return _arm_and_spawn(root, port, args, {
        "message": "准备回滚到 v{}".format(data.get("fromVersion") or "旧版本"),
        "toVersion": normalize_version(data.get("fromVersion")),
        "rollbackFrom": read_version(root),
        "rollbackTo": normalize_version(data.get("fromVersion")),
    }, server_pid=server_pid)


def _replace_file(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".update-tmp")
    shutil.copy2(src, tmp)
    os.replace(tmp, dest)


def _replace_from_stage(root: Path, staged: Path, files: list[str]) -> None:
    for rel in files:
        _replace_file(staged / rel, Path(root) / rel)


def run_apply(
    root: Path,
    *,
    from_zip: str | None = None,
    url: str | None = None,
    version: str | None = None,
    sha256: str | None = None,
    restart: bool = True,
    port: int = 8090,
    skip_health_check: bool = False,
) -> dict:
    """执行更新主流程（在独立 updater 进程中运行）。"""
    root = Path(root)
    runtime = _runtime(root)
    runtime.mkdir(parents=True, exist_ok=True)
    state = _read_state(root)
    now = int(time.time() * 1000)
    from_version = normalize_version(read_version(root))
    state.update({
        "phase": "downloading",
        "currentVersion": from_version,
        "fromVersion": from_version,
        "toVersion": normalize_version(version) if version else state.get("toVersion") or "",
        "error": "",
        "updaterPid": os.getpid(),
        "serverPid": state.get("serverPid") or _resolve_server_pid(port),
        "startedAt": now,
        "finishedAt": 0,
        "rolledBack": False,
        "canRollback": False,
        "backup": "",
        "backupMeta": "",
        "rollbackFrom": "",
        "rollbackTo": "",
    })
    staging = runtime / STAGING_DIR_NAME / ("apply-" + uuid.uuid4().hex[:8])
    stopped = False
    replaced = False
    final_state = state
    try:
        zip_path = staging / "package.zip"
        if from_zip:
            src = Path(from_zip)
            if not src.is_file():
                raise UpdateError("离线更新包不存在：{}".format(src))
            staging.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, zip_path)
            state = _phase(root, state, "downloading", "已载入离线更新包 {}".format(src.name))
            if sha256:
                actual = sha256_file(zip_path)
                if actual.lower() != str(sha256).lower():
                    raise UpdateError("更新包 sha256 校验失败")
        else:
            if not url or not sha256:
                raise UpdateError("缺少更新包地址或校验值")
            if not _SHA256.match(str(sha256)):
                raise UpdateError("更新校验值格式不合法")
            staging.mkdir(parents=True, exist_ok=True)
            state = _phase(root, state, "downloading", "开始下载更新包…",
                           downloadedBytes=0, totalBytes=0, percent=0)
            last_pct = [-1]

            def _on_download_progress(done: int, total: int):
                pct = min(100, int(done * 100 / total)) if total else 0
                if total and pct == last_pct[0] and done < total:
                    return
                last_pct[0] = pct
                size_txt = "{:.1f} MB".format(done / (1024 * 1024))
                total_txt = " / {:.1f} MB（{}%）".format(total / (1024 * 1024), pct) if total else ""
                nonlocal state
                state = _phase(root, state, "downloading",
                               "正在下载更新包… " + size_txt + total_txt,
                               downloadedBytes=done, totalBytes=total, percent=pct)

            digest = download_package(url, zip_path, expected_sha256=sha256, root=root,
                                      on_progress=_on_download_progress)
            state = _phase(root, state, "verifying", "下载完成，sha256 校验通过（{}…）".format(digest[:12]))

        state = _phase(root, state, "extracting", "正在解压更新包…")
        extracted_dir = staging / "pkg"
        safe_extract_zip(zip_path, extracted_dir)
        pkg_version = validate_package(extracted_dir, expected_version=version)
        files = collect_install_files(extracted_dir)
        if not files:
            raise UpdateError("更新包中没有可安装的文件")
        state["toVersion"] = pkg_version
        state = _phase(root, state, "backing_up",
                       "正在备份当前版本 v{}（{} 个文件）…".format(from_version, len(files)))
        added = [rel for rel in files if not (root / rel).is_file()]
        backup = create_backup(root, from_version, pkg_version, files, added)
        state.update({
            "backup": backup["zipName"],
            "backupMeta": backup["metaName"],
        })
        _log_line(root, "备份已生成：{}（覆盖 {} 个 / 新增 {} 个）".format(
            backup["zipName"], len(backup["meta"]["files"]), len(backup["meta"]["added"])))

        # 停服 → 替换（下载/校验/备份都在停服前完成，减少中断时间）
        if restart:
            state = _phase(root, state, "stopping", "正在停止服务…")
            _stop_server(root, port, state.get("serverPid") or 0)
            stopped = True
            if not _wait_port_free(port):
                raise UpdateError("端口 {} 未能释放，无法替换文件".format(port))

        state = _phase(root, state, "replacing", "正在替换程序文件…")
        replaced = True
        _replace_from_stage(root, extracted_dir, files)
        _log_line(root, "已替换 {} 个文件".format(len(files)))

        if restart:
            state = _phase(root, state, "starting", "正在启动新版本服务…")
            if not _start_server(root, port):
                raise UpdateError("新版本服务启动失败")
            state = _phase(root, state, "health_checking", "正在检查新版本服务健康状态…")
            if not skip_health_check:
                health_check(port, expected_version=pkg_version)

        final_state = _phase(
            root, state, "done",
            "已更新到 v{}".format(pkg_version),
            currentVersion=pkg_version,
            canRollback=True,
            error="",
        )
        return final_state
    except Exception as e:
        err = str(e)
        _log_line(root, "更新失败：{}".format(err))
        rolled_back = False
        rollback_error = ""
        backup_meta_name = state.get("backupMeta") or ""
        meta_path = (Path(root) / "backup" / Path(backup_meta_name).name) if backup_meta_name else None
        if replaced:
            try:
                state = _phase(root, state, "rolling_back", "更新失败，正在自动回滚…")
                if restart:
                    _stop_server(root, port, state.get("serverPid") or 0)
                    stopped = True
                    _wait_port_free(port)
                restore_backup(root, meta_path)
                rolled_back = True
                _log_line(root, "已恢复备份文件：{}".format(meta_path.name))
                if restart:
                    if _start_server(root, port):
                        try:
                            health_check(port, expected_version=from_version)
                        except UpdateError as he:
                            rollback_error = str(he)
                    else:
                        rollback_error = "回滚后旧版本服务启动失败"
            except Exception as re_err:
                rollback_error = str(re_err)
                _log_line(root, "自动回滚失败：{}".format(rollback_error))
        elif restart and stopped:
            # 尚未替换文件但已停服：重新拉起旧服务即可
            if _start_server(root, port):
                try:
                    health_check(port, expected_version=from_version)
                except UpdateError as he:
                    rollback_error = str(he)
            else:
                rollback_error = "失败后重启旧版本服务失败"
        message = "更新失败：{}".format(err)
        if rolled_back:
            message += "（已自动回滚）"
        elif rollback_error:
            message += "（回滚异常：{}）".format(rollback_error)
        final_state = _phase(
            root, state, "failed", message,
            error=err,
            rolledBack=rolled_back,
            canRollback=False,
            rollbackError=rollback_error,
        )
        return final_state
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def run_rollback(
    root: Path,
    meta_path: Path | None = None,
    *,
    restart: bool = True,
    port: int = 8090,
    skip_health_check: bool = False,
) -> dict:
    root = Path(root)
    state = _read_state(root)
    meta = Path(meta_path) if meta_path else latest_backup_meta(root)
    from_version = normalize_version(read_version(root))
    state.update({
        "phase": "rolling_back",
        "currentVersion": from_version,
        "fromVersion": from_version,
        "updaterPid": os.getpid(),
        "serverPid": state.get("serverPid") or _resolve_server_pid(port),
        "startedAt": int(time.time() * 1000),
        "finishedAt": 0,
        "error": "",
        "rolledBack": False,
        "rollbackError": "",
    })
    try:
        sp = int(state.get("serverPid") or 0)
        if not (sp > 0 and _pid_alive(sp)):
            state["serverPid"] = _resolve_server_pid(port)
        if not meta or not meta.is_file():
            raise UpdateError("回滚备份不存在")
        try:
            meta_data = json.loads(meta.read_text(encoding="utf-8-sig"))
        except Exception as e:
            raise UpdateError("回滚备份元数据无法读取") from e
        target_version = normalize_version(meta_data.get("fromVersion"))
        state["toVersion"] = target_version
        state["rollbackFrom"] = from_version
        state["rollbackTo"] = target_version
        if restart:
            state = _phase(root, state, "stopping", "正在停止服务以回滚…")
            _stop_server(root, port, state.get("serverPid") or 0)
            if not _wait_port_free(port):
                raise UpdateError("端口 {} 未能释放，无法回滚".format(port))
        state = _phase(root, state, "replacing", "正在恢复备份 {}…".format(meta.name))
        info = restore_backup(root, meta)
        _log_line(root, "已从备份恢复 {} 个文件".format(info.get("restored", 0)))
        if restart:
            state = _phase(root, state, "starting", "正在启动回滚后的服务…")
            if not _start_server(root, port):
                raise UpdateError("回滚后的旧版本服务启动失败")
            state = _phase(root, state, "health_checking", "正在检查旧版本服务健康状态…")
            if not skip_health_check:
                health_check(port, expected_version=target_version)
        return _phase(
            root, state, "rolled_back",
            "已回滚到 v{}".format(target_version),
            currentVersion=target_version,
            canRollback=False,
            error="",
        )
    except Exception as e:
        err = str(e)
        message = "回滚失败：{}".format(err)
        try:
            if restart:
                _start_server(root, port)
        except Exception:
            pass
        return _phase(root, state, "failed", message, error=err, canRollback=False)


# ── CLI ─────────────────────────────────────────────────

def _wait_terminal(root: Path, timeout: float = 180.0, on_phase=None) -> dict:
    deadline = time.time() + timeout
    last_phase = None
    while time.time() < deadline:
        status = get_status(root)
        phase = status.get("phase")
        if phase != last_phase and on_phase:
            on_phase(status)
        last_phase = phase
        if phase in TERMINAL_PHASES:
            return status
        time.sleep(0.4)
    return get_status(root)


def cli(argv: list[str], *, root: Path = HERE, port: int = 8090,
        wait: bool = True) -> int:
    """供 manage.py update 与直接命令行调用。返回退出码。"""
    argv = list(argv)
    want_apply = "--apply" in argv
    want_rollback = "--rollback" in argv
    want_check = "--check" in argv
    want_now = "--now" in argv
    from_zip = None
    if "--from" in argv:
        i = argv.index("--from")
        if i + 1 >= len(argv):
            print("  [!] --from 需要指定 zip 路径")
            return 1
        from_zip = argv[i + 1]
    if "--no-restart" in argv:
        want_restart = False
    else:
        want_restart = True

    try:
        if want_apply:
            token = None
            if "--lock-token" in argv:
                i = argv.index("--lock-token")
                token = argv[i + 1] if i + 1 < len(argv) else None
            acquired = _acquire_lock(root, token)
            try:
                url = version = sha256 = None
                for flag, key in (("--url", "url"), ("--version", "version"), ("--sha256", "sha256")):
                    if flag in argv:
                        i = argv.index(flag)
                        val = argv[i + 1] if i + 1 < len(argv) else None
                        if key == "url":
                            url = val
                        elif key == "version":
                            version = val
                        else:
                            sha256 = val
                state = _read_state(root)
                if not state:
                    now = int(time.time() * 1000)
                    state = {
                        "phase": "queued", "fromVersion": read_version(root),
                        "updaterPid": os.getpid(), "startedAt": now,
                    }
                print("  [*] 开始应用更新…")
                final = run_apply(
                    root, from_zip=from_zip, url=url, version=version, sha256=sha256,
                    restart=want_restart, port=port,
                )
                print("  [{}] {}".format("√" if final.get("phase") == "done" else "!", final.get("message")))
                return 0 if final.get("phase") == "done" else 1
            finally:
                if acquired:
                    _release_lock(root)

        if want_rollback:
            token = None
            if "--lock-token" in argv:
                i = argv.index("--lock-token")
                token = argv[i + 1] if i + 1 < len(argv) else None
            acquired = _acquire_lock(root, token)
            try:
                meta = None
                if "--meta" in argv:
                    i = argv.index("--meta")
                    meta = Path(argv[i + 1]) if i + 1 < len(argv) else None
                print("  [*] 开始回滚…")
                final = run_rollback(root, meta, restart=want_restart, port=port)
                print("  [{}] {}".format("√" if final.get("phase") == "rolled_back" else "!", final.get("message")))
                return 0 if final.get("phase") == "rolled_back" else 1
            finally:
                if acquired:
                    _release_lock(root)

        if want_now or from_zip:
            # 由当前进程直接启动更新任务并等待，便于交互式 CLI
            try:
                if from_zip:
                    state = trigger_apply_zip(root, Path(from_zip), port, restart=want_restart)
                else:
                    state = trigger_latest_update(root, port, restart=want_restart)
            except UpdateError as e:
                print("  [!] {}".format(e))
                return 1
            print("  [*] 更新任务已启动（PID={}）".format(state.get("updaterPid") or "启动中"))
            if not wait:
                return 0
            last = [None]

            def on_phase(st):
                nonlocal last
                if st.get("phase") != last[0]:
                    last[0] = st.get("phase")
                    print("  [{}] {}".format(st.get("phase"), st.get("message") or ""))
                    tail = (st.get("log") or "").splitlines()
                    if tail:
                        print("      " + tail[-1])

            final = _wait_terminal(root, on_phase=on_phase)
            return 0 if final.get("phase") == "done" else 1

        # 默认 --check 或裸命令：只检查
        payload = check_update(force=True, root=root)
        print("  当前版本: v{}".format(payload.get("current") or "?"))
        if not payload.get("ok"):
            print("  [!] {}".format(payload.get("reason") or "检查更新失败"))
            return 1
        if not payload.get("available"):
            print("  最新版本: v{}（已是最新）".format(payload.get("latest") or payload.get("current") or "?"))
            return 0
        print("  最新版本: v{}".format(payload.get("latest")))
        if payload.get("canUpdate"):
            print("  可自助更新: 是（更新包 {}，原大小 {:.1f} MB）".format(
                payload.get("assetName"), int(payload.get("assetSize") or 0) / (1024 * 1024)))
        else:
            print("  可自助更新: 否（{}）".format(payload.get("reason") or "暂无更新包"))
        if payload.get("notes"):
            print("  更新说明:\n    " + payload["notes"].replace("\n", "\n    ")[:1000])
        print("  运行 `python manage.py update --now` 立即更新")
        return 0
    except UpdateError as e:
        print("  [!] {}".format(e))
        return 1


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--apply" in argv or "--rollback" in argv:
        # 直接执行（子进程路径）；输出丢弃，状态全部走 state/log
        port = 8090
        if "--port" in argv:
            i = argv.index("--port")
            port = int(argv[i + 1]) if i + 1 < len(argv) else 8090
        token = None
        if "--lock-token" in argv:
            i = argv.index("--lock-token")
            token = argv[i + 1] if i + 1 < len(argv) else None
        acquired = None
        try:
            acquired = _acquire_lock(HERE, token)
            if "--apply" in argv:
                from_zip = url = version = sha256 = None
                if "--from" in argv:
                    i = argv.index("--from")
                    from_zip = argv[i + 1] if i + 1 < len(argv) else None
                if "--url" in argv:
                    i = argv.index("--url")
                    url = argv[i + 1] if i + 1 < len(argv) else None
                if "--version" in argv:
                    i = argv.index("--version")
                    version = argv[i + 1] if i + 1 < len(argv) else None
                if "--sha256" in argv:
                    i = argv.index("--sha256")
                    sha256 = argv[i + 1] if i + 1 < len(argv) else None
                final = run_apply(
                    HERE, from_zip=from_zip, url=url, version=version, sha256=sha256,
                    restart="--restart" in argv and "--no-restart" not in argv,
                    port=port,
                )
            else:
                meta = None
                if "--meta" in argv:
                    i = argv.index("--meta")
                    meta = Path(argv[i + 1]) if i + 1 < len(argv) else None
                final = run_rollback(
                    HERE, meta, restart="--restart" in argv and "--no-restart" not in argv,
                    port=port,
                )
            return 0 if final.get("phase") in ("done", "rolled_back") else 1
        except Exception as e:
            # 进程入口兜底：记录失败状态，避免 UI 永久等待
            try:
                state = _read_state(HERE)
                now = int(time.time() * 1000)
                state.setdefault("updaterPid", os.getpid())
                state.setdefault("startedAt", now)
                _phase(HERE, state, "failed", "更新进程异常：{}".format(e), error=str(e))
            except Exception:
                pass
            return 1
        finally:
            try:
                _release_lock(HERE)
            except Exception:
                pass
    return cli(argv)


if __name__ == "__main__":
    sys.exit(main())
