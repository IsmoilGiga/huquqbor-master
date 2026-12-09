import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Build natijasi templates/dist ga tushadi — Django (whitenoise) uni o'zi beradi, Node faqat dasturchiga kerak.
export default defineConfig({
  plugins: [react()],
  build: { outDir: "dist", emptyOutDir: true, assetsDir: "assets", sourcemap: false,
           chunkSizeWarningLimit: 900 },
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000", "/health": "http://127.0.0.1:8000" } },
});
