import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

const devApiTarget = process.env.VITE_DEV_API_TARGET ?? 'http://localhost:8000'

// 开发模式通过 Vite 代理转发后端路径，避免为了本地联调修改后端 CORS。
const apiProxy = {
  '/auth': { target: devApiTarget, changeOrigin: true },
  '/rag': { target: devApiTarget, changeOrigin: true },
  '/health': { target: devApiTarget, changeOrigin: true },
}

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: apiProxy,
  },
  preview: {
    port: 4173,
  },
  build: {
    // Ant Design 是被指定的重型 UI 框架，单 chunk 超过默认 500KB 属预期；
    // 这里保留 vendor 分包用于缓存，并把阈值调整到可接受范围。
    chunkSizeWarningLimit: 1100,
    rollupOptions: {
      output: {
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
          antd: ['antd', '@ant-design/icons'],
          data: ['@tanstack/react-query', 'zustand'],
        },
      },
    },
  },
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
    include: ['src/**/*.test.{ts,tsx}'],
  },
})
