<template>
  <div class="settings-page">
    <header class="set-hero ui-surface">
      <div class="hero-copy">
        <span class="ui-eyebrow">Preferences / 偏好设置</span>
        <h1>让日志中心<span class="ui-grad-text">更适合你</span></h1>
        <p>站点主题、日志主题、字体、阅读行为与版本更新按板块分页设置，另可导入导出配置。偏好改动先编辑为草稿，保存后才会应用到全站；离开本页不会写入。</p>
      </div>
      <div class="hero-side">
        <span class="ui-chip" :class="dirty ? 'ui-chip--warn' : 'ui-chip--ok'">
          <i class="ui-dot" :class="dirty ? 'ui-dot--warn' : 'ui-dot--ok'" />
          {{ dirty ? '有未保存的更改' : '设置已同步' }}
        </span>
        <span class="ui-chip ui-chip--accent">{{ themeLabel }}主题</span>
        <span class="ui-chip ui-chip--accent">日志 · {{ logThemeText }}</span>
      </div>
    </header>

    <div class="set-tabs" role="tablist" aria-label="设置分区">
      <button
        v-for="s in sections"
        :id="`settings-tab-${s.id}`"
        :key="s.id"
        type="button"
        role="tab"
        class="set-tab"
        :class="{ on: activeSection === s.id }"
        :aria-selected="activeSection === s.id"
        :aria-controls="`settings-panel-${s.id}`"
        :tabindex="activeSection === s.id ? 0 : -1"
        :title="s.hint"
        @click="selectSection(s.id)"
        @keydown="onTabKeydown"
      >
        <el-icon :size="15"><component :is="sectionIcons[s.icon]" /></el-icon>
        <span>{{ s.label }}</span>
      </button>
    </div>

    <section
      v-for="s in sections"
      v-show="activeSection === s.id"
      :id="`settings-panel-${s.id}`"
      :key="s.id"
      class="set-card ui-surface"
      role="tabpanel"
      :aria-labelledby="`settings-tab-${s.id}`"
    >
      <header class="card-head">
        <span class="card-icon">
          <el-icon :size="18"><component :is="sectionIcons[s.icon]" /></el-icon>
        </span>
        <div class="card-title">
          <h2>{{ s.title }}</h2>
          <p>{{ s.desc }}</p>
        </div>
      </header>
      <div class="card-body">
        <component :is="sectionComponents[s.component]" v-bind="propsFor(s)" />
      </div>
    </section>

    <footer class="set-bar">
      <div class="bar-note">
        <el-button link @click="onReset">恢复默认</el-button>
        <span>{{ dirty ? '草稿尚未写入，离开本页不会保存' : '当前设置已与本地存储同步' }}</span>
      </div>
      <div class="bar-actions">
        <el-button :disabled="!dirty" @click="onDiscard">放弃更改</el-button>
        <el-button type="primary" :disabled="!dirty" @click="onSave">保存设置</el-button>
      </div>
    </footer>
  </div>
</template>

<script setup>
/**
 * SettingsPage —— 独立设置视图（keep-alive 内）
 * 布局：顶部横向 Tab 切换四个板块，一次只显示当前板块；「外观」板块内再用二级分段
 * 切「站点主题 / 日志主题」（见 SettingsAppearance）。
 * 草稿只在本组件：进入页面时从 settings.cfg 深拷贝一次，切走即丢弃，不误写入。
 * 保存仍走 settings.commit()，保留 apply/save/onCommit(needsReload) 契约。
 */
import { reactive, computed, ref, onMounted, onActivated, onDeactivated, onBeforeUnmount, nextTick, watch } from 'vue'
import { MagicStick, EditPen, Operation, Connection, Box, Download } from '@element-plus/icons-vue'
import { useSettings } from '../../composables/useSettings'
import { useToast } from '../../composables/useToast'
import { useNavigation } from '../../composables/useNavigation'
import { clampContextConfig } from '../../constants/logContextConfig'
import { LOG_LIMITS } from '../../constants/logLimits'
import { applyLogTheme, logThemeLabel } from '../../constants/themes'
import { SETTINGS_SECTIONS } from '../../constants/settingsOptions'

