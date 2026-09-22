import { describe, expect, it } from 'vitest'

import {
  formatBytes,
  ingestionAttemptText,
  isStuck,
  isTerminalStatus,
  refetchIntervalFor,
  shouldPollStatus,
} from './ingestion'

describe('ingestion 轮询规则', () => {
  it('pending / running 需要轮询', () => {
    expect(shouldPollStatus('pending')).toBe(true)
    expect(shouldPollStatus('running')).toBe(true)
    expect(refetchIntervalFor('pending')).toBe(2000)
    expect(refetchIntervalFor('running')).toBe(2000)
  })

  it('succeeded / failed 是终态，停止轮询', () => {
    expect(isTerminalStatus('succeeded')).toBe(true)
    expect(isTerminalStatus('failed')).toBe(true)
    expect(refetchIntervalFor('succeeded')).toBe(false)
    expect(refetchIntervalFor('failed')).toBe(false)
  })

  it('尚无数据时不轮询', () => {
    expect(refetchIntervalFor(undefined)).toBe(false)
  })

  it('长时间 pending / running 判定为卡住', () => {
    const created = new Date('2024-01-01T00:00:00Z').toISOString()
    const later = Date.parse('2024-01-01T00:06:00Z')
    expect(isStuck('running', created, later)).toBe(true)
    expect(isStuck('pending', created, later)).toBe(true)
    expect(isStuck('succeeded', created, later)).toBe(false)
    expect(isStuck('running', 'not-a-date', later)).toBe(false)
  })
})

describe('formatBytes', () => {
  it('按人类可读单位格式化', () => {
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(2048)).toBe('2.0 KB')
    expect(formatBytes(5 * 1024 * 1024)).toBe('5.0 MB')
    expect(formatBytes(-1)).toBe('-')
  })
})

describe('ingestionAttemptText', () => {
  it('成功后不再显示尝试次数，避免裸 1/3 被误读', () => {
    expect(ingestionAttemptText('succeeded', 1, 3)).toBeNull()
    expect(ingestionAttemptText('succeeded', 2, 3)).toBeNull()
  })

  it('失败时显示已用配额', () => {
    expect(ingestionAttemptText('failed', 3, 3)).toBe('已尝试 3/3')
    expect(ingestionAttemptText('failed', 1, 3)).toBe('已尝试 1/3')
  })

  it('pending 显示下一次尝试序号', () => {
    expect(ingestionAttemptText('pending', 0, 3)).toBe('第 1 次')
    expect(ingestionAttemptText('pending', 1, 3)).toBe('第 2 次')
  })

  it('running 显示当前尝试序号且至少为 1', () => {
    expect(ingestionAttemptText('running', 1, 3)).toBe('第 1 次')
    expect(ingestionAttemptText('running', 2, 3)).toBe('第 2 次')
    expect(ingestionAttemptText('running', 0, 3)).toBe('第 1 次')
  })
})
