// Vite config for the two pages (index.html: pipeline, analytics.html: charts).
//
// `npm run dev` and `npm run preview` serve /config.json pointing the pages at /api,
// and answer /api with a mock of the pipeline API (mock/mockApi.js), so the pages
// work with no AWS and no Python. To use a deployed stack instead, set
// API_PROXY_TARGET to its ApiEndpoint output: /api is then proxied there (same
// origin for the browser, so no CORS setup is needed).
//
// Mock options (environment variables): MOCK_FAIL=parse,vectorize makes those runs
// fail; MOCK_NO_DATA=1 makes /api/visualize return 404 like a fresh stack;
// MOCK_PAYLOAD=path/to/payload.json replaces the bundled sample payload.
//
// Only these variables are read. Vite's loadEnv isn't used, so no .env file is read.

import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";
import { createMockApi } from "./mock/mockApi.js";

const ROOT = fileURLToPath(new URL(".", import.meta.url));
const SAMPLE_PAYLOAD = resolve(ROOT, "src/test/fixtures/visualize-payload.json");

/** /config.json and, unless proxying, the mock API, for the dev and preview servers. */
function localBackend({ proxyTarget }) {
  const install = (server) => {
    let mock = null;
    if (!proxyTarget) {
      const payloadPath = process.env.MOCK_PAYLOAD ? resolve(process.env.MOCK_PAYLOAD) : SAMPLE_PAYLOAD;
      mock = createMockApi({
        fail: (process.env.MOCK_FAIL || "").split(",").map((s) => s.trim()).filter(Boolean),
        payload: process.env.MOCK_NO_DATA ? null : JSON.parse(readFileSync(payloadPath, "utf-8")),
      });
    }
    server.middlewares.use((req, res, next) => {
      const path = (req.url || "").split("?", 1)[0];
      if (path === "/config.json") {
        res.setHeader("Content-Type", "application/json");
        res.setHeader("Cache-Control", "no-store");
        res.end(JSON.stringify({ apiEndpoint: "/api" }));
        return;
      }
      if (mock) return mock(req, res, next);
      return next();
    });
    server.httpServer?.once("listening", () => {
      const where = proxyTarget ? `proxying /api to ${proxyTarget}` : "mock API at /api";
      server.config.logger.info(`  ➜  Backend: ${where}`);
    });
  };
  return { name: "local-backend", configureServer: install, configurePreviewServer: install };
}

export default defineConfig(() => {
  const proxyTarget = (process.env.API_PROXY_TARGET || "").trim().replace(/\/+$/, "");
  const proxy = proxyTarget
    ? { "/api": { target: proxyTarget, changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, "") } }
    : undefined;

  return {
    plugins: [react(), tailwindcss(), localBackend({ proxyTarget })],
    build: {
      rolldownOptions: {
        input: {
          index: resolve(ROOT, "index.html"),
          analytics: resolve(ROOT, "analytics.html"),
        },
      },
      // Plotly is one ~4.6 MB chunk, loaded only when the analytics page draws a chart.
      chunkSizeWarningLimit: 5000,
    },
    server: { host: "127.0.0.1", port: 5173, proxy },
    preview: { host: "127.0.0.1", port: 4173, proxy },
    test: {
      environment: "jsdom",
      setupFiles: ["./src/test/setup.js"],
      include: ["src/**/*.test.{js,jsx}", "mock/**/*.test.js"],
      css: false,
    },
  };
});
