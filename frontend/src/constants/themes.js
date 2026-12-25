/**
 * 主题色板 —— 唯一配置源
 * useSettings 只负责读写 / 应用到 DOM，不内嵌色板定义。
 *
 * 两层主题：
 *   THEMES       站点主题（壳层：导航 / 工具栏 / 设置页 / 表单）
 *   LOG_THEMES   日志主题（只决定日志阅读区，14 个 token 独立于站点）
 * 默认 logTheme='auto'：日志区跟随站点（色板随站点明暗冷暖微调，级别色取站点色），
 * 与引入日志主题之前的表现完全一致。
 */

/** 预设：暗黑=冷灰蓝；暖色=棕琥珀；明亮=浅灰蓝 */
export const THEMES = {
  dark: {
    name: '暗黑',
    colors: {
      bg: '#0d1117', s1: '#161b22', s2: '#21262d', bd: '#30363d', bd2: '#484f58',
      t1: '#e6edf3', t2: '#8b949e', t3: '#6e7681',
      ac: '#58a6ff', ac2: '#388bfd',
      info: '#3fb950', warn: '#d29922', err: '#f85149', dbg: '#79c0ff', trc: '#d2a8ff',
    },
  },
  light: {
    name: '明亮',
    colors: {
      bg: '#f6f8fa', s1: '#ffffff', s2: '#eef1f4', bd: '#d0d7de', bd2: '#afb8c1',
      t1: '#1f2328', t2: '#656d76', t3: '#8b949e',
      ac: '#0969da', ac2: '#0550ae',
      info: '#1a7f37', warn: '#9a6700', err: '#cf222e', dbg: '#0550ae', trc: '#8250df',
    },
  },
  warm: {
    name: '暖色',
    colors: {
      bg: '#1a1612', s1: '#221c17', s2: '#2c241d', bd: '#3f342a', bd2: '#564738',
      t1: '#f0e6dc', t2: '#a89888', t3: '#7d6f60',
      ac: '#d4a06a', ac2: '#c4894a',
      info: '#8fbc8f', warn: '#d4b06a', err: '#d4847a', dbg: '#9ab0c4', trc: '#c4a8d4',
    },
  },
}

/** 日志区 14 个 token 键（与 global.css 的 --log-* 一一对应） */
export const LOG_TOKEN_KEYS = [
  'bg', 'fg', 'muted', 'num',
  'info', 'warn', 'err', 'dbg', 'trc',
  'sqlTag', 'sqlKw', 'sqlStr', 'res', 'hl',
]

/** 「跟随站点」时日志区随站点微调的 8 个基础 token（始终深色底，冷暖倾向不同） */
export const LOG_PALETTES = {
  dark: {
    bg: '#111418', fg: '#c8cdd5', muted: '#6b7280', num: '#555b66',
    sqlTag: '#6aadb3', sqlKw: '#7a9fc2', sqlStr: '#a89070', res: '#7a9e80',
  },
  warm: {
    bg: '#17130f', fg: '#d8cfc4', muted: '#7a6e62', num: '#5c5248',
    sqlTag: '#b89a6e', sqlKw: '#c4a882', sqlStr: '#b8956c', res: '#9aaf8a',
  },
  light: {
    bg: '#111418', fg: '#c8cdd5', muted: '#6b7280', num: '#555b66',
    sqlTag: '#6aadb3', sqlKw: '#7a9fc2', sqlStr: '#a89070', res: '#7a9e80',
  },
  custom: {
    bg: '#111418', fg: '#c8cdd5', muted: '#6b7280', num: '#555b66',
    sqlTag: '#6aadb3', sqlKw: '#7a9fc2', sqlStr: '#a89070', res: '#7a9e80',
  },
}

/** 搜索命中默认底色（与旧版 mark.hit 的 #f0c000 保持一致） */
export const LOG_HL_DEFAULT = '#f0c000'

/** 日志行级别底色浓度（0–1）：预设各自定义，自定义 / 跟随站点用默认值 */
export const LOG_ALPHA_DEFAULT = 0.12

/**
 * 日志主题预设：14 个 token 完整独立于站点主题。
 * colors 的键与 LOG_TOKEN_KEYS 完全一致（测试会校验）。
 */
export const LOG_THEMES = {
  console: {
    name: '深色控制台',
    desc: '默认配色',
    alpha: 0.12,
    colors: {
      bg: '#111418', fg: '#c8cdd5', muted: '#6b7280', num: '#555b66',
      info: '#3fb950', warn: '#d29922', err: '#f85149', dbg: '#79c0ff', trc: '#d2a8ff',
      sqlTag: '#6aadb3', sqlKw: '#7a9fc2', sqlStr: '#a89070', res: '#7a9e80', hl: '#f0c000',
    },
  },
  paper: {
    name: '浅色纸面',
    desc: '截图打印',
    alpha: 0.1,
    colors: {
      bg: '#fbfaf6', fg: '#2c313a', muted: '#8b919b', num: '#b3b8c0',
      info: '#15803d', warn: '#b45309', err: '#dc2626', dbg: '#1d4ed8', trc: '#7c3aed',
      sqlTag: '#0f766e', sqlKw: '#1d4ed8', sqlStr: '#b45309', res: '#15803d', hl: '#f59e0b',
    },
  },
  forest: {
    name: '森林护眼',
    desc: '暗绿护眼',
    alpha: 0.11,
    colors: {
      bg: '#0d1913', fg: '#c9d9cb', muted: '#6f8a78', num: '#4e6556',
      info: '#63c98f', warn: '#e2b45c', err: '#f07a70', dbg: '#7cc7d6', trc: '#c49be0',
      sqlTag: '#62b894', sqlKw: '#8fd0b0', sqlStr: '#d6b877', res: '#9bcf8d', hl: '#e8c34a',
    },
  },
  contrast: {
    name: '高对比',
    desc: '纯黑强对比',
    alpha: 0.15,
    colors: {
      bg: '#000000', fg: '#f2f5f9', muted: '#a9b2bf', num: '#8b94a3',
      info: '#4ade80', warn: '#fbbf24', err: '#ff6b6b', dbg: '#60a5fa', trc: '#c084fc',
      sqlTag: '#5eead4', sqlKw: '#93c5fd', sqlStr: '#fcd34d', res: '#86efac', hl: '#fde047',
    },
  },
  amber: {
    name: '琥珀复古',
    desc: '暖棕复古',
    alpha: 0.12,
    colors: {
      bg: '#1b1409', fg: '#e9d9b8', muted: '#9d8a62', num: '#7b6a48',
      info: '#b9c97a', warn: '#e0b055', err: '#e07a5f', dbg: '#9fb8c9', trc: '#c9a8d8',
      sqlTag: '#c9a36a', sqlKw: '#e3c07f', sqlStr: '#d9a066', res: '#a9c08a', hl: '#f2c14e',
    },
  },
}

