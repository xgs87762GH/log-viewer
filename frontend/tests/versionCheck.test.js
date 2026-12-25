import test from 'node:test'
import assert from 'node:assert/strict'
import {
  normalizeVersion, compareVersions, pickLatestTag,
  isUpdateAvailable, shouldRecheck, parseCheckCache,
  parseUpdateCheckCache, isActiveUpdatePhase, isTerminalUpdatePhase,
} from '../src/utils/versionCheck.js'
import {
  VERSION_CHECK_TTL_MS,
  VERSION_CHECK_INTERVAL_MS,
} from '../src/constants/timing.js'

test('规整版本：去 v 前缀、补零、保留预发布、丢弃 build 元数据', () => {
  assert.equal(normalizeVersion('v1.0.2'), '1.0.2')
  assert.equal(normalizeVersion('  V2  '), '')
  assert.equal(normalizeVersion('v2'), '2.0.0')
  assert.equal(normalizeVersion('1.0'), '1.0.0')
  assert.equal(normalizeVersion('1.0.3-rc.1'), '1.0.3-rc.1')
  assert.equal(normalizeVersion('1.0.2+build.7'), '1.0.2')
  for (const bad of ['', null, undefined, 'nightly', 'v1.x.0', '1.0.2.3', 'http://x']) {
    assert.equal(normalizeVersion(bad), '', `${bad} 应视为非法`)
  }
})

test('语义化比较按数字段，不被字符串序误导', () => {
  assert.equal(compareVersions('1.0.10', '1.0.9'), 1)
  assert.equal(compareVersions('v1.0.2', '1.0.2'), 0)
  assert.equal(compareVersions('1.0', '1.0.0'), 0)
  assert.equal(compareVersions('2.0.0', '1.99.99'), 1)
  assert.equal(compareVersions('1.0.3', '1.0.3'), 0)
})

test('正式版高于同号预发布，预发布按段比较', () => {
  assert.equal(compareVersions('1.0.3', '1.0.3-rc.1'), 1)
  assert.equal(compareVersions('1.0.3-rc.1', '1.0.3-rc.2'), -1)
  assert.equal(compareVersions('1.0.3-rc.10', '1.0.3-rc.2'), 1)
  assert.equal(compareVersions('1.0.3-alpha', '1.0.3-beta'), -1)
  assert.equal(compareVersions('1.0.3-1', '1.0.3-alpha'), -1)
})

test('非法版本按最低处理，不影响合法比较', () => {
  assert.equal(compareVersions('nightly', '1.0.0'), -1)
  assert.equal(compareVersions('1.0.0', 'nightly'), 1)
  assert.equal(compareVersions('bad', 'worse'), 0)
})

test('从乱序 / 脏 tag 列表中选出最大语义化版本', () => {
  const tags = [
    { name: 'v1.0.1' },
    { name: 'v1.0.10' },
    { name: 'nightly' },
    { name: 'v1.0.9' },
    { name: 'v1.0.2-rc.1' },
    null,
    { name: 'v1.0.2' },
  ]
  assert.deepEqual(pickLatestTag(tags), { version: '1.0.10', tag: 'v1.0.10' })
  assert.equal(pickLatestTag(['v1.0.2', 'v1.0.1']).version, '1.0.2')
  assert.deepEqual(pickLatestTag(['v1.0.2', 'v1.0.3-rc.1']), {
    version: '1.0.3-rc.1', tag: 'v1.0.3-rc.1',
  })
  assert.equal(pickLatestTag([]), null)
  assert.equal(pickLatestTag(null), null)
  assert.equal(pickLatestTag([{ name: 'nightly' }]), null)
})

test('更新判定只在严格更高版本时为真', () => {
  assert.equal(isUpdateAvailable('1.0.2', 'v1.0.3'), true)
  assert.equal(isUpdateAvailable('1.0.2', 'v1.0.2'), false)
  assert.equal(isUpdateAvailable('1.0.2', 'v1.0.1'), false)
  assert.equal(isUpdateAvailable('1.0.3', 'v1.0.3-rc.1'), false)
  assert.equal(isUpdateAvailable('1.0.2', 'nightly'), false)
})

