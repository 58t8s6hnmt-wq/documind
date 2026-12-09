import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    host: true,
    // 通过内网穿透的临时域名访问时，Vite 会校验 Host 头，这里放开
    allowedHosts: true,
    proxy: {
      // 开发期由 Vite 代理到后端，顺便绕开跨域
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  // 生产预览：给外网演示用，静态产物 + 同样的 /api 代理
  preview: {
    port: 4173,
    host: true,
    allowedHosts: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
