import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { THEMES, LOG_TOKEN_KEYS } from '../src/constants/themes.js'
import { CONTEXT_CONFIG, CONTEXT_LIMITS } from '../src/constants/logContextConfig.js'
import {
  SETTINGS_SECTIONS,
  ENV_ICON_OPTIONS,
  colorLabels,
  logColorLabels,
  fontOptions,
  sizeOptions,
} from '../src/constants/settingsOptions.js'

const readSrc = (p) => readFileSync(new URL(p, import.meta.url), 'utf8')

test('分区配置 id 唯一，声明的分区组件都存在', () => {
  const ids = SETTINGS_SECTIONS.map((s) => s.id)
  assert.deepEqual(ids, ['appearance', 'typography', 'behavior', 'services', 'config', 'update'])
  assert.equal(new Set(ids).size, ids.length)
  for (const s of SETTINGS_SECTIONS) {
    assert.ok(s.label && s.title && s.desc && s.hint && s.icon && s.component, `${s.id} 字段完整`)
    assert.ok(
      existsSync(new URL(`../src/components/settings/${s.component}.vue`, import.meta.url)),
      `${s.component}.vue 分区组件存在`,
    )
  }
})

test('分区图标名与 Element Plus 图标库一一对应', async () => {
  const icons = await import('@element-plus/icons-vue')
  for (const s of SETTINGS_SECTIONS) {
    assert.ok(icons[s.icon], `${s.id} 图标 ${s.icon} 不存在`)
  }
  const page = readSrc('../src/components/settings/SettingsPage.vue')
  assert.ok(page.includes('const sectionIcons ='), '设置页按名称解析分区图标')
})

test('环境推荐图标与品牌图标资源完整', () => {
  assert.ok(ENV_ICON_OPTIONS.length >= 8)
  assert.equal(new Set(ENV_ICON_OPTIONS).size, ENV_ICON_OPTIONS.length)
  for (const ic of ENV_ICON_OPTIONS) assert.ok(ic.length <= 16, ic)
  const services = readSrc('../src/components/settings/SettingsServices.vue')
  assert.ok(services.includes('ENV_ICON_OPTIONS') && services.includes('svc-icon-pick'), '环境图标提供可视化选择器')
  const html = readSrc('../index.html')
  assert.ok(html.includes('favicon.svg') && html.includes('favicon.ico'), '页面声明品牌图标')
  assert.ok(existsSync(new URL('../public/favicon.svg', import.meta.url)))
  assert.ok(existsSync(new URL('../public/favicon.ico', import.meta.url)))
  assert.ok(existsSync(new URL('../../assets/log-viewer.ico', import.meta.url)))
  assert.ok(existsSync(new URL('../../assets/log-viewer.svg', import.meta.url)))
  const hub = readSrc('../../launcher-hub.import.json')
  assert.ok(hub.includes('assets\\\\log-viewer.ico'), 'Launcher Hub 清单使用品牌图标')
})

test('colorLabels 覆盖全部预设色板键', () => {
  for (const [name, theme] of Object.entries(THEMES)) {
    for (const key of Object.keys(theme.colors)) {
      assert.ok(colorLabels[key], `${name}.${key} 缺标签`)
    }
  }
  assert.equal(Object.keys(colorLabels).length, Object.keys(THEMES.dark.colors).length)
})

test('logColorLabels 与日志 token 键一一对应', () => {
  assert.deepEqual(Object.keys(logColorLabels), LOG_TOKEN_KEYS)
  assert.equal(Object.keys(logColorLabels).length, 14)
  for (const label of Object.values(logColorLabels)) assert.ok(label && label.length >= 2)
})

test('fontOptions 与 DEFAULTS 字体一致且无重复项', () => {
  assert.equal(
    fontOptions.ui[0],
    "-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif",
  )
  assert.equal(fontOptions.log[0], "Consolas,'Courier New','Microsoft YaHei',monospace")
  for (const list of Object.values(fontOptions)) {
    assert.ok(list.length >= 2)
    assert.equal(new Set(list).size, list.length)
  }
})

test('sizeOptions 覆盖默认字号 / 行高且取值合法', () => {
  assert.ok(sizeOptions.base.includes('14px'))
  assert.ok(sizeOptions.log.includes('13px'))
  assert.ok(sizeOptions.lh.includes('1.65'))
  for (const [group, list] of Object.entries(sizeOptions)) {
    assert.ok(list.length >= 3, `${group} 选项过少`)
    assert.equal(new Set(list).size, list.length)
    for (const value of list) {
      assert.match(value, group === 'lh' ? /^\d+(\.\d+)?$/ : /^\d+px$/, `${group} ${value}`)
    }
  }
})

