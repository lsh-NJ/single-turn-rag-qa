import { ReloadOutlined } from '@ant-design/icons'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { App, Button, Progress, Space } from 'antd'
import { useEffect, useRef } from 'react'

import { retryIngestionJob } from '../api/rag'
import { ApiError } from '../api/errors'
import { useIngestionJob } from '../hooks/useIngestionJob'
import { formatBytes, formatDateTime, ingestionAttemptText, isStuck } from '../utils/ingestion'
import { IngestionStatusTag } from './IngestionStatusTag'
import { StateBlock } from './StateBlock'

interface IngestionJobCardProps {
  jobId: string
  /** 初次上传返回的 filename，可避免 job 查询完成前空白 */
  fallbackFilename?: string
  /** job 首次变为 succeeded 时通知父组件刷新文档列表 */
  onSucceeded?: () => void
}

/** 单个 ingestion job 的状态卡片：自动轮询、失败重试、卡住提示。 */
export function IngestionJobCard({
  jobId,
  fallbackFilename,
  onSucceeded,
}: IngestionJobCardProps) {
  const { message } = App.useApp()
  const queryClient = useQueryClient()
  const query = useIngestionJob(jobId)
  const jobStatus = query.data?.status
  const attemptText = query.data
    ? ingestionAttemptText(
        query.data.status,
        query.data.attempts,
        query.data.max_attempts,
      )
    : null

  const retryMutation = useMutation({
    mutationFn: () => retryIngestionJob(jobId),
    onSuccess: async () => {
      message.success('已重新入队，等待 worker 处理')
      await queryClient.invalidateQueries({ queryKey: ['ingestion-job', jobId] })
    },
    onError: (error: unknown) => {
      message.error(error instanceof ApiError ? error.message : '重试失败')
    },
  })

  const succeededNotified = useRef(false)
  useEffect(() => {
    if (jobStatus === 'succeeded' && !succeededNotified.current) {
      succeededNotified.current = true
      onSucceeded?.()
    }
  }, [jobStatus, onSucceeded])

  const job = query.data

  return (
    <div
      className="panel"
      style={{
        padding: 'var(--space-3)',
        display: 'grid',
        gap: 'var(--space-2)',
        borderLeft: job
          ? `3px solid ${
              job.status === 'failed'
                ? 'var(--color-error)'
                : job.status === 'succeeded'
                  ? 'var(--color-success)'
                  : 'var(--color-primary)'
            }`
          : '1px solid var(--color-border)',
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 'var(--space-2)',
          flexWrap: 'wrap',
        }}
      >
        <span style={{ fontWeight: 600, wordBreak: 'break-all' }}>
          {job?.filename ?? fallbackFilename ?? '上传任务'}
        </span>
        {job ? (
          <IngestionStatusTag
            status={job.status}
            suffix={attemptText ? ` · ${attemptText}` : undefined}
          />
        ) : (
          <span className="text-secondary">状态读取中…</span>
        )}
      </div>

      <div
        className="mono text-secondary"
        style={{ display: 'flex', gap: 'var(--space-3)', flexWrap: 'wrap' }}
      >
        <span>job_id {jobId}</span>
        {job ? <span>{formatBytes(job.size_bytes)}</span> : null}
        {job ? <span>创建 {formatDateTime(job.created_at)}</span> : null}
      </div>

      {query.isError ? (
        <StateBlock
          variant="error"
          title="无法读取任务状态"
          description={
            query.error instanceof ApiError
              ? query.error.message
              : '请稍后重试'
          }
          onRetry={() => query.refetch()}
        />
      ) : null}

      {job && (job.status === 'pending' || job.status === 'running') ? (
        <div>
          <Progress
            percent={100}
            status="active"
            showInfo={false}
            strokeLinecap="butt"
            aria-label="ingestion 进行中"
          />
          {isStuck(job.status, job.created_at) ? (
            <p
              style={{ margin: 'var(--space-2) 0 0', color: 'var(--color-warning)' }}
              role="status"
            >
              任务已停留超过 5 分钟，可能仍在排队中；状态仍在自动刷新。
            </p>
          ) : (
            <p
              className="text-secondary"
              style={{ margin: 'var(--space-2) 0 0' }}
            >
              正在自动刷新状态，完成后会停止轮询。
            </p>
          )}
        </div>
      ) : null}

      {job?.status === 'failed' ? (
        <div
          style={{
            display: 'grid',
            gap: 'var(--space-2)',
            borderTop: '1px solid var(--color-border)',
            paddingTop: 'var(--space-2)',
          }}
        >
          <span style={{ color: 'var(--color-error)' }}>
            失败原因：{job.error_message?.trim() || '后端未返回错误信息'}
          </span>
          <Space>
            <Button
              danger
              icon={<ReloadOutlined />}
              loading={retryMutation.isPending}
              onClick={() => retryMutation.mutate()}
            >
              重试 ingestion
            </Button>
          </Space>
        </div>
      ) : null}

      {job?.status === 'succeeded' ? (
        <p style={{ margin: 0, color: 'var(--color-success)' }} role="status">
          文档已完成解析并入库，可在下方文档列表中检索。
        </p>
      ) : null}
    </div>
  )
}
