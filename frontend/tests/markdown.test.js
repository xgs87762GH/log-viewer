import test from 'node:test'
import assert from 'node:assert/strict'
import { renderMarkdown, escapeHtml } from '../src/utils/markdown.js'

test('转义原始 HTML 与危险链接，防止 XSS', () => {
  const html = renderMarkdown('<script>alert(1)</script>\n\n[点我](javascript:alert(1))')
  assert.ok(!html.includes('<script>'))
  assert.ok(html.includes('&lt;script&gt;alert(1)&lt;/script&gt;'))
  assert.ok(!html.includes('href="javascript:'))
  assert.ok(html.includes('[点我](javascript:alert(1))'))
  assert.equal(escapeHtml('a<b>&"c'), 'a&lt;b&gt;&amp;&quot;c')
})

test('标题、列表、粗体与行内代码', () => {
  const html = renderMarkdown('## 更新内容\n\n- **新增** `MRO` 直链\n- 修复问题\n\n1. 第一步\n2. 第二步')
  assert.match(html, /<h2>更新内容<\/h2>/)
  assert.match(html, /<ul><li><strong>新增<\/strong> <code>MRO<\/code> 直链<\/li><li>修复问题<\/li><\/ul>/)
  assert.match(html, /<ol><li>第一步<\/li><li>第二步<\/li><\/ol>/)
})

test('代码块、引用、分隔线与 http(s) 链接', () => {
  const html = renderMarkdown('```\n<span>raw</span>\n```\n\n> 提示\n\n---\n\n[发布页](https://github.com/xgs87762GH/log-viewer/releases)')
  assert.match(html, /<pre><code>&lt;span&gt;raw&lt;\/span&gt;<\/code><\/pre>/)
  assert.match(html, /<blockquote>提示<\/blockquote>/)
  assert.match(html, /<hr>/)
  assert.match(html, /<a href="https:\/\/github\.com\/[^"]+" target="_blank" rel="noopener noreferrer">发布页<\/a>/)
})

test('空输入与纯文本安全兜底', () => {
  assert.equal(renderMarkdown(''), '')
  assert.equal(renderMarkdown(null), '')
  assert.equal(renderMarkdown('普通说明'), '<p>普通说明</p>')
})
