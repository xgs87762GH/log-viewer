# Launcher Hub 接入

本目录已按 Launcher Hub 的 LSC v1 规范提供非交互入口，供 `launcher-hub` 使用：

| 入口 | 作用 |
| --- | --- |
| `start.cmd` | 幂等启动（已在运行直接返回 0） |
| `stop.cmd` | 幂等停止（已停止直接返回 0） |
| `status.cmd` | 探测状态；`status.cmd -Json` 输出单行 `launcher-status/v1` JSON |
| `launcher.json` | Hub 识别启动器目录 / 端口 / 图标用的元数据 |
| `launcher-hub.import.json` | 可直接导入 Hub 的完整 manifest |

旧的 `Log-Viewer.bat` 与 `manage.py` 菜单保留不变，仍可双击使用。

导入方法：Launcher Hub → ＋ 添加 → 选择脚本或程序… → 文件类型选「清单文件」→
选择本目录的 `launcher-hub.import.json`（也可以直接把它拖进 Hub 窗口）。
导入前不需要先启动或停止当前服务。
