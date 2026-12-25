## 多端口启动与 Launcher Hub 隔离（修复）

- 默认端口仍为 **8090**，继续支持 `python manage.py start --port <端口>`（`-p` / `--port=<端口>`）指定端口；`stop` / `status` / `restart` / `open` / `update` 同步支持 `--port`。
- `.runtime/pids.json` 新增按端口的 `servers` 映射，顶层 `server` / `port` / `cwd` 只代表默认 8090（兼容旧版与 Launcher Hub）；自定义端口使用独立日志 `.runtime/server-<port>.log`。
- `stop` / `status` / 自更新停服与 PID 解析均按端口隔离：指定端口的实例不会覆盖默认 8090 记录，默认 8090 的停止操作也不会误杀其它端口实例；Launcher Hub 的 `start.cmd` / `stop.cmd` 显式传入 `launcher.json` 的端口（默认 8090）。
- 同步更新 `README.md`、`LAUNCHER.md`，新增 `tests/test_manage_ports.py` 覆盖多端口记录、旧格式兼容、失效清理与日志隔离。

## 验证

- Python 单测 **42/42** 通过（新增 `tests/test_manage_ports.py` 4 例），前端单测 **181/181** 通过，`py_compile`、`git diff --check` 与文档相对链接校验通过。
- 双端口实测：8090（Launcher Hub 入口）与 8091（`--port 8091`）同时健康；执行 Hub `stop.cmd` 仅关闭 8090，8091 继续正常服务；`status.cmd -Json` 返回 `running`，`start.cmd` 幂等启动成功。
- 版本号统一升至 **1.7.1**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 发布包

- `log-viewer-v1.7.1.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