// 分区组件按文件名自动发现：新增分区只需放一个 Settings*.vue 并在 SETTINGS_SECTIONS 声明
const modules = import.meta.glob(['./Settings*.vue', '!./SettingsPage.vue'], { eager: true })
const sectionComponents = Object.fromEntries(
  Object.entries(modules).map(([path, mod]) => [
    path.split('/').pop().replace('.vue', ''),
    mod.default,
  ]),
)
// 只引入 SETTINGS_SECTIONS 用到的图标，避免整包体积膨胀
const sectionIcons = { MagicStick, EditPen, Operation, Connection, Box, Download }

const settings = useSettings()
const toast = useToast()
const nav = useNavigation()
const sections = SETTINGS_SECTIONS

/** 按 SETTINGS_SECTIONS 的 props 声明装配入参，避免把无关属性落到分区根元素 */
function propsFor(section) {
  const props = {}
  if (section.props.draft) props.draft = draft
  if (section.props.themes) props.themes = settings.THEMES
  if (section.props.update) props.onUpdate = onSectionUpdate
  return props
}

const draft = reactive({
  theme: 'dark',
  colors: {},
  logTheme: 'auto',
  logColors: null,
  logBase: '',
  fonts: {},
  sizes: {},
  behavior: {},
})
const validSection = (id) => sections.some((s) => s.id === id)
const activeSection = ref(validSection(nav.settingsSection) ? nav.settingsSection : sections[0].id)

function ensureTabVisible(id) {
  nextTick(() => {
    const el = document.getElementById(`settings-tab-${id}`)
    const bar = el?.parentElement
    if (!el || !bar) return
    const left = el.offsetLeft
    const right = left + el.offsetWidth
    if (left < bar.scrollLeft) bar.scrollLeft = left
    else if (right > bar.scrollLeft + bar.clientWidth) bar.scrollLeft = right - bar.clientWidth
  })
}

function selectSection(id) {
  if (!validSection(id)) return
  activeSection.value = id
  nav.setSettingsSection?.(id)
  ensureTabVisible(id)
}

// 侧栏「有更新」通过地址栏 / 导航状态直达「更新」板块
watch(() => nav.settingsSection, (id) => {
  if (validSection(id) && id !== activeSection.value) {
    activeSection.value = id
    ensureTabVisible(id)
  }
})

function snapshot(source) {
  return JSON.parse(JSON.stringify({
    theme: source.theme,
    colors: source.colors,
    logTheme: source.logTheme,
    logColors: source.logColors,
    fonts: source.fonts,
    sizes: source.sizes,
    behavior: source.behavior,
  }))
}

function copyInto(target, source) {
  target.theme = source.theme
  Object.assign(target.colors, source.colors)
  target.logTheme = source.logTheme
  target.logColors = source.logColors ? { ...source.logColors } : null
  // 自定义日志主题「基于哪个预设」只是草稿内的展示信息，不落盘
  target.logBase = ''
  Object.assign(target.fonts, source.fonts)
  Object.assign(target.sizes, source.sizes)
  Object.assign(target.behavior, source.behavior)
}

function hydrateDraft() {
  copyInto(draft, snapshot(settings.cfg))
}

const dirty = computed(() =>
  JSON.stringify(snapshot(draft)) !== JSON.stringify(snapshot(settings.cfg)))
const themeLabel = computed(() => settings.THEMES[draft.theme]?.name || '自定义')
const logThemeText = computed(() => logThemeLabel(draft.logTheme))

function pickTheme(key) {
  const theme = settings.THEMES[key]
  if (!theme) return
  draft.theme = key
  Object.assign(draft.colors, JSON.parse(JSON.stringify(theme.colors)))
}

