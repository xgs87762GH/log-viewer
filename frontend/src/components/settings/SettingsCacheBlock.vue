<template>
  <div class="cache-block">
    <p class="group-label">本地缓存</p>

    <div class="field">
      <div class="field-label">
        <span>缓存总上限</span>
        <small>已用 {{ fmtMB(stats?.bytes) }} / 共 {{ stats?.files ?? 0 }} 个文件；超限按最久未访问淘汰到 90%</small>
      </div>
      <el-input-number
        v-model="form.maxGB"
        :min="LIMITS.maxGB[0]"
        :max="LIMITS.maxGB[1]"
        :step="1"
        :precision="1"
        controls-position="right"
        aria-label="缓存总上限"
      />
      <span class="unit">GB</span>
    </div>

    <div class="field">
      <div class="field-label">
        <span>过期时间</span>
        <small>超过该天数未访问的缓存自动清理；0 表示不过期</small>
      </div>
      <el-input-number
        v-model="form.ttlDays"
        :min="LIMITS.ttlDays[0]"
        :max="LIMITS.ttlDays[1]"
        :step="1"
        controls-position="right"
        aria-label="缓存过期天数"
      />
      <span class="unit">天</span>
    </div>

    <div class="field">
      <div class="field-label">
        <span>单文件上限</span>
        <small>随「尾部下载」只升不降：调大尾部会放宽上限，调小不会缩小已缓存文件</small>
      </div>
      <span class="cache-ro">{{ fmtMB(stats?.maxFileBytes) }}</span>
      <span class="unit">只读</span>
    </div>

    <div class="field">
      <div class="field-label">
        <span>清理缓存</span>
        <small>删除本机全部缓存文件；下次打开历史日志需重新从线上拉取</small>
      </div>
      <span class="cache-grow" />
      <el-button
        size="small"
        type="danger"
        plain
        :loading="clearing"
        :disabled="!stats?.files"
        @click="confirmOpen = true"
      >清空全部缓存</el-button>
    </div>

    <div class="cache-actions">
      <span class="cache-note">
        <el-icon><InfoFilled /></el-icon>
        缓存设置独立保存在服务端，修改后立即生效，不随「保存设置」草稿一起提交
      </span>
      <el-button
        size="small"
        type="primary"
        :disabled="!dirty"
        :loading="saving"
        @click="saveConfig"
      >保存缓存设置</el-button>
    </div>

    <el-dialog
      v-model="confirmOpen"
      title="清空全部本地缓存"
      width="420px"
      append-to-body
    >
      <p class="cache-confirm-text">
        将删除本机全部 {{ stats?.files ?? 0 }} 个缓存文件，释放 {{ fmtMB(stats?.bytes) }}；
        下次打开历史日志需重新从线上拉取。此操作不可恢复。
      </p>
      <template #footer>
        <el-button :disabled="clearing" @click="confirmOpen = false">取消</el-button>
        <el-button type="danger" :loading="clearing" @click="clearAll">确认清空</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 本地缓存设置块：展示占用 / 单文件上限，可改总上限与过期天数，提供「清空全部缓存」。
 * 缓存配置在服务端（config/cache.json），与设置页其它草稿字段相互独立、即时保存。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { InfoFilled } from '@element-plus/icons-vue'
import { requestJson } from '../../utils/apiClient'
import { formatMegabytes } from '../../utils/format'
import { useLogCache } from '../../composables/useLogCache'
import { useToast } from '../../composables/useToast'

/** 与服务端 logcache.CONFIG_LIMITS 保持一致；默认值取服务端 cache.json */
const LIMITS = { maxGB: [0.1, 200], ttlDays: [0, 3650] }
const DEFAULTS = { maxGB: 8, ttlDays: 30 }

const toast = useToast()
const cacheState = useLogCache()
const stats = computed(() => cacheState.stats.value)

const form = reactive({ maxGB: DEFAULTS.maxGB, ttlDays: DEFAULTS.ttlDays })
const saving = ref(false)
const clearing = ref(false)
const confirmOpen = ref(false)

