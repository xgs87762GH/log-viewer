/**
 * useLogsConfigAdmin —— 环境与服务配置管理编排（模块单例）
 *
 * 领域变换 → utils/logsConfig.js（纯函数）
 * 网络 → utils/apiClient.js；配置读写复用 /api/config/export|import（白名单权限、备份、原子写）
 * 写入成功后热重载 useLogs 配置并校正 useNavigation 选择，避免刷新页面才生效。
 */
import { reactive } from 'vue'
import { requestJson } from '../utils/apiClient'
import { describeConfigBackendError } from '../utils/configError'
import { CONFIG_BACKEND_TIMEOUT_MS } from '../constants/timing'
import { useLogs } from './useLogs.js'
import { useNavigation } from './useNavigation.js'

const state = reactive({
  config: null,
  canEdit: false,
  reason: '',
  loading: false,
  saving: false,
})

function cloneConfig(raw) {
  const src = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {}
  const copy = JSON.parse(JSON.stringify(src))
  if (!copy.environments || typeof copy.environments !== 'object' || Array.isArray(copy.environments)) {
    copy.environments = {}
  }
  if (typeof copy.baseUrl !== 'string') copy.baseUrl = ''
  return copy
}

async function load({ force = false } = {}) {
  if (state.config && !force) return state
  state.loading = true
  try {
    const data = await requestJson('/api/config/export', {
      timeoutMs: CONFIG_BACKEND_TIMEOUT_MS,
      cache: 'no-store',
    })
    state.config = cloneConfig(data?.logs)
    state.canEdit = true
    state.reason = ''
  } catch (e) {
    state.config = null
    state.canEdit = false
    state.reason = describeConfigBackendError(e)
  } finally {
    state.loading = false
  }
  return state
}

async function save(nextConfig) {
  state.saving = true
  try {
    const res = await requestJson('/api/config/import', {
      method: 'POST',
      body: { logs: nextConfig },
      timeoutMs: CONFIG_BACKEND_TIMEOUT_MS,
    })
    const fresh = await useLogs().reloadConfig?.()
    useNavigation().reload?.()
    state.config = cloneConfig(fresh || nextConfig)
    state.canEdit = true
    state.reason = ''
    return res
  } finally {
    state.saving = false
  }
}

const instance = Object.assign(state, { load, save })

let singleton = null
export function useLogsConfigAdmin() {
  if (!singleton) singleton = instance
  return singleton
}
