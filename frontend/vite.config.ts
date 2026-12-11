import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { version } from './package.json'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  // The version of this build, which the backend, desktop app, and Android app share.
  define: { __APP_VERSION__: JSON.stringify(version) },
  server: {
    // Forward API calls to the local reader server to avoid CORS setup.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
