/**
 * 环境与服务配置域 —— 纯函数（校验 / 草稿构造 / 不可变增删改）。
 *
 * 直接操作 config/logs.json 的 JSON 结构，保留未在表单中暴露的扩展字段
 * （例如环境 mro、服务 logFile、未知字段），不依赖 Vue / DOM / 网络。
 * 网络写入由 composables/useLogsConfigAdmin.js 编排。
 */
import { LOG_LEVELS } from '../constants/logLevels.js'

export const ENV_KEY_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/
export const HOST_RE = /^[^\s/]+$/
export const APP_RE = /^[^\s]+$/
export const BASE_URL_RE = /^https?:\/\/\S+$/i

export const URL_STYLE_OPTIONS = [
  { value: 'host-app', label: '按主机 + 应用（默认）' },
  { value: 'app', label: '仅应用路径（独立日志根）' },
]

export function splitHosts(raw) {
  return String(raw ?? '')
    .split(/[\s,，;；]+/)
    .map((s) => s.trim())
    .filter(Boolean)
}

function cloneShallow(value) {
  return value && typeof value === 'object' && !Array.isArray(value) ? { ...value } : {}
}

function baseConfig(config) {
  const src = cloneShallow(config)
  return {
    ...src,
    environments: cloneShallow(src.environments),
  }
}

export function environmentList(config) {
  const envs = config?.environments && typeof config.environments === 'object'
    ? config.environments : {}
  return Object.entries(envs).map(([key, env]) => ({
    key,
    label: (env && typeof env.label === 'string' && env.label.trim()) || key,
    icon: env && typeof env.icon === 'string' ? env.icon : '',
    services: env && Array.isArray(env.services) ? env.services : [],
  }))
}

export function countConfig(config) {
  const envs = environmentList(config)
  return {
    environments: envs.length,
    services: envs.reduce((n, env) => n + env.services.length, 0),
  }
}

export function makeEnvironmentDraft(config, envKey = '') {
  const env = config?.environments?.[envKey]
  return {
    key: envKey || '',
    label: env?.label || '',
    icon: env?.icon || '',
  }
}

export function validateEnvironmentDraft(draft, config, originalKey = '') {
  const errors = {}
  const key = String(draft?.key ?? '').trim()
  const label = String(draft?.label ?? '').trim()
  const icon = String(draft?.icon ?? '').trim()
  const envs = config?.environments && typeof config.environments === 'object'
    ? config.environments : {}

  if (!key) errors.key = '请输入环境标识'
  else if (!ENV_KEY_RE.test(key)) {
    errors.key = '仅支持字母、数字、点、下划线和短横线，且以字母或数字开头（最多 40 位）'
  } else if (key !== (originalKey || '') && Object.prototype.hasOwnProperty.call(envs, key)) {
    errors.key = `环境标识 ${key} 已存在`
  }
  if (label.length > 40) errors.label = '展示名称最多 40 个字符'
  if (icon.length > 16) errors.icon = '图标最多 16 个字符'

  return {
    ok: Object.keys(errors).length === 0,
    errors,
    value: { key, label: label || key, icon },
  }
}

/** 新增或编辑环境（编辑时可同步改名）；返回 { ok, errors, value, config } */
export function applyEnvironment(config, draft, originalKey = '') {
  const checked = validateEnvironmentDraft(draft, config, originalKey)
  if (!checked.ok) return checked
  const { key, label, icon } = checked.value
  const base = baseConfig(config)
  const envs = { ...base.environments }
  const prevKey = originalKey && envs[originalKey] ? originalKey : ''
  const prevEnv = prevKey ? cloneShallow(envs[prevKey]) : {}
  const nextEnv = {
    ...prevEnv,
    label,
    services: Array.isArray(prevEnv.services) ? prevEnv.services : [],
  }
  if (icon) nextEnv.icon = icon
  else delete nextEnv.icon

  if (prevKey && prevKey !== key) {
    const rebuilt = {}
    for (const [k, env] of Object.entries(envs)) {
      if (k === prevKey) rebuilt[key] = nextEnv
      else rebuilt[k] = env
    }
    base.environments = rebuilt
  } else {
    envs[key] = nextEnv
    base.environments = envs
  }
  return { ok: true, errors: {}, value: checked.value, config: base }
}

export function removeEnvironment(config, envKey) {
  const base = baseConfig(config)
  delete base.environments[envKey]
  return base
}

export function makeServiceDraft(config, envKey, index = -1) {
  const svc = index >= 0 ? config?.environments?.[envKey]?.services?.[index] : null
  if (!svc || typeof svc !== 'object') {
    return {
      module: '',
      host: '',
      app: '',
      extraHosts: '',
      levels: [...LOG_LEVELS],
      baseUrl: '',
      urlStyle: 'host-app',
      logFileActive: '',
      logFileArchive: '',
    }
  }
  const primary = String(svc.host || '').trim()
  const seen = new Set([primary])
  const extra = []
  for (const raw of Array.isArray(svc.hosts) ? svc.hosts : []) {
    const host = String(raw || '').trim()
    if (host && !seen.has(host)) {
      seen.add(host)
      extra.push(host)
    }
  }
  const rawLevels = Array.isArray(svc.levels) ? svc.levels : []
  const levels = LOG_LEVELS.filter((lv) => rawLevels.includes(lv))
  const rule = svc.logFile && typeof svc.logFile === 'object' ? svc.logFile : {}
  return {
    module: svc.module || '',
    host: primary,
    app: svc.app || '',
    extraHosts: extra.join('\n'),
    levels: levels.length ? levels : [...LOG_LEVELS],
    baseUrl: svc.baseUrl || '',
    urlStyle: svc.urlStyle === 'app' ? 'app' : 'host-app',
    logFileActive: typeof rule.active === 'string' ? rule.active : '',
    logFileArchive: typeof rule.archive === 'string' ? rule.archive : '',
  }
}

