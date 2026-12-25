/**
 * 轻量 Markdown 渲染 —— 仅用于 GitHub Release 更新说明（v-html 前的纯函数）。
 *
 * 安全约束：先对整个输入做 HTML 转义，再只注入白名单标签；链接仅允许 http(s)，
 * 不接受原始 HTML、javascript: 或 data:，避免不可信发布说明造成 XSS。
 * 支持：标题、有序/无序列表、粗体、斜体、删除线、行内代码、代码块、引用、分隔线、链接、段落。
 */

const ESC_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
}

export function escapeHtml(raw) {
  return String(raw ?? '').replace(/[&<>"']/g, (c) => ESC_MAP[c])
}

function renderInline(escaped) {
  const codes = []
  let text = escaped.replace(/`([^`]+)`/g, (_, code) => {
    codes.push(code)
    return `\u0000CODE${codes.length - 1}\u0000`
  })
  // 输入已转义，URL 中的引号已是 &quot;，且只放行 http(s)
  text = text.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    (_, label, href) => `<a href="${href}" target="_blank" rel="noopener noreferrer">${label}</a>`)
  text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  text = text.replace(/~~([^~]+)~~/g, '<del>$1</del>')
  text = text.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>')
  text = text.replace(/(^|[^_])_([^_\n]+)_/g, '$1<em>$2</em>')
  return text.replace(/\u0000CODE(\d+)\u0000/g, (_, idx) => `<code>${codes[Number(idx)]}</code>`)
}

export function renderMarkdown(raw) {
  const lines = String(raw ?? '').replace(/\r\n?/g, '\n').split('\n')
  const out = []
  let para = []
  const flushPara = () => {
    if (para.length) {
      out.push(`<p>${renderInline(escapeHtml(para.join(' ')))}</p>`)
      para = []
    }
  }
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    const t = line.trim()
    if (!t) {
      flushPara()
      i += 1
      continue
    }
    if (t.startsWith('```')) {
      flushPara()
      const buf = []
      i += 1
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        buf.push(lines[i])
        i += 1
      }
      if (i < lines.length) i += 1
      out.push(`<pre><code>${escapeHtml(buf.join('\n'))}</code></pre>`)
      continue
    }
    const heading = /^(#{1,4})\s+(.+)$/.exec(t)
    if (heading) {
      flushPara()
      const level = heading[1].length
      out.push(`<h${level}>${renderInline(escapeHtml(heading[2]))}</h${level}>`)
      i += 1
      continue
    }
    if (/^([-*_])\1{2,}$/.test(t)) {
      flushPara()
      out.push('<hr>')
      i += 1
      continue
    }
    if (t.startsWith('> ')) {
      flushPara()
      const buf = []
      while (i < lines.length && lines[i].trim().startsWith('> ')) {
        buf.push(lines[i].trim().slice(2))
        i += 1
      }
      out.push(`<blockquote>${renderInline(escapeHtml(buf.join(' ')))}</blockquote>`)
      continue
    }
    if (/^\s*[-*+]\s+/.test(t)) {
      flushPara()
      const items = []
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*+]\s+/, ''))
        i += 1
      }
      out.push(`<ul>${items.map((x) => `<li>${renderInline(escapeHtml(x))}</li>`).join('')}</ul>`)
      continue
    }
    if (/^\s*\d+\.\s+/.test(t)) {
      flushPara()
      const items = []
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, ''))
        i += 1
      }
      out.push(`<ol>${items.map((x) => `<li>${renderInline(escapeHtml(x))}</li>`).join('')}</ol>`)
      continue
    }
    para.push(t)
    i += 1
  }
  flushPara()
  return out.join('\n')
}
