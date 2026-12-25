/**
 * 剪贴板写入 —— 统一校验与错误文案，供日志窗口、上下文弹窗、仪表盘复用。
 * 注：仅在安全上下文（https / localhost）下 navigator.clipboard 可用，不可用时抛错由调用方提示。
 */
export async function copyToClipboard(text) {
  if (!navigator.clipboard?.writeText) throw new Error('剪贴板不可用')
  await navigator.clipboard.writeText(String(text ?? ''))
}
