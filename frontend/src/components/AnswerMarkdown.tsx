import ReactMarkdown from 'react-markdown'
import type { Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'

/**
 * 回答正文的 Markdown 渲染。
 *
 * - 使用 react-markdown：默认不解析原始 HTML，避免模型输出注入；
 * - remark-gfm 支持表格、任务列表、删除线等；
 * - 不加载外部图片，避免 Markdown 图片 URL 造成外链/追踪与布局破坏；
 * - 链接统一新窗口打开并加 rel="noopener noreferrer"。
 * - 样式在 global.css 的 `.markdown-body` 中集中定义，组件不写 raw hex。
 */
const components: Components = {
  a: ({ node: _node, ...props }) => (
    <a {...props} target="_blank" rel="noopener noreferrer" />
  ),
  img: ({ node: _node, alt }) => (
    <span className="text-secondary">[图片：{alt || '未提供描述'}]</span>
  ),
}

export function AnswerMarkdown({ content }: { content: string }) {
  return (
    <div className="answer-body markdown-body">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {content}
      </ReactMarkdown>
    </div>
  )
}
