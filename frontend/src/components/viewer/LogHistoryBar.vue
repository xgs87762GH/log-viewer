<template>
  <div class="hist-row" :title="[dateFilter && !filteredLogFiles.length ? '该日期无归档' : '', indexHint, ruleHint].filter(Boolean).join(' · ') || undefined">
    <el-date-picker
      :model-value="dateFilter"
      type="date"
      size="small"
      class="hist-date"
      placeholder="按日期筛"
      value-format="YYYY-MM-DD"
      clearable
      @update:model-value="(v) => emit('update:dateFilter', v)"
    />
    <el-select
      :model-value="selectedFile"
      size="small"
      class="hist-sel"
      filterable
      placeholder="选择文件（可输入日期检索）"
      :loading="filesLoading"
      @update:model-value="(v) => emit('update:selectedFile', v)"
      @change="(v) => emit('change', v)"
    >
      <el-option
        v-for="f in filteredLogFiles"
        :key="f.name"
        :label="optionLabel(f)"
        :value="f.name"
      >
        <span class="file-opt">
          <span>{{ optionLabel(f) }}</span>
          <el-tag v-if="f.active" size="small" type="success" effect="plain">活跃</el-tag>
          <el-tooltip
            v-else-if="tagFor(f.name)"
            :content="titleFor(f.name)"
            placement="top"
            :show-after="300"
          >
            <el-tag
              size="small"
              effect="plain"
              class="opt-cache"
              :class="{ 'opt-cache--full': tagFor(f.name).full }"
            >{{ tagFor(f.name).text }}</el-tag>
          </el-tooltip>
        </span>
      </el-option>
    </el-select>
    <el-tooltip content="强制全量扫描目录并更新本地索引" placement="top" :show-after="400">
      <button
        type="button"
        class="ui-icon-btn hist-refresh"
        :disabled="filesLoading"
        aria-label="重新探测"
        @click="emit('refresh')"
      ><el-icon :class="{ 'is-loading': filesLoading }"><Refresh /></el-icon></button>
    </el-tooltip>
    <span class="ui-chip">{{ filteredLogFiles.length }}/{{ logFiles.length }} 个文件</span>
    <button
      v-if="hitSummary.count"
      type="button"
      class="ui-chip hist-cache-chip"
      :title="cacheHint"
      @click="emit('open-cache')"
    >
      本地命中 {{ hitSummary.count }} 个 · 共 {{ fmtSize(hitSummary.bytes) }}
    </button>
    <span v-if="dateFilter && !filteredLogFiles.length" class="hist-cache">该日期无归档</span>
    <span v-if="indexHint" class="hist-cache" :title="indexHint">{{ indexHint }}</span>
    <span v-if="ruleHint" class="ui-chip hist-rule" :title="ruleHint">{{ ruleHint }}</span>
  </div>
</template>

<script setup>
/** 历史文件区：从 LogViewer 顶部搬入抽屉，状态仍由父组件持有 */
import { computed } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { formatBytes, formatMegabytes } from '../../utils/format'
import { cacheTag, cacheTagTitle, cacheSummary } from '../../utils/cacheLabel'

const props = defineProps({
  dateFilter: { type: String, default: '' },
  selectedFile: { type: String, default: '' },
  logFiles: { type: Array, default: () => [] },
  /** 已缓存到本地的文件：name -> { size, totalSize, full, lastAccess } */
  cachedFiles: { type: Object, default: () => ({}) },
  /** 全局缓存用量：{ files, bytes, maxBytes, ... } */
  cacheStats: { type: Object, default: null },
  /** 当前「尾部下载」设置（MB），仅用于标签悬停说明 */
  tailMB: { type: Number, default: 0 },
  filteredLogFiles: { type: Array, default: () => [] },
  filesLoading: { type: Boolean, default: false },
  indexHint: { type: String, default: '' },
  ruleHint: { type: String, default: '' },
})

const emit = defineEmits([
  'update:dateFilter',
  'update:selectedFile',
  'change',
  'refresh',
  'open-cache',
])

function optionLabel(f) {
  // 时间来自目录页（精确到分钟）；旧索引无 mtime 时回退到文件名里的日期
  const when = f.mtime || f.date || ''
  const base = f.active
    ? `当前（${f.name}）`
    : (f.idx != null && f.idx > 0 ? `${when} #${f.idx}` : (when || f.name))
  // 大小同样来自目录 HTML，仅做展示；目录未给出时为空
  return f.size ? `${base} · ${f.size}` : base
}

function fmtMB(n) {
  return formatMegabytes(n)
}

/** 命中合计用通用字节格式：小文件显示 KB，避免 99KB 被取整成 0 MB */
function fmtSize(n) {
  return formatBytes(n)
}

/** 某个文件的缓存标签：整份→「本地」，尾部→「50M/300M」；未缓存返回 null */
function tagFor(name) {
  return cacheTag(props.cachedFiles && props.cachedFiles[name])
}

function titleFor(name) {
  return cacheTagTitle(props.cachedFiles && props.cachedFiles[name], props.tailMB)
}

/** 当前列表可命中的文件数与已缓存大小合计（与下拉标签一致） */
const hitSummary = computed(() => cacheSummary(props.cachedFiles))

/** 缓存用量的完整说明：命中数 + 总占用 + 上限（LRU 容量） */
const cacheHint = computed(() => {
  const s = props.cacheStats
  if (!s) return '点击去设置清理本地缓存'
  return `本地缓存共 ${s.files} 个，占用 ${fmtMB(s.bytes)} / 上限 ${fmtMB(s.maxBytes)}；点击去设置清理`
})
</script>

<style scoped>
.opt-cache { margin-left: 6px; font-variant-numeric: tabular-nums }
.opt-cache--full { color: var(--ac); border-color: color-mix(in srgb, var(--ac) 45%, var(--bd)) }
.hist-cache-chip {
  flex: none;
  cursor: pointer;
  font-family: inherit;
  color: inherit;
  border: 1px solid var(--bd);
  background: var(--s2);
}
.hist-cache-chip:hover { border-color: color-mix(in srgb, var(--ac) 45%, var(--bd)); color: var(--ac) }
.hist-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}
.hist-date { width: 140px; flex-shrink: 0 }
.hist-sel { width: 100%; min-width: 0; flex: 1 1 100% }
.hist-row :deep(.el-date-editor) { height: 32px }
.hist-row :deep(.el-input__wrapper),
.hist-row :deep(.el-select__wrapper) {
  min-height: 32px;
  border-radius: 8px;
  background: var(--s2);
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--bd) 85%, transparent) inset;
}
.hist-row :deep(.el-input__wrapper.is-focus),
.hist-row :deep(.el-select__wrapper.is-focused) {
  box-shadow: 0 0 0 1px var(--ac) inset, 0 0 0 3px var(--ring);
}
.hist-refresh {
  border-radius: 9px;
  color: var(--ac);
  border-color: color-mix(in srgb, var(--ac) 42%, transparent);
  background: color-mix(in srgb, var(--ac) 12%, transparent);
}
.hist-refresh:hover:not(:disabled) { background: color-mix(in srgb, var(--ac) 22%, transparent) }
.hist-rule { opacity: .85; max-width: 360px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
.hist-cache { font-size: var(--fs-xs); color: var(--t3); opacity: .8 }
.file-opt { display: flex; align-items: center; justify-content: space-between; gap: var(--sp-2); width: 100% }
@media (max-width: 900px) {
  .hist-date { width: 132px }
  .hist-sel { flex-basis: 100% }
}
</style>
