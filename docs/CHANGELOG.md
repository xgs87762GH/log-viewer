# 变更记录

> 讲什么：版本来源、已发布基线与历次改造、各版变更、已知限制与后续方向。提交号来自仓库 `git log`，不记录规划草稿。

## 版本

| 项 | 值 |
| --- | --- |
| 当前版本 | `1.7.9` |
| 版本源 | `VERSION`（唯一源）；前端包与锁文件、`frontend/src/constants/version.js`、`frontend/index.html` 需同步；后端统一由 `updater.read_version` 读取（兼容 BOM，无硬编码兜底） |
| 历史发布说明 | [`RELEASE_NOTES_v1.0.1.md`](../RELEASE_NOTES_v1.0.1.md) · [`RELEASE_NOTES_v1.4.0.md`](../RELEASE_NOTES_v1.4.0.md) · [`RELEASE_NOTES_v1.5.0.md`](../RELEASE_NOTES_v1.5.0.md) · [`RELEASE_NOTES_v1.6.0.md`](../RELEASE_NOTES_v1.6.0.md) · [`RELEASE_NOTES_v1.7.0.md`](../RELEASE_NOTES_v1.7.0.md) · [`RELEASE_NOTES_v1.7.1.md`](../RELEASE_NOTES_v1.7.1.md) · [`RELEASE_NOTES_v1.7.2.md`](../RELEASE_NOTES_v1.7.2.md) · [`RELEASE_NOTES_v1.7.3.md`](../RELEASE_NOTES_v1.7.3.md) · [`RELEASE_NOTES_v1.7.4.md`](../RELEASE_NOTES_v1.7.4.md) · [`RELEASE_NOTES_v1.7.5.md`](../RELEASE_NOTES_v1.7.5.md) · [`RELEASE_NOTES_v1.7.6.md`](../RELEASE_NOTES_v1.7.6.md) · [`RELEASE_NOTES_v1.7.7.md`](../RELEASE_NOTES_v1.7.7.md) · [`RELEASE_NOTES_v1.7.8.md`](../RELEASE_NOTES_v1.7.8.md) · [`RELEASE_NOTES_v1.7.9.md`](../RELEASE_NOTES_v1.7.9.md) |
| 本版变更 | 见下文「v1.7.9」；提交顺序以 `git log` 为准 |
| 发布分支 | `main`（推送至 `origin/main`） |

## 已发布基线（v1.0.1）

来自发布说明：三栏布局、Range 尾部下载、可变行高虚拟滚动（≥2500 行走 Worker）、请求取消与正文短期缓存、视图保活与异步分包、Grafana 风格过滤与历史归档索引。安全约定：仅 `config/*.example` 入库，真实配置与 `.env` 已 gitignore，代理 Basic Auth 无内置默认账号。

> 发布说明中的「仪表盘 / 日志聚合 / 统计」是当时的一级导航项；当前新增「设置」，共四项。页面布局始终是两级侧栏 + 主内容三栏。

## 已提交改造

按主题汇总（`git log --oneline` 可看完整顺序）：

| 主题 | 提交 | 结论 |
| --- | --- | --- |
| 发布与凭据 | `22dd871`、`5c63321` | v1.0.1 公开基线；Basic Auth 改从本地 `.env` 读取 |
| 阅读体验 | `a4d566f`、`d1aa3a4` | 折叠与过滤交互改进、布局度量拆分；改造前基线 |
| 下载与上下文 | `5debdae`、`20fb3eb` | 仪表盘整文件流式下载；Grafana 风格上下文弹窗与懒加载 |
| 性能与文档 | `fa1d17f`、`26f929b` | Worker 增量查询 + 常驻搜索索引；补齐端点 / 弹窗 / 协议文档 |
| 设计与导航 | `b6bd8f1`、`5a6da4c` | 语义 token + Element Plus 桥接；仪表盘、导航与二级视图重设计 |
| 请求编排 | `ca6f2ae` | `envKey` 贯穿 URL 与缓存键；`apiClient` 超时 / 错误体、同键请求共享与独立取消、LRU 正文缓存、索引内存快照与跨标签失效、有限并发探测；含仪表盘 hero 裁切与级别分段按钮修复 |
| 设置页 | `bdc5bbe` | 弹窗改独立视图 `?view=settings`；一级导航加入口、移除底部齿轮；分区锚点、草稿保存与三套主题用例 |
| 日志主题 | v1.4.0 | 日志内容主题独立于站点：6 预设 + 14 色自定义 + 实时预览；设置页改顶部 Tab，外观内分段切换站点 / 日志主题 |
| 自更新与配置管理 | `236d9f5` 等（v1.5.0 / v1.6.0） | 自更新执行器与发布链路、设置页环境 / 服务可视化配置、后端 `ConfigStore` 领域重构与预览资源校验 |
| 审查与打磨 | v1.7.0 | MRO 直链在日志窗口内查看、服务弹窗、统一顶层 `baseUrl`、每日更新检查、配置归档与缓存 / 锁 / 版本读取健壮性修复、公共工具去重 |
| 多端口隔离 | v1.7.1 | 默认 8090 + `--port` 指定端口、按端口 PID 与日志隔离、Launcher Hub 适配器透传端口 |
| 更新链路兼容 | v1.7.2 | GitHub 代理备选（API / 校验清单 / 更新包）、更新说明 Markdown 安全渲染 |
| 更新体验与自愈 | v1.7.3 | 消除 cmd 弹窗、下载进度 `el-progress`、Element Plus 确认/提示、进程脱离 Job 与启动自恢复 |
| 更新状态与依赖保护 | v1.7.4 / v1.7.5 | 常驻「正在更新」进度弹窗；`package-lock.json` 变化时自动 `npm ci` 同步 `node_modules` |

