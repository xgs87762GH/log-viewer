## 配置导入修复与代理 / 渲染性能优化

- **配置导入不再限制大小**：去掉前端归档文件 2 MB 校验与后端 `POST /api/config/import` 的 1 MB 请求体上限，环境 / 服务数量较多、体积较大的配置可正常导入；其他 JSON 接口仍保留 256 KB 上限。
- **代理与缓存流式化**：缓存命中改为按 64 KB 分块输出，不再把整份归档读入内存；上游忽略 `Range` 返回全量 200 时用环形缓冲只保留尾部 `tail_bytes`，`X-Total-Size` / `X-Truncated` 响应语义不变。
- **修复大日志 Worker 报错**：`LogViewer` 的 `lines` 改为 `shallowRef`，`logProcessClient` 发送前用 `toRaw` 取回原始数组，避免 Vue 响应式 Proxy 触发 `DataCloneError`。
- **多实例探测补齐**：`discoverEnvLevels` 按「服务 × 主机」逐实例展开，进度与失败统计（`服务@主机`）与仪表盘实例数对齐，不再漏探 `hosts` 中的其它实例。
- **原型文档**：新增 `docs/performance-prototype.html`（性能与交互优化方案原型）。

## 验证

- 前端单测 **187/187**、Python 单测 **47/47**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- 版本号统一升至 **1.7.8**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 发布包

- `log-viewer-v1.7.8.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
