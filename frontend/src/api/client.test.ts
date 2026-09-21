import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  apiRequest,
  configureAuthClient,
  resetAuthClient,
} from './client'
import { ApiError } from './errors'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

describe('apiRequest', () => {
  let fetchMock: ReturnType<typeof vi.fn>
  let onUnauthorized: ReturnType<typeof vi.fn>

  beforeEach(() => {
    fetchMock = vi.fn()
    onUnauthorized = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    configureAuthClient({
      getToken: () => 'test-token',
      onUnauthorized: () => onUnauthorized(),
    })
  })

  afterEach(() => {
    resetAuthClient()
  })

  it('GET 自动附加 Authorization', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ ok: true }))

    await apiRequest('/rag/documents')

    const [, init] = fetchMock.mock.calls[0]
    const headers = init.headers as Headers
    expect(headers.get('Authorization')).toBe('Bearer test-token')
  })

  it('JSON POST 设置 content-type 并序列化 body', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ answer: 'hi' }))

    await apiRequest('/rag/query', {
      method: 'POST',
      body: { question: 'q', top_k: 5 },
    })

    const [, init] = fetchMock.mock.calls[0]
    expect(init.method).toBe('POST')
    expect((init.headers as Headers).get('Content-Type')).toBe('application/json')
    expect(init.body).toBe(JSON.stringify({ question: 'q', top_k: 5 }))
  })

  it('multipart 交给浏览器设置 content-type', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ job_id: 'j1' }))
    const formData = new FormData()
    formData.append('file', new File(['# hi'], 'doc.md'))

    await apiRequest('/rag/documents', { method: 'POST', formData })

    const [, init] = fetchMock.mock.calls[0]
    expect((init.headers as Headers).get('Content-Type')).toBeNull()
    expect(init.body).toBe(formData)
  })

  it('skipAuth 不附加 token', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ access_token: 't' }))

    await apiRequest('/auth/login', {
      method: 'POST',
      form: { username: 'a', password: 'b' },
      skipAuth: true,
    })

    const [, init] = fetchMock.mock.calls[0]
    expect((init.headers as Headers).get('Authorization')).toBeNull()
    expect((init.headers as Headers).get('Content-Type')).toBe(
      'application/x-www-form-urlencoded',
    )
    expect(init.body).toBeInstanceOf(URLSearchParams)
  })

  it('401 调用 onUnauthorized 并抛出可读 ApiError', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: '登录状态已失效' }, 401))

    await expect(apiRequest('/rag/documents')).rejects.toMatchObject({
      status: 401,
      message: '登录状态已失效',
    })
    expect(onUnauthorized).toHaveBeenCalledTimes(1)
  })

  it('登录（skipAuth）401 不触发全局登出', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: '用户名或密码错误' }, 401))

    await expect(
      apiRequest('/auth/login', { method: 'POST', form: {}, skipAuth: true }),
    ).rejects.toBeInstanceOf(ApiError)
    expect(onUnauthorized).not.toHaveBeenCalled()
  })

  it('解析 422 的 detail 数组', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: [
            {
              loc: ['body', 'question'],
              msg: 'String should have at most 4000 characters',
              type: 'string_too_long',
            },
          ],
        },
        422,
      ),
    )

    await expect(
      apiRequest('/rag/query', { method: 'POST', body: {} }),
    ).rejects.toMatchObject({
      status: 422,
      message: 'question: String should have at most 4000 characters',
    })
  })

  it('网络错误转换为 ApiError(0)', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))

    await expect(apiRequest('/rag/documents')).rejects.toMatchObject({
      status: 0,
      message: '无法连接后端服务，请检查网络后重试',
    })
  })

  it('204 返回 undefined', async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }))

    await expect(apiRequest('/rag/documents/d1', { method: 'DELETE' })).resolves.toBeUndefined()
  })
})