## v1.0.2

搜索工具区与文档体系升级：

- 顶部收敛为一行主工具条 + 可固定 / 可自动收起的**搜索工具抽屉**，四个分区：过滤、独立高亮、查找、历史文件；未固定时点击外部或切走视图自动缩回。
- 独立高亮改为**回车逐条添加**的词条，整串匹配（可含逗号、空格），自绘胶囊样式，与过滤词、查找词状态隔离。
- 新增查找定位：基于过滤后可见行显示「第 n/N 处」、循环跳转、滚动到命中行并标记当前行；折叠条目内的命中先展开。
- 三层高亮（过滤 `hit` / 高亮 `hl` / 查找 `find-hit`）与对应全局样式，高亮 HTML 缓存键扩展。
- 新增纯函数与用例：`logFind.js`、`highlightTerms.js`、`toolDrawerState.js` 及三组测试。
- README 收敛为总览与文档索引，`docs/` 拆成架构、功能、设计、数据链路、访问统计、变更记录六篇，统一简体中文并同步当前代码事实。

发布前验证：前端构建、**61/61** 单测、`py_compile`、lint、57 个文档相对链接，以及暗黑 / 明亮双主题与自动收起行为的无头浏览器核对均通过。

## v1.0.3

- 下载文件按「中文环境标签_项目展示名_级别.log」命名（如「测试环境_订单服务_INFO.log」，环境取配置 `label`、缺失回退 key；`utils/downloadName.js`），前端保存名与后端附件头保持一致。
- 新增配置导入导出：设置页第四分区、归档纯函数与编排层、后端 `GET /api/config/export` / `POST /api/config/import`（白名单、1MB 上限、结构校验、备份与原子写）；导入前预览并逐项勾选。
- 仪表盘级别按钮显示当前日志文件大小：目录列表 HTML 自带大小，解析后随索引持久化，探测级别或按日软刷新后自动出现，不增加额外请求。
- 版本更新提示：页面加载时比对 GitHub 最新 tag 与本地版本（`utils/versionCheck.js` 语义化比较 + 1 小时缓存），更高版本时在侧栏版本号旁显示可点击的「有更新」标签；网络不可达 / 限流 / 非法 tag 静默降级。端点与链接集中在 `constants/versionCheck.js`，缓存键纳入 `storageKeys.js`。
- 导入配置即生效：本地段写入后立即触发各 composable 的 `reload()`，设置页订阅 `useSettings` 的提交广播同步草稿，导入后不再提示「有未保存的更改」，也不再需要刷新页面。
- 仪表盘卡片修复：服务名过长时 IP 不再被挤压或截断——应用名改为只收缩不撑开（截断后 IP 紧随其后，消除右侧大段空白），移除主机名的 62% 宽度上限，长主机名在紧凑布局下也完整可见。
- 代码规范收敛：本地存储键统一到 `constants/storageKeys.js`；配置段升级为 `configBundle.js` 的 `SECTION_DEFS` 唯一 descriptor（新增段只改一处）；设置分区按常量动态挂载；消除重复写设置、模块级正则状态与前后端附件名清洗规则不一致。
- 历史文件按日期筛选时不再保留「当前」活跃日志：下拉只列该日期归档，选日期即自动打开该日期滚动序号最大（时间最新）的归档；无匹配日期时保持当前文件并提示「该日期无归档」。筛选与默认选择抽为纯函数 `utils/logFileFilter.js`，文件列表刷新 / 清空选择的回落同样遵守筛选。
- 修复日志行高大段空白与侧栏来回切换后日志区空白：容器尺寸改用 `ResizeObserver` 实时重测（覆盖侧栏折叠 / 抽屉开合 / 窗口缩放），换行列数用同字体 DOM 探针实测字符宽度取代 `fontSize × 0.62` 经验值，视图隐藏时一律跳过测量；`onActivated` 重测并夹紧恢复滚动位置，`onDeactivated` 解绑观察器，滚到末尾在隐藏期间改为激活后补做。新增 `logTextMetrics` / `logVirtualLayout` 用例。
- 修复侧边导航栏「设置」图标忽闪忽灭：齿轮是镂空 SVG，按钮底色的 200ms 过渡会让镂空处明暗渐变、快速切换时反复触发；`NavViewSwitch` 与设置页分区导航改为底色/颜色离散切换（`transition: none`），hover 不再改图标颜色与位移。CDP 逐帧像素采样：图标区域由 8 个中间帧收敛为 2 个离散状态，静止 / hover / 快速切换 / reduced-motion 均无闪烁，运行中动画 0。
- 本次改动验证：前端构建通过、`node --test` **102/102** 通过（`logFileFilter` 5 例、`logTextMetrics` 5 例、`logVirtualLayout` 3 例）、lint 0；后端与浏览器冒烟未重跑。
- 后续在 v1.0.4 补齐构建、Python `py_compile`、lint、文档相对链接与无头浏览器核对（导入即生效端到端、双主题、仪表盘长服务名下 IP 完整可见）均通过。

## v1.0.4

发布 `cead0ff` 累积的修复并升级版本，用于验证「版本更新检查」链路（线上 tag 高于本地版本时侧栏显示「有更新」）。

