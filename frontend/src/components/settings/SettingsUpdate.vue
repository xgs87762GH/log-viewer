<template>
  <div class="upd-panel">
    <div class="upd-status-row">
      <span class="ui-chip" :class="chipClass">
        <i class="ui-dot" :class="dotClass" />
        {{ statusText }}
      </span>
      <span class="upd-sub">
        当前版本 v{{ APP_VERSION }}
        <template v-if="serverVersion && serverVersion !== APP_VERSION"> · 服务端已是 v{{ serverVersion }}</template>
      </span>
      <span v-if="update.checkedAt" class="upd-sub">上次检查 {{ fmtTime(update.checkedAt) }}</span>
    </div>

    <el-alert v-if="update.reason" class="upd-reason-alert" :title="update.reason" type="warning" :closable="false" show-icon />

    <section v-if="update.notes" class="upd-notes-wrap">
      <header class="upd-head">
        <h3>更新说明</h3>
        <span v-if="update.latest">v{{ update.latest }}</span>
      </header>
      <div v-if="update.notes" class="upd-notes upd-md" v-html="notesHtml"></div>
    </section>

    <div class="upd-actions">
      <el-button :disabled="phaseActive" :loading="update.checking" @click="onCheck">检查更新</el-button>
      <el-button
        v-if="canApply"
        type="primary"
        :disabled="phaseActive"
        @click="confirmMode = 'apply'"
      >
        更新到 v{{ update.latest }}
      </el-button>
      <el-button
        v-if="canRollback"
        :disabled="phaseActive"
        @click="confirmMode = 'rollback'"
      >
        回滚到 v{{ rollbackTarget }}
      </el-button>
      <a class="upd-link" :href="update.releaseUrl || GITHUB_RELEASE_PAGE" target="_blank" rel="noopener noreferrer">
        查看发布页
      </a>
    </div>

    <p v-if="update.available && !update.canUpdate && update.reason" class="upd-tip">
      当前版本可以提示更新，但发布包暂不可用；可前往发布页手动下载，或使用离线包。
    </p>

    <el-dialog
      :model-value="Boolean(confirmMode)"
      width="min(520px, 92vw)"
      :title="confirmMode === 'apply' ? '确认更新' : '确认回滚'"
      class="upd-confirm-dialog"
      @update:model-value="(v) => { if (!v) confirmMode = '' }"
    >
      <p v-if="confirmMode === 'apply'" class="upd-confirm-text">
        确认更新到 <strong>v{{ update.latest }}</strong>？更新期间服务会短暂停止并自动重启；
        本地配置（config/*.json）、.env、data/ 与 backup/ 不会被覆盖，新版本启动失败会自动回滚。
      </p>
      <p v-else class="upd-confirm-text">
        确认回滚到 <strong>v{{ rollbackTarget }}</strong>？服务会短暂重启，本地配置与数据保留。
      </p>
      <template #footer>
        <el-button type="primary" :loading="submitting" :disabled="phaseActive" @click="confirmAction">
          {{ confirmMode === 'apply' ? '确认更新' : '确认回滚' }}
        </el-button>
        <el-button :disabled="submitting || phaseActive" @click="confirmMode = ''">取消</el-button>
      </template>
    </el-dialog>

    <!-- 更新进行中的常驻弹窗：从点击确认起持续显示阶段、进度与日志，直到终态 -->
    <el-dialog
      :model-value="updateRunning"
      width="min(540px, 92vw)"
      :title="actionMode === 'rollback' || status.phase === 'rolled_back' ? '正在回滚' : '正在更新'"
      class="upd-running-dialog"
      :close-on-click-modal="false"
      :close-on-press-escape="false"
      :show-close="false"
      align-center
    >
      <div class="upd-running-body">
        <el-progress :percentage="activePercent" :stroke-width="10" />
        <p class="upd-running-phase">{{ dialogPhaseLabel }}</p>
        <p class="upd-running-msg">{{ dialogMessage }}</p>
        <pre v-if="status.log" class="upd-log upd-running-log">{{ status.log }}</pre>
        <p class="upd-running-tip">服务会短暂重启，请勿关闭页面；本地配置与数据将保留。</p>
      </div>
    </el-dialog>

    <div v-if="status.phase === 'downloading'" class="upd-dl">
      <el-progress :percentage="downloadPercent" :stroke-width="8" />
      <span v-if="downloadText" class="upd-sub">{{ downloadText }}</span>
    </div>

    <section v-if="showProgress" class="upd-progress ui-surface">
      <header class="upd-progress-head">
        <strong>{{ phaseLabel }}</strong>
        <span v-if="progressMessage" class="upd-sub">{{ progressMessage }}</span>
      </header>
      <p v-if="status.error" class="upd-error">{{ status.error }}</p>
      <pre v-if="status.log" class="upd-log">{{ status.log }}</pre>
    </section>

    <div v-if="reloadNeeded" class="upd-reload ui-surface">
      <span>服务端版本已变为 v{{ serverVersion }}，刷新页面以加载新界面。</span>
      <el-button type="primary" @click="reloadPage">刷新页面</el-button>
    </div>
  </div>
</template>

<script setup>
/**
 * 版本更新分区 —— 检查 / 安装 / 进度 / 回滚。
 * 检查走 useVersionCheck（与侧栏提示共享状态）；安装与回滚调用后端 /api/update/*。
 * 更新期间服务会重启：轮询失败的短暂窗口显示「等待服务恢复」并继续重试。
 */