test('上下文区间合法，行为分区沿用同一区间源', () => {
  for (const [key, { min, max }] of Object.entries(CONTEXT_LIMITS)) {
    assert.ok(min <= max, `${key} 区间`)
    assert.ok(CONTEXT_CONFIG[key] >= min && CONTEXT_CONFIG[key] <= max, `${key} 默认值`)
  }
  const behavior = readSrc('../src/components/settings/SettingsBehavior.vue')
  for (const key of ['initialLines', 'lazyStep', 'maxLinesPerSide']) {
    assert.ok(behavior.includes(`CONTEXT_LIMITS.${key}.min`), `${key} min 绑定`)
    assert.ok(behavior.includes(`CONTEXT_LIMITS.${key}.max`), `${key} max 绑定`)
  }
})

test('设置页保留草稿提交 / 激活重取语义与布局 2 结构', () => {
  const page = readSrc('../src/components/settings/SettingsPage.vue')
  assert.ok(page.includes('settings.commit(snapshot(draft))'))
  assert.ok(page.includes('onActivated('), '切回页面应重取草稿')
  assert.ok(page.includes('role="tablist"') && page.includes('role="tab"'), '顶部横向 Tab')
  assert.ok(page.includes('v-show="activeSection === s.id"'), '一次只显示当前板块')
  assert.ok(!page.includes('IntersectionObserver'), '不再使用滚动锚点高亮')
  assert.ok(!page.includes('scrollIntoView'), '不再按锚点滚动')
  assert.ok(page.includes('sectionComponents[s.component]'), '分区按常量动态挂载')
  assert.ok(!page.includes("s.id === 'config'"), '不再按 id 硬编码分区分支')
  assert.ok(!page.includes('activeElement.blur()'), '不再使用 DOM 失焦 hack')
  assert.ok(page.includes("logTheme: 'auto'"), '草稿含日志主题字段')
  assert.ok(page.includes('logColors: source.logColors'), 'snapshot / copyInto 带 logColors')
  assert.ok(page.includes('pickLogTheme'), '日志主题预设由页面统一处理')

  const appearance = readSrc('../src/components/settings/SettingsAppearance.vue')
  assert.ok(appearance.includes('el-segmented'), '外观内二级分段')
  assert.ok(appearance.includes('SettingsSiteTheme') && appearance.includes('SettingsLogTheme'))
  for (const f of ['SettingsSiteTheme.vue', 'SettingsLogTheme.vue']) {
    assert.ok(
      existsSync(new URL(`../src/components/settings/${f}`, import.meta.url)),
      `${f} 存在`,
    )
  }
  const site = readSrc('../src/components/settings/SettingsSiteTheme.vue')
  assert.ok(site.includes('type="button"') && site.includes(':aria-pressed'))
  const log = readSrc('../src/components/settings/SettingsLogTheme.vue')
  assert.ok(log.includes('resolveLogPalette'), '日志主题走统一解析')
  assert.ok(log.includes('el-color-picker') && log.includes('logColorLabels'), '14 色逐项自定义')
  assert.ok(log.includes('LOG_THEME_OPTIONS'), '预设卡片来自常量')

  const navigation = readSrc('../src/composables/useNavigation.js')
  assert.ok(navigation.includes("'settings'"), '?view=settings 应被接受')
  assert.ok(navigation.includes('openSettingsSection'), '支持直达设置页更新板块')
  const app = readSrc('../src/App.vue')
  assert.ok(app.includes('SettingsPage'))
  assert.ok(!app.includes('SettingsModal'), '弹窗不再常驻挂载')
})

