import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    chunkSizeWarningLimit: 1200,
    rollupOptions: {
      output: {
        manualChunks: {
          "mapbox-vendor": ["mapbox-gl", "react-map-gl"],
          "charts-vendor": ["recharts"],
          "react-vendor": ["react", "react-dom", "@tanstack/react-query", "axios"],
        },
      },
    },
  },
});
