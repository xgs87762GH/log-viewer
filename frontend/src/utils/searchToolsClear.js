/**
 * 搜索工具「清空全部」汇总 —— 纯函数。
 *
 * 数字角标 = 过滤条件数 + 高亮词数 + 查找词(有算 1) + 日期筛选(有算 1) + 已切换文件(是算 1)。
 * 悬停提示列出将被清空的项；没有可清空内容时返回固定文案。
 */
export function clearableSummary({
  filters = 0,
  highlights = 0,
  findActive = false,
  dateActive = false,
  fileSwitched = false,
} = {}) {
  const count =
    (Number(filters) || 0) +
    (Number(highlights) || 0) +
    (findActive ? 1 : 0) +
    (dateActive ? 1 : 0) +
    (fileSwitched ? 1 : 0)
  const parts = []
  if (filters) parts.push(`${filters} 个过滤条件`)
  if (highlights) parts.push(`${highlights} 个高亮词`)
  if (findActive) parts.push('查找词')
  if (dateActive) parts.push('日期筛选')
  if (fileSwitched) parts.push('文件选择')
  return {
    count,
    tooltip: parts.length ? `清空全部：${parts.join('、')}` : '暂无可清空的表单内容',
  }
}
