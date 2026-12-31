import test from 'node:test'
import assert from 'node:assert/strict'
import { compactSize, cacheTag, cacheTagTitle, cacheSummary } from '../src/utils/cacheLabel.js'

const MB = 1024 * 1024
const GB = 1024 * MB

test('整份缓存显示「本地」，尾部缓存显示「片段/总大小」', () => {
  assert.equal(cacheTag({ size: 300 * MB, totalSize: 300 * MB, full: true }).text, '本地')
  assert.equal(cacheTag({ size: 50 * MB, totalSize: 300 * MB, full: false }).text, '50M/300M')
  // 总大小未知时只显示已缓存片段
  assert.equal(cacheTag({ size: 50 * MB, totalSize: 0, full: false }).text, '50M')
  // 未缓存没有标签
  assert.equal(cacheTag(null), null)
  assert.equal(cacheTag(undefined), null)
})

test('紧凑容量文案：小数一位、大数取整、GB 用 G', () => {
  assert.equal(compactSize(50 * MB), '50M')
  assert.equal(compactSize(150 * MB), '150M')
  assert.equal(compactSize(1536 * MB), '1.5G')
  assert.equal(compactSize(0), '0M')
  assert.equal(compactSize(1.25 * MB), '1.3M')
})

test('悬停说明区分整份与尾部缓存', () => {
  const full = cacheTagTitle({ size: 300 * MB, totalSize: 300 * MB, full: true }, 50)
  assert.match(full, /已整份缓存 300 MB/)
  const tail = cacheTagTitle({ size: 50 * MB, totalSize: 300 * MB, full: false }, 50)
  assert.match(tail, /已缓存文件末尾 50 MB/)
  assert.match(tail, /文件共 300 MB/)
  assert.match(tail, /当前尾部下载 50MB/)
  assert.equal(cacheTagTitle(null, 50), '')
})

test('命中合计：个数与已缓存字节合计', () => {
  const sum = cacheSummary({
    'a.log': { size: 50 * MB, totalSize: 300 * MB },
    'b.log': { size: 100 * MB, totalSize: 100 * MB, full: true },
  })
  assert.equal(sum.count, 2)
  assert.equal(sum.bytes, 150 * MB)
  assert.deepEqual(cacheSummary({}), { count: 0, bytes: 0 })
  assert.deepEqual(cacheSummary(null), { count: 0, bytes: 0 })
})
