import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The API in development. compose.yaml's dev server runs in its own container, where the API is http://api:8080:
// set API_PROXY_TARGET there.
const apiTarget = process.env.API_PROXY_TARGET ?? "http://127.0.0.1:8080";

export default defineConfig({
  plugins: [react()],
  // The manual's chunk (three.js, drei, the sheet) is about 1.25 MB before gzip and loads only when the manual
  // opens; the first screens are a separate chunk of about 250 kB.
  build: { chunkSizeWarningLimit: 1400 },
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: { "/api": { target: apiTarget, changeOrigin: false } },
  },
});
