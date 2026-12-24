import { fileURLToPath } from 'node:url'
import { defineConfig } from '@playwright/test'

const baseURL = 'http://127.0.0.1:5174'

export default defineConfig({
  testDir: '.',
  outputDir: '../test-results',
  timeout: 30_000,
  workers: 1,
  use: { baseURL, browserName: 'chromium', channel: process.env.E2E_CHANNEL, trace: 'retain-on-failure' },
  projects: [
    { name: 'simulated', testMatch: 'simulated.spec.ts' },
    ...(process.env.E2E_LIVE === '1' ? [{ name: 'live', testMatch: 'live.spec.ts' }] : []),
  ],
  webServer: process.env.E2E_EXTERNAL === '1' ? undefined : {
    cwd: fileURLToPath(new URL('..', import.meta.url)),
    command: 'npm run dev -- --host 127.0.0.1 --port 5174',
    url: baseURL,
    reuseExistingServer: false,
  },
})
