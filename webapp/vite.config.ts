import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // 0.0.0.0 is required so Chrome-on-Windows can reach the WSL dev server
    // via wsl-localhost forwarding. Do NOT change to 'localhost' without also
    // setting up explicit WSL localhost forwarding. See README §Dashboard.
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
  },
})
