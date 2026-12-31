<template>
  <section
    ref="rootRef"
    class="tools-drawer"
    :class="{ pinned: tools.drawerPinned.value, open }"
    :data-open="open ? 'true' : 'false'"
    :aria-hidden="open ? 'false' : 'true'"
    aria-label="日志搜索工具"
  >
    <header class="dw-hd">
      <div class="dw-title">
        <span class="ui-eyebrow">Search tools</span>
        <h2>搜索与过滤</h2>
        <p>过滤隐藏行 · 高亮只染色 · 查找定位并跳转</p>
      </div>
      <div class="dw-actions">
        <el-tooltip
          :content="tools.drawerPinned.value ? '取消固定（可收起）' : '固定展开'"
          placement="left"
          :show-after="400"
        >
          <button
            type="button"
            class="ui-icon-btn"
            :class="{ on: tools.drawerPinned.value }"
            :aria-label="tools.drawerPinned.value ? '取消固定工具区' : '固定展开工具区'"
            :aria-pressed="tools.drawerPinned.value"
            @click="tools.drawerPinned.value ? tools.unpinDrawer() : tools.pinDrawer()"
          ><el-icon><Unlock v-if="tools.drawerPinned.value" /><Lock v-else /></el-icon></button>
        </el-tooltip>
        <el-tooltip v-if="!tools.drawerPinned.value" content="收起工具区" placement="left" :show-after="400">
          <button
            type="button"
            class="ui-icon-btn"
            aria-label="收起工具区"
            @click="tools.closeDrawer()"
          ><el-icon><ArrowRight /></el-icon></button>
        </el-tooltip>
      </div>
      <div class="dw-chips">
        <span v-if="filterCount" class="ui-chip ui-chip--accent">{{ filterCount }} 个过滤条件</span>
        <span v-if="tools.matches.value.length" class="ui-chip ui-chip--accent">
          查找 {{ tools.matches.value.length }} 处
        </span>
        <span v-if="resultCount != null" class="ui-chip">{{ resultCount }} 行可见</span>
      </div>
    </header>

    <div class="dw-body">
      <div class="dw-rows">
      <div class="dw-row" data-tool="filter">
        <span class="dw-label">过滤</span>
        <div class="dw-content"><LogFilterBar ref="filterBarRef" :result-count="resultCount" /></div>
      </div>
      <div class="dw-row" data-tool="highlight">
        <span class="dw-label">高亮</span>
        <div class="dw-content"><LogHighlightBar ref="highlightBarRef" /></div>
      </div>
      <div class="dw-row" data-tool="find">
        <span class="dw-label">查找</span>
        <div class="dw-content">
          <LogFindBar ref="findBarRef" @step="(delta) => emit('step', delta)" />
        </div>
      </div>
      <div v-if="!nav.currentMro" class="dw-row" data-tool="files">
        <span class="dw-label">日志文件</span>
        <div class="dw-content">
          <LogHistoryBar
            :date-filter="dateFilter"
            :selected-file="selectedFile"
            :log-files="logFiles"
            :filtered-log-files="filteredLogFiles"
            :files-loading="filesLoading"
            :cached-files="cachedFiles"
            :cache-stats="cacheStats"
            :cacheTailMB="cacheTailMB"
            :index-hint="indexHint"
            :rule-hint="ruleHint"
            @update:dateFilter="(v) => emit('update:dateFilter', v)"
            @update:selectedFile="(v) => emit('update:selectedFile', v)"
            @change="(v) => emit('change-file', v)"
            @refresh="emit('refresh-files')"
            @open-cache="emit('open-cache')"
          />
        </div>
      </div>
      </div>
    </div>

    <footer class="dw-foot">
      <span class="foot-sum">
        <b>{{ filterCount }}</b> 条件 ·
        <b>{{ highlightCount }}</b> 高亮 ·
        <b>{{ matchCount }}</b> 处匹配<template v-if="dateActive"> · 已筛日期</template><template v-if="fileSwitched"> · 已切换文件</template> ·
        可见 <b>{{ visibleCount }}</b> 行
      </span>
      <button
        type="button"
        class="clear-all"
        :disabled="!clearInfo.count"
        :title="clearInfo.tooltip"
        aria-label="清空全部条件"
        @click="clearAll"
      >
        <svg
          class="ca-icon"
          viewBox="0 0 24 24"
          width="14"
          height="14"
          fill="none"
          stroke="currentColor"
          stroke-width="1.9"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M4 15l8-8 7 7-5 5H8z" />
          <path d="M9.5 10.5l5 5" />
          <path d="M9 20h11" />
        </svg>
        <span>清空全部</span>
        <span v-if="clearInfo.count" class="ca-count">{{ clearInfo.count }}</span>
      </button>
    </footer>

    <Transition name="dw-toast">
      <div v-if="toastTip" class="dw-toast" role="status">{{ toastTip }}</div>
    </Transition>
  </section>
