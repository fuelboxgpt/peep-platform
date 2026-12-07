import { defineConfig, devices } from "@playwright/test";

// Runs against a PEEP stack that is already up on 127.0.0.1:8080 (CI job `stack`, or locally after `docker compose up`).
// The plain install key is read from PEEP_E2E_INSTALL_KEY or ../secrets/install_key (what the launcher holds).
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.PEEP_E2E_BASE_URL ?? "http://127.0.0.1:8080",
    trace: "retain-on-failure",
    channel: process.env.PEEP_E2E_CHANNEL || undefined,      // e.g. "chrome" to use an installed Chrome
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
