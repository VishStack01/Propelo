import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

export default defineConfig({
  base: "./",
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "src"),
      // Radix locks page scrolling by adding a <style> to the page, which the window's security policy refuses. This
      // window's page never scrolls, so there is nothing to lock.
      "react-remove-scroll": path.resolve(import.meta.dirname, "src/lib/no-scroll-lock.tsx"),
    },
  },
  // Flat file names: the local service hands out one folder of files, listed at start. No data: addresses either,
  // because the security policy allows fonts only from the app itself.
  build: { outDir: "dist", emptyOutDir: true, assetsDir: "", assetsInlineLimit: 0, chunkSizeWarningLimit: 1500, modulePreload: { polyfill: false } },
})
