## 更新体验修复与自愈能力

- **不再反复弹 cmd 窗口**：Windows 下 `tasklist` / `taskkill` / `netstat` / PowerShell / npm 等辅助进程统一加 `CREATE_NO_WINDOW`（`procutil.py`、`updater.py`、`manage.py`），更新过程不再闪烁控制台窗口。
- **下载进度可视化（不破坏架构）**：更新包仍由后端独立 `updater.py` 下载并校验 sha256，下载过程按字节写入 `.runtime/update-state.json` 的 `downloadedBytes` / `totalBytes` / `percent`；前端轮询 `/api/update/status` 并用 Element Plus `el-progress` 展示进度、已下载/总大小，避免浏览器直连 GitHub（会引入 CORS、凭据暴露与校验信任问题）。
- **更多 Element Plus 组件**：更新板块的提示、进度与二次确认改用 `el-alert`、`el-progress`、`el-dialog`，沿用项目语义 token 保持视觉风格一致，减少手写维护。
- **中断自愈**：`updater._spawn_self` 优先尝试 `CREATE_BREAKAWAY_FROM_JOB` 脱离父 Job Object；`manage.start_server` 启动前调用 `updater.recover_interrupted`，若上次更新进程意外退出且已开始替换文件，自动用 `backup/` 备份恢复旧版本并标记失败，避免「更新后服务挂掉」。

## 验证

- Python 单测 **47/47** 通过（新增下载进度回调与中断自恢复用例）；前端单测 **185/185** 通过（新增 Element Plus 组件断言）。
- `npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- 版本号统一升至 **1.7.3**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 发布包

- `log-viewer-v1.7.3.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
