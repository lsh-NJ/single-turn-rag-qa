import { LockOutlined, UserOutlined } from '@ant-design/icons'
import { useMutation } from '@tanstack/react-query'
import { Alert, Button, Form, Input } from 'antd'
import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'

import { register } from '../api/auth'
import { ApiError } from '../api/errors'
import { AuthShell } from '../components/AuthShell'
import { useAuthStore, selectIsAuthenticated } from '../stores/auth'

interface RegisterForm {
  username: string
  password: string
  confirm: string
}

export function RegisterPage() {
  const navigate = useNavigate()
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const isAuthenticated = useAuthStore(selectIsAuthenticated)

  const mutation = useMutation({
    mutationFn: (values: RegisterForm) =>
      register({ username: values.username, password: values.password }),
    onSuccess: (_data, values) => {
      navigate('/login', {
        replace: true,
        state: { registeredUsername: values.username },
      })
    },
    onError: (error: unknown) => {
      setErrorMessage(
        error instanceof ApiError ? error.message : '注册失败，请稍后重试',
      )
    },
  })

  if (isAuthenticated) {
    return <Navigate to="/query" replace />
  }

  return (
    <AuthShell
      title="注册"
      subtitle="注册后系统会自动创建个人知识库空间。"
      footer={
        <span>
          已有账号？<Link to="/login">返回登录</Link>
        </span>
      }
    >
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

      <Form<RegisterForm>
        layout="vertical"
        requiredMark={false}
        onFinish={(values) => {
          setErrorMessage(null)
          mutation.mutate(values)
        }}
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
          hasFeedback
        >
          <Input.Password
            prefix={<LockOutlined aria-hidden />}
            placeholder="8～32 个字符"
            autoComplete="new-password"
            size="large"
          />
        </Form.Item>
        <Form.Item
          label="确认密码"
          name="confirm"
          dependencies={['password']}
          rules={[
            { required: true, message: '请再次输入密码' },
            ({ getFieldValue }) => ({
              validator(_rule, value) {
                if (!value || getFieldValue('password') === value) {
                  return Promise.resolve()
                }
                return Promise.reject(new Error('两次输入的密码不一致'))
              },
            }),
          ]}
          hasFeedback
        >
          <Input.Password
            prefix={<LockOutlined aria-hidden />}
            placeholder="再次输入密码"
            autoComplete="new-password"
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
          注册
        </Button>
      </Form>
    </AuthShell>
  )
}