/** 日志主题预设：跟随站点不存自定义色；其余预设把色板拷进草稿，保存时一并落盘 */
function pickLogTheme(key) {
  const next = applyLogTheme(key)
  if (next) Object.assign(draft, next)
}

function onSectionUpdate(payload = {}) {
  if (payload.theme) pickTheme(payload.theme)
  if (payload.logTheme) pickLogTheme(payload.logTheme)
}

/** 顶部 Tab 键盘导航：左右方向键切换板块，Home / End 跳首尾（roving tabindex） */
function onTabKeydown(e) {
  const idx = sections.findIndex((s) => s.id === activeSection.value)
  let next = null
  if (e.key === 'ArrowRight') next = (idx + 1) % sections.length
  else if (e.key === 'ArrowLeft') next = (idx - 1 + sections.length) % sections.length
  else if (e.key === 'Home') next = 0
  else if (e.key === 'End') next = sections.length - 1
  if (next == null) return
  e.preventDefault()
  selectSection(sections[next].id)
  nextTick(() => document.getElementById(`settings-tab-${sections[next].id}`)?.focus())
}

function clampBehavior() {
  const b = draft.behavior
  // 行数与尾部大小都不设上限，只保证是 >=1 的整数
  const rawTailMB = Number(b.tailMB)
  b.tailMB = Number.isFinite(rawTailMB)
    ? Math.max(LOG_LIMITS.tailMB.min, Math.round(rawTailMB))
    : LOG_LIMITS.tailMB.default
  b.foldMaxLines = Math.min(50000, Math.max(1, Number(b.foldMaxLines) || 5))
  const ctx = clampContextConfig({
    initialLines: b.contextInitialLines,
    lazyStep: b.contextLazyStep,
    maxLinesPerSide: b.contextMaxLines,
  })
  b.contextInitialLines = ctx.initialLines
  b.contextLazyStep = ctx.lazyStep
  b.contextMaxLines = ctx.maxLinesPerSide
}

async function onSave() {
  // 让 InputNumber 失焦时的 v-model 更新先落地（无需手动触发 DOM 失焦）
  await nextTick()
  clampBehavior()
  settings.commit(snapshot(draft))
  toast.success('设置已保存', '主题与参数已应用到全站')
}

function onDiscard() {
  hydrateDraft()
  toast.info('已放弃未保存的更改')
}

function onReset() {
  copyInto(draft, snapshot(settings.DEFAULTS))
  toast.info('已恢复默认值', '点击「保存设置」后生效')
}

// 首次挂载与每次从 keep-alive 激活都重取草稿：切走即丢弃，绝不自动写入
// 订阅 settings 的提交广播：保存或「导入配置」写入 settings 段都会触发，
// 此时把草稿重置为当前 cfg（= 刚导入/保存的值），既立即生效又消除「未保存」误报。
let stopCommit = null
function syncDraftFromCommit() { hydrateDraft() }

onMounted(() => { hydrateDraft() })
onActivated(() => {
  hydrateDraft()
  if (validSection(nav.settingsSection)) {
    activeSection.value = nav.settingsSection
    ensureTabVisible(nav.settingsSection)
  }
  if (!stopCommit) stopCommit = settings.onCommit(syncDraftFromCommit)
})
onDeactivated(() => {
  stopCommit?.()
  stopCommit = null
})
onBeforeUnmount(() => {
  stopCommit?.()
  stopCommit = null
})
</script>

<style scoped>
.settings-page {
  flex: 1; min-height: 0; overflow-y: auto;
  display: flex; flex-direction: column; gap: var(--sp-4);
  padding: var(--sp-5) var(--sp-6) var(--sp-6);
}
/* 内容超高时整页滚动，不能把首块压扁裁掉标题 */
.settings-page > * { flex-shrink: 0 }

