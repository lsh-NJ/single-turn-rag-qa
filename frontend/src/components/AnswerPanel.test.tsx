import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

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
