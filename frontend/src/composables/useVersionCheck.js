/**
 * useVersionCheck —— 启动时经后端检查 GitHub Release 新版本，页面常驻时每天自动复查（模块级单例）
 *
 * 版本解析 → utils/versionCheck.js；网络 → utils/apiClient.js
 * 服务端统一访问 GitHub（失败静默降级），前端结果按 1 小时缓存在 localStorage。
 */
import { reactive } from 'vue'
import { requestJson } from '../utils/apiClient'
import { isUpdateAvailable, shouldRecheck, parseUpdateCheckCache } from '../utils/versionCheck'
import { UPDATE_CHECK_API, GITHUB_RELEASE_PAGE } from '../constants/versionCheck'
import { VERSION_CHECK_KEY } from '../constants/storageKeys'
import {
  VERSION_CHECK_TTL_MS,
  VERSION_CHECK_INTERVAL_MS,
  VERSION_CHECK_TIMEOUT_MS,
} from '../constants/timing'
import { APP_VERSION } from '../constants/version'

const state = reactive({
  status: 'idle', // idle | up-to-date | available | unavailable
  latest: '',
  checkedAt: 0,
  ok: true,
  available: false,
  canUpdate: false,
  reason: '',
  notes: '',
  publishedAt: '',
  releaseUrl: GITHUB_RELEASE_PAGE,
  assetName: '',
  assetUrl: '',
  assetSize: 0,
  sha256: '',
  checking: false,
})

let inflight = null

function readCache() {
  try {
    return parseUpdateCheckCache(localStorage.getItem(VERSION_CHECK_KEY))
  } catch {
    return null
  }
}

function writeCache(payload) {
  try {
    localStorage.setItem(VERSION_CHECK_KEY, JSON.stringify({
      current: payload.current || APP_VERSION,
      latest: payload.latest,
      checkedAt: payload.checkedAt,
      ok: payload.ok !== false,
      available: payload.available === true,
      canUpdate: payload.canUpdate === true,
      reason: payload.reason || '',
      notes: payload.notes || '',
      publishedAt: payload.publishedAt || '',
      releaseUrl: payload.releaseUrl || '',
      assetName: payload.assetName || '',
      assetUrl: payload.assetUrl || '',
      assetSize: payload.assetSize || 0,
      sha256: payload.sha256 || '',
    }))
  } catch {
    /* 存储不可用：仅本次会话内有效，不阻断提示 */
  }
}

function apply(payload) {
  state.ok = payload.ok !== false
  state.checkedAt = Number(payload.checkedAt) || 0
  state.latest = payload.latest || ''
  state.available = state.ok && isUpdateAvailable(APP_VERSION, state.latest)
  state.canUpdate = state.available && payload.canUpdate === true
  state.reason = payload.reason || ''
  state.notes = payload.notes || ''
  state.publishedAt = payload.publishedAt || ''
  state.releaseUrl = payload.releaseUrl || GITHUB_RELEASE_PAGE
  state.assetName = payload.assetName || ''
  state.assetUrl = payload.assetUrl || ''
  state.assetSize = Number(payload.assetSize) || 0
  state.sha256 = payload.sha256 || ''
  if (!state.ok) state.status = 'unavailable'
  else state.status = state.available ? 'available' : 'up-to-date'
}

async function fetchServer(force) {
  const path = force ? `${UPDATE_CHECK_API}?force=1` : UPDATE_CHECK_API
  return requestJson(path, {
    timeoutMs: VERSION_CHECK_TIMEOUT_MS,
    cache: 'no-store',
  })
}

/** 页面加载时调用；缓存未过期则跳过网络，force 可强制重新检测 */
function check({ force = false } = {}) {
  const cached = readCache()
  const cacheValid = Boolean(cached && cached.current === APP_VERSION && cached.detailed)
  if (cacheValid) apply(cached)
  if (!force && cacheValid && !shouldRecheck(cached.checkedAt, Date.now(), VERSION_CHECK_TTL_MS)) {
    return Promise.resolve(state.status)
  }
  if (inflight) return inflight
  state.checking = true
  inflight = (async () => {
    try {
      const data = await fetchServer(force)
      if (!data || typeof data !== 'object') throw new Error('版本检查响应不合法')
      const payload = { ...data, checkedAt: Number(data.checkedAt) || Date.now() }
      apply(payload)
      if (payload.ok !== false && payload.latest) writeCache(payload)
    } catch {
      // 内网不通 / 超时 / 后端不可用：保留已有缓存，无缓存则静默降级
      if (!cacheValid) {
        state.status = 'unavailable'
        state.ok = false
        state.available = false
        state.canUpdate = false
      }
    } finally {
      state.checking = false
      inflight = null
    }
    return state.status
  })()
  return inflight
}

const instance = Object.assign(state, { check, start, stop })

let timer = null
let started = false
let onVisibility = null

/** 标签页隐藏时跳过；切回可见时 check() 会按 1 小时缓存决定是否补查 */
function scheduledTick() {
  if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return
  void check()
}

/** 启动检查 + 每天自动复查（页面常驻），重复调用只启动一次 */
function start({ intervalMs = VERSION_CHECK_INTERVAL_MS } = {}) {
  if (started) return
  started = true
  void check()
  if (typeof window !== 'undefined' && intervalMs > 0) {
    timer = window.setInterval(scheduledTick, intervalMs)
  }
  if (typeof document !== 'undefined' && typeof document.addEventListener === 'function') {
    onVisibility = () => {
      if (document.visibilityState === 'visible') void check()
    }
    document.addEventListener('visibilitychange', onVisibility)
  }
}

function stop() {
  if (timer !== null && typeof window !== 'undefined') window.clearInterval(timer)
  if (onVisibility && typeof document !== 'undefined') {
    document.removeEventListener('visibilitychange', onVisibility)
  }
  timer = null
  onVisibility = null
  started = false
}

let singleton = null
export function useVersionCheck() {
  if (!singleton) singleton = instance
  return singleton
}
