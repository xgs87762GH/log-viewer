## 统一品牌图标与界面图标优化

- **品牌图标**：新增深色圆角底 + 三色日志行 + 蓝色放大镜的 Log Viewer 图标，`frontend/public/favicon.svg`、`favicon.ico` 与 `assets/log-viewer.ico` / `log-viewer.svg` / `log-viewer.png`；浏览器标签、Launcher Hub 清单（`launcher-hub.import.json`）与桌面快捷方式（`manage.py` 的 `IconLocation`）统一使用，不再显示默认 `.bat` / `shell32.dll,41` 图标。发布包必需清单同步补齐图标资源。
- **界面图标**：仍只用 `@element-plus/icons-vue`，无新依赖。一级导航 `DataBoard / Tickets / TrendCharts / Setting`；设置分区 `MagicStick / EditPen / Operation / Connection / Box / Download`；设置页按需引入这 6 个图标，避免整包引入造成体积膨胀。
- **环境图标**：设置页「服务」的环境表单新增 12 个统一风格推荐 emoji 一键选择器（`ENV_ICON_OPTIONS`），仍支持手填；示例与本地配置调整为 `DEV 💻 / TEST 🔬 / PRE 🧩 / PROD 🚀`。

## 验证

- 前端单测 **187/187**、Python 单测 **47/47**、`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- 版本号统一升至 **1.7.7**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 发布包

- `log-viewer-v1.7.7.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
