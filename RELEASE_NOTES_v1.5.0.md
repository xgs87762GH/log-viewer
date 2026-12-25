## 自更新

- 新增后端更新检查 `GET /api/update/check`：直连 GitHub Release 读取最新版本、更新说明、`log-viewer-v<ver>.zip` 与校验清单 `release.json`（sha256），服务端缓存 30 分钟、前端 localStorage 缓存 1 小时，失败静默降级；Release 尚未发布时退回 tags 仅提示有新版本。
- 新增自更新执行器 `updater.py` 与独立进程更新流程：下载更新包（200MB 上限）→ 校验 sha256 → 安全解压（拒绝路径穿越、绝对路径、符号链接与超限压缩包）→ 备份当前版本到 `backup/update-<old>-<ts>.zip`（附 `.json` 元数据）→ 停止服务 → 原子替换程序文件 → 启动并轮询 `/api/health` 校验版本；任一步失败自动回滚并重启旧版本。
- 本地私有配置与数据永不覆盖：`config/logs.json`、`config/access.json`、`config/cache.json`、`.env`、`data/`、`backup/`、`.runtime/`、`frontend/node_modules/`、`.git/` 等路径在安装阶段被跳过。
- 支持手动回滚到上一版本；更新阶段、错误、日志落盘 `.runtime/update-state.json` 与 `.runtime/update.log`；更新锁避免并发触发，异常退出的任务会被识别为失败；开发模式或端口被其他进程占用时拒绝更新。
- 更新与回滚接口不校验 IP 白名单，所有页面用户都可以在设置页「更新」板块经二次确认后触发。

## 设置页「更新」与侧栏入口

- 设置页新增「更新」第五个 Tab（`SettingsUpdate.vue`）：版本状态、更新说明、检查更新、确认更新 / 确认回滚、阶段进度与日志、完成后刷新提示；服务重启期间轮询失败显示「服务正在重启」并继续重试。
- 侧栏「有更新 vX」改为按钮，点击直达设置页「更新」板块；地址栏支持 `?view=settings&section=update`。
- 版本检查改为由后端统一访问 GitHub，前端仍保留 1 小时缓存并兼容旧缓存；检查失败或无更新包时在更新板块给出原因与发布页链接。

## 运维与发布

- 新增 API：`GET /api/health`、`GET /api/update/check`、`GET /api/update/status`、`POST /api/update/apply`、`POST /api/update/rollback`。
- 新增 CLI：`python manage.py update --check | --now | --from <zip> | --rollback`；交互菜单新增「9. 检查并更新版本」。
- 新增 `scripts/build-release.py`：校验版本源同步、构建前端并打包 `release/log-viewer-v<ver>.zip`（含 `frontend/dist` 与根 `release.json`）及 `release/release.json` 校验清单；自检排除私有配置与运行数据。
- 新增 GitHub Actions：`.github/workflows/release.yml`，推送 `v*` tag 后运行前端与 Python 单测、构建并上传 Release 资产（zip + `release.json`）。
- 版本号统一升至 **1.5.0**（`VERSION`、前端包与锁文件、`version.js`、`index.html`、`server.py` / `manage.py` 兜底值）。

## 验证

- 前端单测 **166/166** 通过；`npm run build` 通过。
- Python 单测 **30/30** 通过（`tests/test_updater.py` 20 例 + `tests/test_logcache.py` 10 例），含路径安全、校验失败、备份恢复、自动回滚、检查缓存/降级、下载边界与锁互斥。
- 真实服务端到端冒烟与边界测试 **40/40** 通过：真实进程启动 `server.py`，mock GitHub Release 驱动检查 → 应用更新 → 服务重启 → `/api/health` 新版本 → 手动回滚 → 旧版本恢复；并验证开发模式阻断、并发触发 409、私有配置/数据保留、sha256 错误拒绝、健康检查失败自动回滚、CLI `--check` / `--from` / `--rollback`。
- 真实浏览器核对通过：设置页「更新」Tab、侧栏/地址栏直达、确认面板、进度日志、更新完成刷新提示与手动回滚（详见 `docs/CHANGELOG.md`）。

## 发布包

- `log-viewer-v1.5.0.zip`：仓库源码 + 已构建的 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- 解压后按 README 复制 `config/*.example` 为真实配置即可 `python manage.py start`；或在已安装目录使用设置页「更新」/ `python manage.py update --now` 升级。
