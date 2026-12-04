import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: 'e2e', workers: 1,
  webServer: [
    { command: '../.venv/bin/python e2e/stack.py', url: 'http://localhost:5001/healthz', reuseExistingServer: false, timeout: 60000 },
    { command: 'npx vite', url: 'http://localhost:5173', reuseExistingServer: false },
  ],
  use: { baseURL: 'http://localhost:5173' },
})
