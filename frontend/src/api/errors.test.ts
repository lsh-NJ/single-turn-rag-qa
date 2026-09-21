import { describe, expect, it } from 'vitest'

import { ApiError, extractErrorMessage } from './errors'

describe('extractErrorMessage', () => {
  it('优先使用字符串 detail', () => {
    expect(extractErrorMessage({ detail: '用户名已存在' }, 409)).toBe('用户名已存在')
  })

  it('拼接校验错误数组并带字段名', () => {
    expect(
      extractErrorMessage(
        {
          detail: [
            { loc: ['body', 'username'], msg: 'too short' },
            { loc: ['body', 'password'], msg: 'too short' },
          ],
        },
        422,
      ),
    ).toBe('username: too short；password: too short')
  })

  it('文本响应体直接使用', () => {
    expect(extractErrorMessage('Bad Gateway', 502)).toBe('Bad Gateway')
  })

  it('未知结构回退到状态码文案', () => {
    expect(extractErrorMessage({ unexpected: true }, 413)).toBe(
      '上传文件过大，请选择更小的文件',
    )
    expect(extractErrorMessage(null, 500)).toBe('服务端内部错误，请稍后重试')
    expect(extractErrorMessage(undefined, 418)).toBe('请求失败（HTTP 418）')
  })
})

describe('ApiError', () => {
  it('暴露 401 / 403 判定', () => {
    expect(new ApiError(401, 'x').isUnauthorized).toBe(true)
    expect(new ApiError(403, 'x').isForbidden).toBe(true)
    expect(new ApiError(500, 'x').isForbidden).toBe(false)
  })
})
