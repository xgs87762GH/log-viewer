# 日志下载/加载进度条（已确认，实施中）

> 已确认（2026-12-31）：替换现有居中转圈为进度卡片；显示下载速度

## 1. 结论

可行，改动不大：**后端基本不动**（`/api/proxy` 已经带 `Content-Length`），主要改前端 3 处，预计 100–150 行（含样式与测试）。

## 2. 现状

- 拉取：`useLogs.js` → `fetchLogText()` 调 `/api/proxy?url=&tail=`，目前用 `await res.text()` 一次性等全部正文回来，期间只有「加载中…」转圈，看不到进度。
- 响应头：代理已返回 `Content-Length`（Range 响应和本地缓存命中都有）；总量另有 `X-Total-Size`、`X-Truncated`，缓存命中还有 `X-Cache: hit`。
- 页面：`LogViewer.vue` 里 `loading-panel` 居中显示转圈 + 「加载中…」。

## 3. 方案

### 3.1 下载阶段（有进度）

- `fetchLogText()` 把 `res.text()` 换成流式读取：`res.body.getReader()` 循环读 `Uint8Array`，用 `TextDecoder(stream: true)` 边读边拼文本，同时累加 `received`。
- 进度回调：新增参数 `onProgress({ received, total, phase })`，`total` 取 `Content-Length`；读不到长度时为 0 → 显示不确定进度（滚动条纹）。
- 解析、拆分行为、截断首行、缓存写入等逻辑保持原样（仍是读完再 `splitAllLines`）。
- 兼容：`res.body?.getReader` 不存在时退回 `res.text()`，现有测试 mock 不用全改。

### 3.2 解析与渲染阶段（分段文案）

大文件下载完后还要拆行、丢给 Worker 过滤，这段时间也占时间，进度条切成三段：

| 阶段 | 显示 |
|---|---|
| 下载中 | 进度条 + `下载中 45% · 4.5 MB / 10 MB · 3.2 MB/s`（已知总量）/ `已下载 4.5 MB · 3.2 MB/s`（未知总量） |
| 解析中 | 进度条走满，文案 `解析日志中…` |
| 渲染中 | `渲染中…`，Worker 返回后消失 |

下载速度：按最近约 1 秒窗口的字节增量计算（滑动窗口，避免瞬时抖动），每 ~200ms 刷新一次；下载结束后不再显示。

### 3.3 界面

- 把现在的 `loading-panel` 转圈替换成一张小卡片：一行状态文案 + 一条进度条（沿用 Element Plus `el-progress` 或自绘细条，跟随站点主题变量）。
- 位置仍在日志区中央（现有 `loading-panel` 位置），不遮挡已加载内容（加载时本来就清空旧内容）。
- 命中前端缓存（`readLogCache`）不显示进度，直接出内容。
- 本地磁盘缓存命中（`X-Cache: hit`）同样走流式，几毫秒就走完，无感。
- 高频更新做节流（约 100ms 或每帧一次），避免大文件每块都触发渲染。

## 4. 改动点

| 文件 | 改动 |
|---|---|
| `frontend/src/composables/useLogs.js` | `fetchLogText` 流式读取 + `onProgress` 回调 + 解析/渲染阶段状态；`fetchLog` 透传回调 |
| `frontend/src/components/viewer/LogViewer.vue` | `loading-panel` 改为进度卡片（百分比、已下载/总量、阶段文案），接入回调 |
| `frontend/src/utils/apiClient.js` | 不改（`requestRaw` 已返回原始 Response，超时用 AbortController，流式读取兼容） |
| `server.py` | 不改（`Content-Length` 已有；本地截取返回时同样带 `Content-Length`） |
| 测试 | `fetchLogText` 流式读取/无 body 回退/进度回调的用例；组件进度展示用例 |

## 5. 验收

1. 拉取 50MB 尾部时能看到百分比和 `已下载 / 总量` 递增；拉取完成后进入解析/渲染文案再出日志。
2. 未知总量（上游没给 `Content-Length`）时显示不确定进度条 + `已下载 X MB`，不出现 NaN/负值。
3. 取消/切换文件/切换实例时进度条立即消失，不残留旧进度。
4. 命中前端缓存不闪进度条；失败时正常显示错误面板。
5. 现有 187 个前端测试全部通过（旧 mock 走 `res.text()` 回退分支）。

## 6. 已确认

- 进度条位置：**日志区中央卡片**（替换现有转圈）。
- **显示下载速度**（如 `3.2 MB/s`）。
