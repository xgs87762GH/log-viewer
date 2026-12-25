<template>
  <div class="log-theme">
    <div class="group-head">
      <p class="group-label">日志主题预设</p>
      <span class="group-hint">{{ hint }}</span>
    </div>
    <div class="lt-grid">
      <button
        v-for="opt in presets"
        :key="opt.key"
        type="button"
        class="lt-card"
        :class="{ on: isActive(opt.key), base: isBase(opt.key) }"
        :aria-pressed="draft.logTheme === opt.key"
        @click="emit('update', { logTheme: opt.key })"
      >
        <span class="lt-thumb" :style="paletteStyle(optionPalette(opt.key))" aria-hidden="true">
          <span v-for="(row, i) in THUMB_ROWS" :key="i" class="ln" :class="row.cls">
            <span class="tx"><span class="kw">{{ row.kw }}</span> {{ row.text }}</span>
          </span>
        </span>
        <span class="lt-meta">
          <b>{{ opt.name }}</b>
          <small>{{ metaText(opt) }}</small>
        </span>
      </button>
    </div>

    <div class="preview-box">
      <div class="preview-bar">
        <span class="preview-title"><i />实时预览</span>
        <span class="preview-path">测试环境 › order-service / error.log</span>
        <span class="ui-chip ui-chip--accent preview-chip">{{ logLabel }}</span>
      </div>
      <div class="pv" :style="previewStyle">
        <div v-for="(row, i) in PREVIEW_ROWS" :key="i" class="ln" :class="row.cls">
          <span class="no">{{ i + 1 }}</span>
          <span class="tx"><span v-for="(p, j) in row.parts" :key="j" :class="p.c">{{ p.t }}</span></span>
        </div>
      </div>
    </div>

    <div class="group-head gap">
      <p class="group-label">日志自定义颜色</p>
      <span class="group-hint">调整任意颜色会切换为「自定义」日志主题</span>
    </div>
    <div class="color-grid">
      <div v-for="(label, key) in logColorLabels" :key="key" class="color-row">
        <el-color-picker
          :model-value="palette.colors[key]"
          size="small"
          :aria-label="`日志颜色 ${label}`"
          @change="(val) => onColorChange(key, val)"
        />
        <span class="color-name">{{ label }}</span>
        <code class="color-value">{{ palette.colors[key] }}</code>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 日志主题：6 张预设卡（跟随站点 + 5 套独立色板）+ 实时预览 + 14 个日志颜色逐项自定义。
 * 预览直接复用全局 .ln 日志行样式：容器内联注入 --log-* 变量即可与真实日志区同款渲染，
 * 并跟随草稿里的日志字体 / 字号 / 行高即时变化。保存前不改动全站实际主题。
 */
import { computed } from 'vue'
import {
  THEMES, LOG_THEMES, LOG_THEME_OPTIONS, resolveLogPalette, applyLogColor,
} from '../../constants/themes'
import { logColorLabels } from '../../constants/settingsOptions'
import { withAlpha } from '../../utils/color'

const props = defineProps({
  draft: { type: Object, required: true },
})
const emit = defineEmits(['update'])

const presets = LOG_THEME_OPTIONS

/** 当前草稿解析出的日志色板（预设 / 跟随站点 / 自定义统一走同一个纯函数） */
const palette = computed(() => resolveLogPalette(props.draft))

const autoName = computed(() => {
  const key = THEMES[props.draft.theme] ? props.draft.theme : 'custom'
  return key === 'warm' ? '暖色控制台' : '深色控制台'
})

const logLabel = computed(() => {
  const d = props.draft
  if (d.logTheme === 'auto') return `跟随站点 · ${autoName.value}`
  if (d.logTheme === 'custom') return d.logBase ? `自定义（基于${d.logBase}）` : '自定义'
  return LOG_THEMES[d.logTheme]?.name || '自定义'
})

const hint = computed(() => (
  props.draft.logTheme === 'custom'
    ? `当前：${logLabel.value} · 点预设可重新套用`
    : `当前：${logLabel.value}`
))

