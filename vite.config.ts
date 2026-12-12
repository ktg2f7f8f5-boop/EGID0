import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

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
  // Relative asset URLs keep the same build usable at the GitHub Pages
  // repository subpath and on an independently hosted root domain.
  base: './',
  plugins: [react(), reactAppOutputPath],
  // Keep the legacy preview as the root entry while building React separately.
  // The React source HTML lives under src/ so branch-based Pages publishing
  // cannot expose an uncompiled TSX entrypoint.
  build: {
    rollupOptions: {
      input: {
        legacy: 'index.html',
        app: 'src/app-entry.html',
      },
    },
  },
})
