import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  // Relative asset URLs keep the same build usable at the GitHub Pages
  // repository subpath and on an independently hosted root domain.
  base: './',
  plugins: [react()],
})
