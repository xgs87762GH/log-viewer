#!/usr/bin/env python3
"""配置存储层：config/logs.json 与 config/access.json 的读取、校验、备份与原子写入。

职责边界（高内聚）：
- 只处理配置文件的 IO、结构校验、备份和导入；不涉及 HTTP 路由、访问统计存储细节。
- 通过 ConfigStore(root) 注入配置根目录，便于在临时目录中单元测试。
- 服务端 server.py 只做 HTTP 适配：鉴权（白名单）、请求体大小、响应封装。
"""
from __future__ import annotations

import json
import os
import shutil
import threading
import time
from pathlib import Path

CONFIG_FILES = ("logs.json", "access.json")

DEFAULT_ACCESS_CONFIG = {
    "enabled": True,
    "heartbeatSec": 25,
    "onlineTimeoutSec": 90,
    "retainDays": 30,
    "statsAllowIps": ["127.0.0.1", "::1"],
}


class ConfigError(Exception):
    """配置结构不合法；消息可直接展示给调用方。"""


def _is_str(value, allow_empty=False) -> bool:
    return isinstance(value, str) and (allow_empty or bool(value.strip()))


def validate_logs_config(obj):
    """校验 logs.json 结构；合法时原样返回（保留 mro / logFile 等扩展字段）。"""
    if not isinstance(obj, dict):
        raise ConfigError("logs 配置顶层必须是 JSON 对象")
    envs = obj.get("environments")
    if not isinstance(envs, dict):
        raise ConfigError("logs 配置缺少 environments 对象")

    if "baseUrl" in obj and not isinstance(obj["baseUrl"], str):
        raise ConfigError("baseUrl 必须是字符串")
    if "logFile" in obj and not isinstance(obj["logFile"], (dict, str)):
        raise ConfigError("logFile 必须是对象或预设名")

    for env_key, env in envs.items():
        if not _is_str(env_key):
            raise ConfigError("环境标识必须是非空字符串")
        if not isinstance(env, dict):
            raise ConfigError("环境 {} 必须是 JSON 对象".format(env_key))
        for field in ("label", "icon"):
            if field in env and env[field] is not None and not isinstance(env[field], str):
                raise ConfigError("环境 {} 的 {} 必须是字符串".format(env_key, field))
        if "logFile" in env and not isinstance(env["logFile"], (dict, str)):
            raise ConfigError("环境 {} 的 logFile 必须是对象或预设名".format(env_key))
        if "mro" in env:
            mro = env["mro"]
            if not isinstance(mro, list):
                raise ConfigError("环境 {} 的 mro 必须是数组".format(env_key))
            for idx, item in enumerate(mro):
                if not isinstance(item, dict) or not isinstance(item.get("label", ""), str) \
                        or not isinstance(item.get("url", ""), str):
                    raise ConfigError("环境 {} 的 mro 第 {} 项结构不合法".format(env_key, idx + 1))

        services = env.get("services", [])
        if not isinstance(services, list):
            raise ConfigError("环境 {} 的 services 必须是数组".format(env_key))
        for idx, svc in enumerate(services):
            where = "环境 {} 第 {} 个服务".format(env_key, idx + 1)
            if not isinstance(svc, dict):
                raise ConfigError("{}必须是 JSON 对象".format(where))
            for field in ("host", "app"):
                if not _is_str(svc.get(field)):
                    raise ConfigError("{}缺少 {}（非空字符串）".format(where, field))
            if "module" in svc and not isinstance(svc["module"], str):
                raise ConfigError("{}的 module 必须是字符串".format(where))
            if "hosts" in svc:
                hosts = svc["hosts"]
                if not isinstance(hosts, list) or not all(_is_str(h) for h in hosts):
                    raise ConfigError("{}的 hosts 必须是非空字符串数组".format(where))
            if "levels" in svc:
                levels = svc["levels"]
                if not isinstance(levels, list) or not all(_is_str(x) for x in levels):
                    raise ConfigError("{}的 levels 必须是非空字符串数组".format(where))
            if "baseUrl" in svc and not isinstance(svc["baseUrl"], str):
                raise ConfigError("{}的 baseUrl 必须是字符串".format(where))
            if "urlStyle" in svc and svc["urlStyle"] not in ("host-app", "app"):
                raise ConfigError("{}的 urlStyle 只能是 host-app 或 app".format(where))
            if "logFile" in svc and not isinstance(svc["logFile"], (dict, str)):
                raise ConfigError("{}的 logFile 必须是对象或预设名".format(where))
    return obj


