import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  ClockCircleOutlined,
  SyncOutlined,
} from '@ant-design/icons'
import type { ReactNode } from 'react'

import type { IngestionJobStatus } from '../api/types'
import { INGESTION_STATUS_LABEL } from '../utils/ingestion'

interface StatusTagProps {
  status: IngestionJobStatus
  /** 追加自定义文案，例如 attempts 信息 */
  suffix?: ReactNode
}

/**
 * 状态标签：矩形 + 边框 + 图标 + 文字，不依赖颜色单独表达。
 */
export function IngestionStatusTag({ status, suffix }: StatusTagProps) {
  const icon =
    status === 'succeeded' ? (
      <CheckCircleOutlined aria-hidden />
    ) : status === 'failed' ? (
      <CloseCircleOutlined aria-hidden />
    ) : status === 'running' ? (
      <SyncOutlined spin aria-hidden />
    ) : (
      <ClockCircleOutlined aria-hidden />
    )

  const color =
    status === 'succeeded'
      ? 'var(--color-success)'
      : status === 'failed'
        ? 'var(--color-error)'
        : status === 'running'
          ? 'var(--color-primary)'
          : 'var(--color-warning)'

  return (
    <span className="status-tag" style={{ color }} aria-label={`状态：${INGESTION_STATUS_LABEL[status]}`}>
      {icon}
      <span>{INGESTION_STATUS_LABEL[status]}</span>
      {suffix ? <span className="text-secondary">{suffix}</span> : null}
    </span>
  )
}