- 侧边导航栏「设置」图标闪烁修复：镂空 SVG 齿轮下的按钮底色 200ms 过渡导致明暗插值，改为离散切换（`transition: none`），hover 不再改图标颜色与位移；CDP 逐帧像素采样确认图标区域由 8 个中间帧收敛为 2 个离散状态。
- 历史文件按日期筛选只列该日期归档（不混入「当前」活跃日志）、默认打开该日期最新滚动序号；抽为纯函数 `utils/logFileFilter.js`。
- 日志虚拟列表：`ResizeObserver` 重测容器、同字体 DOM 探针实测字符宽取代经验值、隐藏时跳过测量、激活时重测并夹紧恢复滚动位置；修复行高大段空白与侧栏切换后日志区空白。
- 新增 `logFileFilter` / `logTextMetrics` / `logVirtualLayout` 三组共 13 例单测；文档同步。
- 验证：构建、**102/102** 单测、4 个 Python 文件 `py_compile`、lint 0、`diff --check` 通过。

## v1.1.0

发布 `c85db4c`、`0cbd331` 累积的阅读体验与运维能力改造。

**阅读与布局**

- 搜索与过滤区从顶部横向抽屉改为**右侧浮层抽屉**，过滤 / 高亮 / 查找 / 日志文件四区各占一整行；过滤历史面板改为内联展开，不再被滚动区裁切。
- 工具栏「末尾」开关移除，底部状态栏新增**置顶 / 置底**按钮组（24px 图标，到顶或到底自动置灰，2px 容差）；只做一次性平滑滚动，不读写「自动滚动到末尾」设置。
- 上下文弹窗紧凑化：标题拆为主副两行、操作条压成单行（去掉边框卡片）、日志区按视口高度 `flex` 分配；遮罩层锁定不滚动，修复「弹窗跟着页面滚、标题被顶掉」。
- 折叠语义回归设置项定义：仅对**单条日志的预览**限高 + 底部淡出，按**视觉行数**超过阈值才折叠，正文数据不截断、不隐藏其它日志行；查找命中位于折叠预览内时先展开。
- 修复 `\t` 与显式 `\n` 的行高估算偏小：制表符按 8 列制表位推进、换行逐段累加，避免 `overflow:hidden` 物理裁字（含 tab 的堆栈行由「估算 3 行 / 实际 5 行」修正为一致）。
- 进入日志（刷新、切服务 / 级别 / 文件）默认置底；`onActivated` 切回仍恢复原阅读位置。
- 目录探测失败时快速报错（约 12 秒），日志请求超时由 95s 降为 45s。

**启动与运维脚本**

- 新增 `procutil.py`：PID 精确匹配、`taskkill` 真实返回码、netstat 端口精确解析、脚本目录解析，供启停与状态查询复用。
- `start` / `status` 输出端口归属（本目录 / 外部进程）与占用者的 PID、目录、命令行；关闭服务时打印同样的三元组，关闭失败不再静默。
- `stop` / `restart` 只结束 `pids.json` 记录或确认属于本服务的进程，不再按端口无差别清理。
- 启动前置检查：`config/logs.json` 缺失或 `baseUrl` 为空直接失败并给出复制命令；对 `baseUrl` 做 4 秒直连探测，不可达只警告。
- 新增 `--port`（start / stop / status / restart 通用）与 `--rebuild`（强制重建前端）；前端构建并入「启动 / 重启」，菜单由 9 项收敛为 8 项。
- `.runtime/server.log` 超过 5MB 时启动前裁剪，保留最近 5000 行，旧内容覆盖到 `server.log.1`。
- 打开管理脚本时自动清理 `pids.json` 中已退出的失效记录，不结束存活进程。

**其他修复**

- 统计页 30s 定时刷新改为**切走视图即停止**（此前 keep-alive 缓存导致后台持续轮询本机 API）。
- 明确禁止对日志服务器做定时轮询，并在 `useLogs.js`、`LogViewer.loadLog`、`server.py handle_proxy` 与 `docs/DESIGN.md` 写入硬约束。
- 文档同步 README / FEATURES / DESIGN / CHANGELOG，`procutil.py` 列入项目结构。
- 验证：构建、**118/118** 单测、5 个 Python 文件 `py_compile`、lint 0、`diff --check` 通过；真实浏览器核对抽屉四行布局、状态栏按钮、弹窗自适应、折叠预览、启动预检与日志轮转边界。

## v1.2.0

多实例、仪表盘分组与日志加载策略调整。

**多实例与仪表盘**

- `services[].hosts` 支持列出同一服务的多台主机（`host` 为默认值）；日志页工具栏新增主机切换，切换后按该主机重新拉取文件与日志，地址栏 `host` 同步；模块树与目录索引都按当前主机计算。
- 仪表盘改为「服务 → 实例」两级：组头展示服务名、应用名与实例数，组内每台主机一张卡片；级别、文件大小、目录直链、下载与探测状态均按实例计算，进入日志页会带上所选实例。
- 搜索同时匹配服务名、应用名与任一实例主机。

**日志加载**

- 移除「最大行数」设置与状态栏「行数上限」提示：实际行数由「尾部下载」决定（1 ~ 1024 MB），状态栏仍统计行数。
- 新增「隐藏 SQL」快捷过滤：按「动词 + 结构」双条件识别 SQL 行，过滤条一键开关、状态独立持久化；设置页可关闭该开关的显示。
- 历史文件与日期筛选统一按更新时间倒序（活跃置顶 → 日期降序 → 同日序号降序），文件下拉展示目录页已解析的大小。
- 日志请求超时随尾部大小放大（每 MB 约 3 秒，至少 45 秒，最长 10 分钟），避免大文件被提前中断。