export function validateServiceDraft(config, envKey, draft, originalIndex = -1) {
  const errors = {}
  const moduleName = String(draft?.module ?? '').trim()
  const host = String(draft?.host ?? '').trim()
  const app = String(draft?.app ?? '').trim()
  const extraHosts = []
  const seenHosts = new Set([host])
  for (const item of splitHosts(draft?.extraHosts)) {
    if (!HOST_RE.test(item)) {
      errors.hosts = `额外主机格式不合法：${item}`
      break
    }
    if (!seenHosts.has(item)) {
      seenHosts.add(item)
      extraHosts.push(item)
    }
  }
  const rawLevels = Array.isArray(draft?.levels) ? draft.levels : []
  const selectedLevels = new Set(rawLevels.filter((lv) => LOG_LEVELS.includes(lv)))
  const levels = LOG_LEVELS.filter((lv) => selectedLevels.has(lv))
  const baseUrl = String(draft?.baseUrl ?? '').trim()
  const urlStyle = draft?.urlStyle === 'app' ? 'app' : 'host-app'
  const logFileActive = String(draft?.logFileActive ?? '').trim()
  const logFileArchive = String(draft?.logFileArchive ?? '').trim()

  if (!moduleName) errors.module = '请输入服务展示名称'
  else if (moduleName.length > 80) errors.module = '展示名称最多 80 个字符'
  if (!host) errors.host = '请输入主机（IP 或域名）'
  else if (!HOST_RE.test(host) || host.length > 128) errors.host = '主机不能包含空格或斜杠'
  if (!app) errors.app = '请输入应用标识（日志目录名）'
  else if (!APP_RE.test(app) || app.length > 128) errors.app = '应用标识不能包含空格'
  if (!levels.length) errors.levels = '至少选择一个日志级别'
  if (baseUrl && !BASE_URL_RE.test(baseUrl)) {
    errors.baseUrl = '服务地址需以 http:// 或 https:// 开头'
  }
  if (logFileActive.length > 200) errors.logFileActive = '活跃文件规则过长'
  if (logFileArchive.length > 200) errors.logFileArchive = '归档规则过长'
  if (logFileArchive && !logFileActive) {
    errors.logFileActive = '填写归档规则前请先填写活跃文件规则'
  }
  const env = config?.environments?.[envKey]
  if (!env || typeof env !== 'object') {
    errors.form = '当前环境不存在，请刷新后重试'
  } else if (originalIndex >= 0
    && originalIndex >= (Array.isArray(env.services) ? env.services.length : 0)) {
    errors.form = '服务已不存在，请刷新后重试'
  }

  return {
    ok: Object.keys(errors).length === 0,
    errors,
    value: {
      module: moduleName,
      host,
      app,
      extraHosts,
      levels,
      baseUrl,
      urlStyle,
      logFileActive,
      logFileArchive,
    },
  }
}

/** 新增或编辑环境下的服务；保留原有未知字段；返回 { ok, errors, value, config } */
export function applyService(config, envKey, draft, originalIndex = -1) {
  const checked = validateServiceDraft(config, envKey, draft, originalIndex)
  if (!checked.ok) return checked
  const v = checked.value
  const base = baseConfig(config)
  const env = base.environments[envKey]
  const services = Array.isArray(env.services) ? [...env.services] : []
  const existing = originalIndex >= 0 ? services[originalIndex] : null
  const prev = existing && typeof existing === 'object' ? existing : {}
  const next = {
    ...prev,
    module: v.module,
    host: v.host,
    app: v.app,
    levels: v.levels,
  }
  if (v.extraHosts.length) next.hosts = [v.host, ...v.extraHosts]
  else delete next.hosts
  if (v.baseUrl) next.baseUrl = v.baseUrl
  else delete next.baseUrl
  if (v.urlStyle === 'app') next.urlStyle = 'app'
  else delete next.urlStyle
  if (v.logFileActive || v.logFileArchive) {
    const prevRule = prev.logFile && typeof prev.logFile === 'object' ? { ...prev.logFile } : {}
    if (v.logFileActive) prevRule.active = v.logFileActive
    else delete prevRule.active
    if (v.logFileArchive) prevRule.archive = v.logFileArchive
    else delete prevRule.archive
    if (Object.keys(prevRule).length) next.logFile = prevRule
    else delete next.logFile
  } else {
    delete next.logFile
  }
  if (existing) services[originalIndex] = next
  else services.push(next)
  base.environments[envKey] = { ...env, services }
  return { ok: true, errors: {}, value: next, config: base }
}

export function removeService(config, envKey, index) {
  const base = baseConfig(config)
  const env = base.environments[envKey]
  if (!env || typeof env !== 'object') return base
  const services = Array.isArray(env.services) ? env.services.filter((_, i) => i !== index) : []
  base.environments[envKey] = { ...env, services }
  return base
}