/** 自定义时高亮「基于的预设」：虚线描边 + 副标题说明 */
const baseKey = computed(() => {
  const d = props.draft
  if (d.logTheme !== 'custom' || !d.logBase) return ''
  const hit = presets.find((o) => o.name === d.logBase)
  return hit ? hit.key : ''
})
function isBase(key) { return props.draft.logTheme === 'custom' && baseKey.value === key }
function isActive(key) { return props.draft.logTheme === key || baseKey.value === key }
function metaText(opt) { return isBase(opt.key) ? '基于此预设自定义' : opt.desc }

/** 预设卡片缩略图取各自色板；「跟随站点」取按当前草稿站点解析出的 auto 色板 */
function optionPalette(key) {
  if (key === 'auto') {
    return resolveLogPalette({
      theme: props.draft.theme,
      colors: props.draft.colors,
      logTheme: 'auto',
      logColors: null,
    })
  }
  const preset = LOG_THEMES[key]
  return preset ? { theme: key, colors: preset.colors, alpha: preset.alpha } : palette.value
}

/** 色板 → 容器内联 --log-* 变量（与 useSettings.apply 注入根节点的变量同名同值） */
function paletteStyle(p) {
  const c = p.colors
  return {
    '--log-bg': c.bg, '--log-fg': c.fg, '--log-muted': c.muted, '--log-num': c.num,
    '--log-info': c.info, '--log-warn': c.warn, '--log-err': c.err, '--log-dbg': c.dbg, '--log-trc': c.trc,
    '--log-info-bg': withAlpha(c.info, p.alpha), '--log-warn-bg': withAlpha(c.warn, p.alpha),
    '--log-err-bg': withAlpha(c.err, p.alpha), '--log-dbg-bg': withAlpha(c.dbg, p.alpha),
    '--log-trc-bg': withAlpha(c.trc, p.alpha),
    '--log-sql-tag': c.sqlTag, '--log-sql-kw': c.sqlKw, '--log-sql-str': c.sqlStr,
    '--log-res': c.res, '--log-hl': c.hl,
  }
}

const previewStyle = computed(() => ({
  ...paletteStyle(palette.value),
  fontFamily: props.draft.fonts?.log,
  fontSize: props.draft.sizes?.log,
  lineHeight: props.draft.sizes?.lh,
}))

/** 改单个日志颜色：首次改动先把当前色板（预设 / 跟随站点）落成草稿副本，再切「自定义」 */
function onColorChange(key, val) {
  if (!val) return
  const next = applyLogColor(props.draft, key, val)
  if (!next) return
  Object.assign(props.draft, next)
  emit('update', { type: 'logColor', key })
}

/* ── 缩略图与实时预览的示例日志（与原型一致，覆盖级别 / SQL / 堆栈 / 结果） ── */
const THUMB_ROWS = [
  { cls: 'ln-I', kw: 'INFO', text: '订单创建成功' },
  { cls: 'ln-W', kw: 'WARN', text: '同步库存超时' },
  { cls: 'ln-E', kw: 'ERROR', text: '支付验签失败' },
]