def validate_access_config(obj, current=None):
    """访问配置按已知字段重建并夹紧数值，避免把任意内容写进白名单文件。"""
    if not isinstance(obj, dict):
        raise ConfigError("access 配置顶层必须是 JSON 对象")
    out = dict(DEFAULT_ACCESS_CONFIG)
    if isinstance(current, dict):
        out.update(current)
    if isinstance(obj.get("enabled"), bool):
        out["enabled"] = obj["enabled"]
    for key, lo, hi in (
        ("heartbeatSec", 5, 3600),
        ("onlineTimeoutSec", 10, 86400),
        ("retainDays", 1, 3650),
    ):
        value = obj.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and lo <= value <= hi:
            out[key] = value
    ips = obj.get("statsAllowIps")
    if isinstance(ips, list) and all(isinstance(x, str) for x in ips):
        out["statsAllowIps"] = ips
    keys = ("enabled", "heartbeatSec", "onlineTimeoutSec", "retainDays", "statsAllowIps")
    return {k: out[k] for k in keys}


class ConfigStore:
    """config 目录配置仓库：读取、导入校验、备份与原子写。"""

    def __init__(self, root):
        self.root = Path(root)
        self.config_dir = self.root / "config"
        self.backup_dir = self.root / "backup"
        self._lock = threading.Lock()

    def _config_path(self, filename: str) -> Path:
        if filename not in CONFIG_FILES:
            raise ValueError("unsupported config file: {}".format(filename))
        return self.config_dir / filename

    def read_json(self, filename: str):
        """读取固定配置文件；缺失或损坏返回 None，避免向上泄漏路径与堆栈。"""
        path = self._config_path(filename)
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def export_config(self) -> dict:
        return {
            "logs": self.read_json("logs.json"),
            "access": self.read_json("access.json"),
        }

    def write_json(self, filename: str, obj) -> str:
        """备份原文件后原子替换；返回备份文件名（空表示原本不存在）。"""
        target = self._config_path(filename)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        backup_name = ""
        if target.is_file():
            stem = target.stem
            backup = self.backup_dir / "{}-{}.json".format(stem, stamp)
            counter = 1
            while backup.exists():
                backup = self.backup_dir / "{}-{}-{}.json".format(stem, stamp, counter)
                counter += 1
            shutil.copy2(target, backup)
            backup_name = backup.name
        tmp = self.backup_dir / ".{}-{}.tmp".format(filename, stamp)
        try:
            tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, target)
        finally:
            try:
                if tmp.is_file():
                    tmp.unlink()
            except OSError:
                pass
        return backup_name

    def import_configs(self, logs=None, access=None) -> dict:
        """原子写入一组已校验配置；返回 written / backups。"""
        written = []
        backups = []
        with self._lock:
            if logs is not None:
                backups.append(self.write_json("logs.json", logs))
                written.append("logs.json")
            if access is not None:
                backups.append(self.write_json("access.json", access))
                written.append("access.json")
        return {"ok": True, "written": written, "backups": [b for b in backups if b]}

    def import_payload(self, body, current_access=None) -> dict:
        """校验导入请求体（{logs?, access?}）并写入；不合法抛 ConfigError。"""
        if not isinstance(body, dict):
            raise ConfigError("配置内容格式不正确")
        if "logs" not in body and "access" not in body:
            raise ConfigError("没有可导入的配置")
        logs = validate_logs_config(body.get("logs")) if "logs" in body else None
        access = (
            validate_access_config(body.get("access"), current_access)
            if "access" in body else None
        )
        return self.import_configs(logs=logs, access=access)
