import type { RagCitation } from '../api/types'

function CitationCard({ citation }: { citation: RagCitation }) {
  return (
    <li className="citation-card" style={{ listStyle: 'none' }}>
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
    </li>
  )
}

/** 引用列表：只展示后端真实返回字段，不伪造正文或页码。 */
export function CitationList({ citations }: { citations: RagCitation[] }) {
  if (citations.length === 0) {
    return (
      <p className="text-secondary" role="status" style={{ margin: 0 }}>
        后端未返回引用来源。
      </p>
    )
  }

  return (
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
        />
      ))}
    </ul>
  )
}