import { computed, ref, onMounted, onActivated, onDeactivated, onBeforeUnmount } from 'vue'
import { useVersionCheck } from '../../composables/useVersionCheck'
import { useToast } from '../../composables/useToast'
import { requestJson } from '../../utils/apiClient'
import { isActiveUpdatePhase } from '../../utils/versionCheck'
import { renderMarkdown } from '../../utils/markdown'
import {
  UPDATE_APPLY_API, UPDATE_ROLLBACK_API, UPDATE_STATUS_API,
  UPDATE_PHASE_LABELS, GITHUB_RELEASE_PAGE,
} from '../../constants/versionCheck'
import { VERSION_CHECK_TIMEOUT_MS, UPDATE_STATUS_POLL_MS } from '../../constants/timing'
import { APP_VERSION } from '../../constants/version'

const update = useVersionCheck()
const toast = useToast()
const notesHtml = computed(() => renderMarkdown(update.notes))

const status = ref({ phase: 'idle', currentVersion: APP_VERSION, log: '' })
const confirmMode = ref('')
const actionMode = ref('')
const submitting = ref(false)
const polling = ref(false)
const pollDown = ref(false)

let pollTimer = 0
let pollStartedAt = 0
let alive = true
let booted = false
const POLL_MAX_MS = 5 * 60 * 1000

const serverVersion = computed(() => status.value.currentVersion || '')
const phaseLabel = computed(() => UPDATE_PHASE_LABELS[status.value.phase] || '处理中…')
const progressMessage = computed(() => pollDown.value ? '服务正在重启，等待恢复…' : (status.value.message || ''))
const phaseActive = computed(() => submitting.value || polling.value || isActiveUpdatePhase(status.value.phase))
const updateRunning = computed(() => phaseActive.value)
const PHASE_PERCENT = {
  queued: 10, verifying: 55, extracting: 65, backing_up: 75,
  stopping: 80, replacing: 85, starting: 90, health_checking: 95,
}
const activePercent = computed(() => {
  if (submitting.value) return 5
  if (status.value.phase === 'downloading') return Math.max(5, downloadPercent.value)
  return PHASE_PERCENT[status.value.phase] ?? 20
})
const dialogPhaseLabel = computed(() => submitting.value ? '正在提交更新任务…' : phaseLabel.value)
const dialogMessage = computed(() => submitting.value
  ? '正在请求后端启动更新，请稍候…'
  : (progressMessage.value || '更新进行中，请稍候…'))
const canApply = computed(() =>
  update.available && update.canUpdate && !phaseActive.value
  && update.latest !== APP_VERSION && !reloadNeeded.value)
const canRollback = computed(() =>
  Boolean(status.value.canRollback) && !phaseActive.value && status.value.phase !== 'rolled_back')
const rollbackTarget = computed(() =>
  status.value.rollbackTo || status.value.fromVersion || '上一版本')
const showProgress = computed(() =>
  Boolean(status.value.phase && status.value.phase !== 'idle') || Boolean(status.value.log))
