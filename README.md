# Log Viewer

内网日志浏览工具：本地 Python 代理通过 HTTP Range 拉取 LogIndex（或兼容服务）的日志尾部，Vue 3 前端提供仪表盘、日志聚合、访问统计与设置。**日志正文默认只在浏览器内存短期缓存、不落盘；唯一例外是可选的归档文件尾部磁盘缓存（`data/logcache`，`config/cache.json` 可关闭）。**

- 当前版本 `1.7.9`（[`VERSION`](VERSION)）
- 仓库：<https://github.com/xgs87762GH/log-viewer>

## 功能速览

| 领域 | 能力 |
| --- | --- |
| 日志阅读 | 只拉尾部 N MB（大小不设上限）/ 行数不限制、流式加载进度（百分比 / 速度 / 解析与渲染阶段）、可变行高虚拟滚动、自动换行、长条目折叠、双击行查看上下文（前后行懒加载）、状态栏一键置顶 / 置底、整文件流式下载（按「中文环境标签_项目展示名_级别.log」命名，如「测试环境_订单服务_INFO.log」） |
| 搜索工具 | 芯片式包含/排除过滤与过滤历史、过滤后行数反馈、独立高亮词条（整串匹配，可含逗号）、查找并跳转「第 n/N 处」并标记当前行 |
| 历史归档 | 按日期筛选滚动日志文件；文件名索引本地持久化、按日软刷新、可强制全量探测 |
| 界面 | 仪表盘 / 日志聚合 / 统计 / 设置四个视图；两级导航；设置页顶部 Tab 分板块（外观 / 字体 / 行为 / 服务 / 配置 / 更新）；站点三套主题 + 日志内容 6 套主题（跟随站点 / 控制台 / 纸张 / 森林 / 高对比 / 琥珀）与 14 色自定义、实时预览；字体与阅读行为设置；统一品牌图标（浏览器标签 / Launcher Hub / 桌面快捷方式） |
| 工具区 | 过滤、高亮、查找、历史文件统一收进右侧搜索工具抽屉，四区各占一行；可固定，未固定时点击外部或切走视图自动收起；底部吸底栏汇总当前条件与可见行数，并支持一键清空全部（保留隐藏 SQL / AND-OR / 固定态 / 过滤历史） |
| 访问统计（可选） | SQLite 记录在线与操作事件，仅白名单 IP 可查看；不记录日志正文 |
| 性能 | 请求超时与取消、同键进行中请求共享、正文内存短期缓存、≥2500 行交给 Web Worker、视图 keep-alive |
| 配置管理 | 设置页「服务」可视化新增 / 编辑 / 删除环境与服务（编辑服务用弹窗，日志 URL 统一使用顶层 `baseUrl`，写 `config/logs.json`，自动备份、结构校验、保存即热重载）；单个 JSON 导入导出服务配置与本地偏好（含站点 / 日志主题）；已有环境的 `mro` 直链可在日志窗口内按尾部加载展示，也保留新标签打开入口 |
| 版本检查与自更新 | 页面启动时即由后端比对 GitHub Release 最新版本（启动即查、页面常驻每 24 小时复查、切回标签页按缓存补查；服务端 30 分钟缓存 + 前端 1 小时缓存、失败静默；GitHub 直连超时自动尝试代理备选，可用 `LOG_VIEWER_GITHUB_PROXIES` 配置）；有新版本时侧栏版本号旁显示「有更新」，设置页「更新」以 Markdown 展示更新说明并可一键在线安装（备份、原子替换、重启健康检查、失败自动回滚，支持手动回滚），本地配置与数据始终保留；也支持 `python manage.py update --check/--now/--from/--rollback` |

完整功能清单见 [`docs/FEATURES.md`](docs/FEATURES.md)，加载与缓存链路见 [`docs/DATA-FLOW.md`](docs/DATA-FLOW.md)。

## 环境要求

- Python 3.8+（仅标准库，无额外 pip 依赖）
- Node.js 18+（仅构建前端需要）
- 可访问的日志索引服务（Basic Auth、目录列表，文件 Range 可选）

## 快速开始

```bash
git clone git@github.com:xgs87762GH/log-viewer.git
cd log-viewer
```

复制示例配置（真实配置含内网地址，已 gitignore，勿提交）：

```bash
copy config\logs.json.example config\logs.json
copy config\access.json.example config\access.json
copy .env.example .env
# macOS / Linux 用 cp 代替 copy
```

按本地环境编辑 `config/logs.json`（顶层 `baseUrl`、环境、`host` / `app` / `module`，可选 `hosts` / `levels` / `logFile` 与环境的 `mro` 直链）；按需调整 `config/access.json` 的 `statsAllowIps`；在 `.env` 填写代理 Basic Auth 的 `LOG_VIEWER_USER` / `LOG_VIEWER_PASS`。也可用进程环境变量（覆盖 `.env`）或启动参数 `--user` / `--password`，无内置默认账号。

