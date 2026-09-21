import { CopyOutlined } from '@ant-design/icons'
import { App, Button } from 'antd'

import type { RagAnswerResponse } from '../api/types'
import { copyText } from '../utils/clipboard'
import { CitationList } from './CitationList'

/**
 * 答案展示。
 * - refused=true 是正常业务响应，用左侧警告色信息块表达；
 * - 正文限制约 70ch、16px / 1.5，并提供复制按钮；
 * - 引用只展示后端真实字段。
 */
export function AnswerPanel({ result }: { result: RagAnswerResponse }) {
  const { message } = App.useApp()

  const handleCopy = async () => {
    const ok = await copyText(result.answer)
    if (ok) {
      message.success('回答已复制')
    } else {
      message.error('复制失败，请手动选择文本')
    }
  }

  if (result.refused) {
    return (
      <section aria-label="问答结果" style={{ display: 'grid', gap: 'var(--space-4)' }}>
        <div className="refusal-block" role="status">
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 'var(--space-2)',
              color: 'var(--color-warning)',
              fontWeight: 700,
              marginBottom: 'var(--space-2)',
            }}
          >
            <span aria-hidden>!</span>
            <span>已拒答（refused）</span>
          </div>
          <p className="answer-body" style={{ margin: 0, color: 'var(--color-text)' }}>
            {result.refusal_reason?.trim() || '知识库中没有足够相关的资料来回答该问题。'}
          </p>
        </div>

        <div style={{ display: 'grid', gap: 'var(--space-3)' }}>
          <h2 className="section-title">引用来源（{result.citations.length}）</h2>
          <CitationList citations={result.citations ?? []} />
        </div>
      </section>
    )
  }

  return (
    <section aria-label="问答结果" style={{ display: 'grid', gap: 'var(--space-4)' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 'var(--space-2)',
          }}
        >
          <h2 className="section-title">回答</h2>
          <Button
            icon={<CopyOutlined />}
            onClick={handleCopy}
            aria-label="复制回答"
            size="small"
          >
            复制
          </Button>
        </div>
        <p className="answer-body" style={{ margin: 0, color: 'var(--color-text)' }}>
          {result.answer}
        </p>
      </div>

      <div style={{ display: 'grid', gap: 'var(--space-3)' }}>
        <h2 className="section-title">引用来源（{result.citations?.length ?? 0}）</h2>
        <CitationList citations={result.citations ?? []} />
      </div>
    </section>
  )
}
