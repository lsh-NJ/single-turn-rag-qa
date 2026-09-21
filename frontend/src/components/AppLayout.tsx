import {
  DatabaseOutlined,
  LogoutOutlined,
  MenuOutlined,
  MessageOutlined,
} from '@ant-design/icons'
import { Button, Drawer, Grid, Layout, Menu, Popconfirm, Tag } from 'antd'
import { useMemo, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useAuthStore } from '../stores/auth'
import { layout } from '../styles/tokens'

const { Header, Sider, Content } = Layout

const NAV_ITEMS = [
  { key: '/documents', icon: <DatabaseOutlined />, label: '知识库' },
  { key: '/query', icon: <MessageOutlined />, label: '问答' },
]

function NavMenu({
  selectedKey,
  onNavigate,
}: {
  selectedKey: string
  onNavigate: (path: string) => void
}) {
  return (
    <Menu
      theme="dark"
      mode="inline"
      selectedKeys={[selectedKey]}
      items={NAV_ITEMS}
      onClick={({ key }) => onNavigate(key)}
      style={{ background: 'transparent', borderInlineEnd: 'none' }}
    />
  )
}

/** 顶部栏 + 左侧固定导航 + 主内容区。 */
export function AppLayout() {
  const navigate = useNavigate()
  const location = useLocation()
  const username = useAuthStore((state) => state.username)
  const clearSession = useAuthStore((state) => state.clearSession)
  const screens = Grid.useBreakpoint()
  const [drawerOpen, setDrawerOpen] = useState(false)

  const selectedKey = useMemo(() => {
    if (location.pathname.startsWith('/documents')) {
      return '/documents'
    }
    return '/query'
  }, [location.pathname])

  const handleNavigate = (path: string) => {
    navigate(path)
    setDrawerOpen(false)
  }

  const handleLogout = () => {
    clearSession()
    navigate('/login', { replace: true })
  }

  const isCompact = !screens.lg

  const sidebar = <NavMenu selectedKey={selectedKey} onNavigate={handleNavigate} />

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header
        className="app-topbar"
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 'var(--space-3)',
          position: 'sticky',
          top: 0,
          zIndex: 20,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
          {isCompact ? (
            <Button
              type="text"
              className="touch-target"
              aria-label="打开导航菜单"
              icon={<MenuOutlined />}
              onClick={() => setDrawerOpen(true)}
            />
          ) : null}
          <span
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 'var(--space-2)',
              color: 'var(--color-text)',
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.08em',
              fontSize: 13,
            }}
          >
            <DatabaseOutlined style={{ color: 'var(--color-primary)' }} aria-hidden />
            垂直知识库工作台
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
          <Tag
            style={{
              margin: 0,
              borderRadius: 'var(--radius-sm)',
              borderColor: 'var(--color-border)',
              color: 'var(--color-text-secondary)',
            }}
            className="mono"
          >
            {username ?? '未登录'}
          </Tag>
          <Popconfirm
            title="退出登录"
            description="将清除本地登录状态。"
            okText="退出"
            cancelText="取消"
            onConfirm={handleLogout}
          >
            <Button
              icon={<LogoutOutlined />}
              aria-label="退出登录"
              className="touch-target"
            >
              退出
            </Button>
          </Popconfirm>
        </div>
      </Header>

      <Layout>
        {isCompact ? (
          <Drawer
            title="导航"
            placement="left"
            open={drawerOpen}
            onClose={() => setDrawerOpen(false)}
            width={layout.sidebarWidth}
            styles={{ body: { padding: 0, background: 'var(--color-bg-panel)' } }}
          >
            {sidebar}
          </Drawer>
        ) : (
          <Sider
            className="app-sider"
            width={layout.sidebarWidth}
            style={{ background: 'var(--color-bg-panel)' }}
          >
            {sidebar}
          </Sider>
        )}

        <Content
          style={{
            padding: isCompact ? 'var(--space-4)' : 'var(--space-5)',
            maxWidth: layout.contentMaxWidth,
            width: '100%',
            margin: '0 auto',
          }}
        >
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  )
}
