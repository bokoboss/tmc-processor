import {fileURLToPath} from 'node:url'

export default {
  resolve: {alias: {'./api.ts': fileURLToPath(new URL('./client.ts', import.meta.url))}},
  build: {outDir: '../dist/browser', emptyOutDir: true},
}
