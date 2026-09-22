import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'

import type { RagAnswerResponse } from '../api/types'

/**
 * 单轮问答的本地历史记录。
 *
 * 目标：切换路由、主动刷新后仍能恢复上一次问答视图。
 * 只保存在浏览器 localStorage，不写后端、不做多轮会话。
 */

export const QUERY_HISTORY_STORAGE_KEY = 'rag-query-history'
export const MAX_HISTORY_ENTRIES = 50

export interface QueryHistoryEntry {
  id: string
  question: string
  topK: number
  result: RagAnswerResponse
  createdAt: string
}

export interface QueryHistoryState {
  entries: QueryHistoryEntry[]
  /** 当前展示的记录 id；null 表示主动清空了视图 */
  activeId: string | null
  addEntry: (entry: {
    question: string
    topK: number
    result: RagAnswerResponse
  }) => string
  setActive: (id: string | null) => void
  removeEntry: (id: string) => void
  clearAll: () => void
}

function createEntryId(): string {
  const globalCrypto = globalThis.crypto
  if (globalCrypto && typeof globalCrypto.randomUUID === 'function') {
    return globalCrypto.randomUUID()
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`
}

export const useQueryHistoryStore = create<QueryHistoryState>()(
  persist(
    (set) => ({
      entries: [],
      activeId: null,
      addEntry: ({ question, topK, result }) => {
        const entry: QueryHistoryEntry = {
          id: createEntryId(),
          question,
          topK,
          result,
          createdAt: new Date().toISOString(),
        }
        set((state) => ({
          entries: [entry, ...state.entries].slice(0, MAX_HISTORY_ENTRIES),
          activeId: entry.id,
        }))
        return entry.id
      },
      setActive: (id) => set({ activeId: id }),
      removeEntry: (id) =>
        set((state) => {
          const entries = state.entries.filter((entry) => entry.id !== id)
          const activeId =
            state.activeId === id ? (entries[0]?.id ?? null) : state.activeId
          return { entries, activeId }
        }),
      clearAll: () => set({ entries: [], activeId: null }),
    }),
    {
      name: QUERY_HISTORY_STORAGE_KEY,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        entries: state.entries,
        activeId: state.activeId,
      }),
    },
  ),
)

export function selectActiveEntry(
  state: QueryHistoryState,
): QueryHistoryEntry | null {
  if (!state.activeId) {
    return null
  }
  return state.entries.find((entry) => entry.id === state.activeId) ?? null
}
