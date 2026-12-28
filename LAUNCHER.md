# Launcher Hub 接入

本目录已按 Launcher Hub 的 LSC v1 规范提供非交互入口，供 `launcher-hub` 使用：

| 入口 | 作用 |
| --- | --- |
| `start.cmd` | 幂等启动（已在运行直接返回 0） |
| `stop.cmd` | 幂等停止（已停止直接返回 0） |
| `status.cmd` | 探测状态；`status.cmd -Json` 输出单行 `launcher-status/v1` JSON |
| `launcher.json` | Hub 识别启动器目录 / 端口 / 图标用的元数据 |
| `launcher-hub.import.json` | 可直接导入 Hub 的完整 manifest（默认使用 `assets/log-viewer.ico` 品牌图标） |

旧的 `Log-Viewer.bat` 与 `manage.py` 菜单保留不变，仍可双击使用。

导入方法：Launcher Hub → ＋ 添加 → 选择脚本或程序… → 文件类型选「清单文件」→
选择本目录的 `launcher-hub.import.json`（也可以直接把它拖进 Hub 窗口）。
导入前不需要先启动或停止当前服务。

## 端口与 Launcher Hub 隔离

- Hub 默认使用 **8090**：`launcher.json` / `launcher-hub.import.json` 中的 `port`、`url`、`health.url` 均为 8090；`start.cmd` / `stop.cmd` / `status.cmd` 会把该端口传给 `manage.py`，与清单保持一致。
- 需要自定义端口时用 `python manage.py start --port 8091`（或 `-p 8091` / `--port=8091`）；`stop` / `status` / `restart` / `open` / `update` 同样支持 `--port`。
- `.runtime/pids.json` 以 `servers` 按端口记录各实例，顶层 `server` / `port` / `cwd` 只表示默认 8090；自定义端口使用独立日志 `.runtime/server-<port>.log`。因此手动指定端口启动的实例不会覆盖 Hub 的 8090 记录，Hub 的 `stop.cmd` 也只结束清单指定端口的实例，不会误杀其它端口。
- 若修改 `launcher.json` 的 `port`，请同步修改 `url` 与 `launcher-hub.import.json` 中的 `ports` / `homeUrl` / `health.url`。
