import test from 'node:test'
import assert from 'node:assert/strict'
import {
  readTextWithProgress,
  createSpeedMeter,
  formatSpeed,
  describeProgress,
} from '../src/utils/streamProgress.js'

/** 构造带 ReadableStream 的最小响应对象（Node 18+ 提供 TextEncoder/ReadableStream） */
function streamResponse(chunks, contentLength) {
  const enc = new TextEncoder()
  let i = 0
  return {
    headers: { get: (k) => (k.toLowerCase() === 'content-length' && contentLength != null ? String(contentLength) : null) },
    body: {
      getReader() {
        return {
          async read() {
            if (i >= chunks.length) return { done: true, value: undefined }
            return { done: false, value: enc.encode(chunks[i++]) }
          },
          releaseLock() {},
        }
      },
    },
  }
}

test('流式读取：边读边回调进度，拼出完整文本', async () => {
  const events = []
  const res = streamResponse(['hello ', 'world'], 11)
  const out = await readTextWithProgress(res, { onProgress: (p) => events.push({ ...p }) })
  assert.equal(out.text, 'hello world')
  assert.equal(out.received, 11)
  assert.ok(events.length >= 3)
  assert.equal(events[0].received, 0)
  assert.equal(events[0].total, 11)
  assert.equal(events.at(-1).received, 11)
  assert.equal(events.at(-1).phase, 'download')
})

test('无流能力时退回 res.text()，仍回调一次进度', async () => {
  const events = []
  const res = { headers: { get: () => null }, async text() { return 'plain body' } }
  const out = await readTextWithProgress(res, { onProgress: (p) => events.push(p) })
  assert.equal(out.text, 'plain body')
  assert.equal(out.received, 'plain body'.length)
  assert.equal(events.length, 1)
  assert.equal(events[0].total, 0)
})

test('速度计：按时间窗口计算字节/秒', () => {
  let t = 1000
  const meter = createSpeedMeter({ now: () => t, windowMs: 1000 })
  assert.equal(meter.update(0), 0)
  t += 500
  assert.equal(meter.update(512 * 1024), (512 * 1024) / 0.5)
  t += 500
  const speed = meter.update(1024 * 1024)
  // 1 秒内 1MB
  assert.equal(Math.round(speed), 1024 * 1024)
  // 停顿后速度回落到 0（窗口只保留最近 1 秒）
  t += 2000
  assert.equal(meter.update(1024 * 1024), 0)
})

test('速度文案：按量级切换 B/KB/MB/GB，未知为空串', () => {
  assert.equal(formatSpeed(0), '')
  assert.equal(formatSpeed(512), '512 B/s')
  assert.equal(formatSpeed(2048), '2 KB/s')
  assert.equal(formatSpeed(3.2 * 1024 * 1024), '3.2 MB/s')
  assert.equal(formatSpeed(1.5 * 1024 ** 3), '1.5 GB/s')
})

test('进度文案：已知总量显示百分比与速度，未知总量为不确定进度', () => {
  const known = describeProgress({ phase: 'download', received: 5 * 1024 * 1024, total: 10 * 1024 * 1024, speed: 2 * 1024 * 1024 })
  assert.equal(known.main, '下载中 50%')
  assert.equal(known.percent, 50)
  assert.equal(known.indeterminate, false)
  assert.match(known.sub, /5\.0 MB \/ 10\.0 MB · 2\.0 MB\/s/)

  const unknown = describeProgress({ phase: 'download', received: 1024 * 1024, total: 0, speed: 0 })
  assert.equal(unknown.main, '下载中')
  assert.equal(unknown.indeterminate, true)
  assert.equal(unknown.sub, '已下载 1.0 MB')

  const parse = describeProgress({ phase: 'parse', received: 100, total: 100, speed: 999 })
  assert.equal(parse.main, '解析日志中…')
  assert.equal(parse.percent, 100)
  const render = describeProgress({ phase: 'render' })
  assert.equal(render.main, '渲染中…')

  // 空状态兜底：不出现 NaN / 负值
  const empty = describeProgress(null)
  assert.equal(empty.main, '下载中')
  assert.equal(empty.percent, 0)
})
