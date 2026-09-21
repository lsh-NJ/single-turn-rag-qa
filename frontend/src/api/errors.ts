/**
 * 把后端 FastAPI 的错误响应解析成可读中文消息。
 *
 * 后端约定错误体为 `{ "detail": string | ValidationError[] }`：
 * - 认证、业务错误：detail 是字符串；
 * - 请求校验失败（422）：detail 是 Pydantic 错误数组。
 * 前端必须容错：未知结构不能导致崩溃。
 */

export interface ValidationIssue {
  loc?: Array<string | number>
  msg?: string
  type?: string
}

export class ApiError extends Error {
  readonly status: number
  readonly detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }

  get isUnauthorized(): boolean {
    return this.status === 401
  }

  get isForbidden(): boolean {
    return this.status === 403
  }
}

function stringifyIssues(issues: ValidationIssue[]): string {
  return issues
    .map((issue) => {
      const field = (issue.loc ?? [])
        .filter((part) => part !== 'body' && part !== 'query' && part !== 'path')
        .join('.')
      const message = issue.msg ?? '字段校验失败'
      return field ? `${field}: ${message}` : message
    })
    .join('；')
}

/** 从任意响应体里提取人类可读消息；无法识别时回退到状态码文案。 */
export function extractErrorMessage(payload: unknown, status: number): string {
  if (typeof payload === 'string' && payload.trim()) {
    return payload
  }

  if (payload && typeof payload === 'object') {
    const detail = (payload as { detail?: unknown }).detail

    if (typeof detail === 'string' && detail.trim()) {
      return detail
    }

    if (Array.isArray(detail)) {
      const issues = detail.filter(
        (item): item is ValidationIssue =>
          !!item && typeof item === 'object',
      )
      if (issues.length > 0) {
        return stringifyIssues(issues)
      }
    }

    const message = (payload as { message?: unknown }).message
    if (typeof message === 'string' && message.trim()) {
      return message
    }
  }

  return fallbackMessage(status)
}

function fallbackMessage(status: number): string {
  switch (status) {
    case 400:
      return '请求参数有误，请检查后重试'
    case 401:
      return '登录状态已失效，请重新登录'
    case 403:
      return '权限不足，无法执行该操作'
    case 404:
      return '请求的资源不存在'
    case 409:
      return '资源冲突，请刷新后重试'
    case 413:
      return '上传文件过大，请选择更小的文件'
    case 422:
      return '提交内容不符合服务端校验要求'
    case 429:
      return '请求过于频繁，请稍后重试'
    case 500:
      return '服务端内部错误，请稍后重试'
    case 502:
      return '上游服务返回异常，请稍后重试'
    case 504:
      return '服务处理超时，请稍后重试'
    default:
      return `请求失败（HTTP ${status}）`
  }
}
