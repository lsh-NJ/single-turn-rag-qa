import { describe, expect, it } from 'vitest'

import { validateUploadFile } from './upload'

describe('validateUploadFile', () => {
  it('接受支持的 Markdown / HTML 文件', () => {
    expect(validateUploadFile({ name: 'notes.md', size: 1024 })).toEqual({ ok: true })
    expect(validateUploadFile({ name: 'page.HTML', size: 10 })).toEqual({ ok: true })
  })

  it('拒绝空文件', () => {
    expect(validateUploadFile({ name: 'empty.md', size: 0 })).toEqual({
      ok: false,
      message: '上传文件不能为空',
    })
  })

  it('拒绝超过 5MB 的文件', () => {
    const result = validateUploadFile({ name: 'big.md', size: 5 * 1024 * 1024 + 1 })
    expect(result.ok).toBe(false)
  })

  it('拒绝不支持的类型', () => {
    const result = validateUploadFile({ name: 'a.txt', size: 10 })
    expect(result).toMatchObject({ ok: false })
  })

  it('拒绝没有文件名的文件', () => {
    expect(validateUploadFile({ name: '   ', size: 10 }).ok).toBe(false)
  })
})
