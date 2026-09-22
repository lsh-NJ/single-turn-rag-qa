import { CopyOutlined } from '@ant-design/icons'
import { useQuery } from '@tanstack/react-query'
import { App, Button, Drawer } from 'antd'

import { ApiError } from '../api/errors'
import { getChunk } from '../api/rag'
import type { RagCitation } from '../api/types'
import { copyText } from '../utils/clipboard'
import { StateBlock } from './StateBlock'

interface CitationDetailDrawerProps {
  citation: RagCitation | null
  onClose: () => void
}

/**
 * 引用原文抽屉：点击引用后按 chunk_id 读取后端真实片段内容并展示。
 * 只展示后端返回的字段，不伪造正文。
 */
export function CitationDetailDrawer({
  citation,
  onClose,
}: CitationDetailDrawerProps) {
  const { message } = App.useApp()
  const query = useQuery({
    queryKey: ['chunk', citation?.chunk_id],
    queryFn: ({ signal }) => getChunk(citation!.chunk_id, signal),
    enabled: citation !== null,
    retry: false,
  })

  const handleCopy = async () => {
    if (!query.data) {
      return
    }
    const ok = await copyText(query.data.content)
    if (ok) {
      message.success('原文已复制')
    } else {
      message.error('复制失败，请手动选择文本')
    }
  }

  return (
    <Drawer
      title={citation ? `引用 [${citation.label}] 原文` : '引用原文'}
      placement="right"
      width={560}
      open={citation !== null}
      onClose={onClose}
    >
      {citation ? (
        <div style={{ display: 'grid', gap: 'var(--space-3)' }}>
          <dl
            className="mono text-secondary"
            style={{
              margin: 0,
              display: 'grid',
              gridTemplateColumns: 'auto 1fr',
              gap: '2px var(--space-3)',
              fontSize: 12,
            }}
          >
            <dt>score</dt>
            <dd style={{ margin: 0 }}>{citation.score.toFixed(4)}</dd>
            <dt>source</dt>
            <dd style={{ margin: 0, wordBreak: 'break-all' }}>{citation.source}</dd>
            <dt>chunk_id</dt>
            <dd style={{ margin: 0, wordBreak: 'break-all' }}>{citation.chunk_id}</dd>
            <dt>document_id</dt>
            <dd style={{ margin: 0, wordBreak: 'break-all' }}>
              {citation.document_id}
            </dd>
            <dt>位置</dt>
            <dd style={{ margin: 0 }}>
              {citation.start} – {citation.end}
            </dd>
          </dl>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 'var(--space-2)',
            }}
          >
            <h3 className="section-title" style={{ margin: 0 }}>
              原文片段
            </h3>
            <Button
              size="small"
              icon={<CopyOutlined />}
              onClick={handleCopy}
              disabled={!query.data}
              aria-label="复制原文"
            >
              复制原文
            </Button>
          </div>

          {query.isLoading ? (
            <StateBlock variant="loading" title="正在读取原文…" />
          ) : query.isError ? (
            <StateBlock
              variant={
                query.error instanceof ApiError && query.error.isForbidden
                  ? 'forbidden'
                  : 'error'
              }
              title="原文不可用"
              description={
                query.error instanceof ApiError
                  ? query.error.message
                  : '读取原文失败，请稍后重试'
              }
              onRetry={() => query.refetch()}
            />
          ) : query.data ? (
            <div
              style={{
                background: 'var(--color-bg-elevated)',
                border: '1px solid var(--color-border)',
                borderRadius: 'var(--radius-sm)',
                padding: 'var(--space-3)',
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
                fontSize: 15,
                lineHeight: 1.6,
                maxHeight: '55vh',
                overflowY: 'auto',
              }}
            >
              {query.data.content}
            </div>
          ) : null}

          {query.data ? (
            <p className="text-secondary" style={{ margin: 0, fontSize: 12 }}>
              片段来自「{query.data.source}」的第 {query.data.start}–
              {query.data.end} 字符位置。
            </p>
          ) : null}
        </div>
      ) : null}
    </Drawer>
  )
}
