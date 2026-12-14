/**
 * Vite build/dev configuration.
 * Dev server proxies /api and /health to the FastAPI backend so the browser talks to ONE
 * origin (same as production behind nginx): session cookies stay first-party and no CORS
 * is needed. Override the backend with VITE_DEV_API_TARGET.
 */
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const target = process.env.VITE_DEV_API_TARGET || 'http://localhost:8000';
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': target, '/health': target } },
  preview: { port: 4173, proxy: { '/api': target, '/health': target } },
});
