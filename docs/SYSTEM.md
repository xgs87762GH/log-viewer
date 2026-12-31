# 系统架构

> 讲什么：系统的分层、目录、视图与前后端边界。运行命令见 [README](../README.md)，日志如何加载与缓存见 [DATA-FLOW](DATA-FLOW.md)，编码约束见 [DESIGN](DESIGN.md)。

## 技术栈

| 层次 | 技术 |
| --- | --- |
| 前端 | Vue 3 + Vite + Element Plus（按需引入） |
| 后端 | `server.py`，单进程托管构建产物、代理、下载、访问统计与更新 API；`config_store.py` 负责配置文件校验/备份/原子写；`logcache.py` 负责归档尾部落盘缓存；`updater.py` 独立进程执行自更新 |
| 配置 | `config/logs.json`、`config/access.json`、根目录 `.env` |
| 数据 | 日志来自远端 LogIndex 服务；访问统计存 SQLite `data/access.db` |
| 运维 | `manage.py` / `manage.bat` |

前端只与同源后端通信，不直连 LogIndex。绝大多数界面改动无需改后端。

## 分层

```mermaid
flowchart TD
    A[配置文件 logs.json / access.json / .env] --> B[server.py<br/>代理 下载 配置 access API]
    B --> C[utils/apiClient.js<br/>超时 取消 错误体解析]
    C --> D[composables<br/>模块级单例状态与编排]
    D --> E[components<br/>四个视图与交互]
    D --> F[utils + constants<br/>纯函数引擎与规则]
    F --> G[workers/logProcess.worker.js<br/>大日志分组与增量查询]
    E --> H[styles/global.css<br/>语义 token 与 v-html 样式]
```

各层职责与禁止事项见 [DESIGN.md](DESIGN.md)。要点：

- `composables` 是共享状态的唯一来源，模块级单例，组件之间不靠父子 ref 传递导航状态。
- `utils` 与 `constants` 不依赖 Vue；`workers` 常驻大日志数据，只接收命令。
- `components` 只做渲染与本地交互；网络请求经 `apiClient` 收口。

## 视图与导航

| 视图 | 组件 | 说明 |
| --- | --- | --- |
| 仪表盘 `dashboard` | `Dashboard.vue` | 环境切换、模块列表、探测级别、下载 |
| 日志聚合 `viewer` | `LogViewer.vue` | 日志阅读与搜索工具区 |
| 统计 `stats` | `AccessStats.vue` | 在线与访问事件（白名单可见） |
| 设置 `settings` | `SettingsPage.vue` | 顶部 Tab 切换外观 / 字体 / 行为 / 服务 / 配置 / 更新六板块；外观内分段「站点主题（`SettingsSiteTheme`）/ 日志主题（`SettingsLogTheme`）」；偏好草稿保存后生效 |

- `App.vue` 用 `keep-alive` + `defineAsyncComponent` 分发，二级导航**仅在 `viewer` 挂载**。
- 一级导航四项：仪表盘 / 日志聚合 / 统计 / 设置；两级侧栏可分别折叠（本地持久化）。
- 地址栏 `?view=&env=&app=&host=&level=&file=&mro=&section=` 双向同步，刷新与分享可还原，见 `useNavigation.js`。

## 目录

```text
frontend/src/
├── App.vue / main.js
├── components/
│   ├── nav/          # NavPrimary / NavSecondary / NavViewSwitch / NavEnvModuleTree / NavModuleItem
│   ├── viewer/       # LogViewer、LogFilterBar、LogFoldBar、LogContextDialog
│   │                 # LogToolsDrawer、LogHighlightBar、LogFindBar、LogHistoryBar、LogScrollNav
│   ├── dashboard/    # Dashboard
│   ├── stats/        # AccessStats
│   └── settings/     # SettingsPage + Appearance(SettingsSiteTheme/SettingsLogTheme) / Typography
│                     # / Behavior / Services / ConfigTransfer / Update
├── composables/      # useLogs / useNavigation / useNavPrefs / useSettings / useLogViewFilters
│                     # useLogSearchTools / useLogCache / useConfigTransfer / useLogsConfigAdmin
│                     # usePresence / useAccessLog / useToast / useVersionCheck
├── constants/        # logLevels / logFileRules / logHighlightRules / logContextConfig / logLimits
│                     # themes / timing / settingsOptions / logSearchTools / version
│                     # storageKeys（所有本地存储键的唯一来源）/ versionCheck
├── utils/            # apiClient / logParser / logEntries / logViewRows / logProcessClient
│                     # logFilterMatch / logSqlFilter / logFind / logVirtualLayout / logFileIndex
│                     # logFileFilter / logScrollState
│                     # highlightTerms / toolDrawerState / filterHistory / logDownload
│                     # logContextWindow / logTextMetrics / logTime / dirListing
│                     # serviceHosts / color / format / clipboard / storage
│                     # downloadName / configBundle / versionCheck / logsConfig / configError / navPrefs
├── workers/          # logProcess.worker.js
└── styles/           # global.css（静态 token、UI 原子类、v-html 样式）
```

