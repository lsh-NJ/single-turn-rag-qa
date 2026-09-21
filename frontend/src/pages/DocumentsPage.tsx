import { ReloadOutlined } from '@ant-design/icons'
import { useQuery } from '@tanstack/react-query'
import { Button, Segmented, Space } from 'antd'
import { useCallback, useState } from 'react'

import { ApiError } from '../api/errors'
import { listDocuments } from '../api/rag'
import type {
  DocumentStatus,
  RagDocumentUploadResponse,
} from '../api/types'
import { DocumentTable } from '../components/DocumentTable'
import { IngestionJobCard } from '../components/IngestionJobCard'
import { StateBlock } from '../components/StateBlock'
import { UploadPanel } from '../components/UploadPanel'

type StatusFilter = 'active' | 'all' | 'failed'

const FILTER_OPTIONS: Array<{ label: string; value: StatusFilter }> = [
  { label: '可检索', value: 'active' },
  { label: '全部', value: 'all' },
  { label: '失败', value: 'failed' },
]

function toStatus(filter: StatusFilter): DocumentStatus | undefined {
  return filter === 'all' ? undefined : filter
}

export function DocumentsPage() {
  const [filter, setFilter] = useState<StatusFilter>('active')
  const [jobs, setJobs] = useState<RagDocumentUploadResponse[]>([])

  const documentsQuery = useQuery({
    queryKey: ['documents', filter],
    queryFn: ({ signal }) => listDocuments(toStatus(filter), signal),
    retry: 1,
  })

  const handleUploaded = useCallback((response: RagDocumentUploadResponse) => {
    setJobs((current) => [response, ...current])
  }, [])

  const { refetch } = documentsQuery
  const handleJobSucceeded = useCallback(() => {
    void refetch()
  }, [refetch])

  const documents = documentsQuery.data?.documents ?? []
  const isForbidden =
    documentsQuery.error instanceof ApiError && documentsQuery.error.isForbidden

  return (
    <div style={{ display: 'grid', gap: 'var(--space-5)' }}>
      <header style={{ display: 'grid', gap: 'var(--space-1)' }}>
        <h1 style={{ margin: 0, fontSize: 20 }}>知识库文档</h1>
        <p className="text-secondary" style={{ margin: 0 }}>
          上传文档后由后台异步解析与向量化，处理完成后即可被检索。
        </p>
      </header>

      <section className="panel" style={{ padding: 'var(--space-4)' }}>
        <h2 className="section-title" style={{ marginBottom: 'var(--space-3)' }}>
          上传文档
        </h2>
        <UploadPanel onUploaded={handleUploaded} />

        {jobs.length > 0 ? (
          <div
            style={{
              marginTop: 'var(--space-4)',
              display: 'grid',
              gap: 'var(--space-3)',
            }}
          >
            <h3 className="section-title">本次上传任务（{jobs.length}）</h3>
            {jobs.map((job) => (
              <IngestionJobCard
                key={job.job_id}
                jobId={job.job_id}
                fallbackFilename={job.filename}
                onSucceeded={handleJobSucceeded}
              />
            ))}
          </div>
        ) : null}
      </section>

      <section className="panel" style={{ padding: 'var(--space-4)' }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 'var(--space-3)',
            flexWrap: 'wrap',
            marginBottom: 'var(--space-3)',
          }}
        >
          <Space wrap>
            <h2 className="section-title">文档列表</h2>
            <Segmented
              options={FILTER_OPTIONS}
              value={filter}
              onChange={(value) => setFilter(value as StatusFilter)}
              aria-label="文档状态筛选"
            />
          </Space>
          <Button
            icon={<ReloadOutlined />}
            onClick={() => documentsQuery.refetch()}
            loading={documentsQuery.isFetching}
          >
            刷新
          </Button>
        </div>

        {documentsQuery.isLoading ? (
          <StateBlock variant="loading" title="正在加载文档列表…" />
        ) : isForbidden ? (
          <StateBlock
            variant="forbidden"
            title="无权限查看文档"
            description="当前账号在该组织中没有查看知识库的权限，请联系管理员。"
          />
        ) : documentsQuery.isError ? (
          <StateBlock
            variant="error"
            title="文档列表加载失败"
            description={
              documentsQuery.error instanceof ApiError
                ? documentsQuery.error.message
                : '请稍后重试'
            }
            onRetry={() => documentsQuery.refetch()}
          />
        ) : documents.length === 0 ? (
          <StateBlock
            variant="empty"
            title="当前筛选下没有文档"
            description="请在上方上传 Markdown / HTML 文档，完成后会自动出现在列表中。"
          />
        ) : (
          <DocumentTable
            documents={documents}
            loading={documentsQuery.isFetching}
          />
        )}
      </section>
    </div>
  )
}