**修复**

- 修复大日志「重新加载后不置底」：虚拟列表高度会分批更新，改为在 3 秒窗口内持续追底，用户滚动即取消。
- `index.html` 增加 `Cache-Control: no-cache`，避免升级后浏览器继续加载旧 bundle（表现为新功能不生效）。
- 修正 `logFilterMatch` 的 ESM 导入扩展名，Node 单测可直接加载。

**验证**

- 新增单测：`serviceHosts` 4 例、`logFileFilter` 排序 7 例、`logSqlFilter` 3 例；合计 **127/127** 通过。
- 真实浏览器核对：主机切换（82 ↔ 83）、仪表盘分组（10 服务 / 11 实例）、隐藏 SQL（16393 → 1950 行）、大日志刷新置底（bottom=0）、文件下拉按时间倒序并显示大小。

## v1.3.0

导航重构、过滤增强与本地缓存。

**二级导航**

- 环境切换从顶部 Tab 改为**下拉**（每项带服务数），切换即写回地址栏 `env`。
- 新增服务搜索（`module / app / host` 任一匹配）；`/` 聚焦、`Esc` 清空，搜索时只保留「全部服务」的结果。
- 新增**收藏**（按应用全局记、手动增删、FIFO 20）与**最近访问**（按环境 + 应用、LRU 8 条、展示 5 条、渲染层排除已收藏）。
- 服务项显示「N 实例」；支持 `↑↓` 移动、`Enter` 打开、`focus-visible` 焦点环。

**过滤**

- 包含条件支持 **AND / OR** 切换（排除条件始终 OR 丢弃），选择持久化在 `log_viewer_filter_mode_v1`。
- 新增「隐藏 SQL」快捷过滤：按「动词 + 结构」双条件判定 SQL 行，过滤条一键开关，设置页可关闭其显示。

**日志加载与缓存**

- 去掉「最大行数」限制：行数由「尾部下载」决定（1 ~ 1024 MB），状态栏保留行数统计。
- 新增磁盘缓存 `logcache.py`：归档尾部片段按需落盘、按字节 LRU（默认 8 GB，`config/cache.json` 可调）、单文件 300 MB 上限、启动清理过期；`/api/cache/status` 供文件列表标注「本地」与用量，`python manage.py cache` 可查看 / 清空 / 调上限。
- 文件下拉按更新时间倒序并显示 `日期 时:分 · 大小`；状态栏显示当前文件**末行时间**（精确到秒，零额外请求）。
- 日志请求超时随尾部大小放大（每 MB 约 3 秒，最长 10 分钟）；`index.html` 改为 `no-cache`，避免升级后加载旧 bundle。

**测试**

- 前端新增 `navPrefs` 12 例、`logSqlFilter` 3 例、`logTime` 5 例、`logFileFilter` 排序 7 例、`serviceHosts` 4 例；合计 **149/149**。
- 后端新增 `tests/test_logcache.py` **10 例**（key、命中、失效、上限、LRU 水位、清空、TTL、配置夹紧、按服务列表）。

## v1.4.0

日志内容主题独立化与设置页分板块布局。

**日志主题**

- 新增 14 个日志 token：背景 / 正文 / 时间戳 / 堆栈 / 行号、INFO / WARN / ERROR / DEBUG / TRACE、SQL 标签 / 关键字 / 字符串、结果、状态、搜索命中；日志阅读区（行、级别、SQL、HTTP 状态、折叠条、查找命中）全部消费 `--log-*` 变量，与站点色板解耦。
- 6 套日志预设：跟随站点（`auto`，默认）/ 控制台（`console`）/ 纸张（`paper`）/ 森林（`forest`）/ 高对比（`contrast`）/ 琥珀（`amber`）；`auto` 跟随站点主题，`warm` 用暖色控制台底、其余用深色控制台底。
- 自定义：在任一预设基础上逐色调整 14 个颜色，自动转为 `custom` 并记录来源预设（仅草稿展示）；支持取色器选色。
- 兼容：旧配置缺 `logTheme` / `logColors` 按 `auto` 处理，行为与升级前一致；预设键在加载与保存时以代码最新色板为准。
- 实时预览复用真实日志行样式（`.ln`），叠加草稿的日志字体 / 字号 / 行高，保存前不影响全站。

**设置页（布局 2）**

- 顶部横向 Tab 切换 4 个板块（外观 / 字体 / 行为 / 配置），`role=tablist/tab/tabpanel`、`aria-selected`、roving `tabindex`，支持 ←/→ 回绕与 Home/End。
- 「外观」内二级分段「站点主题 / 日志主题」：站点写 `theme/colors`，日志写 `logTheme/logColors`，互不覆盖。
- 草稿语义不变：保存写入 `log_viewer_settings` 并即时生效，放弃还原；配置板块仍独立流程。
- 配置导入导出摘要显示「站点 X · 日志 Y」。

**测试**

