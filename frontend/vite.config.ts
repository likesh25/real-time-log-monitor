import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const apiTarget = "http://localhost:8000";

export default defineConfig(({ command }) => ({
  plugins: [react(), tailwindcss()],
  base: command === "build" ? "/dashboard/" : "/",
  server: {
    port: 5173,
    proxy: {
      "/logs": apiTarget,
      "/alerts": apiTarget,
      "/stats": apiTarget,
      "/anomalies": apiTarget,
      "/config": apiTarget,
      "/health": apiTarget,
      "/system": apiTarget,
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    globals: true,
    css: true,
    restoreMocks: true,
  },
}));
