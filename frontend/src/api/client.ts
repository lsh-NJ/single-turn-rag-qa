import { ApiError, extractErrorMessage } from './errors'

/**
 * 统一请求封装。
 *
 * 设计要点：
 * - 自动附加 `Authorization: Bearer <token>`；
 * - 收到 401 时调用注册好的 `onUnauthorized`（清 token + 跳登录），
 *   但显式 `skipAuth` 的登录/注册失败不触发登出；
 * - JSON 与 multipart 共用同一入口，保持类型安全；
 * - 网络错误 / 超时统一转换为 ApiError，方便 UI 展示。
 *
 * 与 Zustand 的解耦：client 不认识 store，由入口调用 `configureAuthClient` 注入。
 */

export interface AuthClientConfig {
  getToken: () => string | null
  onUnauthorized: () => void
}

let authConfig: AuthClientConfig = {
  getToken: () => null,
  onUnauthorized: () => {},
}

export function configureAuthClient(config: AuthClientConfig): void {
  authConfig = config
}

/** 重置为默认配置，供测试隔离使用。 */
export function resetAuthClient(): void {
  authConfig = { getToken: () => null, onUnauthorized: () => {} }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  /** JSON 请求体 */
  body?: unknown
  /** application/x-www-form-urlencoded 请求体 */
  form?: Record<string, string>
  /** multipart/form-data 请求体 */
  formData?: FormData
  signal?: AbortSignal
  /** 请求超时毫秒数；超时后中止并抛出 ApiError(0)。 */
  timeoutMs?: number
  /** 登录/注册等不需要 token 且不应触发登出的请求 */
  skipAuth?: boolean
}

const API_BASE_URL: string = import.meta.env?.VITE_API_BASE_URL ?? ''

function buildHeaders(options: RequestOptions): Headers {
  const headers = new Headers({ Accept: 'application/json' })

  if (!options.skipAuth) {
    const token = authConfig.getToken()
    if (token) {
      headers.set('Authorization', `Bearer ${token}`)
    }
  }

  if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json')
  }

  if (options.form !== undefined) {
    headers.set('Content-Type', 'application/x-www-form-urlencoded')
  }

  // multipart：交给浏览器自动带 boundary，不能手写 Content-Type。
  return headers
}

function buildBody(options: RequestOptions): BodyInit | undefined {
  if (options.formData !== undefined) {
    return options.formData
  }
  if (options.form !== undefined) {
    return new URLSearchParams(options.form)
  }
  if (options.body !== undefined) {
    return JSON.stringify(options.body)
  }
  return undefined
}

async function parsePayload(response: Response): Promise<unknown> {
  if (response.status === 204) {
    return undefined
  }
  const contentType = response.headers.get('content-type') ?? ''
  try {
    if (contentType.includes('application/json')) {
      return await response.json()
    }
    const text = await response.text()
    return text.length > 0 ? text : undefined
  } catch {
    return undefined
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const method = options.method ?? (options.body || options.form || options.formData ? 'POST' : 'GET')

  // 组合外部 signal 与超时 signal。
  let timeoutId: ReturnType<typeof setTimeout> | undefined
  let controller: AbortController | undefined
  let signal = options.signal
  if (options.timeoutMs !== undefined) {
    controller = new AbortController()
    timeoutId = setTimeout(() => controller?.abort(), options.timeoutMs)
    if (options.signal) {
      if (options.signal.aborted) {
        controller.abort()
      } else {
        options.signal.addEventListener('abort', () => controller?.abort(), {
          once: true,
        })
      }
    }
    signal = controller.signal
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: buildHeaders(options),
      body: buildBody(options),
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(0, '请求超时或已取消，请稍后重试')
    }
    throw new ApiError(0, '无法连接后端服务，请检查网络后重试')
  } finally {
    if (timeoutId !== undefined) {
      clearTimeout(timeoutId)
    }
  }

  const payload = await parsePayload(response)

  if (!response.ok) {
    if (response.status === 401 && !options.skipAuth) {
      authConfig.onUnauthorized()
    }
    throw new ApiError(
      response.status,
      extractErrorMessage(payload, response.status),
    )
  }

  return payload as T
}