test('缓存 TTL 边界与异常时间', () => {
  const now = 1_700_000_000_000
  const ttl = 60 * 60 * 1000
  assert.equal(shouldRecheck(now - ttl + 1, now, ttl), false)
  assert.equal(shouldRecheck(now - ttl, now, ttl), true)
  assert.equal(shouldRecheck(now - ttl - 1, now, ttl), true)
  assert.equal(shouldRecheck(0, now, ttl), true)
  assert.equal(shouldRecheck(now + 1, now, ttl), true)
  assert.equal(shouldRecheck('bad', now, ttl), true)
})

test('自动更新检查节奏：启动即查，页面常驻每天复查且晚于缓存 TTL', () => {
  assert.equal(VERSION_CHECK_TTL_MS, 60 * 60 * 1000)
  assert.equal(VERSION_CHECK_INTERVAL_MS, 24 * 60 * 60 * 1000)
  assert.ok(VERSION_CHECK_INTERVAL_MS > VERSION_CHECK_TTL_MS, '每日复查不会被 1 小时缓存拦截')
})

test('缓存脏数据按无缓存处理', () => {
  const now = Date.now()
  assert.deepEqual(parseCheckCache(JSON.stringify({ latest: 'v1.0.3', checkedAt: now })), {
    latest: '1.0.3', checkedAt: now,
  })
  for (const bad of ['{oops', null, '', '{}', '{"latest":"nightly","checkedAt":1}',
    JSON.stringify({ latest: 'v1.0.3', checkedAt: 0 }),
    JSON.stringify({ latest: 'v1.0.3', checkedAt: 'x' }), '[]']) {
    assert.equal(parseCheckCache(bad), null, `${bad} 应无效`)
  }
})

test('解析后端更新检查缓存：完整字段 / 旧缓存 / 脏数据', () => {
  const now = Date.now()
  const rich = parseUpdateCheckCache(JSON.stringify({
    current: 'v1.4.0', latest: 'v1.5.0', checkedAt: now, ok: true,
    available: true, canUpdate: true, reason: '', notes: '说明',
    publishedAt: '2026-12-25T10:00:00Z', releaseUrl: 'https://example.com/r',
    assetName: 'log-viewer-v1.5.0.zip', assetUrl: 'https://example.com/z',
    assetSize: 123, sha256: 'a'.repeat(64),
  }))
  assert.equal(rich.current, '1.4.0')
  assert.equal(rich.latest, '1.5.0')
  assert.equal(rich.detailed, true)
  assert.equal(rich.canUpdate, true)
  assert.equal(rich.assetSize, 123)
  assert.equal(rich.notes, '说明')

  // 旧版仅含 latest / checkedAt：可解析但标记非完整，触发重新检查
  const legacy = parseUpdateCheckCache(JSON.stringify({ latest: 'v1.0.3', checkedAt: now }))
  assert.equal(legacy.latest, '1.0.3')
  assert.equal(legacy.current, '')
  assert.equal(legacy.detailed, false)
  assert.equal(legacy.canUpdate, false)

  for (const bad of ['{oops', null, '', '{}', '[]',
    JSON.stringify({ latest: 'nightly', checkedAt: now }),
    JSON.stringify({ latest: 'v1.0.3', checkedAt: 0 })]) {
    assert.equal(parseUpdateCheckCache(bad), null, `${bad} 应无效`)
  }
})

test('更新阶段判定：执行中与终态互斥', () => {
  for (const p of ['queued', 'downloading', 'verifying', 'extracting', 'backing_up',
    'stopping', 'replacing', 'starting', 'health_checking', 'rolling_back']) {
    assert.equal(isActiveUpdatePhase(p), true, p)
    assert.equal(isTerminalUpdatePhase(p), false, p)
  }
  for (const p of ['done', 'failed', 'rolled_back']) {
    assert.equal(isActiveUpdatePhase(p), false, p)
    assert.equal(isTerminalUpdatePhase(p), true, p)
  }
  assert.equal(isActiveUpdatePhase('idle'), false)
  assert.equal(isActiveUpdatePhase(undefined), false)
})
