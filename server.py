#!/usr/bin/env python3
"""Log Viewer - Backend: config + proxy + access stats (SQLite)."""
import http.server
import json
import re
import urllib.request
import urllib.parse
import urllib.error
import os
import argparse
import base64
import threading
import time
import socketserver
from collections import deque
import access_store
import config_store
import logcache
import updater
from envfile import load_env

HERE = os.path.dirname(os.path.abspath(__file__))
load_env(os.path.join(HERE, '.env'))

# 凭据：进程环境 / .env，其次 CLI --user/--password；无内置默认账号
DEFAULT_USER = (
    os.environ.get('LOG_VIEWER_USER')
    or os.environ.get('LOGINDEX_USER')
    or ''
)
DEFAULT_PASS = (
    os.environ.get('LOG_VIEWER_PASS')
    or os.environ.get('LOGINDEX_PASS')
    or ''
)
CONFIG_DIR = os.path.join(HERE, 'config')
DIST_DIR = os.path.join(HERE, 'frontend', 'dist')
_PROXY_CHUNK = 64 * 1024
# 整文件下载与目录探测共用 opener，但探测的 8s 超时不适用于大文件
DOWNLOAD_TIMEOUT_SEC = 300
# 只缓存归档（写完不再变）；活跃文件持续增长，缓存必然过期
_ARCHIVE_LOG_NAME = re.compile(r'_\d{4}-\d{2}-\d{2}_\d+\.log$', re.I)


def _parse_log_url(url):
    """从上游 URL 解析 (host, app, filename)；非日志文件返回 None。"""
    try:
        path = urllib.parse.urlparse(url).path
    except Exception:
        return None
    segs = [s for s in path.split('/') if s]
    if len(segs) < 3:
        return None
    filename = segs[-1]
    if not filename.lower().endswith('.log'):
        return None
    return segs[-3], segs[-2], filename


def read_version():
    """与 updater / manage 共用同一实现（utf-8-sig 兼容 BOM，缺失时回落 0.0.0）。"""
    return updater.read_version(HERE)


APP_VERSION = read_version()
SERVER_PORT = 8090
STARTED_AT = time.time()

# LogIndex 为内网地址：必须直连，不能走系统/环境 HTTP 代理。
# urllib.urlopen 会缓存首开时的 ProxyHandler；用户关掉本地代理后仍可能
# 打向 127.0.0.1:xxxx → WinError 10061 → 前端看到 HTTP 502。
_LOGINDEX_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class BadRequestBody(ValueError):
    """请求体缺失/过大/不是合法 JSON 对象。"""


MAX_JSON_BODY = 256 * 1024


def _json_body(handler, max_bytes=MAX_JSON_BODY):
    """读取并校验 JSON 对象请求体；不合法时抛 BadRequestBody 由调用方返回 400。

    max_bytes 为 None 表示不限制请求体大小（配置导入使用）。
    """
    try:
        length = int(handler.headers.get('Content-Length') or 0)
    except (TypeError, ValueError) as e:
        raise BadRequestBody('无效的 Content-Length') from e
    if length < 0:
        raise BadRequestBody('无效的 Content-Length')
    if length == 0:
        return {}
    if max_bytes is not None and length > max_bytes:
        raise BadRequestBody('请求体过大')
    raw = handler.rfile.read(length)
    try:
        data = json.loads(raw.decode('utf-8-sig') or '{}')
    except Exception as e:
        raise BadRequestBody('请求体不是合法 JSON') from e
    if not isinstance(data, dict):
        raise BadRequestBody('请求体必须是 JSON 对象')
    return data


def _client_ip(handler):
    # 经 Vite/反向代理时优先 X-Forwarded-For
    xff = handler.headers.get('X-Forwarded-For') or handler.headers.get('X-Real-IP')
    if xff:
        ip = xff.split(',')[0].strip()
        if ip.startswith('::ffff:'):
            ip = ip[7:]
        return ip
    ip = handler.client_address[0] if handler.client_address else ''
    if ip.startswith('::ffff:'):
        ip = ip[7:]
    return ip


DOWNLOAD_NAME_MAX = 120
DOWNLOAD_NAME_ILLEGAL = '\\/:*?"<>|\r\n'


