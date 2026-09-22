import { beforeEach, describe, expect, it } from 'vitest'

import type { RagAnswerResponse } from '../api/types'
import {
  MAX_HISTORY_ENTRIES,
  QUERY_HISTORY_STORAGE_KEY,
  selectActiveEntry,
  useQueryHistoryStore,
} from './queryHistory'

const result: RagAnswerResponse = {
  answer: '回答内容',
  citations: [],
  retrieved_chunk_ids: [],
  refused: false,
  refusal_reason: null,
}

function add(question: string) {
  return useQueryHistoryStore.getState().addEntry({ question, topK: 5, result })
}

describe('query history store', () => {
  beforeEach(() => {
    useQueryHistoryStore.setState({ entries: [], activeId: null })
    window.localStorage.clear()
  })

  it('新增记录置顶并设为当前视图', () => {
    const id = add('第一个问题')
    add('第二个问题')

    const state = useQueryHistoryStore.getState()
    expect(state.entries.map((entry) => entry.question)).toEqual([
      '第二个问题',
      '第一个问题',
    ])
    expect(state.activeId).not.toBe(id)
    expect(selectActiveEntry(state)?.question).toBe('第二个问题')
  })

  it('超过上限时丢弃最旧记录', () => {
    for (let index = 0; index < MAX_HISTORY_ENTRIES + 5; index += 1) {
      add(`问题 ${index}`)
    }

    const state = useQueryHistoryStore.getState()
    expect(state.entries).toHaveLength(MAX_HISTORY_ENTRIES)
    expect(state.entries[0].question).toBe(`问题 ${MAX_HISTORY_ENTRIES + 4}`)
  })

  it('切换当前记录与清空视图', () => {
    const first = add('第一个问题')
    add('第二个问题')

    useQueryHistoryStore.getState().setActive(first)
    expect(selectActiveEntry(useQueryHistoryStore.getState())?.question).toBe(
      '第一个问题',
    )

    useQueryHistoryStore.getState().setActive(null)
    expect(selectActiveEntry(useQueryHistoryStore.getState())).toBeNull()
  })

  it('删除当前记录后回退到最近一条', () => {
    const first = add('第一个问题')
    add('第二个问题')
    const activeId = useQueryHistoryStore.getState().activeId

    useQueryHistoryStore.getState().removeEntry(activeId as string)

    const state = useQueryHistoryStore.getState()
    expect(state.entries.map((entry) => entry.id)).toEqual([first])
    expect(state.activeId).toBe(first)
  })

  it('清空全部历史', () => {
    add('问题')
    useQueryHistoryStore.getState().clearAll()

    const state = useQueryHistoryStore.getState()
    expect(state.entries).toHaveLength(0)
    expect(state.activeId).toBeNull()
  })

  it('持久化到 localStorage 并可恢复', async () => {
    const id = add('需要持久化的问题')

    const raw = window.localStorage.getItem(QUERY_HISTORY_STORAGE_KEY)
    expect(raw).toBeTruthy()
    expect(JSON.parse(raw as string).state.activeId).toBe(id)

    await useQueryHistoryStore.persist.rehydrate()
    const restored = useQueryHistoryStore.getState()
    expect(restored.entries[0].question).toBe('需要持久化的问题')
    expect(restored.activeId).toBe(id)
  })
})
