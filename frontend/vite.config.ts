import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("/recharts/") || id.includes("/d3-")) return "charts";
          if (id.includes("/wavesurfer.js/")) return "player";
        },
      },
    },
  },
  plugins: [react(), tailwindcss()],
  server: { proxy: { "/api": "http://127.0.0.1:8017" } },
});
