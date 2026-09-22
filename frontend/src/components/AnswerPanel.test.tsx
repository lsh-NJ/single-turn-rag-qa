import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { RagAnswerResponse } from '../api/types'
import { renderWithProviders } from '../test/render'
import { AnswerPanel } from './AnswerPanel'

const baseResult: RagAnswerResponse = {
  answer: '后端服务使用 FastAPI 构建，检索基于 pgvector。',
  citations: [
    {
      label: '1',
      chunk_id: 'chunk-0001',
      document_id: 'doc-abc',
      source: 'docs/architecture.md',
      start: 100,
      end: 220,
      score: 0.8123,
    },
  ],
  retrieved_chunk_ids: ['chunk-0001'],
  refused: false,
  refusal_reason: null,
}

describe('AnswerPanel', () => {
  it('渲染正常回答与引用字段', () => {
    renderWithProviders(<AnswerPanel result={baseResult} />)

    expect(screen.getByText(/后端服务使用 FastAPI/)).toBeInTheDocument()
    expect(screen.getByText('[1]')).toBeInTheDocument()
    expect(screen.getByText('docs/architecture.md')).toBeInTheDocument()
    expect(screen.getByText('chunk-0001')).toBeInTheDocument()
    expect(screen.getByText('doc-abc')).toBeInTheDocument()
    expect(screen.getByText('score 0.8123')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '复制回答' })).toBeInTheDocument()
  })

  it('把 Markdown 回答渲染为标题/列表/加粗/代码/表格', () => {
    const markdown: RagAnswerResponse = {
      ...baseResult,
      answer: [
        '## 结论',
        '',
        '- 第一条',
        '- 第二条',
        '',
        '**重点** 与 `inline-code`',
        '',
        '| 名称 | 值 |',
        '| --- | --- |',
        '| answer | 42 |',
      ].join('\n'),
    }

    const { container } = renderWithProviders(<AnswerPanel result={markdown} />)

    expect(screen.getByRole('heading', { name: '结论' })).toBeInTheDocument()
    expect(screen.getByText('第一条')).toBeInTheDocument()
    expect(screen.getByText('重点').tagName).toBe('STRONG')
    expect(screen.getByText('inline-code').tagName).toBe('CODE')
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByText('42')).toBeInTheDocument()
    expect(container.querySelector('.markdown-body')).not.toBeNull()
  })

  it('Markdown 链接新窗口打开，图片不加载外链', () => {
    const markdown: RagAnswerResponse = {
      ...baseResult,
      answer: '[官网](https://example.com) 和 ![图](https://example.com/a.png)',
    }

    const { container } = renderWithProviders(<AnswerPanel result={markdown} />)

    const link = screen.getByRole('link', { name: '官网' })
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(container.querySelector('img')).toBeNull()
    expect(screen.getByText(/\[图片：图\]/)).toBeInTheDocument()
  })

  it('点击引用可按 chunk_id 回溯原文', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          chunk_id: 'chunk-0001',
          document_id: 'doc-abc',
          source: 'docs/architecture.md',
          start: 100,
          end: 220,
          content: '这是被引用的原文片段。',
        }),
        { status: 200, headers: { 'content-type': 'application/json' } },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)
    const user = userEvent.setup()

    renderWithProviders(<AnswerPanel result={baseResult} />)

    await user.click(screen.getByRole('button', { name: '查看引用 1 的原文' }))

    expect(await screen.findByText('这是被引用的原文片段。')).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: '复制原文' }),
    ).toBeInTheDocument()
    expect(String(fetchMock.mock.calls[0][0])).toContain('/rag/chunks/chunk-0001')
  })

  it('refused=true 时展示拒答原因，样式与正常回答区分', () => {
    const refused: RagAnswerResponse = {
      answer: '',
      citations: [],
      retrieved_chunk_ids: [],
      refused: true,
      refusal_reason: '知识库中没有足够相关的资料',
    }

    const { container } = renderWithProviders(<AnswerPanel result={refused} />)

    expect(screen.getByText('已拒答（refused）')).toBeInTheDocument()
    expect(screen.getByText('知识库中没有足够相关的资料')).toBeInTheDocument()
    expect(container.querySelector('.refusal-block')).not.toBeNull()
    expect(screen.queryByText('回答')).not.toBeInTheDocument()
  })

  it('refused 且缺少 refusal_reason 时给出兜底文案', () => {
    const refused: RagAnswerResponse = {
      answer: '',
      citations: [],
      retrieved_chunk_ids: [],
      refused: true,
    }

    renderWithProviders(<AnswerPanel result={refused} />)

    expect(
      screen.getByText(/知识库中没有足够相关的资料来回答该问题/),
    ).toBeInTheDocument()
  })

  it('缺少可选字段时不崩溃', () => {
    const sparse = {
      answer: 'ok',
      refused: false,
    } as unknown as RagAnswerResponse

    renderWithProviders(<AnswerPanel result={sparse} />)

    expect(screen.getByText('ok')).toBeInTheDocument()
    expect(screen.getByText('后端未返回引用来源。')).toBeInTheDocument()
  })
})
