# 数据链路：从加载到展示

> 讲什么：一次日志加载经过哪些环节、每一层缓存什么、什么时候失效。系统分层见 [SYSTEM](SYSTEM.md)，功能见 [FEATURES](FEATURES.md)。

**一句话**：日志正文默认只在内存短存。远端尾包 → 浏览器内存（60 秒 LRU）→ Worker 分组 → 虚拟列表只渲染窗口内行；唯一落盘的是用户实际请求过的**归档文件尾部片段**（`data/logcache`，可关闭）。

## 全链路

```mermaid
flowchart TD
    A[选择环境 服务 级别 文件] --> B[LogViewer.loadLog<br/>取消旧请求 清空视图状态]
    B --> C{useLogs.fetchLog<br/>内存 LRU 命中}
    C -->|60秒内且非强制刷新| Z[复用 lines 引用<br/>fromCache=true]
    C -->|未命中| D[apiClient.requestRaw<br/>同键共享 独立取消 按尾部大小放大超时]
    D --> E[server.py 代理<br/>Basic Auth 加 Range 尾部<br/>流式转发；归档尾段可落盘]
    E --> F[掐掉首行残片 末尾取N行<br/>组装 data 写入内存 LRU]
    F --> Z
    Z --> G[回填行数 大小 截断 时间]
    G --> H[rebuildViewRows<br/>60ms防抖 序号丢弃过期结果]
    H --> I{行数达到2500}
    I -->|是| J[Worker setLines 一次<br/>分组 搜索索引 视觉行高缓存<br/>后续只发 query]
    I -->|否| K[主线程同步处理]
    J --> L[编译过滤 展平并插入折叠行<br/>viewRows 加 filteredRowCount]
    K --> L
    L --> M[buildRowLayout<br/>heights offsets totalHeight]
    M --> N[二分求窗口 前后缓冲15行<br/>translateY 撑起总高]
    N --> O[paintRow 只处理窗口内行<br/>hit hl find-hit 三层高亮 缓存HTML]
    O --> P[v-html 渲染可见行]
```

## 逐段说明

**1. 触发与竞态**：`loadLog()` 由首次进入、切换环境/服务/级别/文件、刷新按钮、设置改加载上限触发。它以 `loadSeq` 判定最新请求、用 `AbortController` 取消旧请求，先确保级别索引就绪，再 `resetViewData()` 清空 `lines`、`viewRows`、滚动位置与高亮缓存。

**2. 取数**：`useLogs.fetchLog(host, app, level, filename, { force, envKey, signal })`。

- 缓存键：`envKey|host|app|level|file|maxLines|tailMB`（MRO 直链为 `envKey|mro|url|label|...`）；`envKey` 必填，避免同名服务跨环境取错地址。
- 非 `force` 时命中内存 LRU 直接返回同一份 `lines` 引用，不发请求。
- 未命中时 `trackInflight` 让同键并发只发一次请求，`attachInflight` 让每个调用方独立脱离（全部脱离才中止底层请求）；超时按 `tailMB` 放大（每 MB 约 3 秒，至少 45 秒，最长 10 分钟）。
- 请求 `GET /api/proxy?url=&tail=`（MRO 直链额外带 `noauth=1`，不附加 LogIndex 凭据），`tailBytes` 来自设置的 `tailMB`（默认 10MB，不设上限）。

**3. 后端代理**：`server.py` 加 Basic Auth 与 `Range: bytes=-N`；上游支持 Range 时按 64KB 分块流式转发，并回传 `X-Total-Size`、`X-Truncated`；上游忽略 Range 返回全量 200 时用环形缓冲只保留尾部 `tail_bytes`。响应统一加 `Cache-Control: no-store`。目录探测超时 8 秒、带尾包 30/90 秒、整文件下载 300 秒。

代理层带一个**可选的磁盘缓存**（`logcache.py` + `config/cache.json`）：

- 只缓存**归档文件**（文件名匹配 `_YYYY-MM-DD_N.log`）的尾部请求，key 为 `host|app|file`，一个文件只存一份；
- 未命中时边转发边把数据块收集到内存，结束后写 `data/logcache/{host}/{app}/{file}.{key摘要}.cache`（摘要防止截断 / 字符替换后的 key 碰撞）；先写独立 `.part` 再原子替换，失败不影响本次响应；写入前比较已有缓存大小，只升不降（并发下比较与替换同锁完成）；
- 命中时按本次请求的 `tail` 从缓存末尾截取返回（不删减磁盘文件），响应头带缓存记录的总量与 `X-Cache: hit`；
- 单文件上限峰值记在 `maxFileMB`（随「尾部下载」只升不降）；按字节总量 LRU：超过 `maxGB` 时按 `last_access` 升序删除到 90% 水位；启动时按 `ttlDays` 清理一次过期条目；旧版按 tail 分份的 `.tail*` 缓存首次启动时一次性清空；
- 按 host/app 前缀查询会对 SQLite `LIKE` 通配符（`%` / `_`）做转义并声明 `ESCAPE`；
- **不缓存活跃文件**（前端带 `active=1`，持续增长必然过期），也不做预取或定时刷新——只由用户的实际请求触发。

