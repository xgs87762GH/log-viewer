## MRO 直链在日志窗口内查看（新增）

- 环境的 `mro` 数组（`[{label, url}]`）以只读「MRO 直链」在设置页「服务」板块展示并计数；仪表盘、「日志聚合」二级导航（固定在最底部）与设置页中的条目点击后，直接在日志窗口内按尾部加载展示正文，复用渲染 / 过滤 / 高亮 / 查找 / 复制 / 上下文能力并隐藏普通文件列表，同时保留「新标签打开原地址」入口。
- 地址栏同步 `mro=<idx>`，刷新与分享可还原；`/api/proxy` 新增 `noauth=1` 参数，MRO 请求不附加 LogIndex Basic 凭据。

## 服务配置简化与更新检查节律

- 服务添加 / 编辑改用弹窗；移除服务级 `baseUrl` 与 `urlStyle`（含 `logsConfig.js`、`config_store.py` 校验与 `config/logs.json` 旧字段清理），日志 URL 统一使用顶层 `baseUrl` 的 `{baseUrl}/{host}/{app}/`。
- 版本检查改为启动即查 + 页面常驻每 24 小时复查 + 切回标签页按缓存补齐；有新版本时侧栏版本号旁显示「有更新 vX」高亮并可直达设置页「更新」板块。

## 配置管理与架构打磨

- 配置归档补齐 `logTheme` / `logColors` 往返（兼容旧归档），修复主题段丢失；导入服务配置后同步刷新 `useLogsConfigAdmin` 内存副本，避免随后保存覆盖刚导入的内容。
- `useLogs.loadConfig` / `reloadConfig` 失败时保留已有配置并记录错误；新增 `utils/storage.js`（localStorage / sessionStorage 容错封装）、`utils/clipboard.js` 与 `utils/format.js`（日志窗口、上下文弹窗、仪表盘、历史栏公共工具去重）；`hlCache` 改为有界 LRU；修复 `SettingsUpdate` 在 keep-alive 下首次挂载重复 `boot()`，`SettingsConfigTransfer` 激活时复查后端可用性；`Dashboard.probeEnv / copyUrls` 捕获异步前的环境标识；清理死代码。
- 后端健壮性：`updater` 残留失效锁自动清理、CLI `--no-restart` 透传至更新子进程；`server.py` / `manage.py` / 自更新统一由 `updater.read_version` 读取 `VERSION`（`utf-8-sig`，无硬编码兜底）；`_json_body` 增加大小上限与 JSON 对象校验并返回 400；`access_store.load_access_config` 加锁并兼容 BOM、`envfile.py` 兼容 BOM；`logcache` 路径加入 key 摘要防碰撞、Windows 保留名兜底、`LIKE` 通配符转义与并发独立 `.part` 文件；`scripts/build-release.py --stage-only` 保留暂存目录并补齐打包与 `validate_package` 必需模块清单；CI 增加 tag 与 VERSION 一致性校验。
- 文档全面同步：修正磁盘缓存与「正文不落盘」表述、更新检查节律、测试数量、模块与存储键清单、地址栏参数、CHANGELOG 章节顺序与重复记录，并补充 `config/logs.json.example` 的 `mro` 示例。

## 验证

- 前端单测 **181/181** 通过（新增 `utils.test.js` 等），`npm run build` 通过。
- Python 单测 **38/38** 通过（`tests/test_updater.py` 20 例 + `tests/test_logcache.py` 10 例 + `tests/test_config_store.py` 8 例）。
- 接口与浏览器冒烟覆盖：环境 / 服务 CRUD、MRO 日志窗口内查看、配置热重载、非法输入校验、非白名单 IP 拒绝、备份生成与 8090 健康检查（`/api/health` 返回 `1.7.0`）。
- 版本号统一升至 **1.7.0**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 发布包

- `log-viewer-v1.7.0.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
