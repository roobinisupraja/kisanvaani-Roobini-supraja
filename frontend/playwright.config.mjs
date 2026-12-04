import { defineConfig } from '@playwright/test';

const browserPath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
const port = Number(process.env.PLAYWRIGHT_PORT || 3100);
const baseURL = 'http://127.0.0.1:' + port;
export default defineConfig({
  testDir: './tests',
  workers: 1,
  timeout: 40000,
  expect: { timeout: 8000 },
  use: {
    baseURL,
    launchOptions: {
      executablePath: browserPath || undefined,
      args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'],
    },
  },
  webServer: process.env.PLAYWRIGHT_EXTERNAL_SERVER === '1' ? undefined : {
    command: 'node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port ' + port,
    url: baseURL,
    reuseExistingServer: false,
    timeout: 60000,
  },
});
