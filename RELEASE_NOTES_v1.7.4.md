## 更新状态反馈增强

- 点击「更新到 vX」/「回滚到 vX」仍先弹 `el-dialog` 二次确认；确认后**立即弹出常驻「正在更新 / 正在回滚」进度弹窗**（不可误关），从提交请求开始一直显示到 `done` / `failed` / `rolled_back` 终态。
- 弹窗内实时展示阶段进度条（提交 5% → 下载百分比 → 校验/解压/备份/停服/替换/启动/健康检查）、阶段文案、进度消息与更新日志尾部，并提示「服务会短暂重启，请勿关闭页面」；顶部状态行同步显示「正在启动更新… / 更新中…」。
- 终态自动关闭弹窗，保留更新完成/失败提示与刷新页面入口。

## 验证

- 前端单测 **185/185** 通过，Python 单测 **47/47** 通过，`npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- 版本号统一升至 **1.7.4**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 发布包

- `log-viewer-v1.7.4.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
