import { defineConfig } from "@playwright/test";
export default defineConfig({
  timeout: 180000,
  use: {
    baseURL: process.env.BASE_URL || "http://localhost:5177",
    channel: process.env.CI ? undefined : "chrome",
    viewport: { width: 1440, height: 1040 },
    video: process.env.DEMO ? "on" : "off",
  },
});
