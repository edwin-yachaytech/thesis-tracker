import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// En desarrollo (npm run dev) las llamadas a /api se envían a la API de FastAPI.
// Al compilar (npm run build) el resultado se escribe en ../app/static y FastAPI lo sirve.
export default defineConfig({
  plugins: [react()],
  build: { outDir: '../app/static', emptyOutDir: true },
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000' } },
})
