import {
  ExclamationCircleOutlined,
  InboxOutlined,
  LoadingOutlined,
  LockOutlined,
} from '@ant-design/icons'
import { Button } from 'antd'
import type { ReactNode } from 'react'

export type StateBlockVariant = 'loading' | 'empty' | 'error' | 'forbidden'

interface StateBlockProps {
  variant: StateBlockVariant
  title: string
  description?: ReactNode
  action?: ReactNode
  onRetry?: () => void
  retryText?: string
}

const DEFAULT_TEXT: Record<StateBlockVariant, string> = {
  loading: '正在加载…',
  empty: '暂无数据',
  error: '加载失败',
  forbidden: '当前账号没有访问权限',
}

const BORDER_COLOR: Record<StateBlockVariant, string> = {
  loading: 'var(--color-border)',
  empty: 'var(--color-border)',
  error: 'var(--color-error)',
  forbidden: 'var(--color-warning)',
}

/**
 * 统一的加载 / 空 / 错误 / 无权限状态块。
 * 错误与无权限使用语义色左边框 + 图标 + 文字，保证不只靠颜色表达。
 */
export function StateBlock({
  variant,
  title,
  description,
  action,
  onRetry,
  retryText = '重试',
}: StateBlockProps) {
  const icon =
    variant === 'loading' ? (
      <LoadingOutlined aria-hidden />
    ) : variant === 'error' ? (
      <ExclamationCircleOutlined aria-hidden />
    ) : variant === 'forbidden' ? (
      <LockOutlined aria-hidden />
    ) : (
      <InboxOutlined aria-hidden />
    )

  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      style={{
        border: '1px solid var(--color-border)',
        borderLeft: `3px solid ${BORDER_COLOR[variant]}`,
        background: 'var(--color-bg-panel)',
        borderRadius: 'var(--radius-sm)',
        padding: 'var(--space-5)',
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-2)',
        alignItems: 'flex-start',
        color: 'var(--color-text-secondary)',
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 'var(--space-2)',
          color:
            variant === 'error'
              ? 'var(--color-error)'
              : variant === 'forbidden'
                ? 'var(--color-warning)'
                : 'var(--color-text)',
          fontWeight: 600,
        }}
      >
        {icon}
        <span>{title || DEFAULT_TEXT[variant]}</span>
      </div>
      {description ? <div>{description}</div> : null}
      {(action || onRetry) && (
        <div style={{ display: 'flex', gap: 'var(--space-2)', marginTop: 'var(--space-1)' }}>
          {action}
          {onRetry ? (
            <Button onClick={onRetry} size="small">
              {retryText}
            </Button>
          ) : null}
        </div>
      )}
    </div>
  )
}
