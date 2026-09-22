import { FileTextOutlined } from '@ant-design/icons'
import type { KeyboardEvent } from 'react'
import { useState } from 'react'

import type { RagCitation } from '../api/types'
import { CitationDetailDrawer } from './CitationDetailDrawer'

function CitationCard({
  citation,
  onOpen,
}: {
  citation: RagCitation
  onOpen: () => void
}) {
  const handleKeyDown = (event: KeyboardEvent<HTMLLIElement>) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      onOpen()
    }
  }

  return (
    <li
      className="citation-card"
      role="button"
      tabIndex={0}
      aria-label={`查看引用 ${citation.label} 的原文`}
      onClick={onOpen}
      onKeyDown={handleKeyDown}
      style={{ listStyle: 'none', cursor: 'pointer' }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'baseline',
          justifyContent: 'space-between',
          gap: 'var(--space-2)',
          flexWrap: 'wrap',
        }}
      >
        <span
          className="mono"
          style={{ color: 'var(--color-primary)', fontWeight: 700 }}
        >
          [{citation.label}]
        </span>
        <span
          className="mono"
          style={{
            border: '1px solid var(--color-border-strong)',
            borderRadius: 'var(--radius-sm)',
            padding: '0 6px',
            color: 'var(--color-text-secondary)',
          }}
        >
          score {citation.score.toFixed(4)}
        </span>
      </div>
      <div
        style={{
          marginTop: 'var(--space-2)',
          color: 'var(--color-text)',
          wordBreak: 'break-all',
        }}
      >
        {citation.source}
      </div>
      <dl
        style={{
          margin: 'var(--space-2) 0 0',
          display: 'grid',
          gridTemplateColumns: 'auto 1fr',
          gap: '2px var(--space-2)',
          color: 'var(--color-text-secondary)',
        }}
      >
        <dt>chunk_id</dt>
        <dd className="mono" style={{ margin: 0, wordBreak: 'break-all' }}>
          {citation.chunk_id}
        </dd>
        <dt>document_id</dt>
        <dd className="mono" style={{ margin: 0, wordBreak: 'break-all' }}>
          {citation.document_id}
        </dd>
        <dt>位置</dt>
        <dd className="mono" style={{ margin: 0 }}>
          {citation.start} – {citation.end}
        </dd>
      </dl>
      <div
        className="mono"
        style={{
          marginTop: 'var(--space-2)',
          color: 'var(--color-primary)',
          display: 'flex',
          alignItems: 'center',
          gap: 'var(--space-1)',
        }}
      >
        <FileTextOutlined aria-hidden />
        查看原文
      </div>
    </li>
  )
}

/** 引用列表：点击任一引用可按 chunk_id 回溯后端真实原文。 */
export function CitationList({ citations }: { citations: RagCitation[] }) {
  const [activeCitation, setActiveCitation] = useState<RagCitation | null>(null)

  if (citations.length === 0) {
    return (
      <p className="text-secondary" role="status" style={{ margin: 0 }}>
        后端未返回引用来源。
      </p>
    )
  }

  return (
    <>
      <ul
        style={{
          listStyle: 'none',
          margin: 0,
          padding: 0,
          display: 'grid',
          gap: 'var(--space-3)',
        }}
        aria-label="引用列表"
      >
        {citations.map((citation) => (
          <CitationCard
            key={`${citation.chunk_id}-${citation.label}`}
            citation={citation}
            onOpen={() => setActiveCitation(citation)}
          />
        ))}
      </ul>
      <CitationDetailDrawer
        citation={activeCitation}
        onClose={() => setActiveCitation(null)}
      />
    </>
  )
}
