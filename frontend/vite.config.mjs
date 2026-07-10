import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  root: import.meta.dirname,
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: `http://${process.env.API_HOST || "127.0.0.1"}:${process.env.API_PORT || 5177}`,
        changeOrigin: true
      },
      "/ws": {
        target: `ws://${process.env.API_HOST || "127.0.0.1"}:${process.env.API_PORT || 5177}`,
        changeOrigin: true,
        ws: true
      }
    }
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    chunkSizeWarningLimit: 650,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules/echarts")) return "echarts";
          if (id.includes("node_modules/vue")) return "vue";
        }
      }
    }
  }
});
