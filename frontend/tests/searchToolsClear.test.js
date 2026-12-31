import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { clearableSummary } from '../src/utils/searchToolsClear.js'

test('clearableSummary：无条件时计数为 0 且无角标文案', () => {
  const r = clearableSummary()
  assert.equal(r.count, 0)
  assert.equal(r.tooltip, '暂无可清空的表单内容')
})

test('clearableSummary：角标计数覆盖过滤 / 高亮 / 查找 / 日期 / 文件', () => {
  const r = clearableSummary({
    filters: 2,
    highlights: 2,
    findActive: true,
    dateActive: true,
    fileSwitched: true,
  })
  assert.equal(r.count, 7)
  assert.equal(r.tooltip, '清空全部：2 个过滤条件、2 个高亮词、查找词、日期筛选、文件选择')
})

test('clearableSummary：提示只列出实际有内容的项', () => {
  const r = clearableSummary({ filters: 1, findActive: true })
  assert.equal(r.count, 2)
  assert.equal(r.tooltip, '清空全部：1 个过滤条件、查找词')
})

test('搜索工具抽屉：四个分区带彩色圆点标记并接入一键清空全部', () => {
  const read = (name) => readFileSync(
    new URL(`../src/components/viewer/${name}`, import.meta.url),
    'utf8',
  )
  const drawer = read('LogToolsDrawer.vue')
  assert.ok(drawer.includes('data-tool="filter"'))
  assert.ok(drawer.includes('data-tool="highlight"'))
  assert.ok(drawer.includes('data-tool="find"'))
  assert.ok(drawer.includes('data-tool="files"'))
  assert.ok(drawer.includes('clear-all') && drawer.includes('清空全部'))
  assert.ok(drawer.includes('dw-foot') && drawer.includes('foot-sum'), '位置 2 底部吸底操作栏')
  assert.ok(drawer.includes('已清空全部条件'))
  assert.ok(drawer.includes('clearHighlights') && drawer.includes('clearFind') && drawer.includes('clearTextFilters'))
  assert.ok(drawer.includes('filterBarRef.value?.reset') && drawer.includes('highlightBarRef.value?.reset'))

  const filter = read('LogFilterBar.vue')
  assert.ok(filter.includes('defineExpose({ reset'))
  assert.ok(filter.includes('fb-btn'))
  const highlight = read('LogHighlightBar.vue')
  assert.ok(highlight.includes('defineExpose({ reset'))
  const history = read('LogHistoryBar.vue')
  assert.ok(history.includes('hist-refresh'))
})