/** 「跟随站点」卡片的元信息（不是独立色板，解析见 resolveLogPalette） */
export const LOG_THEME_AUTO = { name: '跟随站点', desc: '随站点联动' }

/** 预设卡片顺序：跟随站点 + 5 套预设（「自定义」不单独成卡，由改色触发） */
export const LOG_THEME_OPTIONS = [
  { key: 'auto', name: LOG_THEME_AUTO.name, desc: LOG_THEME_AUTO.desc },
  ...Object.entries(LOG_THEMES).map(([key, t]) => ({ key, name: t.name, desc: t.desc })),
]

/**
 * 「跟随站点」时的日志色板：基础 token 随站点明暗冷暖微调，
 * 级别色 / 异常色取站点当前颜色（自定义站点同样跟随），搜索命中用默认黄。
 */
export function autoLogColors(siteTheme, siteColors = {}) {
  const key = THEMES[siteTheme] ? siteTheme : 'custom'
  const base = LOG_PALETTES[key] || LOG_PALETTES.dark
  const c = siteColors || {}
  const pick = (k, fallback) => (typeof c[k] === 'string' ? c[k] : fallback)
  return {
    bg: base.bg, fg: base.fg, muted: base.muted, num: base.num,
    info: pick('info', '#3fb950'), warn: pick('warn', '#d29922'), err: pick('err', '#f85149'),
    dbg: pick('dbg', '#79c0ff'), trc: pick('trc', '#d2a8ff'),
    sqlTag: base.sqlTag, sqlKw: base.sqlKw, sqlStr: base.sqlStr, res: base.res,
    hl: LOG_HL_DEFAULT,
  }
}

/**
 * 解析日志主题：返回 { theme, colors(14 个 token), alpha }。
 * cfg 形如 { theme, colors, logTheme, logColors }，草稿与已保存配置通用。
 *   auto    跟随站点（缺省；旧配置没有 logTheme 时行为不变）
 *   预设键   LOG_THEMES 里的 5 套，完全独立于站点
 *   custom   logColors 逐项覆盖（缺项回落到跟随站点色板）
 */
export function resolveLogPalette(cfg = {}) {
  const auto = autoLogColors(cfg.theme, cfg.colors)
  const preset = LOG_THEMES[cfg.logTheme]
  if (preset) return { theme: cfg.logTheme, colors: { ...preset.colors }, alpha: preset.alpha }
  if (cfg.logTheme === 'custom' && cfg.logColors && typeof cfg.logColors === 'object') {
    const colors = { ...auto }
    for (const k of LOG_TOKEN_KEYS) {
      if (typeof cfg.logColors[k] === 'string') colors[k] = cfg.logColors[k]
    }
    return { theme: 'custom', colors, alpha: LOG_ALPHA_DEFAULT }
  }
  return { theme: 'auto', colors: auto, alpha: LOG_ALPHA_DEFAULT }
}

/** 日志主题展示名（不解析色板，供设置页 / 配置摘要使用；缺省视为 auto） */
export function logThemeLabel(logTheme) {
  if (logTheme == null || logTheme === 'auto') return LOG_THEME_AUTO.name
  if (logTheme === 'custom') return '自定义'
  return LOG_THEMES[logTheme]?.name || '自定义'
}

/**
 * 选中日志预设：返回要写回草稿 / 配置的字段。
 * 「跟随站点」清空自定义色；预设把色板整份拷出（不共享常量对象）。
 */
export function applyLogTheme(key) {
  if (key === 'auto') return { logTheme: 'auto', logColors: null, logBase: '' }
  const preset = LOG_THEMES[key]
  if (!preset) return null
  return { logTheme: key, logColors: { ...preset.colors }, logBase: '' }
}

/**
 * 修改单个日志颜色：首次改动先把当前解析出的色板（预设 / 跟随站点）落成自定义副本，
 * 之后只覆盖被改的 token；logBase 记录「基于哪个预设」供界面提示（不落盘）。
 */
export function applyLogColor(draft = {}, key, value) {
  if (!LOG_TOKEN_KEYS.includes(key) || typeof value !== 'string') return null
  const base = resolveLogPalette(draft)
  const logColors = { ...base.colors, [key]: value }
  const logBase = draft.logTheme === 'custom'
    ? (draft.logBase || '')
    : logThemeLabel(draft.logTheme)
  return { logTheme: 'custom', logColors, logBase }
}
