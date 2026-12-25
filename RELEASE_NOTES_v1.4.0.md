## 日志主题

- 日志阅读区（行、级别、SQL、HTTP 状态、折叠条、查找命中）改用 14 个独立 token（`--log-bg` / `--log-fg` / `--log-muted` / `--log-num` / `--log-info` / `--log-warn` / `--log-err` / `--log-dbg` / `--log-trc` / `--log-sql-*` / `--log-res` / `--log-hl`），与站点色板彻底解耦，改站点主题不再连带日志区配色。
- 新增 6 套日志预设：**跟随站点**（默认，随站点明暗联动；暖色站点用暖色控制台底）/ **控制台** / **纸张** / **森林** / **高对比** / **琥珀**。
- 支持在任一预设上逐色修改 14 个颜色，自动转为「自定义」并记录来源预设；带**实时预览**（复用真实日志行样式 + 草稿的日志字体 / 字号 / 行高），保存前不影响全站。
- 兼容旧配置：缺少 `logTheme` / `logColors` 按「跟随站点」处理，升级后观感不变；预设键在加载与保存时以代码最新色板为准。

## 设置页（顶部 Tab + 二级分段）

- 设置页从长滚动改为**顶部横向 Tab**：外观 / 字体 / 行为 / 配置，一次只显示当前板块；`role=tablist/tab/tabpanel`、`aria-selected`、roving `tabindex`，支持 `←` / `→` 回绕与 `Home` / `End`。
- 「外观」内用二级分段切换**站点主题 / 日志主题**：站点写 `theme` / `colors`，日志写 `logTheme` / `logColors`，互不覆盖。
- 草稿语义不变：页面内修改、点「保存设置」才写入 `log_viewer_settings` 并即时生效；离开丢弃，配置板块仍独立流程。
- 配置导入导出摘要显示「站点 X · 日志 Y」。

## 验证

- 前端单测 **163/163**（新增 `logThemes.test.js`；`settingsOptions.test.js` 增布局断言）；`npm run build` 通过；`py_compile` 与 `git diff --check` 通过。
- 真实浏览器核对 **59/59**：分段切换、预设与取色器改色、站点 / 日志互不影响、键盘导航、保存与刷新恢复、放弃 / 恢复默认、900px 窄屏无溢出。
- 版本号统一升至 **1.4.0**（`VERSION`、前端包与锁文件、`version.js`、`index.html`、`server.py` / `manage.py` 兜底值）。

## 发布包

- `log-viewer-v1.4.0.zip`：仓库源码 + 已构建的 `frontend/dist`（不含 `node_modules`、`.git`、`data`、`backup`、真实配置与 `.env`）。解压后按 README 复制 `config/*.example` 为真实配置即可 `python manage.py start`。
