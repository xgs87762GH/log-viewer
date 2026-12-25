## 依赖升级后的构建保护

- 自更新会替换 `frontend/dist` 与 `frontend/package.json` / `frontend/package-lock.json`，但刻意保留 `frontend/node_modules/`（仅开发/构建期依赖，运行使用预构建 `dist`）。
- `manage.py build_frontend` 新增防护：当 `package-lock.json` 比 `node_modules/.package-lock.json` 新时自动执行 `npm ci` 重装，避免后续手动重建前端（`python manage.py build` / `start --rebuild` / `dev`）时残留旧依赖。

## 验证

- Python 单测 **47/47**、前端单测 **185/185**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- 版本号统一升至 **1.7.5**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 发布包

- `log-viewer-v1.7.5.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