.set-hero {
  display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between;
  gap: var(--sp-4); padding: var(--sp-5) var(--sp-6);
  border-radius: var(--r-xl); overflow: hidden;
  background: var(--grad-glow), var(--grad-surface), var(--s1);
  box-shadow: var(--sh-2);
}
.set-hero::after {
  content: ''; position: absolute; right: -40px; top: -90px;
  width: 280px; height: 280px; border-radius: 50%;
  background: var(--grad-accent); opacity: .08; pointer-events: none;
}
.hero-copy { position: relative; z-index: 1; min-width: 0 }
.hero-copy h1 {
  font-size: 30px; font-weight: 760; letter-spacing: -.01em;
  margin: 6px 0 var(--sp-2); color: var(--t1);
}
.hero-copy p {
  font-size: var(--fs-sm); color: var(--t2); line-height: 1.7; max-width: 560px;
}
.hero-side {
  position: relative; z-index: 1;
  display: flex; gap: var(--sp-2); flex-wrap: wrap;
}

/* 顶部横向 Tab：吸顶在滚动容器顶端，窄屏可横向滚动 */
.set-tabs {
  position: sticky; top: 0; z-index: 6;
  display: flex; gap: 2px; overflow-x: auto;
  padding: 4px 2px 0;
  background: var(--bg);
  border-bottom: 1px solid var(--bd);
  scrollbar-width: none;
}
.set-tabs::-webkit-scrollbar { display: none }
.set-tab {
  position: relative; display: inline-flex; align-items: center; gap: 7px; white-space: nowrap;
  padding: 10px 14px 12px; border: 0; border-radius: var(--r) var(--r) 0 0;
  background-color: transparent; color: var(--t2);
  font-family: inherit; font-size: 13px; font-weight: 600; cursor: pointer;
  /* 与左侧标签一致：镂空图标下不做底色过渡，避免明暗插值闪烁 */
  transition: none;
}
.set-tab:hover { color: var(--t1); background-color: var(--surf-hover) }
.set-tab.on { color: var(--ac) }
.set-tab.on::after {
  content: ''; position: absolute; left: 10px; right: 10px; bottom: -1px; height: 2px;
  border-radius: 2px 2px 0 0; background: var(--grad-accent);
}
.set-tab:focus-visible { outline: 2px solid var(--ac); outline-offset: -2px }

.set-card { padding: var(--sp-5); border-radius: var(--r-lg) }
.card-head {
  display: flex; align-items: center; gap: var(--sp-3);
  padding-bottom: var(--sp-4); margin-bottom: var(--sp-4);
  border-bottom: 1px solid var(--bd);
}
.card-icon {
  width: 38px; height: 38px; flex-shrink: 0;
  display: grid; place-items: center; border-radius: var(--r);
  color: var(--ac); background: color-mix(in srgb, var(--ac) 14%, transparent);
  border: 1px solid color-mix(in srgb, var(--ac) 22%, transparent);
  box-shadow: inset 0 1px 0 var(--hi);
}
.card-title h2 { font-size: var(--fs-lg); font-weight: 650; color: var(--t1) }
.card-title p { font-size: var(--fs-xs); color: var(--t3); margin-top: 3px }

.set-bar {
  position: sticky; bottom: 0; z-index: 5; margin-top: auto;
  display: flex; align-items: center; justify-content: space-between;
  flex-wrap: wrap; gap: var(--sp-3); padding: var(--sp-3) var(--sp-4);
  border: 1px solid var(--bd); border-radius: var(--r-lg);
  background: var(--grad-surface), var(--s1);
  box-shadow: var(--sh-2);
}
.bar-note {
  display: flex; align-items: center; gap: var(--sp-3);
  font-size: var(--fs-xs); color: var(--t3);
}
.bar-actions { display: flex; gap: var(--sp-2) }

@media (max-width: 900px) {
  .settings-page { padding: var(--sp-4) }
  .set-hero { padding: var(--sp-4) }
  .hero-copy h1 { font-size: var(--fs-xl) }
  .set-card { padding: var(--sp-4) }
  .set-bar { flex-direction: column; align-items: stretch }
  .bar-actions { justify-content: flex-end }
}
</style>