/** 表单与当前服务端值是否有差异 */
const dirty = computed(() => {
  const s = stats.value
  if (!s) return false
  return Number(form.maxGB) !== Number(s.maxGB) || Number(form.ttlDays) !== Number(s.ttlDays)
})

function fmtMB(n) {
  return formatMegabytes(n)
}

/** 用服务端统计回填表单与展示值 */
function syncForm(s) {
  if (!s) return
  form.maxGB = Number.isFinite(Number(s.maxGB)) ? Number(s.maxGB) : DEFAULTS.maxGB
  form.ttlDays = Number.isFinite(Number(s.ttlDays)) ? Number(s.ttlDays) : DEFAULTS.ttlDays
}

async function refresh() {
  const s = await cacheState.refreshStats()
  syncForm(s)
}

async function saveConfig() {
  if (!dirty.value || saving.value) return
  saving.value = true
  try {
    const res = await requestJson('/api/cache/config', {
      method: 'POST',
      body: { maxGB: Number(form.maxGB), ttlDays: Number(form.ttlDays) },
    })
    if (res?.stats) cacheState.stats.value = res.stats
    syncForm(res?.stats)
    toast.success('缓存设置已保存', `总上限 ${form.maxGB} GB，过期 ${form.ttlDays} 天`)
  } catch (e) {
    toast.error('保存缓存设置失败', e?.message || String(e))
  } finally {
    saving.value = false
  }
}

async function clearAll() {
  if (clearing.value) return
  clearing.value = true
  try {
    const res = await requestJson('/api/cache/clear', { method: 'POST' })
    cacheState.invalidate()
    cacheState.files.value = {}
    await refresh()
    confirmOpen.value = false
    toast.success(
      '已清空本地缓存',
      `删除 ${res?.removed ?? 0} 个缓存文件，释放 ${fmtMB(res?.bytes)}`,
    )
  } catch (e) {
    toast.error('清空缓存失败', e?.message || String(e))
  } finally {
    clearing.value = false
  }
}

onMounted(() => {
  void refresh()
})
</script>

<style scoped>
.group-label {
  font-size: var(--fs-sm); font-weight: 700; color: var(--t2);
  margin: var(--sp-5) 0 var(--sp-1);
}
.field {
  display: grid; grid-template-columns: 180px minmax(0, 1fr) auto;
  gap: var(--sp-4); align-items: center;
  padding: var(--sp-3) 0; border-bottom: 1px solid var(--bd);
}
.field:last-of-type { border-bottom: 0 }
.field-label { display: flex; flex-direction: column; gap: 3px; min-width: 0 }
.field-label span { font-size: var(--fs-sm); font-weight: 650; color: var(--t1) }
.field-label small { font-size: var(--fs-xs); color: var(--t3); line-height: 1.5 }
.unit { font-size: var(--fs-sm); color: var(--t3); white-space: nowrap }
.cache-ro { font-size: var(--fs-sm); font-weight: 650; color: var(--t1); font-variant-numeric: tabular-nums }
.cache-grow { min-width: 0 }
.cache-actions {
  display: flex; align-items: center; justify-content: space-between;
  gap: var(--sp-3); flex-wrap: wrap;
  margin-top: var(--sp-3); padding: var(--sp-3) var(--sp-4);
  border: 1px solid var(--bd); border-radius: var(--r);
  background: var(--s2);
}
.cache-note {
  display: inline-flex; align-items: flex-start; gap: var(--sp-2);
  font-size: var(--fs-xs); color: var(--t2); line-height: 1.6;
}
.cache-note .el-icon { color: var(--ac); flex: none; margin-top: 2px }
.cache-confirm-text { font-size: var(--fs-sm); color: var(--t2); line-height: 1.7; margin: 0 }
@media (max-width: 900px) {
  .field { grid-template-columns: 1fr auto; gap: var(--sp-2) }
  .field-label { grid-column: 1 / -1 }
}
</style>
