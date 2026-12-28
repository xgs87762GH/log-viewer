#!/usr/bin/env python3
"""构建 Log Viewer 发布包：源码 + 预构建 frontend/dist + release.json 校验清单。

用法：
  python scripts/build-release.py            # 构建前端并打包到 release/
  python scripts/build-release.py --skip-build
输出：
  release/log-viewer-v<version>.zip
  release/release.json  (version / asset / sha256 / size / builtAt)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
DIST = HERE / "frontend" / "dist"

# 不进入发布包的内容：版本库、运行时数据、私有配置、依赖与本地缓存
EXCLUDE_DIRS = {
    ".git", ".codebuddy", ".runtime", "data", "backup", "release",
    "node_modules", ".playwright-cli", "__pycache__", ".venv",
    ".idea", ".vscode", ".pytest_cache",
}
EXCLUDE_FILES = {
    ".env", "release.json", ".DS_Store",
    "diagnosis-fullpage.png", "diagnosis-sidebar.png", "verify-fix-fullpage.png",
}
PRIVATE_CONFIGS = {"logs.json", "access.json", "cache.json"}


def _ignore(dirpath: str, names: list[str]) -> set[str]:
    """shutil.copytree 的忽略函数。"""
    ignored: set[str] = set()
    current = Path(dirpath)
    for name in names:
        if name in EXCLUDE_DIRS:
            ignored.add(name)
        elif name in EXCLUDE_FILES:
            ignored.add(name)
        elif name.endswith((".pyc", ".pyo", ".db", ".db-wal", ".db-shm")):
            ignored.add(name)
        elif current == HERE / "config" and name in PRIVATE_CONFIGS:
            ignored.add(name)
    return ignored


def read_version() -> str:
    return (HERE / "VERSION").read_text(encoding="utf-8-sig").strip()


def check_version_sync(version: str) -> None:
    """发布前校验各版本源一致，避免包内版本与 UI 不一致。"""
    problems = []
    pkg = json.loads((HERE / "frontend" / "package.json").read_text(encoding="utf-8"))
    if pkg.get("version") != version:
        problems.append("frontend/package.json={}".format(pkg.get("version")))
    for rel in ("package-lock.json", "frontend/package-lock.json"):
        try:
            data = json.loads((HERE / rel).read_text(encoding="utf-8"))
            if data.get("version") != version:
                problems.append("{}={}".format(rel, data.get("version")))
        except Exception as e:
            problems.append("{} 无法解析: {}".format(rel, e))
    vjs = (HERE / "frontend/src/constants/version.js").read_text(encoding="utf-8")
    m = re.search(r"APP_VERSION\s*=\s*'([^']+)'", vjs)
    if not m or m.group(1) != version:
        problems.append("frontend/src/constants/version.js")
    html = (HERE / "frontend/index.html").read_text(encoding="utf-8")
    if "v{}".format(version) not in html:
        problems.append("frontend/index.html")
    if problems:
        raise SystemExit("版本号未同步（VERSION={}）：\n  - {}".format(
            version, "\n  - ".join(problems)))


def find_npm() -> str:
    for name in (("npm.cmd", "npm") if os.name == "nt" else ("npm",)):
        if shutil.which(name):
            return name
    raise SystemExit("未找到 npm，请先安装 Node.js 或使用 --skip-build（需已有 frontend/dist）")


def build_frontend() -> None:
    frontend = HERE / "frontend"
    npm = find_npm()
    if not (frontend / "node_modules").is_dir():
        print("[*] npm ci ...")
        subprocess.run([npm, "ci"], cwd=str(frontend), check=True)
    print("[*] npm run build ...")
    subprocess.run([npm, "run", "build"], cwd=str(frontend), check=True)
    if not (DIST / "index.html").is_file():
        raise SystemExit("前端构建失败：缺少 frontend/dist/index.html")



def verify_dist_assets(stage: Path) -> None:
    """校验 dist/index.html 引用的 /assets/* 文件确实存在，避免发布后预览资源 404。"""
    index = stage / "frontend" / "dist" / "index.html"
    html = index.read_text(encoding="utf-8")
    refs = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
    missing = [ref for ref in refs if not (stage / "frontend" / "dist" / ref.lstrip("/")).is_file()]
    if missing:
        raise SystemExit("frontend/dist/index.html 引用了不存在的资源：{}".format(", ".join(missing)))


def stage_project(stage: Path, version: str, asset_name: str) -> int:
    shutil.copytree(HERE, stage, ignore=_ignore, dirs_exist_ok=False)
    required = ["server.py", "updater.py", "manage.py", "config_store.py",
                "access_store.py", "logcache.py", "procutil.py", "envfile.py",
                "assets/log-viewer.ico", "VERSION",
                "frontend/dist/index.html", "frontend/dist/favicon.svg", "frontend/dist"]
    for rel in required:
        if not (stage / rel).exists():
            raise SystemExit("发布包缺少必要文件：{}".format(rel))
    verify_dist_assets(stage)
    manifest = {
        "version": version,
        "asset": asset_name,
        "builtAt": int(time.time() * 1000),
    }
    (stage / "release.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 安全自检：私有/运行数据不应进入发布包
    for p in stage.rglob("*"):
        rel = p.relative_to(stage).as_posix()
        low = rel.lower()
        if low == ".env" or low in ("config/logs.json", "config/access.json", "config/cache.json"):
            raise SystemExit("发布包意外包含私有文件：{}".format(rel))
        if any(low.startswith(x) for x in ("data/", "backup/", ".runtime/", ".git/")) \
                or "/node_modules/" in low:
            raise SystemExit("发布包意外包含运行数据/依赖：{}".format(rel))
    count = 0
    for p in stage.rglob("*"):
        if p.is_file():
            count += 1
    return count


def zip_stage(stage: Path, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p in sorted(stage.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(stage).as_posix()
            zf.write(p, arcname=rel)
    os.replace(tmp, out)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Log Viewer release package")
    ap.add_argument("--skip-build", action="store_true", help="跳过 npm run build，使用现有 frontend/dist")
    ap.add_argument("--out", default=str(HERE / "release"), help="输出目录")
    ap.add_argument("--stage-only", action="store_true", help="仅生成暂存目录，不压缩")
    args = ap.parse_args()

    version = read_version()
    check_version_sync(version)
    if not args.skip_build:
        build_frontend()
    elif not (DIST / "index.html").is_file():
        raise SystemExit("缺少 frontend/dist/index.html，不能使用 --skip-build")

    asset_name = "log-viewer-v{}.zip".format(version)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    # --stage-only 时把暂存目录留在输出目录下供检查，不放进会被清理的临时目录
    tmp_root = Path(tempfile.mkdtemp(prefix="log-viewer-release-", dir=str(out_dir)))
    stage = tmp_root / "app"
    keep_stage = bool(args.stage_only)
    try:
        count = stage_project(stage, version, asset_name)
        if args.stage_only:
            keep_stage = True
            print("[√] 暂存目录：{}（{} 个文件）".format(stage, count))
            return 0
        out_zip = out_dir / asset_name
        zip_stage(stage, out_zip)
        digest = sha256_file(out_zip)
        size = out_zip.stat().st_size
        manifest = {
            "version": version,
            "asset": asset_name,
            "sha256": digest,
            "size": size,
            "builtAt": int(time.time() * 1000),
        }
        (out_dir / "release.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("[√] 发布包：{}（{} 个文件，{:.2f} MB）".format(
            out_zip, count, size / (1024 * 1024)))
        print("    sha256: {}".format(digest))
        print("    清单:   {}".format(out_dir / "release.json"))
        return 0
    finally:
        if not keep_stage:
            shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
