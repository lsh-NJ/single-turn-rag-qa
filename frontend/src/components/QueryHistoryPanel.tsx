import { DeleteOutlined, HistoryOutlined } from '@ant-design/icons'
import { Button, Popconfirm, Tag } from 'antd'

import type { QueryHistoryEntry } from '../stores/queryHistory'
import { formatDateTime } from '../utils/ingestion'

interface QueryHistoryPanelProps {
  entries: QueryHistoryEntry[]
  activeId: string | null
  onSelect: (id: string) => void
  onRemove: (id: string) => void
  onClearAll: () => void
}

/** 单轮问答本地历史：点击恢复结果，可单条删除或清空。 */
export function QueryHistoryPanel({
  entries,
  activeId,
  onSelect,
  onRemove,
  onClearAll,
}: QueryHistoryPanelProps) {
  return (
    <section
      className="panel"
      aria-label="问答历史记录"
      style={{ padding: 'var(--space-3)', display: 'grid', gap: 'var(--space-3)' }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 'var(--space-2)',
        }}
      >
        <h2 className="section-title" style={{ margin: 0 }}>
          <HistoryOutlined aria-hidden /> 历史记录（{entries.length}）
        </h2>
        <Popconfirm
          title="清空历史记录"
          description="将删除本地保存的全部问答历史。"
          okText="清空"
          okButtonProps={{ danger: true }}
          cancelText="取消"
          onConfirm={onClearAll}
          disabled={entries.length === 0}
        >
          <Button
            size="small"
            type="text"
            danger
            aria-label="清空历史记录"
            disabled={entries.length === 0}
          >
            清空
          </Button>
        </Popconfirm>
      </div>

      {entries.length === 0 ? (
        <p className="text-secondary" style={{ margin: 0 }} role="status">
          暂无历史记录。提交问题后会保存在本地，切换页面或刷新都不会丢失。
        </p>
      ) : (
        <ul
          style={{
            listStyle: 'none',
            margin: 0,
            padding: 0,
            display: 'grid',
            gap: 'var(--space-2)',
            maxHeight: 420,
            overflowY: 'auto',
          }}
        >
          {entries.map((entry) => {
            const isActive = entry.id === activeId
            return (
              <li
                key={entry.id}
                style={{
                  display: 'flex',
                  alignItems: 'stretch',
                  gap: 'var(--space-1)',
                  border: `1px solid ${
                    isActive ? 'var(--color-primary)' : 'var(--color-border)'
                  }`,
                  borderLeft: `3px solid ${
                    isActive ? 'var(--color-primary)' : 'transparent'
                  }`,
                  borderRadius: 'var(--radius-sm)',
                  background: isActive
                    ? 'var(--color-bg-hover)'
                    : 'var(--color-bg-elevated)',
                }}
              >
                <button
                  type="button"
                  onClick={() => onSelect(entry.id)}
                  aria-label={`查看历史问题：${entry.question}`}
                  aria-current={isActive ? 'true' : undefined}
                  style={{
                    flex: 1,
                    textAlign: 'left',
                    background: 'transparent',
                    border: 0,
                    color: 'var(--color-text)',
                    cursor: 'pointer',
                    padding: 'var(--space-2)',
                    display: 'grid',
                    gap: 'var(--space-1)',
                    minWidth: 0,
                  }}
                >
                  <span
                    style={{
                      overflow: 'hidden',
                      display: '-webkit-box',
                      WebkitLineClamp: 2,
                      WebkitBoxOrient: 'vertical',
                      wordBreak: 'break-word',
                    }}
                  >
                    {entry.question}
                  </span>
                  <span
                    className="mono text-secondary"
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 'var(--space-2)',
                      fontSize: 11,
                    }}
                  >
                    <span>{formatDateTime(entry.createdAt)}</span>
                    <Tag
                      className="mono"
                      style={{
                        margin: 0,
                        borderRadius: 'var(--radius-sm)',
                        borderColor: entry.result.refused
                          ? 'var(--color-warning)'
                          : 'var(--color-success)',
                        color: entry.result.refused
                          ? 'var(--color-warning)'
                          : 'var(--color-success)',
                        fontSize: 11,
                        lineHeight: '16px',
                        padding: '0 4px',
                      }}
                    >
                      {entry.result.refused ? '拒答' : '已回答'}
                    </Tag>
                  </span>
                </button>
                <Popconfirm
                  title="删除这条记录？"
                  okText="删除"
                  okButtonProps={{ danger: true }}
                  cancelText="取消"
                  onConfirm={() => onRemove(entry.id)}
                >
                  <Button
                    type="text"
                    size="small"
                    danger
                    aria-label={`删除历史问题：${entry.question}`}
                    icon={<DeleteOutlined />}
                    style={{ alignSelf: 'center', marginRight: 4 }}
                  />
                </Popconfirm>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