单测与性能基准在 `frontend/tests/`（无第三方测试依赖）。配置导入前的备份写在 `backup/`（已 gitignore）。

## 后端边界

| 端点 | 用途 |
| --- | --- |
| `GET /config/logs.json` | 环境与服务配置；`access.json` 明确拒绝对外提供 |
| `GET /api/proxy?url=&tail=&noauth=1&active=1` | 加 Basic Auth 与 `Range: bytes=-N`，流式回传日志尾部与 `X-Total-Size` / `X-Truncated`；`noauth=1` 时不再附加 LogIndex 凭据（MRO 直链使用）；`active=1` 表示活跃文件，跳过缓存始终回源；归档文件按文件单份命中 `data/logcache` 时从末尾截取本次 tail，附 `X-Cache: hit`；响应统一加 `Cache-Control: no-store` |
| `GET /api/cache/status?host=&app=` | 返回该服务下已缓存的文件（`file/size/totalSize/full/lastAccess`）与全局用量（`files/bytes/maxBytes/maxFileBytes/ttlDays`），供前端在文件列表标记 `50M/300M` / `本地` |
| `POST /api/cache/clear` | 清空本机全部日志缓存文件与索引，返回 `{removed, bytes}`；只影响缓存 |
| `POST /api/cache/config` | 修改 `maxGB` / `ttlDays` 并写回 `config/cache.json`，仅统计白名单 IP |
| `GET /api/download?url=&file=` | 不带 tail，整文件流式下载，带附件头与总大小 |
| `POST /api/access/hello\|ping\|event` | 在线心跳与操作埋点 |
| `GET /api/access/me\|online\|recent\|summary` | 统计查询，后三者仅白名单 IP |
| `GET /api/config/export` | 返回 `logs.json` / `access.json`，仅白名单 IP；由 `ConfigStore` 读取 |
| `POST /api/config/import` | 写回服务端配置，仅白名单 IP；不限制大小、详细结构校验（`ConfigError` 消息直接返回）、`backup/` 自动备份后原子写；包含 `logs` 时前端热重载配置并校正导航选择 |
| `GET /api/health` | 返回 `{status, version, pid, uptime}`，供更新后健康检查与冒烟验证 |
| `GET /api/update/check?force=1` | 后端请求 GitHub Release 与校验清单 `release.json`，返回最新版本、更新说明、包地址与 sha256；缓存 30 分钟，失败返回原因 |
| `POST /api/update/apply` | 任意用户可触发（不校验 IP 白名单）；拉起独立 `updater.py --apply` 进程并返回 202；并发触发返回 409 |
| `GET /api/update/status` | 返回更新阶段、进度消息、错误、可回滚标记与最后 50 行 `.runtime/update.log` |
| `POST /api/update/rollback` | 触发独立进程从 `backup/update-*.zip` 回滚并重启 |

`/api/download` 的路由必须排在 SPA fallback 之前；只有 `/assets/` 下带 hash 的构建产物设置了 7 天强缓存，`index.html` 为 `no-cache`。代理响应默认不缓存日志正文，**唯一例外是归档文件**：每个归档文件只存一份（key `host|app|file`，落盘 `.cache`），二次查看时按本次 tail 从末尾截取命中本地，写入只升不降并按字节 LRU 淘汰（`logcache.py`、`config/cache.json`）。活跃文件由前端带 `active=1` 且永不缓存；旧版按 tail 分份的 `.tail*` 缓存首次启动时一次性清空。

