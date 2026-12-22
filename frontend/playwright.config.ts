import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  workers: 1,
  use: {
    baseURL: process.env.BASE_URL || "http://127.0.0.1:8080",
    channel: process.env.PW_CHANNEL,
    locale: "ru-RU",
    screenshot: "only-on-failure",
  },
});