```bash
python manage.py build    # 构建前端到 frontend/dist
python manage.py start    # 单进程启动，监听 :8090，同时托管页面与 API
python manage.py open     # 打开浏览器
```

访问 <http://localhost:8090>。开发热更新用 `python manage.py dev`（API :8090 + Vite :5173，已代理 `/api` 与 `/config`）；也可直接运行 `python manage.py` 或双击 `Log-Viewer.bat` 打开交互菜单。

`start` / `restart` / `dev` 会先做**启动前置检查**：`config/logs.json` 缺失或 `baseUrl` 为空会直接报错并给出复制命令；随后对 `baseUrl` 做一次 4 秒**直连**探测，不可达只警告（页面仍可打开，但日志会提示无法连接）。探测同样忽略系统代理，与后端请求保持一致。

打开管理脚本（无参数进入菜单或双击 `Log-Viewer.bat`）时会**自动清理 `pids.json` 里已退出的失效记录**，并在界面提示清理了哪些；不会结束任何仍然存活的进程，避免误杀其它目录同时运行的实例。

菜单中的「启动 / 重启」已包含前端构建（缺 `dist` 或源码较新时自动执行），无需单独构建；需要强制重建时用 `python manage.py build`。

`.runtime/server.log` 超过 **5 MB** 时，启动前会自动裁剪：保留最近 5000 行，旧内容覆盖到 `server.log.1`。裁剪只在确认要启动新进程时执行，失败只提示、不阻断启动。

## 常用命令

| 命令 | 说明 |
| --- | --- |
| `python manage.py start` | 启动（缺 `dist` 或源码较新时自动构建）；端口被其它程序占用时会报错并给出占用进程，不再静默跳过 |
| `python manage.py start --port 8091` | 换端口启动（默认 8090）；`stop` / `status` / `restart` / `open` / `update` 同样支持 `--port`（也支持 `-p`、`--port=8091`）。按端口独立记录 PID 与日志，不影响默认 8090（含 Launcher Hub）实例 |
| `python manage.py start --rebuild` | 启动时强制重建前端；**重启默认就会重建**，普通启动仅在 `dist` 缺失或源码 / `public` / `package-lock.json` 更新时构建，跳过时会明确打印提示 |
| `python manage.py cache` | 查看磁盘缓存用量与命中次数；`--clear` 清空，`--max-gb 10` 调整容量上限 |
| `python manage.py stop` / `restart` | 停止 / 重启 |
| `python manage.py status` / `logs` | 查看状态 / 日志 |
| `python manage.py build` | 仅构建前端（缺 `node_modules` 时先 `npm install`） |
| `python manage.py dev` | 后端 + Vite 开发模式 |
| `python manage.py open` | 打开浏览器 |
| `python manage.py shortcut` | 生成桌面快捷方式（`desktop` 为同义命令） |

## 配置

| 文件 | 关键字段 |
| --- | --- |
| [`config/logs.json.example`](config/logs.json.example) | 顶层 `baseUrl`（所有服务统一使用，按 `{baseUrl}/{host}/{app}/` 拼 URL）、`logFile.preset`、`environments.*.services[]`（`module` / `host` / `app` / 可选 `levels` / 可选 `hosts` / 可选 `logFile`）；同一服务部署在多台机器时用 `hosts` 列出全部主机（`host` 为默认值），日志页工具栏会出现主机切换器；环境可选 `mro` 数组（`[{label, url}]`）声明直链日志，点击后在日志窗口内查看 |
| [`config/access.json.example`](config/access.json.example) | `enabled`、`heartbeatSec`、`onlineTimeoutSec`、`retainDays`、`statsAllowIps` |
| [`config/cache.json.example`](config/cache.json.example) | `enabled`、`maxGB`（总上限，默认 8，设置页可改）、`maxFileMB`（单文件上限峰值，随「尾部下载」只升不降）、`ttlDays`（过期天数，默认 30，设置页可改）；一个归档文件只存一份，按字节 LRU 淘汰 |
| [`.env.example`](.env.example) | `LOG_VIEWER_USER` / `LOG_VIEWER_PASS`（由 `envfile.py` 加载） |

`config/access.json` 不会通过 `/config/` 接口对外暴露；访问统计细节见 [`docs/ACCESS.md`](docs/ACCESS.md)。

## 文档索引

