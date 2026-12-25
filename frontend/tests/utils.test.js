import test from 'node:test'
import assert from 'node:assert/strict'
import { formatBytes, formatMegabytes } from '../src/utils/format.js'
import { safeGet, safeSet, safeRemove, safeGetJson, safeSetJson } from '../src/utils/storage.js'

test('formatBytes / formatMegabytes 覆盖 B / KB / MB / GB 与非法输入', () => {
  assert.equal(formatBytes(0), '0 B')
  assert.equal(formatBytes(1023), '1023 B')
  assert.equal(formatBytes(1536), '1.5 KB')
  assert.equal(formatBytes(5 * 1024 * 1024), '5.0 MB')
  assert.equal(formatBytes(2 * 1024 ** 3), '2.0 GB')
  assert.equal(formatBytes(undefined), '0 B')
  assert.equal(formatMegabytes(0), '0 MB')
  assert.equal(formatMegabytes(15 * 1024 * 1024), '15 MB')
  assert.equal(formatMegabytes(2 * 1024 ** 3), '2.0 GB')
  assert.equal(formatMegabytes('bad'), '0 MB')
})

test('storage 在无 window 或存储抛错时降级不抛异常', () => {
  const prev = globalThis.window
  try {
    delete globalThis.window
    assert.equal(safeGet('k', { fallback: 'fb' }), 'fb')
    assert.equal(safeGetJson('k', { a: 1 }).a, 1)
    assert.equal(safeSet('k', 'v'), false)
    assert.equal(safeRemove('k'), false)

    const store = new Map()
    globalThis.window = {
      localStorage: {
        getItem: (k) => (store.has(k) ? store.get(k) : null),
        setItem: (k, v) => store.set(k, String(v)),
        removeItem: (k) => store.delete(k),
      },
    }
    assert.equal(safeSet('a', '1'), true)
    assert.equal(safeGet('a'), '1')
    assert.equal(safeSetJson('j', { x: [1] }), true)
    assert.deepEqual(safeGetJson('j', null), { x: [1] })
    assert.equal(safeRemove('a'), true)
    assert.equal(safeGet('a'), null)
    store.set('broken', '{not json')
    assert.equal(safeGetJson('broken', 'fallback'), 'fallback')

    globalThis.window = { get localStorage() { throw new Error('denied') } }
    assert.equal(safeGet('a', { fallback: 'x' }), 'x')
    assert.equal(safeSet('a', '1'), false)
  } finally {
    if (prev === undefined) delete globalThis.window
    else globalThis.window = prev
  }
})
