import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // Avoids CORS: the browser talks to Vite, Vite forwards to FastAPI.
      "/api": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
});
