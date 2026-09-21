import { DatabaseOutlined } from '@ant-design/icons'
import type { ReactNode } from 'react'

/** 登录/注册页外壳：居中的控制台面板，不做营销落地页。 */
export function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string
  subtitle: string
  children: ReactNode
  footer?: ReactNode
}) {
  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 'var(--space-4)',
        background:
          'linear-gradient(var(--color-border) 1px, transparent 1px), linear-gradient(90deg, var(--color-border) 1px, transparent 1px), var(--color-bg-app)',
        backgroundSize: '32px 32px, 32px 32px, auto',
      }}
    >
      <div
        className="panel"
        style={{ width: '100%', maxWidth: 420, padding: 'var(--space-6)' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
          <DatabaseOutlined style={{ color: 'var(--color-primary)' }} aria-hidden />
          <span
            className="mono"
            style={{ color: 'var(--color-text-secondary)', letterSpacing: '0.08em' }}
          >
            RAG CONSOLE
          </span>
        </div>
        <h1
          style={{
            margin: 'var(--space-4) 0 var(--space-1)',
            fontSize: 22,
            color: 'var(--color-text)',
          }}
        >
          {title}
        </h1>
        <p
          style={{
            margin: '0 0 var(--space-5)',
            color: 'var(--color-text-secondary)',
          }}
        >
          {subtitle}
        </p>
        {children}
        {footer ? (
          <div
            style={{
              marginTop: 'var(--space-4)',
              paddingTop: 'var(--space-4)',
              borderTop: '1px solid var(--color-border)',
              color: 'var(--color-text-secondary)',
            }}
          >
            {footer}
          </div>
        ) : null}
      </div>
    </div>
  )
}
