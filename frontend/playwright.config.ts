import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  timeout: 90000,
  expect: { timeout: 15000 },
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:3317",
    viewport: { width: 1600, height: 1000 },
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: `"${process.env.TEST_PYTHON || "python"}" -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8317`,
      url: "http://127.0.0.1:8317/api/health",
      reuseExistingServer: false,
      env: { DATABASE_URL: "sqlite:///./test-browser.db", GEMINI_API_KEY: "" },
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 3317 --strictPort",
      url: "http://127.0.0.1:3317",
      reuseExistingServer: false,
      env: { API_TARGET: "http://127.0.0.1:8317" },
    },
  ],
});
