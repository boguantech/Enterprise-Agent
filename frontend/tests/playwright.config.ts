import { defineConfig } from "@playwright/test";

const narrowViewport = { width: 390, height: 844 };

export default defineConfig({
  testDir: ".",
  timeout: 30000,
  retries: 1,
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: process.env.ACCEPTANCE_BASE_URL ?? "http://127.0.0.1:3005",
    headless: true,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    actionTimeout: 20000,
    navigationTimeout: 30000,
  },
  projects: [
    {
      name: "chromium",
      use: { browserName: "chromium" },
    },
    {
      name: "firefox",
      use: { browserName: "firefox" },
    },
    {
      name: "webkit",
      use: { browserName: "webkit" },
    },
    {
      name: "chromium-narrow",
      use: { browserName: "chromium", viewport: narrowViewport },
    },
    {
      name: "firefox-narrow",
      use: { browserName: "firefox", viewport: narrowViewport },
    },
    {
      name: "webkit-narrow",
      use: { browserName: "webkit", viewport: narrowViewport },
    },
  ],
});