- 前端新增 `logThemes.test.js`（预设色板、auto 跟随、旧配置兼容、自定义回落、`applyLogTheme` / `applyLogColor`、`useSettings` 注入 `--log-*`、`global.css` 日志区只用 `--log-*`）；`settingsOptions.test.js` 增设置页布局断言；合计 **163/163**。
- 真实页面核对 59 项：分段切换、预设与取色器改色、站点 / 日志互不影响、键盘导航、保存与刷新恢复、放弃 / 恢复默认、900px 窄屏无溢出。

## v1.5.0

自更新与发布链路：

- **在线检查**：新增后端 `GET /api/update/check`，直连 GitHub Release 读取最新版本、更新说明、`log-viewer-v<ver>.zip` 与校验清单 `release.json`（sha256）；Release 不可用时退回 tags 仅做版本提示；服务端缓存 30 分钟，前端 localStorage 缓存 1 小时，失败静默降级。`release.json` 缺失/不匹配时 `available=true` 但 `canUpdate=false` 并给出原因。
- **自更新执行器 `updater.py`**：独立进程完成下载（上限 200MB，边下边算 sha256）、校验清单、安全解压（拒绝路径穿越 / 绝对路径 / 符号链接 / 文件数与解压体积上限）、备份（`backup/update-<old>-<ts>.zip` + `.json` 元数据）、停服、原子替换、启动与 `/api/health` 版本校验；失败自动回滚并重启旧版本。永不覆盖 `config/{logs,access,cache}.json`、`.env`、`data/`、`backup/`、`.runtime/`、`frontend/node_modules/`、`.git/` 等本地文件。状态与日志落盘 `.runtime/update-state.json` / `.runtime/update.log`，异常退出的任务可被识别为失败。
- **并发与回滚**：`.runtime/update.lock` 互斥锁 + armed token 交接，避免重复触发；运行中返回 409；开发模式（Vite）或端口被其他进程占用时拒绝更新；支持从最近备份手动回滚。更新/回滚接口**不校验 IP 白名单**，任何用户均可在 UI 二次确认后触发。
- **服务端 API**：`GET /api/health`、`GET /api/update/check`、`GET /api/update/status`、`POST /api/update/apply`（202，冲突 409）、`POST /api/update/rollback`；轮询/健康/检查请求不写入 server.log。
- **前端更新界面**：设置页新增「更新」Tab（`SettingsUpdate.vue`），展示当前/最新版本、更新说明、检查状态、确认面板、阶段进度与日志、手动回滚与刷新提示；侧栏「有更新」徽标改为按钮，直达设置页更新板块；地址栏支持 `?view=settings&section=update`；服务重启窗口轮询失败时继续重试。`useVersionCheck` 改为调用同源检查接口并兼容旧版缓存。
- **CLI 与菜单**：`python manage.py update --check | --now | --from <zip> | --rollback`；交互菜单新增「9. 检查并更新版本」。
- **发布打包**：新增 `scripts/build-release.py`（校验各版本源同步、构建前端、生成含 `frontend/dist` 与根 `release.json` 的发布 zip、输出 sha256 清单 `release/release.json`，并自检排除私有配置/运行数据/依赖）；新增 `.github/workflows/release.yml`，推送 `v*` tag 后单测、构建并上传 Release 资产；`release/` 目录加入 gitignore。
- **版本**：统一升至 `1.5.0`（`VERSION`、前端包与锁文件、`version.js`、`index.html`）。

**验证**

- 前端单测 **166/166** 通过；`npm run build` 通过。
- Python 单测 **30/30** 通过（`tests/test_updater.py` 20 例 + `tests/test_logcache.py` 10 例），覆盖路径安全、校验失败、备份恢复、自动回滚、检查缓存/降级、下载边界与锁互斥。
- 真实服务端端到端冒烟与边界测试 **40/40** 通过：真实进程启动 `server.py`，mock GitHub Release 驱动检查 → 应用更新 → 服务重启 → `/api/health` 新版本 → 手动回滚 → 旧版本恢复；并验证开发模式阻断、并发触发 409、私有配置/数据保留、sha256 错误拒绝、健康检查失败自动回滚、CLI `--check` / `--from` / `--rollback`。
- 真实浏览器核对：设置页「更新」Tab 渲染、地址栏 `?view=settings&section=update` 直达、检查提示、确认更新 / 回滚、进度日志、更新完成刷新提示与回滚按钮状态；更新后刷新提示期间不再重复显示更新按钮。

## v1.6.0

环境与服务可视化配置、配置层重构与资源报错排查：

- **环境与服务管理**：设置页新增「服务」第六板块（`SettingsServices.vue`），支持新增 / 编辑 / 删除环境（标识、名称、图标，编辑保留 `mro` 等扩展字段，至少保留一个环境）与服务（展示名、`app`、`host`、多实例额外 `hosts` 去重、级别与高级 `logFile.active/archive`）；服务添加 / 编辑使用弹窗；日志 URL 统一使用顶层 `baseUrl`，不提供服务级地址覆盖与路径风格配置；校验不通过展示字段级提示；保存走 `/api/config/import`（白名单 IP、1MB 上限、结构校验、`backup/` 自动备份、原子写）。
- **配置热重载**：`useLogs.reloadConfig()`（`no-store`、清空内存级别缓存）、`useNavigation.reload()` 配置选择校正（删除 / 重排环境或服务后回退有效项并同步 URL）；`useConfigTransfer` 导入含 `logs` 时同样热重载，不再需要刷新页面。
- **后端配置层重构**：新增 `config_store.py`（`ConfigStore` 仓库模式，注入根目录可测试），集中读取 / 校验 / 备份 / 原子写 / 导入；强校验 `logs.json`（环境标识、`host/app` 非空、`hosts` / `levels` 类型、`logFile`、环境 `mro`）并返回可读中文错误；同秒备份自动追加序号；`serve_config` 仅允许 `config/` 平铺文件并拒绝 `access.json` 与路径穿越；`server.py` 仅保留 HTTP 适配。
- **前端领域与共享**：新增纯领域 `utils/logsConfig.js`（校验、草稿、不可变 CRUD、保留扩展字段）、`utils/configError.js` 共享错误文案、`CONFIG_BACKEND_TIMEOUT_MS` 共享时序常量。
- **预览资源报错排查**：18090 报错为临时预览服务关闭后旧页面懒加载所致；正式 8090 的 `index` / `LogViewer` 等资源均 200，dist 与 Release 一致；`scripts/build-release.py` 新增 `verify_dist_assets` 校验 `index.html` 引用的 `/assets/*` 均存在，发布前阻断缺失资源。
- **版本**：统一升至 `1.6.0`（`VERSION`、前端包与锁文件、`version.js`、`index.html`）。

