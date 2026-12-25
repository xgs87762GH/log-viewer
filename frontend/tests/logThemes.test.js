import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import {
  THEMES,
  LOG_PALETTES,
  LOG_THEMES,
  LOG_TOKEN_KEYS,
  LOG_THEME_OPTIONS,
  LOG_THEME_AUTO,
  LOG_ALPHA_DEFAULT,
  LOG_HL_DEFAULT,
  autoLogColors,
  resolveLogPalette,
  logThemeLabel,
  applyLogTheme,
  applyLogColor,
} from '../src/constants/themes.js'

const readSrc = (p) => readFileSync(new URL(p, import.meta.url), 'utf8')

const LOG_VARS = [
  '--log-bg', '--log-fg', '--log-muted', '--log-num',
  '--log-info', '--log-warn', '--log-err', '--log-dbg', '--log-trc',
  '--log-sql-tag', '--log-sql-kw', '--log-sql-str', '--log-res', '--log-hl',
]

test('每套日志预设都有完整 14 个 token，且为合法 hex', () => {
  assert.equal(LOG_TOKEN_KEYS.length, 14)
  assert.equal(new Set(LOG_TOKEN_KEYS).size, 14)
  for (const [name, preset] of Object.entries(LOG_THEMES)) {
    assert.ok(preset.name && preset.desc, `${name} 缺名称 / 描述`)
    assert.deepEqual(Object.keys(preset.colors).sort(), [...LOG_TOKEN_KEYS].sort(), `${name} token 键`)
    for (const k of LOG_TOKEN_KEYS) {
      assert.match(preset.colors[k], /^#[0-9a-f]{6}$/i, `${name}.${k}`)
    }
    assert.ok(preset.alpha > 0 && preset.alpha < 1, `${name}.alpha`)
  }
})

test('预设卡片顺序：跟随站点 + 5 套预设', () => {
  assert.deepEqual(
    LOG_THEME_OPTIONS.map((o) => o.key),
    ['auto', 'console', 'paper', 'forest', 'contrast', 'amber'],
  )
  assert.equal(LOG_THEME_OPTIONS[0].name, LOG_THEME_AUTO.name)
  for (const opt of LOG_THEME_OPTIONS.slice(1)) {
    assert.equal(opt.name, LOG_THEMES[opt.key].name)
    assert.equal(opt.desc, LOG_THEMES[opt.key].desc)
  }
})

test('auto 跟随站点：基础 token 随站点微调，级别色取站点色', () => {
  const dark = resolveLogPalette({ theme: 'dark', colors: THEMES.dark.colors })
  assert.equal(dark.theme, 'auto')
  assert.equal(dark.alpha, LOG_ALPHA_DEFAULT)
  assert.equal(dark.colors.bg, '#111418')
  assert.equal(dark.colors.info, THEMES.dark.colors.info)
  assert.equal(dark.colors.err, THEMES.dark.colors.err)
  assert.equal(dark.colors.hl, LOG_HL_DEFAULT)

  const warm = resolveLogPalette({ theme: 'warm', colors: THEMES.warm.colors })
  assert.equal(warm.colors.bg, '#17130f')
  assert.equal(warm.colors.err, THEMES.warm.colors.err)
  assert.equal(warm.colors.sqlTag, LOG_PALETTES.warm.sqlTag)

  // 明亮站点：日志区仍是深色控制台，级别色跟随明亮站点
  const light = resolveLogPalette({ theme: 'light', colors: THEMES.light.colors })
  assert.equal(light.colors.bg, '#111418')
  assert.equal(light.colors.info, THEMES.light.colors.info)

  // 自定义站点：级别色跟随自定义色，底色仍回退深色控制台
  const custom = resolveLogPalette({
    theme: 'custom',
    colors: { ...THEMES.dark.colors, err: '#ff0000' },
  })
  assert.equal(custom.colors.bg, '#111418')
  assert.equal(custom.colors.err, '#ff0000')
})

test('旧配置缺 logTheme / logColors 时按 auto 解析，14 个 token 全部有值', () => {
  const legacy = resolveLogPalette({ theme: 'dark', colors: THEMES.dark.colors })
  assert.equal(legacy.theme, 'auto')
  for (const k of LOG_TOKEN_KEYS) {
    assert.match(legacy.colors[k], /^#[0-9a-f]{6}$/i, `legacy.${k}`)
  }
  // 完全没有 logTheme 字段（更早的配置）
  const older = resolveLogPalette({ theme: 'warm', colors: THEMES.warm.colors, logTheme: undefined })
  assert.equal(older.theme, 'auto')
  assert.equal(older.colors.bg, '#17130f')
})

test('预设完全独立于站点主题', () => {
  for (const key of Object.keys(LOG_THEMES)) {
    const a = resolveLogPalette({ theme: 'dark', colors: THEMES.dark.colors, logTheme: key })
    const b = resolveLogPalette({ theme: 'light', colors: THEMES.light.colors, logTheme: key })
    const c = resolveLogPalette({ theme: 'warm', colors: THEMES.warm.colors, logTheme: key })
    assert.equal(a.theme, key)
    assert.deepEqual(a.colors, LOG_THEMES[key].colors)
    assert.deepEqual(b.colors, a.colors)
    assert.deepEqual(c.colors, a.colors)
    assert.equal(a.alpha, LOG_THEMES[key].alpha)
  }
})

test('自定义：逐项覆盖、其余回落 auto；未知键忽略', () => {
  const res = resolveLogPalette({
    theme: 'dark',
    colors: THEMES.dark.colors,
    logTheme: 'custom',
    logColors: { bg: '#eeeeee', info: '#ff0000', bogus: '#123456' },
  })
  assert.equal(res.theme, 'custom')
  assert.equal(res.alpha, LOG_ALPHA_DEFAULT)
  assert.equal(res.colors.bg, '#eeeeee')
  assert.equal(res.colors.info, '#ff0000')
  assert.equal(res.colors.fg, LOG_PALETTES.dark.fg)
  assert.equal(res.colors.sqlTag, LOG_PALETTES.dark.sqlTag)
  assert.equal(res.colors.bogus, undefined)
  // logColors 为空对象 / 非对象时回退 auto
  assert.equal(resolveLogPalette({ theme: 'dark', colors: THEMES.dark.colors, logTheme: 'custom', logColors: {} }).theme, 'custom')
  assert.equal(resolveLogPalette({ theme: 'dark', colors: THEMES.dark.colors, logTheme: 'custom', logColors: null }).theme, 'auto')
})

test('logThemeLabel 与预设 / 自定义名称一致', () => {
  assert.equal(logThemeLabel('auto'), '跟随站点')
  assert.equal(logThemeLabel('paper'), '浅色纸面')
  assert.equal(logThemeLabel('contrast'), '高对比')
  assert.equal(logThemeLabel('custom'), '自定义')
  assert.equal(logThemeLabel('nope'), '自定义')
  assert.equal(logThemeLabel(undefined), '跟随站点')
})

test('autoLogColors 输出完整 14 个 token', () => {
  const c = autoLogColors('dark', THEMES.dark.colors)
  assert.deepEqual(Object.keys(c).sort(), [...LOG_TOKEN_KEYS].sort())
})

test('applyLogTheme：跟随站点清空自定义色，预设拷贝独立色板', () => {
  assert.deepEqual(applyLogTheme('auto'), { logTheme: 'auto', logColors: null, logBase: '' })
  const paper = applyLogTheme('paper')
  assert.equal(paper.logTheme, 'paper')
  assert.deepEqual(paper.logColors, LOG_THEMES.paper.colors)
  assert.notEqual(paper.logColors, LOG_THEMES.paper.colors, '应拷贝而非共享常量对象')
  assert.equal(paper.logBase, '')
  assert.equal(applyLogTheme('nope'), null)
})

test('applyLogColor：首次改色从当前色板落副本并记录来源，再次改色只覆盖该 token', () => {
  const draft = { theme: 'dark', colors: THEMES.dark.colors, logTheme: 'auto', logColors: null, logBase: '' }
  const first = applyLogColor(draft, 'info', '#ff0000')
  assert.equal(first.logTheme, 'custom')
  assert.equal(first.logBase, '跟随站点')
  assert.equal(first.logColors.info, '#ff0000')
  assert.equal(first.logColors.bg, LOG_PALETTES.dark.bg)
  assert.equal(first.logColors.warn, THEMES.dark.colors.warn)
  assert.equal(Object.keys(first.logColors).length, 14)

  // 基于预设改色：记录预设名，其余 token 保留预设值
  const onPaper = applyLogColor({ theme: 'dark', colors: THEMES.dark.colors, logTheme: 'paper', logColors: null }, 'bg', '#eeeeee')
  assert.equal(onPaper.logBase, '浅色纸面')
  assert.equal(onPaper.logColors.bg, '#eeeeee')
  assert.equal(onPaper.logColors.fg, LOG_THEMES.paper.colors.fg)

  // 已经是自定义：保留原 logBase，只改目标 token
  const again = applyLogColor({ ...draft, ...first }, 'err', '#00ff00')
  assert.equal(again.logBase, '跟随站点')
  assert.equal(again.logColors.info, '#ff0000')
  assert.equal(again.logColors.err, '#00ff00')

  // 非法键 / 非字符串值忽略
  assert.equal(applyLogColor(draft, 'bogus', '#000000'), null)
  assert.equal(applyLogColor(draft, 'bg', null), null)
})

test('useSettings 注入全部 --log-* 变量并持久化 logTheme / logColors', () => {
  const settings = readSrc('../src/composables/useSettings.js')
  for (const v of LOG_VARS) {
    const literal = settings.includes(`'${v}'`)
    const dynamic = /^--log-(info|warn|err|dbg|trc)$/.test(v) && settings.includes('`--log-${k}`')
    assert.ok(literal || dynamic, `useSettings 未注入 ${v}`)
  }
  assert.ok(settings.includes('`--log-${k}-bg`'), '行底色按日志色板派生')
  assert.ok(settings.includes('resolveLogPalette'), '日志主题走统一解析')
  assert.ok(settings.includes("logTheme: 'auto'") && settings.includes('logColors: null'), 'DEFAULTS 含日志主题字段')
  assert.ok(settings.includes('snap.logTheme') && settings.includes('snap.logColors'), 'commit 写入日志主题字段')
  assert.ok(settings.includes('root.dataset.logTheme'), '根节点标记当前日志主题')
  assert.ok(settings.includes('function normalizeLogTheme'), '日志主题字段归一化')
  assert.ok((settings.match(/normalizeLogTheme\(\)/g) || []).length >= 2, 'load / commit 均归一化')
})

test('global.css 日志行只消费 --log-* 变量，与站点主题解耦', () => {
  const css = readSrc('../src/styles/global.css')
  const start = css.indexOf('/* ══ 日志渲染')
  const end = css.indexOf('/* ══ 行上下文操作项')
  assert.ok(start > 0 && end > start, '日志渲染样式区块存在')
  const logCss = css.slice(start, end)
  for (const v of LOG_VARS) {
    if (v === '--log-sql-tag' || v === '--log-sql-kw' || v === '--log-sql-str') continue
    assert.ok(logCss.includes(`var(${v})`), `日志区未使用 ${v}`)
  }
  assert.ok(logCss.includes('var(--log-sql-tag)') && logCss.includes('var(--log-sql-kw)') && logCss.includes('var(--log-sql-str)'))
  assert.ok(logCss.includes('var(--log-res)'))
  // 级别 / 强调色必须走日志主题，不能直接吃站点变量
  assert.ok(!/var\(--(info|warn|err|dbg|trc|ac)\)/.test(logCss), '日志区不应直接消费站点级别色 / 强调色')
  for (const v of LOG_VARS) {
    assert.ok(css.includes(`${v}:`), `global.css 缺 ${v} fallback`)
  }
})