const downloadPercent = computed(() => {
  const p = Number(status.value.percent)
  return Number.isFinite(p) ? Math.max(0, Math.min(100, Math.round(p))) : 0
})
const downloadText = computed(() => {
  const done = Number(status.value.downloadedBytes) || 0
  const total = Number(status.value.totalBytes) || 0
  const mb = (n) => `${(n / (1024 * 1024)).toFixed(1)} MB`
  return total > 0 ? `${mb(done)} / ${mb(total)}` : (done > 0 ? mb(done) : '')
})
const reloadNeeded = computed(() =>
  Boolean(serverVersion.value) && serverVersion.value !== APP_VERSION)

const statusText = computed(() => {
  if (submitting.value) return '正在启动更新…'
  if (pollDown.value && polling.value) return '服务正在重启…'
  const p = status.value.phase || 'idle'
  if (p === 'done') return '更新完成，请刷新页面'
  if (p === 'rolled_back') return '已回滚到旧版本'
  if (p === 'failed') return '更新失败'
  if (isActiveUpdatePhase(p)) return UPDATE_PHASE_LABELS[p] || '更新中…'
  if (update.checking) return '正在检查更新…'
  if (update.status === 'available') return `发现新版本 v${update.latest}`
  if (update.status === 'up-to-date') return '已是最新版本'
  if (update.status === 'unavailable') return '暂无法检查更新'
  return '尚未检查更新'
})

const chipClass = computed(() => {
  if (status.value.phase === 'failed' || update.status === 'unavailable') return 'ui-chip--warn'
  if (status.value.phase === 'done' || status.value.phase === 'rolled_back') return 'ui-chip--ok'
  if (update.status === 'available' || phaseActive.value) return 'ui-chip--warn'
  return 'ui-chip--ok'
})
const dotClass = computed(() => chipClass.value === 'ui-chip--warn' ? 'ui-dot--warn' : 'ui-dot--ok')

function fmtTime(ms) {
  const d = new Date(Number(ms) || 0)
  return Number.isNaN(d.getTime()) ? '—' : d.toLocaleString()
}

async function refreshStatus() {
  try {
    const data = await requestJson(UPDATE_STATUS_API, {
      timeoutMs: 4000,
      cache: 'no-store',
    })
    if (data && typeof data === 'object') status.value = data
    pollDown.value = false
    return true
  } catch {
    pollDown.value = true
    return false
  }
}

function stopPolling() {
  polling.value = false
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = 0
  }
}

async function pollOnce() {
  if (!alive) return
  await refreshStatus()
  if (!alive) return
  if (polling.value && Date.now() - pollStartedAt > POLL_MAX_MS) {
    stopPolling()
    toast.error('更新等待超时', '请查看 .runtime/update.log 或稍后刷新页面')
    return
  }
  const phase = status.value.phase
  if (polling.value) {
    if (phase === 'done') {
      stopPolling()
      toast.success('更新完成', '请刷新页面以加载新版本界面')
      return
    }
    if (phase === 'failed' || phase === 'rolled_back') {
      stopPolling()
      if (phase === 'failed') toast.error('更新失败', status.value.error || status.value.message || '')
      else toast.info('已回滚到旧版本', status.value.message || '')
      return
    }
  }
  if (polling.value) {
    pollTimer = setTimeout(pollOnce, UPDATE_STATUS_POLL_MS)
  }
}

function startPolling() {
  if (polling.value) return
  polling.value = true
  pollDown.value = false
  pollStartedAt = Date.now()
  clearTimeout(pollTimer)
  pollTimer = setTimeout(pollOnce, UPDATE_STATUS_POLL_MS)
}

async function onCheck() {
  confirmMode.value = ''
  await update.check({ force: true })
  await refreshStatus()
  if (update.status === 'available') {
    if (update.canUpdate) toast.info('发现新版本', `最新版本 v${update.latest}，可在线更新`)
    else toast.warn('发现新版本', update.reason || '暂不支持自助更新')
  } else if (update.status === 'up-to-date') {
    toast.success('已是最新版本', `当前 v${APP_VERSION}`)
  } else {
    toast.warn('暂无法检查更新', update.reason || '请检查网络或稍后重试')
  }
}

