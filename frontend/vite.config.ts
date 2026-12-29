import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const localServer = {
  host: '127.0.0.1',
  port: 5173,
  strictPort: true,
  proxy: { '/api': 'http://127.0.0.1:8000' },
}

export default defineConfig({
  plugins: [vue()],
  server: localServer,
  preview: localServer,
})
