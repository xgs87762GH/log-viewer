/**
 * 本地磁盘缓存状态 —— 只读视图。
 *
 * 后端 /api/cache/status 返回某服务下已缓存的文件与全局用量；
 * 这里只做缓存与去重，不参与请求调度。缓存由 server.py 在转发时写入。
 * 一个文件只存一份：条目自带 size/totalSize/full，前端不再按尾部大小过滤。
 */
import { ref } from 'vue'
import { requestJson } from '../utils/apiClient'

const files = ref({})
const stats = ref(null)
let seq = 0
let lastKey = ''
let lastAt = 0

/** 同一服务 30 秒内不重复拉取，避免频繁小请求 */
const MIN_INTERVAL_MS = 30_000

/**
 * 刷新某服务的缓存状态。
 * @param {string} host
 * @param {string} app
 * @param {{ force?: boolean }} [opts] force=true 时忽略 30 秒去重
 */
async function refresh(host, app, { force = false } = {}) {
  if (!host || !app) {
    files.value = {}
    return
  }
  const key = `${host}|${app}`
  const now = Date.now()
  if (!force && key === lastKey && now - lastAt < MIN_INTERVAL_MS) return
  lastKey = key
  lastAt = now
  const my = ++seq
  try {
    const qs = new URLSearchParams({ host, app })
    const data = await requestJson('/api/cache/status?' + qs.toString())
    if (my !== seq) return
    const map = {}
    for (const item of data.files || []) {
      map[item.file] = item
    }
    files.value = map
    stats.value = data.stats || null
  } catch {
    if (my === seq) files.value = {}
  }
}

/** 全局缓存用量（设置页缓存块 / 底部 chip 悬停说明），不区分服务 */
async function refreshStats() {
  try {
    const data = await requestJson('/api/cache/status')
    stats.value = data.stats || null
    return stats.value
  } catch {
    return stats.value
  }
}

/** 本地缓存变更后（命中/清空/淘汰）可强制刷新一次 */
function invalidate() {
  lastKey = ''
  lastAt = 0
}

export function useLogCache() {
  return { files, stats, refresh, refreshStats, invalidate }
}