</template>

<script setup>
/**
 * 日志工具抽屉：过滤 / 独立高亮 / 查找定位 / 历史文件四个分区。
 * 容器只做布局与开合；历史文件状态仍由 LogViewer 持有（v-model 透传）。
 * 常驻渲染 + open 状态类：既保留 LogFilterBar 的编辑草稿，又能做滑入滑出过渡。
 */
import { computed, ref, watch, onMounted, onBeforeUnmount } from 'vue'
import { Lock, Unlock, ArrowRight } from '@element-plus/icons-vue'
import { useLogSearchTools } from '../../composables/useLogSearchTools'
import { useLogViewFilters } from '../../composables/useLogViewFilters'
import { useNavigation } from '../../composables/useNavigation'
import { shouldAutoCollapse } from '../../utils/toolDrawerState'
import { defaultLogFile } from '../../utils/logFileFilter'
import { clearableSummary } from '../../utils/searchToolsClear'
import LogFilterBar from './LogFilterBar.vue'
import LogHighlightBar from './LogHighlightBar.vue'
import LogFindBar from './LogFindBar.vue'
import LogHistoryBar from './LogHistoryBar.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  dateFilter: { type: String, default: '' },
  selectedFile: { type: String, default: '' },
  logFiles: { type: Array, default: () => [] },
  filteredLogFiles: { type: Array, default: () => [] },
  filesLoading: { type: Boolean, default: false },
  cachedFiles: { type: Object, default: () => ({}) },
  cacheStats: { type: Object, default: null },
  /** 当前尾部下载大小（MB），仅用于缓存标签悬停说明 */
  cacheTailMB: { type: Number, default: 0 },
  indexHint: { type: String, default: '' },
  ruleHint: { type: String, default: '' },
  resultCount: { type: Number, default: null },
})

const emit = defineEmits([
  'update:dateFilter',
  'update:selectedFile',
  'change-file',
  'refresh-files',
  'open-cache',
  'step',
])

const tools = useLogSearchTools()
const { textFilters, clearTextFilters } = useLogViewFilters()
const nav = useNavigation()
const rootRef = ref(null)
const findBarRef = ref(null)
const filterBarRef = ref(null)
const highlightBarRef = ref(null)
const filterCount = computed(() => textFilters.value.length)
const highlightCount = computed(() => tools.highlightTerms.value.length)
const matchCount = computed(() => tools.matches.value.length)
const visibleCount = computed(() => props.resultCount ?? 0)
const activeFile = computed(() => defaultLogFile(props.logFiles, ''))
const dateActive = computed(() => !!String(props.dateFilter || '').trim())
const fileSwitched = computed(() => !!activeFile.value && !!props.selectedFile && props.selectedFile !== activeFile.value)

/** 「清空全部」角标与悬停说明：「隐藏 SQL / AND-OR / 固定态」不计入、不重置 */
const clearInfo = computed(() => clearableSummary({
  filters: filterCount.value,
  highlights: highlightCount.value,
  findActive: !!String(tools.findQuery.value || '').trim(),
  dateActive: dateActive.value,
  fileSwitched: fileSwitched.value,
}))

const toastTip = ref('')
let toastTimer = 0
function showToast(msg) {
  toastTip.value = msg
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { toastTip.value = '' }, 1600)
}

/** 清空过滤 / 高亮 / 查找 / 日期 / 文件选择与草稿；不动隐藏 SQL、AND-OR、抽屉固定态与过滤历史记录 */
function clearAll() {
  if (!clearInfo.value.count) return
  clearTextFilters()
  tools.clearHighlights()
  tools.clearFind()
  filterBarRef.value?.reset?.()
  highlightBarRef.value?.reset?.()
  emit('update:dateFilter', '')
  const target = activeFile.value
  if (target && props.selectedFile !== target) {
    emit('update:selectedFile', target)
    emit('change-file', target)
  }
  showToast('已清空全部条件')
}