前端通过 `GET /api/cache/status?host=&app=` 读取某服务下已缓存的文件与全局用量（同一服务 30 秒内去重），在文件下拉标记 `50M/300M`（已缓存片段 / 文件总大小）或 `本地`（整份），并在底部显示「本地命中 N 个 · 共 X」；该接口只读本地 SQLite，不触达上游。设置 → 行为「本地缓存」可修改总上限 / 过期天数（`POST /api/cache/config`，仅白名单 IP）或清空全部缓存（`POST /api/cache/clear`）。其余响应（目录、活跃文件、整文件下载）**不缓存**；只有带 hash 的 `/assets/` 强缓存 7 天，`index.html` 为 `no-cache`。

**4. 解析与写入内存**：用 `readTextWithProgress()` 从 `res.body` 流式读取并回调下载进度（百分比 / 速度，读完进入解析、渲染阶段）；`X-Truncated=true` 时丢掉第一行残片；不限制行数（`maxLines` 恒为 0，`takeLastLines()` 仅保留兼容路径，实际行数由 `tailMB` 决定）。组装 `{ lines, size, downloadedBytes, truncated, lineCapped, filename, maxLines, tailMB, fromCache }` 后写入内存 LRU（12 条 / 60 秒），再由 `releaseResponse()` 释放响应资源。响应头里的 `ETag` / `Last-Modified` 只记入缓存 meta，**当前未用于条件请求**（代理也未转发上游这两个头）。

**5. 生成视图行**：`rebuildViewRows()` 把 `lines` 与过滤词、折叠集合、换行、列宽交给 `processLogAsync()`。

- 少于 2500 行或 Worker 不可用 → 主线程同步处理。
- ≥2500 行 → `setLines` 仅在 `lines` 引用变化时发送一次，Worker 常驻分组条目、小写搜索索引与按 `(wordWrap, wrapCols)` 缓存的视觉行数；之后只发 `query`（条件 + 折叠/换行参数），连续查询合并、过期结果丢弃。
- 两端返回同构的 `{ viewRows, filteredRowCount }`；过滤按「排除条件恒 OR 丢弃；包含条件可按 AND（全部满足）/ OR（任一满足）切换」编译；折叠条只插入占位行并标记 `clipped`，正文不截断；单行日志用双倍折叠阈值，避免短出参被换行误判为超长条目。
- 过滤词、折叠、换行、字体变化走 60ms 防抖，`processSeq` 丢弃过期结果。

**6. 布局与渲染**：`buildRowLayout()` 由每行 `visualLines × 基准行高` 生成 `heights` / `offsets` / `totalHeight`；二分求可见窗口，前后各缓冲 15 行，用 `translateY(offsets[startIdx])` 定位，外层撑起总高。`renderedRows` 只遍历窗口内行：`paintRow()` 先经 `highlightLine()` 做转义、级别着色与过滤词 `hit`，再由 `applyTextHighlights()` 追加 `hl` 与 `find-hit`，HTML 按「行键 + 词表」缓存（上限 800 条，LRU 淘汰最久未用）；模板用 `v-html` 输出，命中样式必须写在 `global.css`。查找跳转直接用 `offsets[rowIndex]` 计算 `scrollTop`；上下文弹窗按原始 `row.idx` 从 `lines` 取窗口，与过滤结果解耦。

## 缓存分层

| 内容 | 位置 | 生命周期 |
| --- | --- | --- |
| 日志正文 `lines` | 内存 `logBodyCache`，LRU 12 条、TTL 60 秒 | 刷新页面即丢失，不跨标签 |
| 分组条目 / 搜索索引 / 视觉行数 | Worker 内存，`setLines` 时重建 | 换 `lines` 引用或 Worker 重建时失效 |
| `viewRows`、高亮 HTML `hlCache` | 主线程内存 | 条件变化或 `resetViewData()` 时重建 |
| 文件名与级别索引 | localStorage `log_viewer_file_index_v1` | 持久，按日软刷新，跨标签同步 |
| 过滤历史、设置、导航折叠、抽屉固定态 | localStorage | 持久 |
| 构建产物 `/assets/*` | 浏览器 HTTP 缓存 | 7 天 |
| 归档尾部片段 | 磁盘 `data/logcache` + SQLite `data/cache.db` | 按字节 LRU（默认 8 GB），`ttlDays` 过期清理 |

完整的本地存储键见 [SYSTEM.md](SYSTEM.md)。

## 失效与回源

- **直接用缓存**：60 秒内切回同一环境/服务/级别/文件且参数未变。
- **强制回源**（`force: true`）：刷新按钮、切换历史文件、日期筛选、设置改 `tailMB`；同时跳过 LRU 查表。
- **清空视图但保留缓存**：`resetViewData()` 在每次加载前执行；切服务不会删 LRU，因此 60 秒内切回来仍可能命中。
- **刷新页面**：内存缓存全部丢失，localStorage 的索引、历史、设置与抽屉固定态仍在。

## 已知边界

- 上下文弹窗只读内存里已加载的尾部数据，更早的行**不会联网补拉**；MRO 直链同样只拉尾部并复用日志渲染，不做目录探测 / 归档。
- 代理未转发 `ETag` / `Last-Modified`，条件请求尚未启用。
- 整文件下载是独立端点，不走上述正文缓存；断点续传 / Range 分片仍为预留设计。
- 日志正文无轮询，只在打开、切换、刷新时拉取；版本检查按 24 小时间隔复查，统计页与在线心跳有自己的定时器。

## 相关文档

[系统架构](SYSTEM.md) · [功能清单](FEATURES.md) · [设计规范](DESIGN.md) · [变更记录](CHANGELOG.md)
