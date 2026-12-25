/**
 * 安全存储读写 —— localStorage / sessionStorage 的容错封装。
 *
 * 隐私模式、配额满或存储被禁用时浏览器会抛异常；业务侧只关心「读不到返回缺省、写失败返回 false」，
 * 统一在这里兜底，避免各 composable / 组件各自 try/catch 或裸调导致启动白屏。
 */

function getStore(kind) {
  try {
    return kind === 'session' ? window.sessionStorage : window.localStorage
  } catch {
    return null
  }
}

export function safeGet(key, { session = false, fallback = null } = {}) {
  try {
    const store = getStore(session ? 'session' : 'local')
    if (!store) return fallback
    const raw = store.getItem(key)
    return raw == null ? fallback : raw
  } catch {
    return fallback
  }
}

export function safeSet(key, value, { session = false } = {}) {
  try {
    const store = getStore(session ? 'session' : 'local')
    if (!store) return false
    store.setItem(key, String(value))
    return true
  } catch {
    return false
  }
}

export function safeRemove(key, { session = false } = {}) {
  try {
    const store = getStore(session ? 'session' : 'local')
    if (!store) return false
    store.removeItem(key)
    return true
  } catch {
    return false
  }
}

export function safeGetJson(key, fallback = null, opts = {}) {
  const raw = safeGet(key, opts)
  if (raw == null) return fallback
  try {
    return JSON.parse(raw)
  } catch {
    return fallback
  }
}

export function safeSetJson(key, value, opts = {}) {
  try {
    return safeSet(key, JSON.stringify(value), opts)
  } catch {
    return false
  }
}