**验证**

- 前端单测 **176/176** 通过（新增 `logsConfig.test.js` 9 例），`npm run build` 通过。
- Python 单测 **38/38** 通过（`tests/test_updater.py` 20 例 + `tests/test_logcache.py` 10 例 + `tests/test_config_store.py` 8 例）。
- 接口与浏览器核对（v1.6.0 临时预览实例，使用真实配置副本）：新增环境 UAT、添加服务（额外主机去重 / app 路径）、编辑服务、删除服务、删除环境、必填与重复标识校验均符合预期，每次保存均生成 `backup/` 备份；保存后仪表盘环境与导航立即热重载；控制台无错误；仓库 `config/logs.json` 未改动；正式 8090 的页面资源返回 200。
- 发布前 `verify_dist_assets`、`git diff --check`、`py_compile` 通过。

## v1.7.0

MRO 直链体验、服务配置弹窗、更新检查节奏与全项目架构 / 规范打磨：

**功能**

- **MRO 直链查看**：环境的 `mro` 数组（`[{label, url}]`）在设置页服务板块只读展示并计数；仪表盘、「日志聚合」二级导航（固定在最底部）与设置页的条目点击后在日志窗口内按尾部加载展示正文（复用渲染 / 过滤 / 高亮 / 查找 / 复制 / 上下文，隐藏普通文件列表），并保留「新标签打开原地址」入口；`/api/proxy` 增加 `noauth=1` 参数，MRO 请求不附加 LogIndex 凭据；地址栏同步 `mro=<idx>`。
- **服务编辑弹窗**：设置页添加 / 编辑服务改用弹窗，移除服务级 `baseUrl` 与 `urlStyle`（含 `logsConfig.js`、`config_store.py` 校验与 `config/logs.json` 旧字段清理），日志 URL 统一使用顶层 `baseUrl` 的 `{baseUrl}/{host}/{app}/`。
- **更新检查节律**：页面启动即检查，页面常驻每 24 小时复查，切回标签页按缓存补查；有新版本时侧栏版本号旁显示「有更新 vX」高亮，直达设置页更新板块。

**架构与健壮性**

- 配置归档导入导出补齐日志主题字段（`logTheme` / `logColors`，兼容旧归档），修复主题段丢失问题；导入服务配置后同步刷新 `useLogsConfigAdmin` 内存副本，避免随后保存覆盖新配置。
- `useLogs.loadConfig` / `reloadConfig` 失败时保留已有配置并记录错误；新增 `utils/storage.js`（安全读写，替换裸 `localStorage`）、`utils/clipboard.js` 与 `utils/format.js`（日志窗口 / 上下文弹窗 / 仪表盘 / 历史栏公共工具去重）；`hlCache` 改为有界 LRU；`SettingsUpdate` 修复 keep-alive 首次挂载双 `boot()`，`SettingsConfigTransfer` 激活时复查后端可用性；`Dashboard.probeEnv / copyUrls` 捕获异步前的环境标识；清理死代码（`getServicesForEnv`、`useLogs.state.loading`、`resolveFallbackLevel` 未用参数）。
- 后端：`updater._arm_and_spawn` 复用 stale 锁清理，避免残留锁永久阻塞；`trigger_*` 支持 `restart` 参数并让 CLI `--no-restart` 真正透传；`server.py` / `manage.py` / 自更新统一由 `updater.read_version` 读取 `VERSION`（`utf-8-sig`、去硬编码兜底）；`_json_body` 增加大小上限与 JSON 对象校验并返回 400；`access_store.load_access_config` 加锁并兼容 BOM，`envfile.py` 兼容 BOM；`logcache` 路径加入 key 摘要防碰撞、Windows 保留名兜底、`LIKE` 通配符转义、并发独立 `.part` 文件；`scripts/build-release.py --stage-only` 保留暂存目录，打包与 `validate_package` 的必需模块清单补齐 `config_store.py / access_store.py / logcache.py / procutil.py / envfile.py`。
- 测试：修正恒真断言与依赖未入库真实配置的问题；新增 `utils.test.js`（格式化与安全存储）及若干配置 / 生命周期约定断言。

**验证**

- 前端单测 **181/181** 通过，`npm run build` 通过。
- Python 单测 **38/38** 通过（`tests/test_updater.py` 20 例 + `tests/test_logcache.py` 10 例 + `tests/test_config_store.py` 8 例）；`py_compile` 与 `git diff --check` 通过。
- **版本**：统一升至 `1.7.0`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## v1.7.1