| 文档 | 内容 |
| --- | --- |
| [`docs/SYSTEM.md`](docs/SYSTEM.md) | 技术栈、分层、目录、视图与后端边界 |
| [`docs/FEATURES.md`](docs/FEATURES.md) | 按视图与能力汇总的功能清单 |
| [`docs/DATA-FLOW.md`](docs/DATA-FLOW.md) | 从加载到展示的完整链路、缓存与失效策略 |
| [`docs/DESIGN.md`](docs/DESIGN.md) | 工程分层约束、UI 规则与变更检查清单 |
| [`docs/ACCESS.md`](docs/ACCESS.md) | 访问记录与在线统计 |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md) | 版本、改造记录、已知限制与后续方向 |

## 项目结构

```text
log-viewer/
├── VERSION / RELEASE_NOTES_v*.md   # 版本号（唯一版本源）与各版本发布说明
├── backup/                 # 配置导入 / 更新前的自动备份（gitignore）
├── config/                 # *.example 可提交；真实 json 私有
├── docs/                   # 上表六篇文档
├── frontend/
│   ├── src/                # App.vue、components/、composables/、constants/、utils/、workers/、styles/
│   ├── tests/              # node --test 纯函数与组件约定用例
│   └── dist/               # 构建产物（gitignore）
├── manage.py / manage.bat  # 启停、构建、快捷方式、update 命令
├── server.py               # 代理、下载、配置托管、access / health / update API
├── config_store.py         # config/logs.json / access.json 校验、备份与原子写（ConfigStore）
├── logcache.py             # 归档日志尾部磁盘缓存（LRU、TTL、SQLite 索引）
├── updater.py              # 自更新：检查、下载校验、安全解压、备份、替换、回滚
├── scripts/build-release.py # 构建发布包（含 frontend/dist 与 release.json；--stage-only 保留暂存目录）
├── tests/                  # Python 单元与集成测试（updater / logcache / config_store）
├── procutil.py             # 进程与端口查询：占用者、归属目录、精确结束
├── access_store.py         # SQLite 访问记录（data/access.db）
└── envfile.py              # .env 加载
```

页面布局：`| 一级导航 | 二级导航（仅日志聚合） | 主内容 |`。

## 版本与安全

- 版本号以 `VERSION` 为唯一版本源（`server.py` / `manage.py` / `updater.py` 统一读取 `updater.read_version`，兼容 BOM；不再硬编码兜底版本）；`frontend/package.json`、`frontend/src/constants/version.js`、`frontend/index.html` 等需同步，`scripts/build-release.py` 构建前会校验一致性。历史发布说明见 [`RELEASE_NOTES_v1.0.1.md`](RELEASE_NOTES_v1.0.1.md) / [`v1.4.0`](RELEASE_NOTES_v1.4.0.md) / [`v1.5.0`](RELEASE_NOTES_v1.5.0.md) / [`v1.6.0`](RELEASE_NOTES_v1.6.0.md) / [`v1.7.0`](RELEASE_NOTES_v1.7.0.md) / [`v1.7.1`](RELEASE_NOTES_v1.7.1.md) / [`v1.7.2`](RELEASE_NOTES_v1.7.2.md) / [`v1.7.3`](RELEASE_NOTES_v1.7.3.md) / [`v1.7.4`](RELEASE_NOTES_v1.7.4.md) / [`v1.7.5`](RELEASE_NOTES_v1.7.5.md) / [`v1.7.6`](RELEASE_NOTES_v1.7.6.md) / [`v1.7.7`](RELEASE_NOTES_v1.7.7.md) / [`v1.7.8`](RELEASE_NOTES_v1.7.8.md)，本版变更见 [`RELEASE_NOTES_v1.7.9.md`](RELEASE_NOTES_v1.7.9.md) 与 [`docs/CHANGELOG.md`](docs/CHANGELOG.md)。
- 升级前端后执行 `python manage.py build`，再 `python manage.py restart`；在线更新可执行 `python manage.py update --now`，检查/离线包/回滚见 `--check` / `--from <zip>` / `--rollback`。
- 发布打包：`python scripts/build-release.py`（自动构建前端并校验版本号同步），输出 `release/log-viewer-v<ver>.zip` 与 `release/release.json`（sha256 校验清单）；`--stage-only` 会在 `release/` 下保留暂存目录供检查；推送 `v*` tag 后由 `.github/workflows/release.yml` 上传 GitHub Release。
- 含内网 host、账号或 IP 白名单的 `config/*.json` 与 `.env` 已 gitignore，**请勿推送到公开仓库**。
- 导出的配置归档同样包含内网地址与白名单 IP，请妥善保管；代理凭据（`.env`）不会进入归档。
- 设置页「服务」编辑 `config/logs.json` 需当前 IP 位于 `config/access.json` 的 `statsAllowIps` 白名单；保存前会在 `backup/` 生成配置备份，保存后立即生效。
