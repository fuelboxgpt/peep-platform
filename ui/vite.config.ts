import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Built files go to ui/dist; the API serves index.html at / and dist/assets/* at /assets/* (N-117).
// `npm run dev` proxies /api to a running API on 127.0.0.1:8080 (sign in there first with the PEEP shortcut).
export default defineConfig({
  plugins: [react()],
  build: { outDir: "dist", assetsDir: "assets", sourcemap: false, assetsInlineLimit: 0 },
  server: { host: "127.0.0.1", port: 5173, proxy: { "/api": "http://127.0.0.1:8080" } },
  test: { environment: "jsdom", include: ["src/**/*.test.{ts,tsx}"] },
});
