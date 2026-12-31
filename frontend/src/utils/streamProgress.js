/**
 * 流式下载进度与速度 —— 纯函数 / 与 DOM、Vue 解耦，便于单测。
 *
 * - readTextWithProgress：优先用 ReadableStream 边读边回调进度；无流能力时退回 res.text()
 * - createSpeedMeter：按时间窗口计算下载速度，避免瞬时抖动
 * - describeProgress：把进度状态翻译成界面文案（主文案 / 副文案 / 百分比 / 是否不确定进度）
 */
import { formatBytes } from './format.js'

/**
 * 读取响应正文为文本，同时回调下载进度。
 * @param {Response} res
 * @param {{ onProgress?: (p: {received:number,total:number,phase:string}) => void }} [opts]
 * @returns {Promise<{text: string, received: number}>}
 */
export async function readTextWithProgress(res, { onProgress } = {}) {
  const headerLen = Number(res?.headers?.get?.('Content-Length'))
  const total = Number.isFinite(headerLen) && headerLen > 0 ? headerLen : 0
  const report = (received, phase = 'download') => {
    if (typeof onProgress === 'function') onProgress({ received, total, phase })
  }

  if (!res?.body || typeof res.body.getReader !== 'function') {
    const text = await res.text()
    report(text.length, 'download')
    return { text, received: text.length }
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let received = 0
  let text = ''
  report(0, 'download')
  try {
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break
      if (!value) continue
      received += value.byteLength ?? value.length ?? 0
      text += decoder.decode(value, { stream: true })
      report(received, 'download')
    }
  } finally {
    try { reader.releaseLock?.() } catch {}
  }
  text += decoder.decode()
  report(received, 'download')
  return { text, received }
}

/**
 * 滑动窗口测速：update(received) 传入累计字节数，返回当前速度（字节/秒）。
 * @param {{ now?: () => number, windowMs?: number }} [opts]
 */
export function createSpeedMeter({ now = () => Date.now(), windowMs = 1000 } = {}) {
  /** @type {Array<{t:number, bytes:number}>} */
  const samples = []
  return {
    update(received) {
      const t = now()
      const bytes = Math.max(0, Number(received) || 0)
      samples.push({ t, bytes })
      // 保留窗口内样本，外加窗口起点前最近一个样本作为基准
      while (samples.length > 2 && t - samples[1].t >= windowMs) samples.shift()
      return this.speed()
    },
    speed() {
      if (samples.length < 2) return 0
      const first = samples[0]
      const last = samples[samples.length - 1]
      const dt = (last.t - first.t) / 1000
      if (dt <= 0) return 0
      return Math.max(0, (last.bytes - first.bytes) / dt)
    },
  }
}

/** 速度文案：3.2 MB/s；未知返回空串 */
export function formatSpeed(bytesPerSec) {
  const n = Number(bytesPerSec) || 0
  if (n <= 0) return ''
  if (n >= 1024 ** 3) return `${(n / 1024 ** 3).toFixed(1)} GB/s`
  if (n >= 1024 ** 2) return `${(n / 1024 ** 2).toFixed(1)} MB/s`
  if (n >= 1024) return `${Math.round(n / 1024)} KB/s`
  return `${Math.round(n)} B/s`
}

/**
 * 把进度状态翻译成界面文案。
 * @param {{phase?: 'download'|'parse'|'render', received?: number, total?: number, speed?: number}} state
 */
export function describeProgress(state) {
  const phase = state?.phase || 'download'
  const received = Math.max(0, Number(state?.received) || 0)
  const total = Math.max(0, Number(state?.total) || 0)
  if (phase === 'parse') return { main: '解析日志中…', sub: '', percent: 100, indeterminate: false }
  if (phase === 'render') return { main: '渲染中…', sub: '', percent: 100, indeterminate: false }
  const known = total > 0
  const percent = known ? Math.min(100, Math.round((received / total) * 100)) : 0
  const sizeText = known
    ? `${formatBytes(received)} / ${formatBytes(total)}`
    : `已下载 ${formatBytes(received)}`
  const speedText = formatSpeed(state?.speed)
  return {
    main: known ? `下载中 ${percent}%` : '下载中',
    sub: speedText ? `${sizeText} · ${speedText}` : sizeText,
    percent,
    indeterminate: !known,
  }
}
