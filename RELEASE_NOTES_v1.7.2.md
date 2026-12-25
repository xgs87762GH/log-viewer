## GitHub 代理备选与 Markdown 更新说明

- **代理备选**：`updater.py` 请求 GitHub Release API、校验清单 `release.json` 与更新包 zip 时，直连失败 / 超时会依次尝试 GitHub 代理备选（默认 `ghproxy.net` / `gh-proxy.com` / `ghfast.top`），避免偶发网络问题导致「更新包校验信息不可用：网络不可达：timed out」。代理列表可用环境变量 `LOG_VIEWER_GITHUB_PROXIES`（逗号分隔）覆盖，置空字符串可关闭；仅对 GitHub 域名生成候选地址，sha256 校验与下载上限规则不变。
- **Markdown 更新说明**：设置页「更新」板块把 GitHub Release 正文按 Markdown 渲染（标题、有序/无序列表、粗体、斜体、删除线、行内代码、代码块、引用、分隔线、http(s) 链接）；先 HTML 转义再仅注入白名单标签，链接仅放行 http(s)，样式统一在 `global.css` 使用语义 token，不新增第三方依赖。
- 顺带补齐 `global.css` 缺失的 `--fs-md: 14px` 字体令牌（多处设置分区标题原本引用未定义变量）。

## 验证

- Python 单测 **45/45** 通过（新增 `GithubProxyFallbackTest` 3 例：候选地址生成、JSON 请求代理回退、更新包下载代理回退）。
- 前端单测 **185/185** 通过（新增 `markdown.test.js` 4 例：XSS 防护、标题列表与行内格式、代码块与链接、空输入兜底）。
- `npm run build`、`py_compile`、`git diff --check` 与文档相对链接校验通过。
- 版本号统一升至 **1.7.2**（`VERSION` 为唯一版本源，前端包与锁文件、`version.js`、`index.html` 同步）。

## 发布包

- `log-viewer-v1.7.2.zip`：源码 + 预构建 `frontend/dist` + 根 `release.json`（不含 `node_modules`、`.git`、`data`、`backup`、`.runtime`、真实配置与 `.env`）。
- `release/release.json` 提供 sha256 校验清单，供自更新检查与下载校验使用。