多端口启动与 Launcher Hub 隔离：

- 默认 8090 不变，`--port` / `-p` / `--port=<端口>` 支持指定端口；`.runtime/pids.json` 以 `servers` 按端口记录各实例，顶层 `server` / `port` / `cwd` 仅代表默认 8090（兼容旧版与 Launcher Hub）。
- 自定义端口使用独立日志 `.runtime/server-<port>.log`；`stop` / `status` / 自更新停服与 PID 解析均按端口隔离，互不误杀；Launcher Hub 的 `start.cmd` / `stop.cmd` 显式传入 `launcher.json` 端口（默认 8090）。
- 同步 `README.md`、`LAUNCHER.md`，新增 `tests/test_manage_ports.py` 4 例。

**验证**

- Python 单测 **42/42**、前端单测 **181/181**、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- 双端口实测：8090（Launcher Hub 入口）与 8091（`--port 8091`）同时健康；Hub `stop.cmd` 仅关闭 8090，8091 持续正常；`status.cmd -Json` 为 `running`，`start.cmd` 幂等启动成功。
- **版本**：统一升至 `1.7.1`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## v1.7.2

GitHub 代理备选与 Markdown 更新说明：

- `updater.py` 请求 Release API、校验清单与更新包时，直连失败 / 超时自动尝试 GitHub 代理备选（默认 `ghproxy.net` / `gh-proxy.com` / `ghfast.top`；`LOG_VIEWER_GITHUB_PROXIES` 可覆盖或置空关闭），仅对 GitHub 域名生效，sha256 校验不变。
- 设置页更新说明改为安全 Markdown 渲染（新增 `utils/markdown.js` 与 `global.css` 的 `.upd-md` 样式），先转义再仅注入白名单标签，链接仅放行 http(s)；补齐 `--fs-md` 字体令牌。
- 同步 `README.md` / `FEATURES.md` / `SYSTEM.md` / `DESIGN.md`；新增 `tests/test_updater.py` 代理回退 3 例与 `frontend/tests/markdown.test.js` 4 例。

**验证**

- Python 单测 **45/45**、前端单测 **185/185**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- **版本**：统一升至 `1.7.2`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## v1.7.3

更新体验修复与自愈能力：

- Windows 下所有辅助进程（`tasklist` / `taskkill` / `netstat` / PowerShell / npm）加 `CREATE_NO_WINDOW`，更新过程不再反复弹 cmd 窗口。
- 后端下载进度写入 `.runtime/update-state.json`，前端 `SettingsUpdate.vue` 用 `el-progress` 展示进度与已下载/总大小；提示与二次确认改用 `el-alert` / `el-dialog`，复用 Element Plus 并保持语义 token 风格。
- `updater._spawn_self` 优先 `CREATE_BREAKAWAY_FROM_JOB`；`manage.start_server` 启动前调用 `updater.recover_interrupted`，更新进程意外中断且已替换文件时自动恢复备份。
- 同步文档；新增下载进度与中断自恢复单测。

**验证**

- Python 单测 **47/47**、前端单测 **185/185**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- **版本**：统一升至 `1.7.3`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## v1.7.4

更新状态反馈增强：

- 点击「更新到 vX」/「回滚到 vX」先弹 `el-dialog` 二次确认；确认后立即弹出不可误关的「正在更新 / 正在回滚」常驻进度弹窗，直到 `done` / `failed` / `rolled_back` 终态。
- 弹窗实时展示阶段进度条（提交 → 下载百分比 → 校验/解压/备份/停服/替换/启动/健康检查）、阶段文案、消息与日志尾部，顶部状态行同步显示更新状态；终态自动关闭弹窗并保留完成/失败提示与刷新入口。

**验证**

- 前端单测 **185/185**、Python 单测 **47/47**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- **版本**：统一升至 `1.7.4`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## v1.7.5

依赖升级后的构建保护：

- 自更新保留 `frontend/node_modules/`，但替换 `frontend/dist` 与 `frontend/package.json` / `frontend/package-lock.json`；`manage.py build_frontend` 检测到 `package-lock.json` 比 `node_modules/.package-lock.json` 新时自动执行 `npm ci`，避免手动重建前端时残留旧依赖。
- 同步文档；验证 Python **47/47**、前端 **185/185**、`npm run build`、`py_compile`、`git diff --check`。
- **版本**：统一升至 `1.7.5`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## v1.7.6

版本维护与自更新链路验证版本：

- 版本号统一升至 `1.7.6`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步；后端统一由 `updater.read_version` 读取）。
- 用于验证 v1.7.5 → v1.7.6 在线自更新：Markdown 更新说明、GitHub 代理备选、下载进度、常驻「正在更新」弹窗与启动自愈链路。
- 验证：Python **47/47**、前端 **185/185**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。

## v1.7.7

统一品牌图标与界面图标优化：

- 新增自定义品牌图标（`frontend/public/favicon.svg` / `favicon.ico`、`assets/log-viewer.ico` / `svg` / `png`），统一用于浏览器标签、Launcher Hub 清单与桌面快捷方式；发布包必需清单补齐图标资源。
- L1 导航与设置分区改用更贴切的 Element Plus 图标（`DataBoard / Tickets / TrendCharts`、`MagicStick / Box / Download`），按需引入不增包体；环境图标在设置页「服务」提供 12 个推荐 emoji 一键选择，示例与本地配置更新为 `💻 / 🔬 / 🧩 / 🚀`。
- 验证：前端 **187/187**、Python **47/47**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- **版本**：统一升至 `1.7.7`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## v1.7.8

