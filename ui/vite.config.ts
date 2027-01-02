import { fileURLToPath, URL } from 'node:url'

import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (id.includes('lucide-react')) return 'icons'
          if (
            id.includes('@radix-ui') ||
            id.includes('@floating-ui') ||
            id.includes('react-remove-scroll') ||
            id.includes('aria-hidden')
          ) {
            return 'radix'
          }
          if (id.includes('/react/') || id.includes('/react-dom/') || id.includes('/scheduler/')) {
            return 'react'
          }
          return 'vendor'
        },
      },
    },
  },
  server: {
    port: 1420,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:12000',
        changeOrigin: true,
        configure: (proxy) => {
          // The Python runtime checks Origin against its own Host. Vite is the
          // development origin, so the proxy presents the runtime's origin to
          // the same-origin guard; the browser still sees one Vite origin.
          proxy.on('proxyReq', (request) => {
            request.setHeader('origin', 'http://127.0.0.1:12000')
          })
        },
      },
    },
    watch: {
      ignored: [
        '**/node_modules/**',
        '**/.git/**',
        '**/src-tauri/target/**',
      ],
    },
  },
  clearScreen: false,
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    css: true,
    restoreMocks: true,
  },
})
