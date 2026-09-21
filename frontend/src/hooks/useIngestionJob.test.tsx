import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor, act } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { RagIngestionJob } from '../api/types'
import { useIngestionJob } from './useIngestionJob'

function job(status: RagIngestionJob['status']): RagIngestionJob {
  return {
    job_id: 'ing-1',
    filename: 'guide.md',
    content_type: 'text/markdown',
    size_bytes: 10,
    status,
    attempts: 1,
    max_attempts: 3,
    error_message: null,
    created_at: '2024-01-01T00:00:00Z',
    updated_at: '2024-01-01T00:00:00Z',
    started_at: null,
    finished_at: null,
  }
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

describe('useIngestionJob', () => {
  let fetchMock: ReturnType<typeof vi.fn>

  beforeEach(() => {
    fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  function wrapper(queryClient: QueryClient) {
    return ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    )
  }

  it('pending/running 持续轮询，succeeded 后停止', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(job('pending')))
      .mockResolvedValueOnce(jsonResponse(job('running')))
      .mockResolvedValueOnce(jsonResponse(job('succeeded')))

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })

    const { result } = renderHook(() => useIngestionJob('ing-1'), {
      wrapper: wrapper(queryClient),
    })

    await waitFor(() => expect(result.current.data?.status).toBe('pending'))
    expect(fetchMock).toHaveBeenCalledTimes(1)

    // refetchInterval 为 2000ms：pending 会再拉一次 -> running
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 2100)) })
    await waitFor(() => expect(result.current.data?.status).toBe('running'))

    // running 再拉一次 -> succeeded
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 2100)) })
    await waitFor(() => expect(result.current.data?.status).toBe('succeeded'))

    const callsAtSucceeded = fetchMock.mock.calls.length

    // succeeded 是终态，继续等待不应再产生请求
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 2300)) })
    expect(fetchMock.mock.calls.length).toBe(callsAtSucceeded)
  }, 15000)
})
