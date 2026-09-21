import { LockOutlined, UserOutlined } from '@ant-design/icons'
import { useMutation } from '@tanstack/react-query'
import { Alert, Button, Form, Input } from 'antd'
import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'

import { login } from '../api/auth'
import { ApiError } from '../api/errors'
import { AuthShell } from '../components/AuthShell'
import { useAuthStore, selectIsAuthenticated } from '../stores/auth'

interface LoginForm {
  username: string
  password: string
}

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const setSession = useAuthStore((state) => state.setSession)
  const isAuthenticated = useAuthStore(selectIsAuthenticated)

  const registeredUsername =
    (location.state as { registeredUsername?: string } | null)?.registeredUsername ?? null

  const mutation = useMutation({
    mutationFn: (values: LoginForm) => login(values.username, values.password),
    onSuccess: (data, values) => {
      setSession(data.access_token, values.username)
      const from = (location.state as { from?: string } | null)?.from
      navigate(from && from !== '/login' ? from : '/query', { replace: true })
    },
    onError: (error: unknown) => {
      setErrorMessage(
        error instanceof ApiError ? error.message : '登录失败，请稍后重试',
      )
    },
  })

  if (isAuthenticated) {
    return <Navigate to="/query" replace />
  }

  return (
    <AuthShell
      title="登录"
      subtitle="使用已有账号进入知识库工作台。"
      footer={
        <span>
          还没有账号？<Link to="/register">前往注册</Link>
        </span>
      }
    >
      {registeredUsername ? (
        <Alert
          type="success"
          showIcon
          style={{ marginBottom: 'var(--space-4)' }}
          message={`注册成功，请使用 ${registeredUsername} 登录`}
        />
      ) : null}
      {errorMessage ? (
        <Alert
          type="error"
          showIcon
          role="alert"
          style={{ marginBottom: 'var(--space-4)' }}
          message={errorMessage}
          closable
          onClose={() => setErrorMessage(null)}
        />
      ) : null}

      <Form<LoginForm>
        layout="vertical"
        requiredMark={false}
        onFinish={(values) => {
          setErrorMessage(null)
          mutation.mutate(values)
        }}
        initialValues={{ username: registeredUsername ?? '' }}
      >
        <Form.Item
          label="用户名"
          name="username"
          rules={[
            { required: true, message: '请输入用户名' },
            { min: 3, max: 32, message: '用户名长度需为 3～32 个字符' },
          ]}
        >
          <Input
            prefix={<UserOutlined aria-hidden />}
            placeholder="3～32 个字符"
            autoComplete="username"
            size="large"
          />
        </Form.Item>
        <Form.Item
          label="密码"
          name="password"
          rules={[
            { required: true, message: '请输入密码' },
            { min: 8, max: 32, message: '密码长度需为 8～32 个字符' },
          ]}
        >
          <Input.Password
            prefix={<LockOutlined aria-hidden />}
            placeholder="8～32 个字符"
            autoComplete="current-password"
            size="large"
          />
        </Form.Item>
        <Button
          type="primary"
          htmlType="submit"
          size="large"
          block
          loading={mutation.isPending}
        >
          登录
        </Button>
      </Form>
    </AuthShell>
  )
}