def _safe_download_name(raw, url):
    """附件名兜底清洗：非法字符集与长度上限同前端 utils/downloadName.js。

    三段命名、空格折叠等展示规范由前端生成；这里只保证响应头安全。
    """
    name = raw or os.path.basename(urllib.parse.urlparse(url).path) or ''
    name = str(name).replace('\\', '/').split('/')[-1]
    name = ''.join(
        '_' if (not ch.isprintable() or ch in DOWNLOAD_NAME_ILLEGAL) else ch
        for ch in name
    )
    return name[:DOWNLOAD_NAME_MAX] or 'log.txt'


# ── 配置导入 / 导出（仅白名单 IP）───────────────────────────
# 服务端配置导入不限制大小（配置体量随环境/服务数量增长，白名单 IP 才可写）
CONFIG_STORE = config_store.ConfigStore(HERE)


class Handler(http.server.SimpleHTTPRequestHandler):
    """单进程：API/config + 静态前端（frontend/dist）。无需 Nginx。"""

    def __init__(self, *args, **kwargs):
        # 有 dist 就托管构建产物；否则仍可只调 API（开发时由 Vite 提供页面）
        root = DIST_DIR if os.path.isdir(DIST_DIR) else HERE
        super().__init__(*args, directory=root, **kwargs)

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        # 构建产物带 hash，可强缓存，减轻二次打开变慢
        path = urllib.parse.urlparse(self.path).path
        if path.startswith('/assets/'):
            self.send_header('Cache-Control', 'public, max-age=604800, immutable')
        elif path.endswith('.html') or path in ('/', ''):
            # 入口 HTML 必须每次校验：否则升级后浏览器仍加载旧 bundle，
            # 表现为「新功能不生效」（例如刷新后不置底）
            self.send_header('Cache-Control', 'no-cache, must-revalidate')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path.startswith('/config/'):
            self.serve_config(parsed.path)
            return

        if parsed.path == '/api/proxy':
            self.handle_proxy(parsed.query)
            return

        # 必须早于下方 SPA fallback，否则会被改写成 index.html（200 HTML）
        if parsed.path == '/api/download':
            self.handle_download(parsed.query)
            return

        if parsed.path == '/api/config/export':
            self.handle_config_export()
            return

        if parsed.path == '/api/access/online':
            self.handle_access_online()
            return

        if parsed.path == '/api/access/recent':
            self.handle_access_recent(parsed.query)
            return

        if parsed.path == '/api/access/summary':
            self.handle_access_summary()
            return

        if parsed.path == '/api/access/me':
            self.handle_access_me()
            return

        if parsed.path == '/api/cache/status':
            self.handle_cache_status(parsed.query)
            return

        if parsed.path == '/api/health':
            self.handle_health()
            return

        if parsed.path == '/api/update/check':
            self.handle_update_check(parsed.query)
            return

        if parsed.path == '/api/update/status':
            self.handle_update_status()
            return

        # SPA：根路径与未知前端路由回落到 index.html
        if parsed.path in ('/', ''):
            self.path = '/index.html'
            return super().do_GET()

        if os.path.isdir(DIST_DIR):
            rel = parsed.path.lstrip('/').replace('/', os.sep)
            candidate = os.path.join(DIST_DIR, rel)
            if not os.path.isfile(candidate) and not parsed.path.startswith('/assets/'):
                self.path = '/index.html'
                return super().do_GET()

        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        cfg = access_store.load_access_config()
        if not cfg.get('enabled', True) and parsed.path.startswith('/api/access/'):
            self.json_err(503, 'Access tracking disabled')
            return

        if parsed.path == '/api/config/import':
            self.handle_config_import()
            return

        if parsed.path == '/api/access/hello':
            self.handle_access_hello()
            return
        if parsed.path == '/api/access/ping':
            self.handle_access_ping()
            return
        if parsed.path == '/api/access/event':
            self.handle_access_event()
            return

        if parsed.path == '/api/cache/clear':
            self.handle_cache_clear()
            return
        if parsed.path == '/api/cache/config':
            self.handle_cache_config()
            return

        if parsed.path == '/api/update/apply':
            self.handle_update_apply()
            return
        if parsed.path == '/api/update/rollback':
            self.handle_update_rollback()
            return

        self.json_err(404, 'Not found')

    def serve_config(self, path):
        filename = path.replace('/config/', '', 1)
        # 只允许读取 config 目录下的平铺文件；access.json 含 IP 白名单，明确拒绝
        if not filename or '/' in filename or '\\' in filename or '..' in filename \
                or filename == 'access.json' or filename.endswith('/access.json'):
            self.json_err(403 if 'access.json' in filename else 404, 'Forbidden' if 'access.json' in filename else 'Config not found')
            return
        filepath = os.path.join(CONFIG_DIR, filename)
        if not os.path.isfile(filepath):
            self.send_error(404, 'Config not found')
            return
        try:
            with open(filepath, 'rb') as f:
                data = f.read()
            self.send_response(200)
            ct = 'application/json' if filename.endswith('.json') else 'text/plain'
            self.send_header('Content-Type', ct + '; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            self.send_error(500, str(e))

    def handle_config_export(self):
        """导出服务 / 访问配置；含内网地址与白名单，仅统计白名单 IP 可读取。"""
        if self._require_stats_ip() is None:
            return
        self.json_ok(CONFIG_STORE.export_config())

    def handle_config_import(self):
        """导入配置：限白名单 IP、不限大小、校验结构、备份后原子写入固定文件。"""
        if self._require_stats_ip() is None:
            return
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except (TypeError, ValueError):
            self.json_err(400, '无效的 Content-Length')
            return
        if length <= 0:
            self.json_err(400, '配置内容为空')
            return
        body = self._read_body(None)
        if body is None:
            return
        try:
            result = CONFIG_STORE.import_payload(
                body, access_store.load_access_config())
        except config_store.ConfigError as e:
            self.json_err(400, str(e))
            return
        except Exception as e:
            self.json_err(500, '写入配置失败: {}'.format(e))
            return
        if 'access.json' in result.get('written', []):
            access_store.invalidate_config_cache()
        self.json_ok(result)

    def handle_cache_status(self, query):
        """返回某服务下已缓存的文件与全局用量，供前端在文件列表标记缓存状态。"""
        params = urllib.parse.parse_qs(query)
        host = (params.get('host', [''])[0] or '').strip()
        app = (params.get('app', [''])[0] or '').strip()
        try:
            entries = logcache.cache.list_entries(host, app)
        except Exception:
            entries = []
        self.json_ok({
            'enabled': logcache.cache.enabled,
            'files': entries,
            'stats': logcache.cache.stats(),
        })

    def handle_cache_clear(self):
        """清空本机全部日志缓存；只影响缓存，不动配置与访问统计。"""
        try:
            result = logcache.cache.clear()
        except Exception as e:
            self.json_err(500, '清空缓存失败: {}'.format(e))
            return
        print('  Cache: cleared {} entries, freed {:.2f} MB'.format(
            result.get('removed', 0), result.get('bytes', 0) / float(1024 ** 2)))
        self.json_ok(result)

    def handle_cache_config(self):
        """修改缓存总上限 / 过期天数；仅统计白名单 IP 可改，数值夹紧后写回 cache.json。"""
        if self._require_stats_ip() is None:
            return
        body = self._read_body()
        if body is None:
            return
        if not isinstance(body, dict):
            self.json_err(400, '请求体需为 JSON 对象')
            return
        patch = {}
        for key in ('maxGB', 'ttlDays'):
            if key in body and body[key] is not None and body[key] != '':
                try:
                    patch[key] = float(body[key])
                except (TypeError, ValueError):
                    self.json_err(400, '{} 需为数字'.format(key))
                    return
        if not patch:
            self.json_err(400, '缺少可修改的字段（maxGB / ttlDays）')
            return
        try:
            logcache.cache.apply_config(patch)
        except Exception as e:
            self.json_err(500, '保存缓存配置失败: {}'.format(e))
            return
        cfg = logcache.cache.config
        print('  Cache: config updated maxGB={} ttlDays={} maxFileMB={}'.format(
            cfg.get('maxGB'), cfg.get('ttlDays'), cfg.get('maxFileMB')))
        self.json_ok({'stats': logcache.cache.stats()})

    # ── health / self-update ──────────────────────────────

    def handle_health(self):
        self.json_ok({
            'status': 'ok',
            'version': APP_VERSION,
            'pid': os.getpid(),
            'uptime': round(time.time() - STARTED_AT, 1),
        })

    def handle_update_check(self, query):
        params = urllib.parse.parse_qs(query)
        force = (params.get('force', ['0'])[0] or '').lower() in ('1', 'true', 'yes')
        try:
            payload = updater.check_update(force=force, root=HERE)
        except Exception as e:
            payload = {
                'ok': False, 'current': APP_VERSION, 'latest': '', 'available': False,
                'canUpdate': False, 'reason': '检查更新失败：{}'.format(e),
                'checkedAt': int(time.time() * 1000),
            }
        self.json_ok(payload)

    def handle_update_status(self):
        self.json_ok(updater.get_status(root=HERE))

    def handle_update_apply(self):
        # 自更新不校验 IP 白名单：任何使用页面的用户都可以触发
        try:
            updater.trigger_latest_update(root=HERE, port=SERVER_PORT, server_pid=os.getpid())
        except updater.UpdateError as e:
            msg = str(e)
            self.json_err(409 if '进行中' in msg else 400, msg)
            return
        except Exception as e:
            self.json_err(500, '启动更新失败：{}'.format(e))
            return
        self.json_ok({'ok': True, 'state': updater.get_status(root=HERE)}, status=202)

    def handle_update_rollback(self):
        try:
            updater.trigger_rollback(root=HERE, port=SERVER_PORT, server_pid=os.getpid())
        except updater.UpdateError as e:
            msg = str(e)
            self.json_err(409 if '进行中' in msg else 400, msg)
            return
        except Exception as e:
            self.json_err(500, '启动回滚失败：{}'.format(e))
            return
        self.json_ok({'ok': True, 'state': updater.get_status(root=HERE)}, status=202)

    def _send_cached(self, hit, tail_bytes=None):
        """命中缓存时按原语义分块流式返回；tail_bytes 指定时只发最后 N 字节。

        读取失败返回 False，让调用方回源；客户端中途断开时静默结束。
        """
        try:
            f = open(hit['path'], 'rb')
            size = os.path.getsize(hit['path'])
        except OSError:
            return False
        headers_sent = False
        try:
            # 只存一份：缓存比本次请求的尾部更大时，从末尾截取本次需要的字节数
            plan = logcache.slice_plan(size, hit.get('total_size') or 0, tail_bytes)
            self.send_response(200)
            self.send_header('Content-Type', hit['content_type'] or 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Access-Control-Expose-Headers', 'X-Total-Size, X-Truncated, X-Cache')
            self.send_header('Content-Length', str(plan['length']))
            self.send_header('X-Total-Size', str(plan['total']))
            if plan['truncated']:
                self.send_header('X-Truncated', 'true')
            self.send_header('X-Cache', 'hit')
            self.end_headers()
            headers_sent = True
            if plan['offset']:
                f.seek(plan['offset'])
            remaining = plan['length']
            while remaining > 0:
                chunk = f.read(min(_PROXY_CHUNK, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)
            return True
        except (BrokenPipeError, ConnectionResetError):
            return True
        except OSError:
            # 读取失败：响应头未发出才回源，已发出则只能断开
            return headers_sent
        finally:
            f.close()

    def handle_proxy(self, query):
        """单次转发一次日志请求。

        ⚠️ 不得在此加重试、定时预取或后台轮询：上游是内网日志服务，
        高频请求会把它打挂；一次请求失败就直接返回错误，由前端提示用户重试。
        唯一的本地优化是「用户自己请求过的归档尾段」落盘，二次查看不再回源。
        """
        params = urllib.parse.parse_qs(query)
        url = params.get('url', [None])[0]
        if not url:
            self.json_err(400, 'Missing url parameter')
            return

        user = params.get('user', [DEFAULT_USER])[0]
        passwd = params.get('pass', [DEFAULT_PASS])[0]
        noauth = params.get('noauth', ['0'])[0] in ('1', 'true', 'yes')
        # 活跃文件（持续写入）由前端标记 active=1：跳过缓存，始终回源
        skip_cache = params.get('active', ['0'])[0] in ('1', 'true', 'yes')
        tail = params.get('tail', [None])[0]
        tail_bytes = int(tail) if tail and tail.isdigit() else None

        # 单文件上限跟随「尾部下载」只升不降：tail 变大时抬高峰值
        if tail_bytes and logcache.cache.enabled:
            try:
                logcache.cache.note_tail(tail_bytes)
            except Exception:
                pass

        # 只缓存归档文件；活跃文件持续增长，缓存必然过期（active=1 时强制回源）
        cache_key = None
        if tail_bytes and logcache.cache.enabled and not skip_cache:
            parsed = _parse_log_url(url)
            if parsed and _ARCHIVE_LOG_NAME.search(parsed[2]):
                cache_key = logcache.cache.key(parsed[0], parsed[1], parsed[2])
                hit = logcache.cache.lookup(cache_key)
                # 只存一份：缓存够本次 tail 就从本地截取；不够（C < T）回源并在成功后覆盖
                if hit and hit['size'] >= tail_bytes and self._send_cached(hit, tail_bytes):
                    return

        headers_sent = False
        try:
            req = urllib.request.Request(url)
            if user and not noauth:
                cred = base64.b64encode('{}:{}'.format(user, passwd).encode()).decode()
                req.add_header('Authorization', 'Basic {}'.format(cred))

            if tail_bytes:
                req.add_header('Range', 'bytes=-{}'.format(tail_bytes))

            # 目录探测不要拖 30s：否则单线程时代会卡死整站；多线程下也浪费连接
            if tail_bytes:
                timeout = 90 if tail_bytes > 5 * 1024 * 1024 else 30
            else:
                timeout = 8
            with _LOGINDEX_OPENER.open(req, timeout=timeout) as resp:
                ct = resp.headers.get('Content-Type', 'text/plain; charset=utf-8')
                content_range = resp.headers.get('Content-Range', '')

                total_size = None
                truncated = False
                if content_range:
                    parts = content_range.split('/')
                    if len(parts) == 2 and parts[1].strip().isdigit():
                        total_size = int(parts[1].strip())

                # 非 Range 尾截断：上游忽略 Range 返回全量 200 时，只保留尾部 tail_bytes。
                # 用环形缓冲流式读入，避免把整个文件读进内存后再裁剪。
                if not content_range and tail_bytes:
                    cl_hdr = resp.headers.get('Content-Length')
                    upstream_len = int(cl_hdr) if cl_hdr and str(cl_hdr).isdigit() else None
                    buf = deque()
                    buf_len = 0
                    total_read = 0
                    while True:
                        chunk = resp.read(_PROXY_CHUNK)
                        if not chunk:
                            break
                        total_read += len(chunk)
                        buf.append(chunk)
                        buf_len += len(chunk)
                        if buf_len > tail_bytes:
                            excess = buf_len - tail_bytes
                            while buf and excess > 0:
                                head = buf[0]
                                if len(head) <= excess:
                                    excess -= len(head)
                                    buf_len -= len(head)
                                    buf.popleft()
                                else:
                                    buf[0] = head[excess:]
                                    buf_len -= excess
                                    excess = 0
                    data = b''.join(buf)
                    truncated = (
                        (upstream_len is not None and upstream_len > tail_bytes)
                        or total_read > tail_bytes
                    )
                    total_size = upstream_len if upstream_len is not None else total_read
                    self.send_response(200)
                    self.send_header('Content-Type', ct)
                    self.send_header('Cache-Control', 'no-store')
                    self.send_header('Access-Control-Expose-Headers', 'X-Total-Size, X-Truncated')
                    self.send_header('Content-Length', str(len(data)))
                    if total_size:
                        self.send_header('X-Total-Size', str(total_size))
                    if truncated:
                        self.send_header('X-Truncated', 'true')
                    self.end_headers()
                    headers_sent = True
                    self.wfile.write(data)
                    if cache_key:
                        logcache.cache.store(cache_key, data, {
                            'total_size': total_size or len(data),
                            'content_type': ct,
                            'truncated': truncated,
                        })
                    return

                # Range / 目录：先发头再分块写，降低大尾包首字节等待
                cl_hdr = resp.headers.get('Content-Length')
                body_len = int(cl_hdr) if cl_hdr and str(cl_hdr).isdigit() else None
                if total_size is not None and body_len is not None:
                    truncated = body_len < total_size

                self.send_response(200)
                self.send_header('Content-Type', ct)
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Access-Control-Expose-Headers', 'X-Total-Size, X-Truncated')
                if body_len is not None:
                    self.send_header('Content-Length', str(body_len))
                if total_size:
                    self.send_header('X-Total-Size', str(total_size))
                if truncated:
                    self.send_header('X-Truncated', 'true')
                self.end_headers()
                headers_sent = True

                written = 0
                # 边转发边收集：命中条件满足时顺带落盘，不额外发起下载
                buf = bytearray() if cache_key else None
                cache_limit = logcache.cache.max_file_bytes if cache_key else 0
                while True:
                    chunk = resp.read(_PROXY_CHUNK)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    written += len(chunk)
                    if buf is not None:
                        if len(buf) + len(chunk) <= cache_limit:
                            buf.extend(chunk)
                        else:
                            buf = None  # 超过单文件上限，放弃缓存
                if buf:
                    logcache.cache.store(cache_key, bytes(buf), {
                        'total_size': total_size or written,
                        'content_type': ct,
                        'truncated': truncated,
                    })
                # 无 Content-Length 时用已写字节数补截断判断
                if total_size is not None and body_len is None and written < total_size:
                    pass  # 头已发出，无法再改 X-Truncated；Range 通常带 Content-Length

        except (BrokenPipeError, ConnectionResetError):
            return
        except urllib.error.HTTPError as e:
            if not headers_sent:
                self.json_err(e.code, 'LogIndex returned HTTP {}'.format(e.code))
        except urllib.error.URLError as e:
            if not headers_sent:
                self.json_err(
                    502,
                    '无法直连 LogIndex（已绕过系统代理）: {}'.format(e.reason),
                )
        except Exception as e:
            # 响应头已发出后无法再回 JSON 错误体，直接断开让客户端按 Content-Length 识别中断
            if not headers_sent:
                self.json_err(502, str(e))

    def handle_download(self, query):
        """整文件下载：带 Basic 凭据直连 LogIndex，按块流式转发为附件。

        与 handle_proxy 隔离：目录探测的 8s 超时不适用于大文件，
        且这里需要 Content-Disposition 与独立的错误语义。
        """
        params = urllib.parse.parse_qs(query)
        url = params.get('url', [None])[0]
        if not url:
            self.json_err(400, 'Missing url parameter')
            return

        name = _safe_download_name(params.get('file', [None])[0], url)
        user = params.get('user', [DEFAULT_USER])[0]
        passwd = params.get('pass', [DEFAULT_PASS])[0]

        req = urllib.request.Request(url)
        if user:
            cred = base64.b64encode('{}:{}'.format(user, passwd).encode()).decode()
            req.add_header('Authorization', 'Basic {}'.format(cred))

        headers_sent = False
        try:
            with _LOGINDEX_OPENER.open(req, timeout=DOWNLOAD_TIMEOUT_SEC) as resp:
                cl_hdr = resp.headers.get('Content-Length')
                total = int(cl_hdr) if cl_hdr and cl_hdr.isdigit() else None
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header(
                    'Content-Disposition',
                    "attachment; filename*=UTF-8''" + urllib.parse.quote(name, safe=''),
                )
                self.send_header(
                    'Access-Control-Expose-Headers',
                    'X-Total-Size, Content-Disposition',
                )
                if total is not None:
                    self.send_header('Content-Length', str(total))
                    self.send_header('X-Total-Size', str(total))
                self.end_headers()
                headers_sent = True

                while True:
                    chunk = resp.read(_PROXY_CHUNK)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            # 前端取消或连接断开：属正常路径，无需回错误体
            return
        except urllib.error.HTTPError as e:
            if not headers_sent:
                self.json_err(e.code, 'LogIndex returned HTTP {}'.format(e.code))
        except urllib.error.URLError as e:
            if not headers_sent:
                self.json_err(
                    502,
                    '无法直连 LogIndex（已绕过系统代理）: {}'.format(e.reason),
                )
        except Exception as e:
            # 头已发出后只能断开连接；前端会按 Content-Length 检测出不完整下载
            if not headers_sent:
                self.json_err(502, str(e))

    # ── access / presence ─────────────────────────────────

    def _read_body(self, max_bytes=MAX_JSON_BODY):
        """读取 JSON 请求体；解析失败直接回 400 并返回 None。"""
        try:
            return _json_body(self, max_bytes)
        except BadRequestBody as e:
            self.json_err(400, str(e))
            return None

    def _require_stats_ip(self):
        ip = _client_ip(self)
        if not access_store.client_ip_allowed(ip):
            self.json_err(403, '当前 IP（{}）无权查看访问统计，请联系管理员加入白名单'.format(ip))
            return None
        return ip

    def handle_access_me(self):
        ip = _client_ip(self)
        self.json_ok({
            'ip': ip,
            'canViewStats': access_store.client_ip_allowed(ip),
            'enabled': access_store.load_access_config().get('enabled', True),
        })

    def handle_access_hello(self):
        body = self._read_body()
        if body is None:
            return
        ip = _client_ip(self)
        ua = self.headers.get('User-Agent') or body.get('ua') or ''
        sid = body.get('sid') or None
        data = access_store.hello(ip, ua, sid)
        data['ip'] = ip
        self.json_ok(data)

    def handle_access_ping(self):
        body = self._read_body()
        if body is None:
            return
        sid = body.get('sid')
        if not sid:
            self.json_err(400, 'Missing sid')
            return
        ip = _client_ip(self)
        self.json_ok(access_store.ping(sid, ip))

    def handle_access_event(self):
        body = self._read_body()
        if body is None:
            return
        action = body.get('action')
        if not action:
            self.json_err(400, 'Missing action')
            return
        ip = _client_ip(self)
        self.json_ok(access_store.track_event(
            sid=body.get('sid'),
            ip=ip,
            action=action,
            env=body.get('env') or '',
            module=body.get('module') or '',
            app=body.get('app') or '',
            level=body.get('level') or '',
            detail=body.get('detail') or '',
        ))

    def handle_access_online(self):
        if self._require_stats_ip() is None:
            return
        self.json_ok({
            'online': access_store.list_online(),
            'count': access_store.online_count(),
        })

    def handle_access_recent(self, query):
        if self._require_stats_ip() is None:
            return
        params = urllib.parse.parse_qs(query)
        limit = params.get('limit', ['100'])[0]
        self.json_ok({'items': access_store.list_recent(limit)})

    def handle_access_summary(self):
        if self._require_stats_ip() is None:
            return
        self.json_ok(access_store.stats_summary())

    def json_ok(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def json_err(self, code, msg):
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        body = json.dumps({'error': msg}, ensure_ascii=False)
        self.wfile.write(body.encode('utf-8'))

    def log_message(self, fmt, *args):
        # 日志正文与心跳的访问日志不落到 server.log：避免刷屏，
        # 也避免「日志里没有 proxy 记录」被误读成「没有请求过上游」。
        path = str(args[0]) if args else ''
        if any(p in path for p in (
            '/api/proxy', '/api/download', '/config/', '/api/access/ping',
            '/api/update/status', '/api/update/check', '/api/health',
        )):
            return
        super().log_message(fmt, *args)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Log Viewer Server')
    ap.add_argument('--port', type=int, default=8090)
    ap.add_argument('--user', default=DEFAULT_USER)
    ap.add_argument('--password', default=DEFAULT_PASS)
    ap.add_argument('--version', action='version', version='%(prog)s ' + APP_VERSION)
    args = ap.parse_args()

    DEFAULT_USER = args.user
    DEFAULT_PASS = args.password
    SERVER_PORT = args.port

    access_store.purge_old()
    # 布局升级（按 tail 分多份 → 按文件单份）时一次性清空旧缓存，只做一次
    try:
        if logcache.cache.ensure_layout():
            print('  Cache: cleared legacy cache (layout v{})'.format(logcache.LAYOUT_VERSION))
    except Exception:
        pass
    # 缓存过期清理只在启动时做一次，不进入请求路径
    try:
        expired = logcache.cache.purge_expired()
        if expired:
            print('  Cache: purged {} expired entries'.format(expired))
    except Exception:
        pass
    cfg = access_store.load_access_config()
    has_dist = os.path.isdir(DIST_DIR) and os.path.isfile(os.path.join(DIST_DIR, 'index.html'))

    # 多线程：代理拉 LogIndex 时不阻塞 JS/CSS/其它 API
    class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    srv = ThreadingServer(('0.0.0.0', args.port), Handler)
    print('Log Viewer {} started -> http://localhost:{}'.format(APP_VERSION, args.port))
    print('  Mode: threaded HTTP')
    if has_dist:
        print('  UI: single-process (frontend/dist)')
    else:
        print('  UI: frontend/dist missing - run: python manage.py build')
        print('  Dev UI: Vite on :5173 (python manage.py dev)')
    print('  Config dir: {}'.format(CONFIG_DIR))
    print('  Access DB: {}'.format(access_store.DB_PATH))
    print('  Stats allow IPs: {}'.format(', '.join(cfg.get('statsAllowIps') or [])))
    print('  Press Ctrl+C to stop')
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped')
