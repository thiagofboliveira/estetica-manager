/// <reference types="vitest/config" />
import path from 'node:path'
import diagnostics_channel from 'node:diagnostics_channel'
import nodeCrypto from 'node:crypto'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import { defineConfig } from 'vite'

// Polyfill para Node 18 (tracingChannel e crypto)
if (!(diagnostics_channel as any).tracingChannel) {
  (diagnostics_channel as any).tracingChannel = () => ({
    start: { publish: () => {} },
    end: { publish: () => {} },
    asyncStart: { publish: () => {} },
    asyncEnd: { publish: () => {} },
    error: { publish: () => {} },
    trace: (fn: any) => fn(),
  })
}

if (!globalThis.crypto) {
  globalThis.crypto = nodeCrypto.webcrypto as any;
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      injectRegister: 'auto',
      // SW próprio: precisa tratar eventos de push e clique na notificação.
      strategies: 'injectManifest',
      srcDir: 'sw',
      filename: 'sw.ts',
      injectManifest: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg}'],
      },
      devOptions: { enabled: false },
      manifest: {
        name: "Estética Manager",
        short_name: "Estética",
        start_url: "/",
        display: "standalone",
        background_color: "#ffffff",
        theme_color: "#8b5cf6",
        icons: [
          { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "/icon-512.png", sizes: "512x512", type: "image/png" }
        ]
      }
    })
  ],
  server: {
    host: true,
    allowedHosts: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
      '/dev': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
    },
  },
  resolve: {
    alias: { '@': path.resolve(import.meta.dirname, './src') },
  },
  test: {
    environment: 'happy-dom',
    globalSetup: ['./src/test/globalSetup.ts'],
    // O cliente HTTP lê VITE_API_URL ao carregar; sem .env.local (CI) o import quebrava.
    env: { VITE_API_URL: 'http://localhost:8000/api/v1' },
    globals: false,
    pool: 'vmThreads',
    // react-router-dom: o entry CJS faz require de um .mjs e quebra no vmThreads.
    alias: { 'react-router-dom': path.resolve(__dirname, 'node_modules/react-router-dom/dist/index.mjs') },
  },
})
