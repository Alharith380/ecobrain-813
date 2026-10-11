import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The API is read-only and serves artifacts from the repository root. In
// development it runs on a different port, so the proxy below keeps the browser
// on a single origin and avoids any CORS surprise mid-demo.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.VITE_API_TARGET ?? 'http://localhost:5199',
        changeOrigin: true,
      },
    },
  },
  build: { outDir: 'dist', sourcemap: true },
})