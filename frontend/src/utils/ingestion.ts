import type { IngestionJobStatus } from '../api/types'

/** job 轮询的纯逻辑，和 React 解耦，便于单元测试。 */

export const POLL_INTERVAL_MS = 2000

export const INGESTION_STATUS_LABEL: Record<IngestionJobStatus, string> = {
  pending: '排队中',
  running: '处理中',
  succeeded: '已完成',
  failed: '失败',
}

export const INGESTION_STATUS_TONE: Record<
  IngestionJobStatus,
  'default' | 'processing' | 'success' | 'error'
> = {
  pending: 'default',
  running: 'processing',
  succeeded: 'success',
  failed: 'error',
}

/** succeeded / failed 是终态，必须停止轮询。 */
export function isTerminalStatus(status: IngestionJobStatus): boolean {
  return status === 'succeeded' || status === 'failed'
}

/**
 * 状态标签上的尝试次数说明，避免裸 `1/3` 被误读成“1/3 个文档”。
 * - succeeded：不显示尝试次数（成功即可，不用暴露用了 1 次还是 2 次）；
 * - failed：显示已用配额，如 `已尝试 3/3`；
 * - pending：显示“下一次”尝试序号；
 * - running：显示“当前”尝试序号。
 */
export function ingestionAttemptText(
  status: IngestionJobStatus,
  attempts: number,
  maxAttempts: number,
): string | null {
  if (status === 'succeeded') {
    return null
  }
  if (status === 'failed') {
    return `已尝试 ${attempts}/${maxAttempts}`
  }
  const ordinal = status === 'pending' ? attempts + 1 : Math.max(attempts, 1)
  return `第 ${ordinal} 次`
}

/** pending / running 需要继续轮询。 */
export function shouldPollStatus(status: IngestionJobStatus): boolean {
  return !isTerminalStatus(status)
}

/** 返回 TanStack Query 的 refetchInterval；终态返回 false 以停止轮询。 */
export function refetchIntervalFor(
  status: IngestionJobStatus | undefined,
): number | false {
  if (status === undefined || isTerminalStatus(status)) {
    return false
  }
  return POLL_INTERVAL_MS
}

/** 长时间停留在 pending / running 时给用户提示，而不是无限静默。 */
export function isStuck(
  status: IngestionJobStatus,
  createdAt: string,
  now: number = Date.now(),
  thresholdMs = 5 * 60 * 1000,
): boolean {
  if (isTerminalStatus(status)) {
    return false
  }
  const created = Date.parse(createdAt)
  if (Number.isNaN(created)) {
    return false
  }
  return now - created > thresholdMs
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) {
    return '-'
  }
  if (bytes < 1024) {
    return `${bytes} B`
  }
  const units = ['KB', 'MB', 'GB']
  let value = bytes / 1024
  let unitIndex = 0
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024
    unitIndex += 1
  }
  return `${value.toFixed(1)} ${units[unitIndex]}`
}

export function formatDateTime(value?: string | null): string {
  if (!value) {
    return '-'
  }
  const parsed = Date.parse(value)
  if (Number.isNaN(parsed)) {
    return value
  }
  return new Date(parsed).toLocaleString('zh-CN', { hour12: false })
}

export function shortId(value: string, head = 10): string {
  if (!value) {
    return '-'
  }
  return value.length <= head ? value : `${value.slice(0, head)}…`
}