/** 主工具条开关交给自身 toggle；Element Plus 的下拉/日期/弹层 teleport 到 body，不算外部 */
function isOutsideDrawer(target) {
  if (!(target instanceof Element)) return false
  if (rootRef.value?.contains(target)) return false
  // 抽屉开关与状态栏置顶/置底按钮不算外部点击
  return !target.closest('[data-drawer-toggle], [data-scroll-nav], .el-popper, .el-overlay')
}

function collapseIfNeeded({ view = nav.view, inside = true } = {}) {
  if (shouldAutoCollapse(
    { open: tools.drawerOpen.value, pinned: tools.drawerPinned.value },
    { view, inside },
  )) tools.closeDrawer()
}

/** 未固定时点击外部自动缩回；固定态保持常驻 */
function onDocPointerDown(ev) {
  if (nav.view !== 'viewer') return
  collapseIfNeeded({ inside: !isOutsideDrawer(ev.target) })
}

watch(
  () => nav.view,
  (view) => collapseIfNeeded({ view, inside: true }),
)

function focusFind() {
  findBarRef.value?.focus?.()
}

onMounted(() => document.addEventListener('pointerdown', onDocPointerDown, true))
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocPointerDown, true)
  clearTimeout(toastTimer)
})

defineExpose({ focusFind })
</script>

<style scoped>
/* 右侧浮层抽屉：自右向左滑入，覆盖日志区但不遮工具栏与状态条 */
.tools-drawer {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 30;
  width: min(384px, 92%);
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--bd);
  border-radius: var(--r) 0 0 var(--r);
  background: var(--grad-glow), var(--grad-surface), var(--s1);
  box-shadow: var(--sh-2);
  transform: translateX(100%);
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
  transition:
    transform var(--dur-slow) var(--ease),
    opacity var(--dur) var(--ease),
    visibility var(--dur-slow);
}
.tools-drawer.open {
  transform: translateX(0);
  opacity: 1;
  visibility: visible;
  pointer-events: auto;
}
.tools-drawer.pinned { box-shadow: inset 3px 0 0 var(--ac), var(--sh-2) }

/* 头部固定，标题与操作同排，计数芯片独占一行 */
.dw-hd {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--sp-2);
  padding: 12px 14px 10px;
  border-bottom: 1px solid color-mix(in srgb, var(--bd) 65%, transparent);
}
.dw-title { display: flex; align-items: baseline; gap: var(--sp-2); min-width: 0 }
.dw-title .ui-eyebrow { display: none }
.dw-title p { display: none }
.dw-title h2 {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 13px;
  font-weight: 700;
  color: var(--t1);
  margin: 0;
  white-space: nowrap;
}
.dw-title h2::before {
  content: '';
  width: 3px;
  height: 13px;
  border-radius: 2px;
  background: var(--ac);
  flex: none;
}
.dw-chips { display: flex; flex-wrap: wrap; gap: var(--sp-1); width: 100% }
.dw-actions { display: flex; align-items: center; gap: 6px; margin-left: auto }
.dw-actions .ui-icon-btn { border-radius: 9px }
.dw-actions .ui-icon-btn.on { color: var(--ac); border-color: var(--ac); background: var(--surf-active) }

