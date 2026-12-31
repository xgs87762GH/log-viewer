/**
 * 本地缓存标签的纯函数 —— 列表标签、底部计数共用。
 *
 * 后端 /api/cache/status 返回条目：{ file, size, totalSize, full, lastAccess }
 * 约定：
 * - full=true（整份缓存）→ 标签「本地」
 * - 否则显示「已缓存片段/文件总大小」，如 50M/300M；总大小未知时只显示 50M
 */
import { formatMegabytes } from './format.js'

/** 紧凑容量文案：50M / 1.5G（标签内用，避免「50 MB」过宽） */
export function compactSize(bytes) {
  const b = Math.max(0, Number(bytes) || 0)
  if (b >= 1024 ** 3) return trimZero(b / 1024 ** 3) + 'G'
  const mb = b / 1024 ** 2
  if (mb >= 100) return Math.round(mb) + 'M'
  return trimZero(mb) + 'M'
}

function trimZero(n) {
  return (Math.round(n * 10) / 10).toString().replace(/\.0$/, '')
}

/**
 * 生成某个文件的缓存标签。
 * @param {{size?:number,totalSize?:number,full?:boolean}|undefined|null} entry
 * @returns {{text:string, full:boolean, size:number, totalSize:number}|null}
 */
export function cacheTag(entry) {
  if (!entry) return null
  const size = Math.max(0, Number(entry.size) || 0)
  const total = Math.max(0, Number(entry.totalSize) || 0)
  if (entry.full) {
    return { text: '本地', full: true, size, totalSize: total }
  }
  const text = total > size ? `${compactSize(size)}/${compactSize(total)}` : compactSize(size)
  return { text, full: false, size, totalSize: total }
}

/** 标签悬停说明 */
export function cacheTagTitle(entry, tailMB) {
  const tag = cacheTag(entry)
  if (!tag) return ''
  if (tag.full) return `已整份缓存 ${formatMegabytes(tag.size)}，命中本地`
  const total = tag.totalSize > tag.size ? `，文件共 ${formatMegabytes(tag.totalSize)}` : ''
  const tail = tailMB ? `；当前尾部下载 ${tailMB}MB，命中本地` : ''
  return `已缓存文件末尾 ${formatMegabytes(tag.size)}${total}${tail}`
}

/** 命中合计：{ count, bytes }（底部 chip 用） */
export function cacheSummary(map) {
  const list = Object.values(map || {})
  let bytes = 0
  for (const item of list) bytes += Math.max(0, Number(item && item.size) || 0)
  return { count: list.length, bytes }
}
