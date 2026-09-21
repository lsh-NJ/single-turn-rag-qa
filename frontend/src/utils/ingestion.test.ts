import { describe, expect, it } from 'vitest'

import {
  formatBytes,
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