const PREVIEW_ROWS = [
  { cls: 'ln-I', parts: [
    { c: 'ts', t: '2026-12-25 13:18:02.114' }, { c: 'kw', t: ' INFO ' }, { c: 'thr', t: '[http-nio-8080-exec-3] ' },
    { c: '', t: '订单创建成功 ' }, { c: 'res', t: 'orderId=202612250001 amount=1280.00' },
  ] },
  { cls: 'ln-I', parts: [
    { c: 'ts', t: '2026-12-25 13:18:02.287' }, { c: 'kw', t: ' INFO ' }, { c: 'thr', t: '[http-nio-8080-exec-7] ' },
    { c: 'sql-tag', t: 'SQL' }, { c: '', t: ' ' }, { c: 'sql-kw', t: 'SELECT' }, { c: '', t: ' id, order_no, status ' },
    { c: 'sql-kw', t: 'FROM' }, { c: '', t: ' t_order ' }, { c: 'sql-kw', t: 'WHERE' }, { c: '', t: ' id = ' }, { c: 'sql-str', t: '?' },
  ] },
  { cls: 'ln-I', parts: [
    { c: 'ts', t: '2026-12-25 13:18:02.288' }, { c: 'kw', t: ' INFO ' }, { c: 'thr', t: '[http-nio-8080-exec-7] ' },
    { c: 'sql-tag', t: 'SQL' }, { c: '', t: ' ==> ' }, { c: 'sql-kw', t: 'Parameters' }, { c: '', t: ': ' },
    { c: 'sql-str', t: "'202612250001'(String)" },
  ] },
  { cls: 'ln-I', parts: [
    { c: 'ts', t: '2026-12-25 13:18:02.301' }, { c: 'kw', t: ' INFO ' }, { c: 'thr', t: '[http-nio-8080-exec-7] ' },
    { c: 'sql-tag', t: 'SQL' }, { c: '', t: ' <==      ' }, { c: 'res', t: 'Total: 1' },
  ] },
  { cls: 'ln-W', parts: [
    { c: 'ts', t: '2026-12-25 13:18:03.020' }, { c: 'kw', t: ' WARN ' }, { c: 'thr', t: '[scheduling-1] ' },
    { c: '', t: '同步库存超时 ' }, { c: 'res', t: 'retry=2 cost=3012ms' },
  ] },
  { cls: 'ln-E', parts: [
    { c: 'ts', t: '2026-12-25 13:18:03.512' }, { c: 'kw', t: ' ERROR ' }, { c: 'thr', t: '[http-nio-8080-exec-9] ' },
    { c: '', t: '支付回调验签失败 ' }, { c: 'res', t: 'traceId=a91f3c' },
  ] },
  { cls: '', parts: [{ c: 'exc', t: 'java.lang.IllegalArgumentException: ' }, { c: '', t: 'sign mismatch' }] },
  { cls: '', parts: [{ c: 'stk', t: '    at com.loongair.pay.SignUtil.verify(SignUtil.java:88)' }] },
  { cls: '', parts: [{ c: 'stk', t: '    at com.loongair.pay.PayCallback.handle(PayCallback.java:142)' }] },
  { cls: 'ln-I', parts: [
    { c: 'ts', t: '2026-12-25 13:18:04.001' }, { c: 'kw', t: ' INFO ' }, { c: 'thr', t: '[http-nio-8080-exec-2] ' },
    { c: '', t: '库存扣减成功 ' }, { c: 'res', t: 'sku=LA2026 qty=2' },
  ] },
  { cls: 'ln-D', parts: [
    { c: 'ts', t: '2026-12-25 13:18:04.120' }, { c: 'kw', t: ' DEBUG ' }, { c: 'thr', t: '[http-nio-8080-exec-2] ' },
    { c: '', t: 'GET order:detail:202612250001 ' }, { c: 'res', t: 'hit=true' },
  ] },
  { cls: 'ln-T', parts: [
    { c: 'ts', t: '2026-12-25 13:18:04.230' }, { c: 'kw', t: ' TRACE ' }, { c: 'thr', t: '[http-nio-8080-exec-2] ' },
    { c: '', t: 'GET /api/order/202612250001 ' }, { c: 'res', t: '200 18ms' },
  ] },
  { cls: 'ln-W', parts: [
    { c: 'ts', t: '2026-12-25 13:18:04.512' }, { c: 'kw', t: ' WARN ' }, { c: 'thr', t: '[http-nio-8080-exec-5] ' },
    { c: '', t: '下游接口响应慢 ' }, { c: 'res', t: '404 cost=1820ms url=/pay/callback' },
  ] },
]
</script>

<style scoped>
.group-head {
  display: flex; align-items: baseline; justify-content: space-between;
  flex-wrap: wrap; gap: var(--sp-3); margin-bottom: var(--sp-3);
}
.group-head.gap { margin-top: var(--sp-5) }
.group-label {
  font-size: var(--fs-sm); font-weight: 700; color: var(--t2); letter-spacing: .02em;
}
.group-hint { font-size: var(--fs-xs); color: var(--t3); text-align: right }

