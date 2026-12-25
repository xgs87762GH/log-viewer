## 版本维护

- 版本号统一升至 **1.7.6**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。
- 用于验证从 v1.7.5 在线自更新到新版本：Markdown 更新说明、GitHub 代理备选、下载进度、常驻「正在更新」弹窗与启动自愈链路均随本版发布。

## 验证

- Python 单测 **47/47**、前端单测 **185/185**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。

## 发布包

- `log-viewer-v1.7.6.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
