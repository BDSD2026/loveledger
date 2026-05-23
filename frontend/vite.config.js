export default {
  server: {
    port: 5173,
    proxy: {
      '/ws': { target: 'ws://localhost:8000', ws: true },
      '/health': 'http://localhost:8000',
      '/archetypes': 'http://localhost:8000',
      '/join': 'http://localhost:8000',
      '/show': 'http://localhost:8000',
    }
  },
  build: { outDir: 'dist', emptyOutDir: true }
}
