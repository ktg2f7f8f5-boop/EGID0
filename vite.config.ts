import { cp, copyFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

const rootDir = fileURLToPath(new URL('.', import.meta.url))
const distDir = resolve(rootDir, 'dist')

const preserveStandaloneShellAssets: Plugin = {
  name: 'egid-preserve-standalone-shell-assets',
  apply: 'build',
  async closeBundle() {
    // The legacy HTML and its service worker use stable, unhashed paths.
    // Vite bundles imported assets, but it does not publish arbitrary root
    // directories or the service worker automatically.
    await Promise.all([
      cp(resolve(rootDir, 'frontend'), resolve(distDir, 'frontend'), { recursive: true }),
      cp(resolve(rootDir, 'fonts'), resolve(distDir, 'fonts'), { recursive: true }),
      ...[
        'sw.js',
        'manifest.webmanifest',
        'icon-192.png',
        'icon-512.png',
        'icon-512-maskable.png',
        'apple-touch-icon-180.png',
        'robots.txt',
      ].map((file) => copyFile(resolve(rootDir, file), resolve(distDir, file))),
    ])
  },
}

const reactAppOutputPath: Plugin = {
  name: 'egid-react-app-output-path',
  enforce: 'post',
  generateBundle(_options, bundle) {
    const sourceEntry = bundle['src/app-entry.html']
    if (sourceEntry?.type === 'asset') {
      delete bundle['src/app-entry.html']
      sourceEntry.fileName = 'app/index.html'
      bundle['app/index.html'] = sourceEntry
    }
  },
}

export default defineConfig({
  base: './',
  plugins: [react(), reactAppOutputPath, preserveStandaloneShellAssets],
  // Keep the standalone EGID experience at the root and the compiled app separate.
  build: {
    rollupOptions: {
      input: {
        legacy: 'index.html',
        app: 'src/app-entry.html',
      },
    },
  },
})
