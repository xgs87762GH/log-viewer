## 环境与服务管理（新增）

- 设置页新增「服务」板块（`SettingsServices.vue`）：可视化新增 / 编辑 / 删除 **环境** 与 **环境下的服务**，直接保存到 `config/logs.json`，无需手工编辑 JSON。
- 环境：支持环境标识（校验唯一性与合法字符）、展示名称、图标；编辑时可改名并保留 `mro` 等扩展字段；至少保留一个环境。
- 服务：支持展示名称、应用标识（`app`，允许 `cloud-base/auth` 路径形式）、主机（`host`）、额外主机（多实例 `hosts`，自动去重且主主机置前）、日志级别（`INFO/WARN/ERROR/DEBUG/TRACE`）、服务地址覆盖（`baseUrl`）、URL 路径风格（`host-app` / `app`）及高级日志文件命名规则（`logFile.active/archive`）。编辑保留未在表单暴露的扩展字段。
- 写入复用 `/api/config/import`（统计白名单 IP 权限、1MB 上限、结构校验、`backup/` 自动备份、原子替换）；保存成功后热重载前端配置并校正导航选择，无需刷新页面。
- 任一环境或服务变更在后端均有明确中文校验错误提示，写入前备份保留历史版本。

## 配置管理与架构改造

- 新增后端 `config_store.py`（`ConfigStore` 存储/仓库模式）：集中负责配置读取、结构校验、备份（同秒写入自动追加序号避免覆盖）、原子写入与导入；`ConfigStore(root)` 注入根目录便于临时目录单测；`server.py` 只保留 HTTP 鉴权与响应适配。
- 增强 `logs.json` 结构校验：环境标识、`services` 数组、服务 `host/app` 非空、`hosts` / `levels` 类型、`urlStyle` 枚举、`logFile`、环境 `mro` 等，错误消息可直接展示。
- 收紧静态配置读取：仅允许读取 `config/` 下平铺文件，拒绝 `access.json` 与路径分隔符 / `..`。
- 前端新增纯领域模块 `utils/logsConfig.js`：草稿构造、校验与不可变增删改，保留未知扩展字段；新增 `utils/configError.js` 统一后端配置错误文案、共享 `CONFIG_BACKEND_TIMEOUT_MS` 时序常量。
- 新增编排层 `composables/useLogsConfigAdmin.js`；`useLogs.reloadConfig()` 强制 `no-store` 重取并清空内存级别缓存；`useNavigation.reload()` 增加配置选择校正（环境 / 服务 / 主机被删除或重排时自动回退）；配置导入含 `logs` 时同样触发热重载。
- 构建发布脚本增加 `verify_dist_assets`：校验 `frontend/dist/index.html` 引用的 `/assets/*` 均存在，避免发布后出现资源 404。

## 资源加载报错排查

- 确认此前预览端口 18090 的资源报错来自临时预览服务被关闭后旧页面懒加载；当前正式 8090 服务引用的 `index` / `LogViewer` 等 CSS、JS 全部返回 200，`frontend/dist` 与发布包资源引用一致；已清理残留临时预览。
- 构建流程增加资源引用完整性校验，后续发布前即可阻断缺失资源。

## 验证

- 前端单测 **176/176** 通过（新增 `logsConfig.test.js` 9 例），`npm run build` 通过。
- Python 单测 **38/38** 通过（`tests/test_updater.py` 20 例 + `tests/test_logcache.py` 10 例 + `tests/test_config_store.py` 8 例）。
- 接口与浏览器冒烟覆盖：新增环境、添加服务、编辑环境 / 服务、删除服务 / 环境、写入 `config/logs.json` 后热重载生效、非法输入校验、非白名单 IP 拒绝、备份生成与恢复思路；详见发布验证记录。
- 版本号统一升至 **1.6.0**（`VERSION`、前端包与锁文件、`version.js`、`index.html`、`server.py` / `manage.py` 兜底值）。

## 发布包

- `log-viewer-v1.6.0.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
