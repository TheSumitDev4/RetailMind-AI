import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig(({ mode }) => ({
  ...(mode === "tour"
    ? { root: "tour", publicDir: "../public", base: "./" }
    : {}),
  plugins: [react(), tailwindcss()],
  build: {
    license: { fileName: "dependencies.md" },
    rollupOptions: {
      output: {
        manualChunks: {
          charts: ["recharts"],
          store: ["@reduxjs/toolkit"],
        },
      },
    },
  },
  server: { proxy: { "/api": "http://127.0.0.1:8100" } },
}));