配置管理分层：`config_store.py` 的 `ConfigStore(root)` 统一配置读取、校验、备份与原子写（`server.py` 仅做 HTTP 适配）；前端 `utils/logsConfig.js` 以不可变纯函数完成环境 / 服务草稿校验与增删改，`composables/useLogsConfigAdmin.js` 负责网络编排与热重载，`SettingsServices.vue` 只做渲染交互。`/config/*` 仅允许读取 `config/` 下平铺文件，明确拒绝 `access.json`、路径分隔符与 `..`。

版本检查与自更新：前端只调用同源 `/api/update/check`，由后端直连 GitHub Release（公开只读 API，忽略系统代理），读取 `log-viewer-v<ver>.zip` 与 `release.json` 校验清单；Release 不可用时退回 tags 仅做版本提示（`canUpdate=false`），失败静默降级。GitHub API、校验清单与更新包下载在直连失败 / 超时时依次尝试代理备选（`DEFAULT_GITHUB_PROXIES`，环境变量 `LOG_VIEWER_GITHUB_PROXIES` 逗号分隔可覆盖、置空关闭），候选只针对 GitHub 域名，sha256 校验规则不变。检查结果服务端缓存 30 分钟、前端 localStorage 缓存 1 小时；页面启动时检查一次，页面常驻每 24 小时自动复查，切回标签页按缓存补查。

自更新由独立进程 `updater.py` 执行，避免服务替换自身文件：停服前先完成下载、sha256 校验、安全解压（拒绝路径穿越 / 绝对路径 / 符号链接 / 压缩炸弹）与备份（`backup/update-<old>-<ts>.zip` + `.json`）；下载过程把字节进度写入 `.runtime/update-state.json`，前端 `el-progress` 轮询展示；随后停服、原子替换程序文件、启动新版本并轮询 `/api/health` 确认版本；任一步失败自动回滚备份并重启旧版本。`config/{logs,access,cache}.json`、`.env`、`data/`、`backup/`、`.runtime/`、`frontend/node_modules/` 等受保护路径永不覆盖。更新接口**不校验 IP 白名单**，任何页面用户都可经 UI 显式确认后触发；进度与日志写入 `.runtime/update-state.json` / `.runtime/update.log`。Windows 辅助命令统一使用 `CREATE_NO_WINDOW` 避免弹 cmd；更新子进程优先脱离父 Job Object，`manage.start_server` 启动前调用 `updater.recover_interrupted` 对中断更新做备份自愈。

## 本地持久化

| 键 | 存储 | 用途 |
| --- | --- | --- |
| `log_viewer_settings` | localStorage | 站点主题（`theme` / `colors`）、日志主题（`logTheme` / `logColors`）、字体、阅读行为 |
| `log_viewer_settings_init` / `log_viewer_wordwrap_on_v1` | localStorage | 首次初始化、旧设置迁移标志 |
| `log_viewer_nav_l1_collapsed` / `log_viewer_nav_l2_collapsed` | localStorage | 两级导航折叠 |
| `log_viewer_file_index_v1` | localStorage | 文件名、级别索引与目录页大小，按日软刷新、跨标签失效 |
| `log_viewer_filter_history` | localStorage | 过滤条件历史（最多 15 条） |
| `log_viewer_hide_sql_v1` | localStorage | 「隐藏 SQL」快捷过滤开关 |
| `log_viewer_filter_mode_v1` | localStorage | 过滤包含条件的 AND / OR 模式 |
| `log_viewer_nav_favorites_v1` / `log_viewer_nav_recents_v1` | localStorage | 二级导航收藏（FIFO 20）与最近访问（LRU 8 条、展示 5 条） |
| `log_viewer_tools_drawer_v1` | localStorage | 搜索工具抽屉是否固定 |
| `log_viewer_access_sid` | sessionStorage | 在线会话标识 |
| `log_viewer_version_check` | localStorage | 后端更新检查结果（版本、说明、包地址、sha256）与检查时间，1 小时缓存 |

存储读写统一经 `utils/storage.js` 容错（隐私模式 / 配额满 / 存储不可用时不抛异常）。日志正文不在表中：它只在内存里短期缓存；归档文件尾部片段的磁盘缓存位于 `data/logcache`，详见 [DATA-FLOW.md](DATA-FLOW.md)。

## 相关文档

[功能清单](FEATURES.md) · [数据链路](DATA-FLOW.md) · [设计规范](DESIGN.md) · [访问统计](ACCESS.md) · [变更记录](CHANGELOG.md)
