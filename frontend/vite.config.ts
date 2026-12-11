import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The built app is served by FastAPI from frontend/dist, so the production
// build uses relative asset paths. In development, `npm run dev` proxies the
// API to the Python process on port 8000.
export default defineConfig({
  plugins: [react()],
  base: './',
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
  build: { outDir: 'dist', emptyOutDir: true, sourcemap: false },
});