/* 内容区独立滚动，四个分区各占一整行 */
.dw-body { flex: 1; min-height: 0; overflow-y: auto; padding: 14px }
.dw-rows { display: flex; flex-direction: column; gap: 14px }
.dw-row {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 9px;
  min-width: 0;
  padding-bottom: 14px;
  border-bottom: 1px solid color-mix(in srgb, var(--bd) 50%, transparent);
}
.dw-row:last-child { border-bottom: 0; padding-bottom: 0 }
.dw-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: .05em;
  text-transform: uppercase;
  color: var(--t2);
  white-space: nowrap;
}
.dw-label::before {
  content: '';
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex: none;
}
.dw-row[data-tool="filter"] .dw-label::before {
  background: var(--ac);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--ac) 18%, transparent);
}
.dw-row[data-tool="highlight"] .dw-label::before {
  background: var(--trc);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--trc) 18%, transparent);
}
.dw-row[data-tool="find"] .dw-label::before {
  background: var(--warn);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--warn) 18%, transparent);
}
.dw-row[data-tool="files"] .dw-label::before {
  background: var(--info);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--info) 18%, transparent);
}
.dw-content { min-width: 0 }
/* 各分区自带的说明行与重复 label 与外层标签重复，浮层内隐藏 */
.dw-rows :deep(.hl-hint),
.dw-rows :deep(.find-hint),
.dw-rows :deep(.fb-label) { display: none }
/* 「N 行可见」已由头部 chip 展示，隐藏条内重复计数 */
.tools-drawer .dw-rows :deep(.fb-count) { display: none }
/* 索引/规则提示改由 title 承载，避免撑高 */
.tools-drawer .dw-rows :deep(.hist-cache),
.tools-drawer .dw-rows :deep(.hist-rule) { display: none }
.tools-drawer .dw-rows :deep(.hist-date) { width: 140px }
.tools-drawer .dw-rows :deep(.hist-sel) { flex: 1 1 100%; min-width: 0; width: auto }
/* 384px 浮层内让主输入独占一行、操作按钮换行右对齐，避免输入框被挤到极窄 */
.dw-content :deep(.fb-input),
.dw-content :deep(.hl-input) { flex: 1 1 100%; min-width: 0 }
.dw-content :deep(.find-box) { flex: 1 1 100%; min-width: 0 }
.dw-content :deep(.hist-sel) { flex: 1 1 100%; min-width: 0 }
/* 过滤历史面板改为内联展开，避免被 .dw-body 的滚动区裁切 */
.tools-drawer :deep(.fb-panel) {
  position: static;
  margin-top: var(--sp-2);
  max-height: 220px;
  box-shadow: none;
}

/* ── 清空全部按钮（位置 2：底部吸底操作栏） ── */
.clear-all {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex: none;
  white-space: nowrap;
  height: 30px;
  padding: 0 11px;
  border-radius: 9px;
  border: 1px solid color-mix(in srgb, var(--err) 38%, transparent);
  background: color-mix(in srgb, var(--err) 11%, transparent);
  color: var(--err);
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all .15s;
  position: relative;
}
.clear-all:hover:not(:disabled) {
  background: color-mix(in srgb, var(--err) 20%, transparent);
  border-color: color-mix(in srgb, var(--err) 55%, transparent);
}
.clear-all:active:not(:disabled) { transform: scale(.97) }
.clear-all:disabled {
  opacity: .42;
  cursor: not-allowed;
  color: var(--t3);
  border-color: var(--bd);
  background: var(--s2);
}
.clear-all .ca-count {
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 700;
  line-height: 17px;
  background: color-mix(in srgb, var(--err) 22%, transparent);
  color: var(--err);
  text-align: center;
}
.clear-all:disabled .ca-count {
  background: color-mix(in srgb, var(--bd) 70%, transparent);
  color: var(--t3);
}
.clear-all .ca-icon { flex: none }

/* 位置 2：底部吸底操作栏（汇总 + 清空全部） */
.dw-foot {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-top: 1px solid color-mix(in srgb, var(--bd) 65%, transparent);
  background: color-mix(in srgb, var(--s2) 55%, var(--s1));
}
.dw-foot .foot-sum {
  flex: 1;
  min-width: 0;
  font-size: 11.5px;
  color: var(--t3);
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.dw-foot .foot-sum b { color: var(--t2); font-weight: 600 }
.dw-foot .clear-all { height: 32px; padding: 0 13px; border-radius: 9px }

/* 清空后的轻提示（抽屉内底部浮出） */
.dw-toast {
  position: absolute;
  left: 50%;
  bottom: 64px;
  transform: translateX(-50%);
  z-index: 20;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--s1) 92%, var(--info) 8%);
  border: 1px solid color-mix(in srgb, var(--info) 45%, var(--bd));
  color: var(--info);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  box-shadow: var(--sh-2);
  animation: dw-toast-in .18s ease-out;
}
@keyframes dw-toast-in {
  from { opacity: 0; transform: translate(-50%, 6px) }
  to { opacity: 1; transform: translate(-50%, 0) }
}
.dw-toast-enter-active,
.dw-toast-leave-active { transition: opacity .16s ease; }
.dw-toast-enter-from,
.dw-toast-leave-to { opacity: 0 }

@media (max-width: 1200px) {
  .tools-drawer { width: min(340px, 92%) }
}
@media (max-width: 900px) {
  .tools-drawer { width: 92% }
  .dw-body { padding: var(--sp-2) }
  .tools-drawer .dw-rows :deep(.hist-sel) { flex-basis: 100% }
}
</style>
