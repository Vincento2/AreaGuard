import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const frontendRoot = fileURLToPath(new URL('.', import.meta.url))

const outputDirectory = resolve(
  frontendRoot,
  '../custom_components/area_guard/www/panel',
)

export default defineConfig({
  base: './',

  plugins: [vue()],

  // Vue verwendet intern process.env.NODE_ENV.
  // Im Vite-Library-Modus muss dieser Ausdruck explizit ersetzt werden,
  // da im Browser keine Node.js-process-Variable existiert.
  define: {
    'process.env.NODE_ENV': JSON.stringify('production'),
  },

  publicDir: false,

  build: {
    lib: {
      entry: resolve(frontendRoot, 'src/panel.ts'),
      formats: ['es'],
      fileName: () => 'area-guard-panel.js',
    },

    outDir: outputDirectory,

    // Ausschließlich den Panel-Ordner leeren.
    // Die Compact Card bleibt unangetastet.
    emptyOutDir: true,

    cssCodeSplit: false,
    sourcemap: false,
    target: 'es2022',
  },
})