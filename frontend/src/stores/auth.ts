import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'

/**
 * 认证状态。只负责 token / 当前用户名与持久化，不掺业务请求。
 *
 * - 后端登录只返回 token，不返回用户对象，因此用户名在登录成功后一并写入；
 * - token 失效由 API 客户端的 401 处理触发 `clearSession`；
 * - persist 只保存 token 与 username，不保存瞬时 UI 状态。
 */
export interface AuthState {
  token: string | null
  username: string | null
  setSession: (token: string, username: string) => void
  clearSession: () => void
}

export const AUTH_STORAGE_KEY = 'rag-auth'

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      username: null,
      setSession: (token, username) => set({ token, username }),
      clearSession: () => set({ token: null, username: null }),
    }),
    {
      name: AUTH_STORAGE_KEY,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        token: state.token,
        username: state.username,
      }),
    },
  ),
)

export const selectIsAuthenticated = (state: AuthState): boolean =>
  Boolean(state.token)
