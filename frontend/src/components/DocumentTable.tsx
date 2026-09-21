import { CopyOutlined, DeleteOutlined } from '@ant-design/icons'
import { App, Button, Popconfirm, Table, Tooltip } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { deleteDocument } from '../api/rag'
import { ApiError } from '../api/errors'
import type { DocumentStatus, RagDocument } from '../api/types'
import { copyText } from '../utils/clipboard'
import { formatDateTime, shortId } from '../utils/ingestion'

const STATUS_LABEL: Record<DocumentStatus, string> = {
  pending: '待处理',
  active: '可检索',
  failed: '失败',
  deleted: '已删除',
}

const STATUS_COLOR: Record<DocumentStatus, string> = {
  pending: 'var(--color-warning)',
  active: 'var(--color-success)',
  failed: 'var(--color-error)',
  deleted: 'var(--color-text-secondary)',
}

function DocumentStatusTag({ status }: { status: DocumentStatus }) {
  return (
    <span className="status-tag" style={{ color: STATUS_COLOR[status] }}>
      {STATUS_LABEL[status] ?? status}
    </span>
  )
}

interface DocumentTableProps {
  documents: RagDocument[]
  loading?: boolean
}

/** 文档列表：紧凑行高、sticky header、等宽 ID、删除二次确认。 */
export function DocumentTable({ documents, loading }: DocumentTableProps) {
  const { message } = App.useApp()
  const queryClient = useQueryClient()

  const deleteMutation = useMutation({
    mutationFn: (documentId: string) => deleteDocument(documentId),
    onSuccess: async () => {
      message.success('文档已删除')
      await queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
    onError: (error: unknown) => {
      message.error(error instanceof ApiError ? error.message : '删除失败')
    },
  })

  const columns: ColumnsType<RagDocument> = [
    {
      title: 'document_id',
      dataIndex: 'document_id',
      key: 'document_id',
      width: 180,
      render: (value: string) => (
        <Tooltip title={value}>
          <span className="mono">{shortId(value, 16)}</span>
        </Tooltip>
      ),
    },
    {
      title: '来源',
      dataIndex: 'source',
      key: 'source',
      width: 220,
      render: (value: string) => (
        <span style={{ wordBreak: 'break-all' }}>{value}</span>
      ),
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      render: (value?: string | null) =>
        value ? <span>{value}</span> : <span className="text-secondary">-</span>,
    },
    {
      title: '版本',
      dataIndex: 'version',
      key: 'version',
      width: 72,
      render: (value: number) => <span className="mono">v{value}</span>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 110,
      render: (value: DocumentStatus) => <DocumentStatusTag status={value} />,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 170,
      render: (value?: string | null) => (
        <span className="mono text-secondary">{formatDateTime(value)}</span>
      ),
    },
    {
      title: '操作',
      key: 'actions',
      width: 130,
      fixed: 'right',
      render: (_value, record) => (
        <div style={{ display: 'flex', gap: 'var(--space-1)' }}>
          <Tooltip title="复制 document_id">
            <Button
              type="text"
              size="small"
              aria-label="复制 document_id"
              icon={<CopyOutlined />}
              onClick={async () => {
                const ok = await copyText(record.document_id)
                if (ok) {
                  message.success('document_id 已复制')
                } else {
                  message.error('复制失败')
                }
              }}
            />
          </Tooltip>
          <Popconfirm
            title="删除文档"
            description="删除后该文档将从检索中移除，且不可恢复。确认继续？"
            okText="删除"
            okButtonProps={{ danger: true }}
            cancelText="取消"
            onConfirm={() => deleteMutation.mutate(record.document_id)}
          >
            <Button
              type="text"
              size="small"
              danger
              aria-label="删除文档"
              icon={<DeleteOutlined />}
              loading={
                deleteMutation.isPending &&
                deleteMutation.variables === record.document_id
              }
            />
          </Popconfirm>
        </div>
      ),
    },
  ]

  return (
    <Table<RagDocument>
      className="doc-table"
      rowKey="document_id"
      columns={columns}
      dataSource={documents}
      loading={loading}
      pagination={documents.length > 10 ? { pageSize: 10, size: 'small' } : false}
      size="small"
      scroll={{ x: 980 }}
      locale={{ emptyText: ' ' }}
      aria-label="文档列表"
    />
  )
}

export { DocumentStatusTag }
