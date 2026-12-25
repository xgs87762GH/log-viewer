/**
 * 字节数展示格式化 —— 日志窗口、仪表盘、历史栏共用。
 * 默认保留一位小数（B / KB / MB / GB）；compactMB 用于缓存用量（整数 MB / 一位小数 GB）。
 */
export function formatBytes(n) {
  const b = Number(n) || 0
  if (b < 1024) return `${b} B`
  if (b < 1048576) return `${(b / 1024).toFixed(1)} KB`
  if (b < 1073741824) return `${(b / 1048576).toFixed(1)} MB`
  return `${(b / 1073741824).toFixed(1)} GB`
}

export function formatMegabytes(n) {
  const b = Number(n) || 0
  if (b >= 1073741824) return `${(b / 1073741824).toFixed(1)} GB`
  return `${Math.round(b / 1048576)} MB`
}