.lt-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--sp-3) }
.lt-card {
  display: flex; align-items: center; gap: 10px; padding: 8px; min-width: 0;
  border-radius: var(--r-sm); border: 1px solid var(--bd); background: var(--s2);
  color: var(--t2); font-family: inherit; text-align: left; cursor: pointer;
  transition: transform var(--dur) var(--ease), border-color var(--dur) var(--ease),
              box-shadow var(--dur) var(--ease);
}
.lt-card:hover { border-color: var(--bd2); transform: translateY(-1px) }
.lt-card.on { border-color: var(--ac); box-shadow: 0 0 0 3px var(--ring) }
.lt-card.base { border-style: dashed }
.lt-card:focus-visible { outline: 2px solid var(--ac); outline-offset: 2px }
.lt-meta { display: flex; flex-direction: column; gap: 2px; min-width: 0 }
.lt-meta b { font-size: var(--fs-sm); font-weight: 650; color: var(--t1); white-space: nowrap }
.lt-card.on .lt-meta b { color: var(--ac) }
.lt-meta small {
  font-size: var(--fs-xs); color: var(--t3);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.lt-card.base .lt-meta small { color: var(--ac) }

/* 缩略日志：复用全局 .ln 着色，容器内联 --log-* 变量 + 缩小字号 */
.lt-thumb {
  flex: 0 0 94px; width: 94px; display: block; overflow: hidden;
  padding: 5px 0; border-radius: var(--r-xs);
  background: var(--log-bg);
  border: 1px solid color-mix(in srgb, var(--log-fg) 16%, transparent);
}
.lt-thumb :deep(.ln) {
  width: 100%; height: auto; min-height: 0; line-height: 1.6; font-size: 6.5px;
  border-left-width: 2px; padding-right: 3px; white-space: nowrap;
}
.lt-thumb :deep(.ln .tx) { white-space: nowrap; overflow: hidden; padding-right: 0 }

.preview-box {
  margin: var(--sp-4) 0 var(--sp-2);
  border: 1px solid var(--bd); border-radius: var(--r); overflow: hidden;
  background: var(--log-bg);
}
.preview-bar {
  display: flex; align-items: center; gap: var(--sp-3);
  padding: 8px 12px; background: var(--s1); border-bottom: 1px solid var(--bd);
}
.preview-title {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: var(--fs-xs); font-weight: 700; color: var(--t2); white-space: nowrap;
}
.preview-title i {
  width: 6px; height: 6px; border-radius: 50%;
  background: var(--info); box-shadow: 0 0 0 3px var(--info-bg);
}
.preview-path {
  font-size: var(--fs-xs); color: var(--t3); min-width: 0;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.preview-chip { margin-left: auto; flex-shrink: 0 }

/* 实时预览：颜色由容器 --log-* 变量决定，字体 / 字号 / 行高取草稿里的日志排版 */
.pv {
  padding: 8px 0 10px; overflow: hidden;
  background: var(--log-bg); color: var(--log-fg);
}
.pv :deep(.ln) {
  width: 100%; height: auto; min-height: 0;
  font-family: inherit; font-size: inherit; line-height: inherit;
  align-items: flex-start; padding-right: 10px; white-space: pre-wrap;
}
.pv :deep(.ln .no) {
  min-width: 34px; padding: 0 8px 0 6px;
  font-family: inherit; font-size: 0.78em; line-height: inherit;
}
.pv :deep(.ln .tx) {
  flex: 1 1 auto; padding-right: 0;
  font-family: inherit; white-space: pre-wrap; overflow-wrap: anywhere;
}

.color-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: var(--sp-2);
}
.color-row {
  display: flex; align-items: center; gap: var(--sp-2);
  padding: 7px 10px; background: var(--s2);
  border: 1px solid var(--bd); border-radius: var(--r-sm);
  transition: border-color var(--dur) var(--ease);
}
.color-row:hover { border-color: var(--bd2) }
.color-name { flex: 1; font-size: var(--fs-sm); color: var(--t2); white-space: nowrap }
.color-value {
  font-size: var(--fs-xs); color: var(--t3); font-family: var(--font-log);
  white-space: nowrap;
}

@media (max-width: 900px) {
  .lt-grid { grid-template-columns: repeat(2, minmax(0, 1fr)) }
  .group-head { flex-direction: column; gap: 2px }
  .group-hint { text-align: left }
}
@media (max-width: 640px) {
  .lt-grid { grid-template-columns: 1fr }
  .preview-path { display: none }
}
</style>