配置导入修复与代理 / 渲染性能优化：

- 修复导入配置时的文件大小限制：去掉前端归档文件 2 MB 校验与后端 `POST /api/config/import` 的 1 MB 请求体上限，服务与服务数量较多的配置可正常导入；其他 JSON 接口仍保留 256 KB 上限。
- 代理与缓存改为流式：缓存命中（`_send_cached`）按 64 KB 分块输出，不再整文件读入内存；上游忽略 `Range` 返回全量 200 时用环形缓冲只保留尾部 `tail_bytes`，`X-Total-Size` / `X-Truncated` 语义不变。
- 修复大日志走 Worker 时的 `DataCloneError`：`LogViewer` 的 `lines` 改为 `shallowRef`，`logProcessClient` 发送前 `toRaw` 取原始数组，避免 Vue 响应式 Proxy 无法 `structuredClone`。
- 多实例探测：`discoverEnvLevels` 按「服务 × 主机」逐实例展开，进度与失败统计（`服务@主机`）与仪表盘实例数对齐，不再漏探 `hosts` 中的其它实例。
- 新增性能与交互优化方案原型 `docs/performance-prototype.html`。
- 验证：Python **47/47**、前端 **187/187**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- **版本**：统一升至 `1.7.8`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## v1.7.9

本地缓存重构、加载进度、搜索工具抽屉与侧栏折叠按钮优化：

- **磁盘缓存按文件单份存储**：归档文件只保留一份 `.cache`（key 改为 `host|app|file`），请求 `tail` 小于已缓存大小时从末尾截取返回；写入只升不降，比较与替换在同一把锁内完成，避免并发小请求覆盖大缓存；旧版按 tail 分份的 `.tail*` 缓存首次启动时一次性清空并写入布局标记 `v2`。
- **活跃文件永不缓存**：前端请求带 `active=1` 跳过缓存读写，代理响应统一加 `Cache-Control: no-store`；单文件上限峰值随「尾部下载」只升不降。
- **缓存状态与设置**：文件下拉标签改为 `50M/300M`（已缓存片段 / 文件总大小）与 `本地`（整份），底部显示「本地命中 N 个 · 共 X」；设置 → 行为新增「本地缓存」分组（占用、可改的总上限与过期天数、只读单文件上限、清空全部缓存二次确认）；新增 `POST /api/cache/clear` 与 `POST /api/cache/config`（后者仅白名单 IP）。
- **加载进度条**：日志 / MRO 拉取改为流式读取，显示百分比、已下载 / 总量与实时速度，并区分下载 / 解析 / 渲染阶段；未知总量显示不确定进度。
- **搜索工具抽屉**：抽屉 384px，四分区彩色圆点与统一输入框 / 按钮样式；底部吸底栏汇总并在右侧提供「清空全部」（清空过滤 / 高亮 / 查找 / 日期 / 文件选择 / 草稿，1.6 秒提示；保留隐藏 SQL、AND-OR、抽屉固定态与过滤历史）。
- **侧栏折叠按钮统一**：一级栏折叠按钮由底部移到头部右侧，与二级栏头部按钮同一行、同一高度（28×28，头部 62px）；收起 64px 时头部横排 logo 与按钮。
- **审查修复**：缓存配置接口补白名单校验；代理与缓存响应在客户端断开 / 响应头已发出后不再重复写错误体；`logcache.clear()` 释放字节不重复计数；MRO 日志透传进度回调；清空全部文件角标在列表未加载时不误判。
- 验证：前端 **201/201**、Python **53/53**、`npm run build`、`py_compile`、`git diff --check` 通过。
- **版本**：统一升至 `1.7.9`（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 已知限制

- 日志正文默认只在浏览器内存保留 60 秒、最多 12 份，刷新页面即丢失；**唯一落盘的是用户实际请求过的归档文件尾部片段**（`data/logcache`，`config/cache.json` 可关闭），活跃文件不缓存。
- `ETag` / `Last-Modified` 只记入缓存 meta，代理未转发上游这两个头，条件请求尚未启用。
- 上下文弹窗只读已加载的尾部数据，更早的行不联网补拉；按字节区间拉取列为后续方向。
- 整文件下载的 Range 分片 / 断点续传为预留设计，尚未实现。
- 日志正文无轮询；版本检查按启动 + 每 24 小时 + 切回标签页补查；统计页定时刷新已改为切走视图即停，在线心跳仍有自己的定时器。
- 代理 / 下载 / 更新接口保留历史设计取舍（更新接口不校验 IP 白名单，任何页面用户可在 UI 二次确认后触发；代理按传入 URL 直连）；若后续部署环境收紧，可评估增加上游白名单与鉴权。

## 后续方向

- 打通条件请求（`ETag` / 304）与缓存 meta，减少重复传输。
- 上下文按需按字节区间补拉，解除「只有尾部」的边界。
- 后端传输升级；正文是否允许持久化需先确认再评估。
- 继续收敛大日志下的过滤与渲染耗时。

## 相关文档

[系统架构](SYSTEM.md) · [功能清单](FEATURES.md) · [数据链路](DATA-FLOW.md) · [设计规范](DESIGN.md) · [访问统计](ACCESS.md)
