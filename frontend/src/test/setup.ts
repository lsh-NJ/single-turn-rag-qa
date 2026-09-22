import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

/**
 * Node 25 暴露了一个实验性的 `localStorage` 全局，会遮蔽 jsdom 的实现，
 * 导致 `setItem` / `clear` 不存在。这里提供一个内存版 Storage 供测试使用。
 */
function createMemoryStorage(): Storage {
  let store = new Map<string, string>()
  return {
    get length() {
      return store.size
    },
    clear() {
      store = new Map()
    },
    getItem(key: string) {
      return store.has(key) ? (store.get(key) as string) : null
    },
    key(index: number) {
      return Array.from(store.keys())[index] ?? null
    },
    removeItem(key: string) {
      store.delete(key)
    },
    setItem(key: string, value: string) {
      store.set(key, String(value))
    },
  }
}

const memoryStorage = createMemoryStorage()

// 必须在测试模块导入前替换，因为 zustand persist 在 store 创建时就读取 storage。
Object.defineProperty(globalThis, 'localStorage', {
  configurable: true,
  get: () => memoryStorage,
})
Object.defineProperty(window, 'localStorage', {
  configurable: true,
  get: () => memoryStorage,
})

afterEach(() => {
  cleanup()
  memoryStorage.clear()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

// jsdom 没有 matchMedia，antd 的响应式组件需要它。
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }),
})

// jsdom 不支持 getComputedStyle 的伪元素参数；rc-util 测滚动条时会传它，
// 这里忽略第二个参数，避免 Drawer 打开时抛 "Not implemented"。
const getComputedStyle = window.getComputedStyle.bind(window)
Object.defineProperty(window, 'getComputedStyle', {
  writable: true,
  value: (element: Element) => getComputedStyle(element),
})

