import process from 'node:process'
import react, { reactCompilerPreset } from '@vitejs/plugin-react'
import babel from '@rolldown/plugin-babel'
import { defineConfig } from 'vite'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/image_studio/' : '/',
  build: {
    rolldownOptions: {
      // The React Compiler (Babel) is most of the build time by design; don't report it.
      checks: { pluginTimings: false },
      output: {
        // Pages are lazy-loaded (src/routes/AppRoutes.jsx); React itself gets one
        // long-lived chunk so a deploy that only changes app code keeps it cached.
        codeSplitting: {
          groups: [
            {
              name: 'react-vendor',
              test: /node_modules[\\/](react|react-dom|react-router|react-router-dom|scheduler)[\\/]/,
              priority: 2,
            },
          ],
        },
      },
    },
  },
  plugins: [
    react(),
    babel({ presets: [reactCompilerPreset()] }),
    tailwindcss()
  ],
  server: {
    host: '127.0.0.1',
    proxy: {
      '/api': {
        // Override to point a second dev server at another local backend.
        target: process.env.SKU_PLATFORM_API_PROXY_TARGET || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'jsdom',
    clearMocks: true,
  },
}))