async function confirmAction() {
  const mode = confirmMode.value
  if (!mode || submitting.value) return
  confirmMode.value = ''
  actionMode.value = mode
  submitting.value = true
  try {
    const res = await requestJson(mode === 'apply' ? UPDATE_APPLY_API : UPDATE_ROLLBACK_API, {
      method: 'POST',
      body: {},
      timeoutMs: VERSION_CHECK_TIMEOUT_MS,
    })
    if (res?.state) status.value = res.state
    toast.info(
      mode === 'apply' ? '已开始更新' : '已开始回滚',
      mode === 'apply' ? '服务会短暂重启，请勿关闭页面' : '正在恢复备份并重启服务',
    )
    startPolling()
  } catch (err) {
    toast.error(mode === 'apply' ? '无法开始更新' : '无法开始回滚', err?.message || String(err))
    await refreshStatus()
  } finally {
    submitting.value = false
  }
}

function reloadPage() {
  window.location.reload()
}

async function boot() {
  // keep-alive 首次挂载会同时触发 mounted 与 activated：用 booted 防抖，只初始化一次
  if (booted) return
  booted = true
  alive = true
  update.check()
  const ok = await refreshStatus()
  if (ok && isActiveUpdatePhase(status.value.phase) && alive) startPolling()
}

onMounted(boot)
onActivated(boot)
onDeactivated(() => {
  alive = false
  booted = false
  stopPolling()
})
onBeforeUnmount(() => {
  alive = false
  booted = false
  stopPolling()
})
</script>

<style scoped>
.upd-panel { display: flex; flex-direction: column; gap: var(--sp-4) }
.upd-status-row {
  display: flex; align-items: center; flex-wrap: wrap; gap: var(--sp-2);
  padding: var(--sp-3); border: 1px solid var(--bd); border-radius: var(--r-sm);
  background: var(--s2); color: var(--t2); font-size: var(--fs-sm);
}
.upd-sub { color: var(--t3); font-size: var(--fs-xs) }
.upd-reason-alert { border-radius: var(--r-sm) }
.upd-dl { display: flex; flex-direction: column; gap: var(--sp-1) }
.upd-tip { margin: 0; color: var(--t3); font-size: var(--fs-xs); line-height: 1.6 }
.upd-notes-wrap {
  padding: var(--sp-4); border: 1px solid var(--bd); border-radius: var(--r);
  background: var(--s1);
}
.upd-head { display: flex; align-items: baseline; gap: var(--sp-3); margin-bottom: var(--sp-3) }
.upd-head h3 { margin: 0; font-size: var(--fs-md); color: var(--t1) }
.upd-head span { color: var(--t3); font-size: var(--fs-xs) }
.upd-notes {
  margin: 0; max-height: 360px; overflow: auto; word-break: break-word;
  color: var(--t2); font-size: var(--fs-sm); line-height: 1.7;
}
.upd-actions { display: flex; align-items: center; flex-wrap: wrap; gap: var(--sp-3) }
.upd-link { color: var(--ac); font-size: var(--fs-sm); text-decoration: none }
.upd-link:hover { text-decoration: underline }
.upd-confirm-text { margin: 0; color: var(--t2); font-size: var(--fs-sm); line-height: 1.7 }
.upd-running-body { display: flex; flex-direction: column; gap: var(--sp-2) }
.upd-running-phase { margin: var(--sp-2) 0 0; color: var(--t1); font-size: var(--fs-md); font-weight: 600 }
.upd-running-msg { margin: 0; color: var(--t2); font-size: var(--fs-sm); line-height: 1.6 }
.upd-running-tip { margin: 0; color: var(--t3); font-size: var(--fs-xs); line-height: 1.6 }
.upd-running-log { max-height: 180px }
.upd-progress {
  display: flex; flex-direction: column; gap: var(--sp-2);
  padding: var(--sp-4); border-radius: var(--r);
}
.upd-progress-head { display: flex; align-items: baseline; flex-wrap: wrap; gap: var(--sp-3) }
.upd-progress-head strong { color: var(--t1); font-size: var(--fs-md) }
.upd-error { margin: 0; color: var(--err); font-size: var(--fs-sm); line-height: 1.6; word-break: break-word }
.upd-log {
  margin: 0; max-height: 220px; overflow: auto; padding: var(--sp-3);
  border: 1px solid var(--bd); border-radius: var(--r-sm); background: var(--s2);
  color: var(--t2); font-size: var(--fs-xs); line-height: 1.6; white-space: pre-wrap; word-break: break-word;
}
.upd-reload {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: var(--sp-3);
  padding: var(--sp-3) var(--sp-4); border-radius: var(--r-sm); color: var(--t1); font-size: var(--fs-sm);
}
@media (max-width: 900px) {
  .upd-reload { align-items: flex-start; flex-direction: column }
}
</style>
