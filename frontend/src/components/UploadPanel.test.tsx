import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { resetAuthClient } from '../api/client'
import type { RagDocumentUploadResponse } from '../api/types'
import { renderWithProviders } from '../test/render'
import { UploadPanel } from './UploadPanel'

const uploadResponse: RagDocumentUploadResponse = {
  job_id: 'ing-123',
  status: 'pending',
  filename: 'guide.md',
  size_bytes: 6,
  content_sha256: 'a'.repeat(64),
  created_at: '2024-01-01T00:00:00Z',
}

describe('UploadPanel', () => {
  let fetchMock: ReturnType<typeof vi.fn>

  beforeEach(() => {
    fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    resetAuthClient()
  })

  it('上传有效文件后把 202 job 回传给父组件', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify(uploadResponse), {
        status: 202,
        headers: { 'content-type': 'application/json' },
      }),
    )
    const onUploaded = vi.fn()
    const user = userEvent.setup()

    const { container } = renderWithProviders(<UploadPanel onUploaded={onUploaded} />)
    const input = container.querySelector(
      'input[type="file"]',
    ) as HTMLInputElement

    await user.upload(input, new File(['# guide'], 'guide.md', { type: 'text/markdown' }))

    await waitFor(() => expect(onUploaded).toHaveBeenCalledWith(uploadResponse))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(String(fetchMock.mock.calls[0][0])).toContain('/rag/documents')
  })

  it('拒绝不支持的文件类型，不发起请求', async () => {
    const onUploaded = vi.fn()
    const user = userEvent.setup()

    const { container } = renderWithProviders(<UploadPanel onUploaded={onUploaded} />)
    const input = container.querySelector(
      'input[type="file"]',
    ) as HTMLInputElement

    await user.upload(input, new File(['hello'], 'notes.txt', { type: 'text/plain' }))

    await waitFor(() => {
      expect(onUploaded).not.toHaveBeenCalled()
    })
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('将后端 413 错误转为可读提示且不误报成功', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: '上传文件不能超过 5242880 字节' }), {
        status: 413,
        headers: { 'content-type': 'application/json' },
      }),
    )
    const onUploaded = vi.fn()
    const user = userEvent.setup()

    const { container } = renderWithProviders(<UploadPanel onUploaded={onUploaded} />)
    const input = container.querySelector(
      'input[type="file"]',
    ) as HTMLInputElement

    await user.upload(input, new File(['x'], 'big.md', { type: 'text/markdown' }))

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))
    expect(onUploaded).not.toHaveBeenCalled()
    await screen.findByText(/支持.*\.md/)
  })
})
