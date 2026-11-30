import { defineConfig, devices } from '@playwright/test'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const data = process.env.NONIMAKE_E2E_DATA || mkdtempSync(join(tmpdir(), 'nonimake-e2e-'))
const python = process.env.NONIMAKE_TEST_PYTHON || (process.platform === 'win32' ? '../.venv/Scripts/python.exe' : '../.venv/bin/python')
const origin = 'http://127.0.0.1:18766'

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  workers: 1,
  timeout: 35000,
  use: {
    ...devices['Desktop Chrome'],
    viewport: { width: 1440, height: 900 },
    baseURL: origin,
    launchOptions: { executablePath: process.env.CHROMIUM_PATH || undefined },
  },
  webServer: {
    command: `"${python}" -m uvicorn nonimake.app:app --app-dir ../backend --host 127.0.0.1 --port 18766 --no-access-log`,
    env: { NONIMAKE_DEMO: '1', NONIMAKE_DATA_DIR: data, NONIMAKE_BACKUP_HOURS: '0', NONIMAKE_BACKUP_DIR: join(data, 'backups') },
    url: origin + '/api/health',
    reuseExistingServer: false,
    timeout: 25000,
  },
})
