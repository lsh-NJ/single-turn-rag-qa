import { beforeEach, describe, expect, it } from 'vitest'

import {
  AUTH_STORAGE_KEY,
  selectIsAuthenticated,
  useAuthStore,
} from './auth'

describe('auth store', () => {
  beforeEach(() => {
    useAuthStore.setState({ token: null, username: null })
    window.localStorage.clear()
  })

  it('setSession 写入 token 与用户名', () => {
    useAuthStore.getState().setSession('token-123', 'alice')

    const state = useAuthStore.getState()
    expect(state.token).toBe('token-123')
    expect(state.username).toBe('alice')
    expect(selectIsAuthenticated(state)).toBe(true)
  })

  it('clearSession 清空认证状态', () => {
    useAuthStore.getState().setSession('token-123', 'alice')
    useAuthStore.getState().clearSession()

    const state = useAuthStore.getState()
    expect(state.token).toBeNull()
    expect(state.username).toBeNull()
    expect(selectIsAuthenticated(state)).toBe(false)
  })

  it('token 与用户名持久化到 localStorage', () => {
    useAuthStore.getState().setSession('token-abc', 'bob')

    const raw = window.localStorage.getItem(AUTH_STORAGE_KEY)
    expect(raw).toBeTruthy()
    expect(JSON.parse(raw as string).state).toMatchObject({
      token: 'token-abc',
      username: 'bob',
    })
  })

  it('从 localStorage 恢复会话', async () => {
    window.localStorage.setItem(
      AUTH_STORAGE_KEY,
      JSON.stringify({ state: { token: 'restored', username: 'carol' }, version: 0 }),
    )

    await useAuthStore.persist.rehydrate()

    const state = useAuthStore.getState()
    expect(state.token).toBe('restored')
    expect(state.username).toBe('carol')
  })
})