test('更新分区具备检查 / 确认 / 进度轮询 / 回滚 / 刷新提示', () => {
  const update = readSrc('../src/components/settings/SettingsUpdate.vue')
  assert.ok(update.includes('useVersionCheck'), '复用版本检查状态')
  assert.ok(update.includes('UPDATE_APPLY_API') && update.includes('UPDATE_ROLLBACK_API'))
  assert.ok(update.includes('UPDATE_STATUS_API') && update.includes('UPDATE_STATUS_POLL_MS'))
  assert.ok(update.includes('isActiveUpdatePhase'), '按阶段轮询')
  assert.ok(update.includes('确认更新') && update.includes('确认回滚'), '更新与回滚均需显式确认')
  assert.ok(update.includes('刷新页面'), '更新完成后提示刷新加载新界面')
  assert.ok(update.includes('pollDown') && update.includes('等待恢复'), '服务重启窗口继续重试')
  assert.ok(update.includes('booted'), 'keep-alive 首次挂载不重复 boot')
  assert.ok(update.includes('renderMarkdown') && update.includes('v-html="notesHtml"'), '更新说明按 Markdown 渲染')
  assert.ok(update.includes('el-progress') && update.includes('el-dialog') && update.includes('el-alert'), '更新板块复用 Element Plus 组件')
  assert.ok(update.includes('updateRunning') && update.includes('upd-running-dialog') && update.includes('submitting'), '确认后立即常驻显示正在更新弹窗')

  const nav = readSrc('../src/components/nav/NavPrimary.vue')
  assert.ok(nav.includes('openUpdate') && nav.includes('openSettingsSection'), '侧栏徽标直达更新板块')
  assert.ok(!nav.includes('GITHUB_TAGS_PAGE'), '不再跳转外部标签页')
  assert.ok(nav.includes('update.start') && nav.includes('有更新 v'), '启动检查并在版本号旁展示有更新提示')
  const versionComp = readSrc('../src/composables/useVersionCheck.js')
  assert.ok(versionComp.includes('VERSION_CHECK_INTERVAL_MS') && versionComp.includes('setInterval'))
  assert.ok(versionComp.includes('visibilitychange'), '后台标签页切回时按缓存补查')

  const page = readSrc('../src/components/settings/SettingsPage.vue')
  assert.ok(page.includes('sectionIcons[s.icon]') && page.includes('selectSection'), '设置页按名称渲染分区图标并支持板块切换')
})

test('服务管理分区具备环境/服务 CRUD 与保存热重载编排', () => {
  const services = readSrc('../src/components/settings/SettingsServices.vue')
  assert.ok(services.includes('useLogsConfigAdmin'))
  assert.ok(services.includes('applyEnvironment') && services.includes('applyService'))
  assert.ok(services.includes('removeEnvironment') && services.includes('removeService'))
  assert.ok(services.includes('新增环境') && services.includes('添加服务'))
  assert.ok(services.includes('确认删除') && services.includes('至少保留一个环境'))
  assert.ok(services.includes('hostsExtra') === false && services.includes('extraHosts'))
  assert.ok(services.includes('el-dialog') && services.includes('添加服务') && services.includes('保存服务'), '服务编辑/添加使用弹窗')
  assert.ok(!services.includes('服务地址覆盖') && !services.includes('URL 路径风格') && !services.includes('urlStyle'), '不再提供服务级 baseUrl 与 urlStyle')
  assert.ok(services.includes('MRO 直链') && services.includes('currentEnv.mro'), '已有环境 mro 需只读展示')
  assert.ok(services.includes('新增环境暂不提供配置'), '新增环境不要求适配 mro')
  const admin = readSrc('../src/composables/useLogsConfigAdmin.js')
  assert.ok(admin.includes('/api/config/export') && admin.includes('/api/config/import'))
  assert.ok(admin.includes('reloadConfig') && admin.includes('reload?.()'))
  const logs = readSrc('../src/composables/useLogs.js')
  assert.ok(logs.includes('async function reloadConfig'))
  const navigation = readSrc('../src/composables/useNavigation.js')
  assert.ok(navigation.includes('reconcileConfigSelection'))
})

test('日志聚合 MRO 直链在日志窗口展示内容并可新标签打开', () => {
  const tree = readSrc('../src/components/nav/NavEnvModuleTree.vue')
  assert.ok(tree.includes('nav.mro.length') && tree.includes('MRO 直链'))
  assert.ok(tree.includes('nav.openMro') && tree.includes('nav.mroIndex'))
  assert.ok(tree.includes('item.url') && tree.includes('target="_blank"'))
  const viewer = readSrc('../src/components/viewer/LogViewer.vue')
  assert.ok(viewer.includes('fetchMroLog') && viewer.includes('nav.currentMro'))
  assert.ok(viewer.includes('原始直链') && viewer.includes('applyLogData'))
  const drawer = readSrc('../src/components/viewer/LogToolsDrawer.vue')
  assert.ok(drawer.includes('!nav.currentMro'), 'MRO 模式隐藏普通日志文件区')
  const dashboard = readSrc('../src/components/dashboard/Dashboard.vue')
  assert.ok(dashboard.includes('nav.openMro') && dashboard.includes('mro-out'), '仪表盘直达日志窗口并保留外部入口')
  const services = readSrc('../src/components/settings/SettingsServices.vue')
  assert.ok(services.includes('nav.openMro'))

  const transfer = readSrc('../src/composables/useConfigTransfer.js')
  assert.ok(transfer.includes('logTheme') && transfer.includes('logColors'), '配置归档需保留日志主题与自定义日志色板')
  assert.ok(transfer.includes('useLogsConfigAdmin') && transfer.includes("load?.({ force: true })"), '导入服务配置后刷新管理面板内存副本')
})
